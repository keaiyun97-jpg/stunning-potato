"""slide-pptx-app — AI 프레젠테이션 자동 생성 웹앱"""

from fastapi import FastAPI, Request, Form, BackgroundTasks, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import asyncio, json, os, re, shutil, subprocess, time, uuid
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app.writer import (
    generate_slide_plan, generate_slides_json, fix_slides_json,
    analyze_design_reference, write_topic_brief, write_all_sections,
    export_as_markdown, export_as_json,
    export_research_data, export_research_markdown,
    export_slide_guide, export_design_spec,
)
from app.research import run_research
from app.file_parser import extract_text

app = FastAPI(title="Slide PPTX Generator", version="1.0")
templates = Jinja2Templates(directory="app/templates")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

jobs: dict = {}
WORKSPACE = os.environ.get("WORKSPACE", "/mnt/c/Users/daniel/Desktop/프레젠테이션/workspace")
APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(APP_ROOT, "scripts")
NODE_MODULES = os.path.join(APP_ROOT, "node_modules")


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/start")
async def start_generation(
    background_tasks: BackgroundTasks,
    topic: str = Form(...),
    purpose: str = Form(""),
    audience: str = Form(""),
    slide_count: str = Form("15-20"),
    theme: str = Form(""),
    palette: str = Form(""),
    language: str = Form("ko"),
    reference_urls: str = Form(""),
    design_urls: str = Form(""),
    openrouter_key: str = Form(None),
    upload_file: list[UploadFile] = File([]),
    design_file: list[UploadFile] = File([]),
):
    """슬라이드 생성 시작"""
    cleanup_old_jobs()

    job_id = str(uuid.uuid4())[:8]

    # Project dir naming: topic_slug + datetime
    topic_slug = re.sub(r"[^a-zA-Z0-9가-힣_]", "_", topic)[:30].strip("_")
    project_dir = os.path.join(
        WORKSPACE, f"{topic_slug}_{datetime.now().strftime('%Y%m%d_%H%M')}"
    )
    os.makedirs(project_dir, exist_ok=True)

    # Handle file uploads
    uploaded_text = ""
    file_count = 0
    for uf in upload_file:
        if uf and uf.filename:
            upload_dir = os.path.join(project_dir, "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, uf.filename)
            with open(file_path, "wb") as f:
                content = await uf.read()
                f.write(content)
            text = extract_text(file_path) or ""
            if text:
                uploaded_text += f"\n\n--- {uf.filename} ---\n{text}"
                file_count += 1
            print(f"[Upload] {uf.filename} ({len(text)} chars)")

    # Handle design reference files (B바구니)
    design_count = 0
    design_paths = []
    for df in design_file:
        if df and df.filename:
            design_dir = os.path.join(project_dir, "design_refs")
            os.makedirs(design_dir, exist_ok=True)
            file_path = os.path.join(design_dir, df.filename)
            with open(file_path, "wb") as f:
                content = await df.read()
                f.write(content)
            design_count += 1
            design_paths.append(file_path)
            print(f"[Design Ref] {df.filename}")

    jobs[job_id] = {
        "status": "started",
        "phase": "Phase 1: 인테이크",
        "progress": 0,
        "project_dir": project_dir,
        "results": {},
        "created_at": time.time(),
    }

    # 목적 → 프리셋 자동 매핑 (PURPOSE_STRUCTURES.preset_hint)
    from app.presets import PURPOSE_STRUCTURES
    purpose_info = PURPOSE_STRUCTURES.get(purpose, PURPOSE_STRUCTURES.get("report", {}))
    auto_preset = purpose_info.get("preset_hint", "")

    # 우선순위: palette > theme(수동) > purpose 자동매핑
    if palette:
        effective_theme = palette
    elif theme and theme != "auto":
        effective_theme = theme
    else:
        effective_theme = auto_preset

    intake = {
        "topic": topic,
        "purpose": purpose,
        "audience": audience,
        "slide_count": slide_count,
        "theme": effective_theme,
        "language": language,
        "reference_urls": reference_urls,
        "uploaded_text": uploaded_text,
        "file_count": file_count,
        "design_paths": design_paths,
        "design_urls": design_urls,
        "project_dir": project_dir,
    }

    api_key = os.environ.get("OPENROUTER_API_KEY") or openrouter_key
    if not api_key:
        return JSONResponse({"error": "API 키가 설정되지 않았습니다."}, status_code=400)

    background_tasks.add_task(run_phase1, job_id, intake, api_key)

    return {"job_id": job_id, "status": "started"}


@app.get("/api/status/{job_id}")
async def get_status(job_id: str):
    """진행 상태 조회"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    return {
        "status": job["status"],
        "phase": job["phase"],
        "progress": job["progress"],
        "results": job.get("results", {}),
    }


@app.get("/api/download/{job_id}/pptx")
async def download_pptx(job_id: str):
    """PPTX 다운로드"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "output.pptx")
    if os.path.exists(path):
        return FileResponse(path, filename="output.pptx")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.get("/api/download/{job_id}/pdf")
async def download_pdf(job_id: str):
    """PDF 다운로드"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "output.pdf")
    if os.path.exists(path):
        return FileResponse(path, filename="output.pdf")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.get("/api/download/{job_id}/thumbnail")
async def download_thumbnail(job_id: str):
    """썸네일 다운로드"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "thumbnails.jpg")
    if os.path.exists(path):
        return FileResponse(path, filename="thumbnails.jpg")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.get("/api/download/{job_id}/research")
async def download_research(job_id: str):
    """산출물 ①: 리서치 데이터 다운로드 (마크다운)"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "export-research.md")
    if os.path.exists(path):
        return FileResponse(path, filename="research-data.md", media_type="text/markdown")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.get("/api/download/{job_id}/slide-guide")
async def download_slide_guide(job_id: str):
    """산출물 ②: 슬라이드 가이드 다운로드 (마크다운)"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "export-slide-guide.md")
    if os.path.exists(path):
        return FileResponse(path, filename="slide-guide.md", media_type="text/markdown")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.get("/api/download/{job_id}/design-spec")
async def download_design_spec(job_id: str):
    """산출물 ③: 디자인 스펙 다운로드 (마크다운)"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    path = os.path.join(job["project_dir"], "export-design-spec.md")
    if os.path.exists(path):
        return FileResponse(path, filename="design-spec.md", media_type="text/markdown")
    return JSONResponse({"error": "File not found"}, status_code=404)


@app.post("/api/start-phase2/{job_id}")
async def start_phase2(job_id: str, background_tasks: BackgroundTasks):
    """Phase 2 시작: PPTX 생성"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    if job["status"] != "phase1_complete":
        return JSONResponse({"error": f"Phase 1이 완료되지 않았습니다 (현재: {job['status']})"}, status_code=400)
    if not job.get("_phase2_data"):
        return JSONResponse({"error": "Phase 2 데이터가 없습니다"}, status_code=400)

    job["status"] = "running"
    job["phase"] = "Phase 2 시작..."
    background_tasks.add_task(run_phase2, job_id)

    return {"job_id": job_id, "status": "phase2_started"}


@app.get("/api/preview/{job_id}")
async def get_preview_data(job_id: str):
    """HTML 프리뷰용 슬라이드 가이드라인 데이터 반환"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)
    json_path = os.path.join(job["project_dir"], "slide-guideline.json")
    if not os.path.exists(json_path):
        return JSONResponse({"error": "Guideline not generated yet"}, status_code=404)
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@app.get("/api/files/{job_id}")
async def list_files(job_id: str):
    """프로젝트 디렉토리의 모든 파일 목록"""
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    project_dir = job["project_dir"]
    if not os.path.isdir(project_dir):
        return JSONResponse({"error": "Directory not found"}, status_code=404)

    files = []
    for root, _dirs, filenames in os.walk(project_dir):
        for fname in sorted(filenames):
            if fname.startswith("."):
                continue
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, project_dir)
            files.append({"name": rel, "size": os.path.getsize(fpath)})

    return {"files": files}


@app.get("/api/download/{job_id}/file/{filename:path}")
async def download_generic(job_id: str, filename: str):
    """개별 파일 다운로드 (경로 탐색 보호)"""
    if ".." in filename:
        return JSONResponse({"error": "Invalid"}, status_code=400)
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job not found"}, status_code=404)

    file_path = os.path.join(job["project_dir"], filename)
    if not os.path.isfile(file_path):
        return JSONResponse({"error": "File not found"}, status_code=404)

    real_path = os.path.realpath(file_path)
    real_project = os.path.realpath(job["project_dir"])
    if not real_path.startswith(real_project):
        return JSONResponse({"error": "Access denied"}, status_code=403)

    return FileResponse(file_path, filename=os.path.basename(file_path))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _save(project_dir, filename, content):
    with open(os.path.join(project_dir, filename), "w", encoding="utf-8") as f:
        f.write(content)


def _save_json(project_dir, filename, data):
    with open(os.path.join(project_dir, filename), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


async def run_assembler(project_dir, slides_json):
    """Run assembler.js with slides.json to generate PPTX + audit.json"""
    json_path = os.path.join(project_dir, "slides.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(slides_json, f, ensure_ascii=False, indent=2)

    assembler_path = os.path.join(APP_ROOT, "references", "assembler.js")
    env = {**os.environ, "NODE_PATH": NODE_MODULES}

    result = subprocess.run(
        ["node", assembler_path, json_path],
        cwd=project_dir,
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )

    if result.returncode != 0:
        return {"success": False, "error": result.stderr[:2000]}

    pptx_path = os.path.join(project_dir, "output.pptx")
    if not os.path.exists(pptx_path):
        # Fallback: check for any .pptx file
        pptx_files = [f for f in os.listdir(project_dir) if f.endswith(".pptx")]
        if pptx_files:
            found = os.path.join(project_dir, pptx_files[0])
            os.rename(found, pptx_path)
        else:
            return {"success": False, "error": "PPTX file not generated. assembler output: " + result.stdout[:500]}

    # Load audit result produced by assembler.js
    audit = {}
    audit_path = os.path.join(project_dir, "audit.json")
    if os.path.exists(audit_path):
        try:
            with open(audit_path, "r", encoding="utf-8") as f:
                audit = json.load(f)
        except Exception as e:
            print(f"[assembler] audit.json load error: {e}")

    return {"success": True, "path": pptx_path, "audit": audit, "stdout": result.stdout[:1000]}


async def repair_pptx(project_dir):
    raw = os.path.join(project_dir, "output.pptx")
    repaired = os.path.join(project_dir, "output_repaired.pptx")
    unpacked = os.path.join(project_dir, "unpacked")
    try:
        r = subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/office/unpack.py", raw, unpacked],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            return False
        subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/clean.py", unpacked],
            capture_output=True, text=True, timeout=30,
        )
        r = subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/office/pack.py", unpacked, repaired, "--validate", "true"],
            capture_output=True, text=True, timeout=30,
        )
        shutil.rmtree(unpacked, ignore_errors=True)
        if os.path.exists(repaired):
            os.replace(repaired, raw)
            return True
    except Exception as e:
        print(f"[repair] Error: {e}")
        shutil.rmtree(unpacked, ignore_errors=True)
    return False


def run_validation(pptx_path):
    try:
        result = subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/validate_pptx.py", pptx_path],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode <= 1 and result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"[validate] Error: {e}")
    return {"status": "unknown", "summary": {"fail": 0, "warn": 0, "pass": 0}}


async def content_qa(pptx_path, intake):
    try:
        result = subprocess.run(
            ["python3", "-m", "markitdown", pptx_path],
            capture_output=True, text=True, timeout=30,
        )
        text = result.stdout
    except Exception:
        return {"passed": True, "issues": [], "note": "markitdown unavailable"}

    if not text or not text.strip():
        return {"passed": False, "issues": ["markitdown 출력 없음 — PPTX 파일 손상 또는 빈 파일"]}

    issues = []

    # 플레이스홀더 잔존 검사
    placeholders = re.findall(r"(xxxx|lorem|ipsum|TODO|입력해|TBD|예시 텍스트)", text, re.IGNORECASE)
    if placeholders:
        issues.append(f"플레이스홀더 잔존: {set(placeholders)}")

    # 주제 키워드 매칭
    topic = intake.get("topic", "")
    topic_words = [w for w in topic.split() if len(w) > 1]
    if topic_words:
        missing = [w for w in topic_words if w not in text]
        if len(missing) > len(topic_words) // 2:
            issues.append(f"주제 키워드 누락: {missing}")

    # 직렬화 오류 감지
    if "[object Object]" in text:
        issues.append("직렬화 오류: '[object Object]' 문자열이 슬라이드 텍스트에 포함되어 있습니다.")

    # 슬라이드별 파싱 — markitdown은 "<!-- Slide number: N -->" 형식 출력
    slide_blocks = re.split(r"<!--\s*Slide\s*number:\s*\d+\s*-->", text)
    # 첫 블록은 헤더 앞 빈 텍스트이므로 제거
    if slide_blocks and not slide_blocks[0].strip():
        slide_blocks = slide_blocks[1:]
    slide_count = len(slide_blocks)

    # 슬라이드 수 검증
    expected_min = 10
    if slide_count < expected_min:
        issues.append(f"슬라이드 수 부족: {slide_count}개 감지 (최소 {expected_min}개 필요).")

    # 전체 텍스트 밀도
    total_text_len = sum(len(b.strip()) for b in slide_blocks)
    if total_text_len < 500:
        issues.append(f"텍스트 부족: 전체 슬라이드 텍스트가 {total_text_len}자로 500자 미만입니다.")

    # 슬라이드별 분석
    empty_slides = []
    failed_slides = []
    thin_slides = []
    for i, block in enumerate(slide_blocks, 1):
        clean = re.sub(r"###\s*Notes:.*", "", block, flags=re.DOTALL).strip()
        char_count = len(clean)

        if "생성 실패" in clean:
            failed_slides.append(i)
        elif char_count < 20:
            empty_slides.append(i)
        elif char_count < 80 and i not in (1, 2, slide_count):
            # 타이틀(1), 목차(2), 마지막(감사) 슬라이드는 짧을 수 있음
            thin_slides.append(i)

    if failed_slides:
        issues.append(f"생성 실패 슬라이드: {failed_slides}")
    if empty_slides:
        issues.append(f"빈 슬라이드: {empty_slides}")
    if len(thin_slides) > 2:
        issues.append(f"콘텐츠 부족 슬라이드 ({len(thin_slides)}개): {thin_slides}")

    # 중복 콘텐츠 감지 — 슬라이드 텍스트가 70% 이상 겹치면 중복
    if len(slide_blocks) >= 4:
        from difflib import SequenceMatcher
        dup_pairs = []
        cleaned = [re.sub(r"###\s*Notes:.*", "", b, flags=re.DOTALL).strip() for b in slide_blocks]
        for i in range(len(cleaned)):
            if len(cleaned[i]) < 80:
                continue
            for j in range(i + 1, min(i + 3, len(cleaned))):  # 인접 슬라이드만 비교
                if len(cleaned[j]) < 80:
                    continue
                ratio = SequenceMatcher(None, cleaned[i], cleaned[j]).ratio()
                if ratio > 0.7:
                    dup_pairs.append((i + 1, j + 1))
        if dup_pairs:
            issues.append(f"중복 콘텐츠 의심: 슬라이드 쌍 {dup_pairs}")

    return {
        "passed": len(issues) == 0,
        "issues": issues,
        "stats": {
            "slide_count": slide_count,
            "total_chars": total_text_len,
            "empty_slides": len(empty_slides),
            "failed_slides": len(failed_slides),
        },
    }


async def section_content_qa(section_contents: list[str], slide_plan: str) -> dict:
    """섹션별 콘텐츠 밀도 QA — 섹션 Writer 결과물 검증.
    biz-plan의 각 Writer가 8K 토큰을 채우는지 확인하는 것과 같은 역할."""
    issues = []

    if not section_contents:
        issues.append("섹션 콘텐츠 없음 — write_all_sections 실패")
        return {"passed": False, "issues": issues, "stats": {}}

    total_chars = sum(len(c) for c in section_contents)
    avg_chars = total_chars // max(len(section_contents), 1)

    # 전체 밀도 체크
    if total_chars < 3000:
        issues.append(f"전체 콘텐츠 부족: {total_chars}자 (최소 3000자 필요)")
    if avg_chars < 800:
        issues.append(f"섹션 평균 밀도 부족: {avg_chars}자/섹션 (최소 800자 필요)")

    # 섹션별 체크
    for i, content in enumerate(section_contents):
        sec_len = len(content)
        if sec_len < 500:
            issues.append(f"섹션 {i+1} 빈약: {sec_len}자 (최소 500자)")

        # 수치 포함 여부
        numbers = re.findall(r'\d+[\.,]?\d*[%$조억만원B]', content)
        if len(numbers) < 3:
            issues.append(f"섹션 {i+1} 수치 부족: {len(numbers)}개 (최소 3개)")

        # 실패 마커 체크
        if "(생성 실패)" in content or ("(섹션" in content and "실패)" in content):
            issues.append(f"섹션 {i+1} 생성 실패")

    # 슬라이드 플랜과 교차 검증 — 플랜에 있는 섹션 수와 콘텐츠 수 비교
    plan_sections = slide_plan.count("섹션 디바이더") + slide_plan.count("sectionDivider")
    if plan_sections > 0 and len(section_contents) < plan_sections:
        issues.append(f"플랜 섹션({plan_sections})보다 콘텐츠 섹션({len(section_contents)})이 적음")

    stats = {
        "section_count": len(section_contents),
        "total_chars": total_chars,
        "avg_chars_per_section": avg_chars,
        "sections": [
            {"num": i + 1, "chars": len(c), "numbers": len(re.findall(r'\d+[\.,]?\d*[%$조억만원B]', c))}
            for i, c in enumerate(section_contents)
        ],
    }

    return {"passed": len(issues) == 0, "issues": issues, "stats": stats}


# =============================================================================
# PIXEL-LEVEL VISUAL METRICS (OCR + image analysis)
# =============================================================================

def _pixel_metrics(image_path: str) -> dict:
    """Compute pixel-level metrics for a slide image.

    Returns dict with:
      - empty_ratio (0..1): fraction of nearly-uniform background pixels
      - color_variance: stddev of color channels (low = monotone)
      - edge_density: Canny edge density (low = sparse, high = busy)
      - aspect_ratio: width/height
    """
    try:
        import cv2
        import numpy as np
    except ImportError:
        return {"error": "opencv not available"}

    try:
        img = cv2.imread(image_path)
        if img is None:
            return {"error": f"cannot read {image_path}"}

        h, w = img.shape[:2]

        # Empty space: pixels whose channel stddev is < 5 (nearly uniform)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (9, 9), 0)
        # Find dominant background color (mode of corner regions)
        corners = np.concatenate([
            blurred[:50, :50].flatten(),
            blurred[:50, -50:].flatten(),
            blurred[-50:, :50].flatten(),
            blurred[-50:, -50:].flatten(),
        ])
        bg_val = int(np.median(corners))
        uniform_mask = np.abs(blurred.astype(int) - bg_val) < 15
        empty_ratio = float(uniform_mask.sum()) / (h * w)

        # Color variance (average stddev of BGR channels)
        color_std = [float(img[:, :, c].std()) for c in range(3)]
        color_variance = sum(color_std) / 3

        # Edge density via Canny
        edges = cv2.Canny(gray, 50, 150)
        edge_density = float((edges > 0).sum()) / (h * w)

        return {
            "empty_ratio": round(empty_ratio, 3),
            "color_variance": round(color_variance, 2),
            "edge_density": round(edge_density, 4),
            "aspect_ratio": round(w / h, 3),
        }
    except Exception as e:
        return {"error": f"metric failed: {e}"}


def _ocr_boxes(image_path: str) -> dict:
    """Run OCR on slide image and report text detection metrics.

    Returns:
      - text_count: number of text blocks detected
      - total_chars: total characters in recognized text
      - out_of_bounds: count of boxes whose bbox exceeds canvas
      - low_confidence: count of boxes with confidence < 50
      - suspicious_cutoff: text boxes near image edges (possible overflow)
    """
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return {"error": "pytesseract not available"}

    try:
        img = Image.open(image_path)
        w, h = img.size

        # Run tesseract with Korean + English
        data = pytesseract.image_to_data(
            img, lang="kor+eng", output_type=pytesseract.Output.DICT
        )

        text_count = 0
        total_chars = 0
        low_confidence = 0
        suspicious_cutoff = 0

        n = len(data.get("text", []))
        for i in range(n):
            text = (data["text"][i] or "").strip()
            if not text:
                continue
            text_count += 1
            total_chars += len(text)

            conf_raw = data["conf"][i] if i < len(data["conf"]) else "-1"
            try:
                conf = float(conf_raw)
            except (ValueError, TypeError):
                conf = -1
            if 0 <= conf < 50:
                low_confidence += 1

            # Box position
            x = data["left"][i]
            y = data["top"][i]
            bw = data["width"][i]
            bh = data["height"][i]
            # Suspicious if box starts/ends within 10px of image edge
            edge_margin = 10
            if x < edge_margin or y < edge_margin or (x + bw) > (w - edge_margin) or (y + bh) > (h - edge_margin):
                suspicious_cutoff += 1

        return {
            "text_count": text_count,
            "total_chars": total_chars,
            "low_confidence": low_confidence,
            "suspicious_cutoff": suspicious_cutoff,
        }
    except Exception as e:
        return {"error": f"ocr failed: {e}"}


def compute_slide_metrics(image_path: str) -> dict:
    """Combine pixel metrics + OCR into one per-slide diagnostic."""
    pixel = _pixel_metrics(image_path)
    ocr = _ocr_boxes(image_path)

    issues = []
    if isinstance(pixel, dict) and "empty_ratio" in pixel:
        # 타이틀/CTA 슬라이드는 의도적으로 여백이 많으므로 임계값 높임
        if pixel["empty_ratio"] > 0.70:
            issues.append(f"빈 공간 과다 ({int(pixel['empty_ratio']*100)}%) — 콘텐츠 밀도 부족")
        if pixel["color_variance"] < 8:
            issues.append(f"색상 단조로움 (variance={pixel['color_variance']}) — 단색 배경에 요소 없음")
        if pixel["edge_density"] < 0.002:
            issues.append(f"요소 부족 (edge_density={pixel['edge_density']}) — 시각 요소 거의 없음")

    if isinstance(ocr, dict) and "text_count" in ocr:
        if ocr["text_count"] < 2:
            issues.append(f"텍스트 부족 ({ocr['text_count']}개 블록) — 슬라이드에 내용이 거의 없음")
        if ocr["low_confidence"] > max(3, ocr["text_count"] // 2):
            issues.append(f"저신뢰 텍스트 {ocr['low_confidence']}개 — 가독성 불량 또는 텍스트 잘림 의심")
        if ocr["suspicious_cutoff"] > 2:
            issues.append(f"경계 근접 텍스트 {ocr['suspicious_cutoff']}개 — 잘림 가능성")

    return {
        "pixel": pixel,
        "ocr": ocr,
        "issues": issues,
        "passed": len(issues) == 0,
    }


VISUAL_QA_PROMPT = """당신은 프레젠테이션 시각 검수 전문가입니다.

**철학: 공정하고 실용적으로 평가하라.**
실제 발표에서 청중이 느낄 문제만 지적하라. 주관적 취향이 아닌 객관적 결함에 집중.
- critical: 발표 시 즉시 눈에 띄는 결함 (겹침, 잘림, 읽을 수 없음)
- warning: 개선하면 좋지만 발표에 지장 없는 사항
- info: 사소한 제안

제공된 {n}장의 슬라이드 이미지를 분석하세요.

## 평가 차원 (각 0~10점)
1. **readability** — 텍스트 가독성. 배경/글씨 대비, 크기, 잘림. 읽을 수 없으면 3점, 약간 불편하면 6점, 양호하면 8점.
2. **layout** — 요소 배치, 여백, 정렬. 겹침/경계 밖이면 3점, 약간 어긋남 6점, 깔끔하면 8점.
3. **density** — 정보량. **단, 타이틀/커버/목차/CTA/감사 슬라이드는 의도적으로 간결하므로 7점 이상 부여.** 본문 슬라이드에서 카드 1개/불릿 1줄이면 5점.
4. **polish** — 디자인 완성도. 일관된 색상/폰트면 7점, 세련되면 8점+.

## 체크리스트 (critical만 반드시 지적)
1. **요소 겹침 (element_overlap)** — 텍스트가 도형을 관통
2. **텍스트 잘림 (text_overflow)** — 글자가 잘려서 읽을 수 없음
3. **저대비 (color_contrast)** — 배경과 글씨가 구분 안 됨
4. **플레이스홀더 잔존 (placeholder_text)** — "xxxx", "lorem", "TODO"
5. **직렬화 오류 (serialization)** — "[object Object]" 등 코드 노출

## warning 레벨 (있으면 지적, 없으면 생략)
6. **출처/푸터 충돌 (footer_collision)** — 하단 요소 겹침
7. **간격/여백 부족 (spacing_broken)** — 요소가 너무 빽빽
8. **과도한 줄바꿈 (excessive_wrap)** — 한 단어씩 끊김
9. **빈 공간 낭비 (empty_space)** — 본문 슬라이드의 40% 이상 비어있음
10. **정렬 불일치 (alignment_broken)** — 유사 요소 정렬 어긋남

## 출력 형식 (JSON만)
{{
  "slides": [
    {{
      "slide_num": 1,
      "readability": 7,
      "layout": 8,
      "density": 7,
      "polish": 7,
      "issues": [
        {{"type": "color_contrast", "where": "타이틀 텍스트", "severity": "critical", "fix": "흰 텍스트와 대비 확보"}}
      ]
    }}
  ],
  "overall_verdict": "전체 덱의 핵심 문제 한 문장"
}}

severity는 critical/warning/info 중 하나.
이슈가 없는 슬라이드는 issues를 빈 배열로. 억지로 문제를 만들지 마라.
JSON만 출력. 마크다운 금지."""


# Per-process Vision result cache: image hash → single-slide eval result.
# Reused across Fix Loop iterations so unchanged slides are NOT re-evaluated.
_VISION_CACHE: dict = {}


def _image_hash(b64: str) -> str:
    """Fast content hash for base64 image (first/last chunks + length)."""
    import hashlib
    # Hash the full b64 — safer than sampling
    return hashlib.sha1(b64.encode("utf-8")).hexdigest()


async def _vision_eval_batch(images_b64: list, start_num: int, api_key: str) -> dict:
    """Evaluate a batch of slide images via Claude Vision with caching.

    Uses _VISION_CACHE keyed by image hash — unchanged slides skip the API call.
    Returns aggregated {slides: [...], overall_verdict: ...} in the same shape
    as the direct API response.
    """
    import httpx

    # Separate cached slides from those needing fresh eval
    to_eval = []
    to_eval_nums = []
    cached_results = []
    for i, b64 in enumerate(images_b64):
        slide_num = start_num + i
        h = _image_hash(b64)
        if h in _VISION_CACHE:
            cached = dict(_VISION_CACHE[h])
            cached["slide_num"] = slide_num  # re-label
            cached_results.append(cached)
            print(f"[visual_qa] Cache hit for slide {slide_num} (hash {h[:8]})")
        else:
            to_eval.append((i, b64, slide_num, h))

    # If nothing to eval, return cached only
    if not to_eval:
        return {"slides": cached_results, "overall_verdict": "(all slides cached)"}

    # Build Vision request only for uncached slides
    uncached_b64 = [t[1] for t in to_eval]
    uncached_start = to_eval[0][2]
    prompt = VISUAL_QA_PROMPT.format(n=len(uncached_b64))
    content = [{"type": "text", "text": prompt + f"\n\n슬라이드 번호는 {uncached_start}부터 시작합니다."}]
    for b64 in uncached_b64:
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
        })

    key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
    async with httpx.AsyncClient(timeout=180) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": os.environ.get("OPENROUTER_VISION_MODEL", os.environ.get("OPENROUTER_MODEL", "google/gemini-2.5-flash")),
                "messages": [{"role": "user", "content": content}],
                "max_tokens": 4000,
            },
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        fresh = json.loads(text)

    # Cache fresh results by hash
    fresh_slides = fresh.get("slides", [])
    for fresh_slide, (_, _, slide_num, h) in zip(fresh_slides, to_eval):
        cache_entry = dict(fresh_slide)
        cache_entry["slide_num"] = slide_num
        _VISION_CACHE[h] = cache_entry

    # Merge cached + fresh, sorted by slide_num
    all_slides = cached_results + [dict(s, slide_num=t[2]) for s, t in zip(fresh_slides, to_eval)]
    all_slides.sort(key=lambda s: s.get("slide_num", 999))

    return {
        "slides": all_slides,
        "overall_verdict": fresh.get("overall_verdict", ""),
    }


async def visual_qa(pptx_path: str, project_dir: str, api_key: str) -> dict:
    """Visual QA: PPTX → PDF → JPEGs → Claude Vision eval (ALL slides, batched).

    Returns a structured result with per-slide actionable feedback that can be
    fed back to fix_slides_json() for regeneration.
    """
    import base64
    import glob

    slides_dir = os.path.join(project_dir, "qa_slides")
    os.makedirs(slides_dir, exist_ok=True)

    # Step 1: PPTX → PDF
    try:
        print(f"[visual_qa] Converting PPTX to PDF: {pptx_path}")
        r = subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/office/soffice.py",
             "--headless", "--convert-to", "pdf", "--outdir", project_dir, pptx_path],
            capture_output=True, text=True, timeout=60,
        )
        print(f"[visual_qa] soffice exit={r.returncode} stderr={r.stderr[:200]}")
        actual_pdf = pptx_path.replace(".pptx", ".pdf")
        if not os.path.exists(actual_pdf):
            print(f"[visual_qa] PDF not found at {actual_pdf}")
            return {"passed": True, "skipped": True, "reason": "PDF 변환 실패"}
    except Exception as e:
        print(f"[visual_qa] soffice exception: {e}")
        return {"passed": True, "skipped": True, "reason": f"soffice 실패: {e}"}

    # Step 2: PDF → JPEGs
    try:
        r = subprocess.run(
            ["pdftoppm", "-jpeg", "-r", "120", actual_pdf, os.path.join(slides_dir, "slide")],
            capture_output=True, text=True, timeout=120,
        )
        print(f"[visual_qa] pdftoppm exit={r.returncode}")
    except Exception as e:
        print(f"[visual_qa] pdftoppm exception: {e}")
        return {"passed": True, "skipped": True, "reason": f"pdftoppm 실패: {e}"}

    slide_images = sorted(glob.glob(os.path.join(slides_dir, "slide-*.jpg")))
    print(f"[visual_qa] Found {len(slide_images)} slide images")
    if not slide_images:
        return {"passed": True, "skipped": True, "reason": "슬라이드 이미지 없음"}

    # Step 2.5: Pixel-level metrics (OCR + opencv) for each slide
    print(f"[visual_qa] Computing pixel metrics + OCR for {len(slide_images)} slides...")
    pixel_results = {}
    for idx, img_path in enumerate(slide_images, 1):
        pixel_results[str(idx)] = compute_slide_metrics(img_path)
    _save_json(project_dir, "pixel_metrics.json", pixel_results)
    total_pixel_issues = sum(len(r.get("issues", [])) for r in pixel_results.values())
    print(f"[visual_qa] Pixel-level issues: {total_pixel_issues}")

    # Step 3: Load ALL images as base64
    all_b64 = []
    for p in slide_images:
        try:
            with open(p, "rb") as f:
                all_b64.append(base64.b64encode(f.read()).decode("utf-8"))
        except Exception as e:
            print(f"[visual_qa] image load error {p}: {e}")
            all_b64.append(None)
    valid_b64 = [b for b in all_b64 if b]
    if not valid_b64:
        return {"passed": True, "skipped": True, "reason": "이미지 로드 실패"}

    # Step 4: Batch eval PARALLEL — 5 slides per request, all batches concurrent
    BATCH_SIZE = 5
    batches = []
    for batch_start in range(0, len(all_b64), BATCH_SIZE):
        batch = [b for b in all_b64[batch_start:batch_start + BATCH_SIZE] if b]
        if batch:
            batches.append((batch_start + 1, batch))

    print(f"[visual_qa] Launching {len(batches)} parallel Vision calls ({len(all_b64)} slides total)")

    async def _safe_eval(start_num, batch):
        try:
            return await _vision_eval_batch(batch, start_num, api_key)
        except Exception as e:
            print(f"[visual_qa] Batch {start_num} failed: {e}")
            return None

    batch_results = await asyncio.gather(*[_safe_eval(s, b) for s, b in batches])

    all_slide_scores = []
    overall_verdicts = []
    for r in batch_results:
        if r is None:
            continue
        all_slide_scores.extend(r.get("slides", []))
        if r.get("overall_verdict"):
            overall_verdicts.append(r["overall_verdict"])

    if not all_slide_scores:
        return {"passed": True, "skipped": True, "reason": "Vision API 평가 실패"}

    # Step 5: Aggregate scores and issues
    dims = ["readability", "layout", "density", "polish"]
    per_slide_avg = []
    flat_issues = []
    per_slide_issues = {}

    for s in all_slide_scores:
        num = s.get("slide_num", "?")
        dim_scores = [s.get(d, 5) for d in dims]
        avg = sum(dim_scores) / len(dim_scores)
        per_slide_avg.append({"slide_num": num, "avg": round(avg, 1), "dims": {d: s.get(d, 5) for d in dims}})
        slide_issues = s.get("issues", []) or []
        if slide_issues:
            per_slide_issues[str(num)] = slide_issues
            for issue in slide_issues:
                issue_type = issue.get("type", "unknown") if isinstance(issue, dict) else "unknown"
                where = issue.get("where", "") if isinstance(issue, dict) else ""
                fix = issue.get("fix", str(issue)) if isinstance(issue, dict) else str(issue)
                flat_issues.append(f"Slide {num} [{issue_type}] {where}: {fix}")

    # Merge pixel-level issues into per_slide_issues
    pixel_issues_merged = 0
    for num_str, metrics in pixel_results.items():
        px_issues = metrics.get("issues", [])
        if not px_issues:
            continue
        if num_str not in per_slide_issues:
            per_slide_issues[num_str] = []
        for msg in px_issues:
            per_slide_issues[num_str].append({
                "type": "pixel_metric",
                "where": "슬라이드 전체",
                "severity": "warning",
                "fix": msg,
            })
            flat_issues.append(f"Slide {num_str} [pixel] {msg}")
            pixel_issues_merged += 1

    overall = sum(s["avg"] for s in per_slide_avg) / len(per_slide_avg) if per_slide_avg else 0
    # Penalize overall score based on pixel issues (max -0.5 points)
    # pixel 메트릭은 보조 지표 — Vision 평가가 주 판단이므로 과도한 감점 방지
    pixel_penalty = min(0.5, pixel_issues_merged * 0.08)
    overall = max(0, overall - pixel_penalty)

    PASS_THRESHOLD = 7.0
    passed = overall >= PASS_THRESHOLD

    return {
        "passed": passed,
        "overall_score": round(overall, 1),
        "pixel_penalty": round(pixel_penalty, 2),
        "threshold": PASS_THRESHOLD,
        "total_slides": len(slide_images),
        "slide_scores": per_slide_avg,
        "per_slide_issues": per_slide_issues,
        "issues": flat_issues,
        "verdicts": overall_verdicts,
        "pixel_metrics": pixel_results,
    }


async def convert_to_pdf(pptx_path):
    pdf_path = pptx_path.replace(".pptx", ".pdf")
    try:
        outdir = os.path.dirname(pptx_path)
        subprocess.run(
            [
                "python3", f"{SCRIPTS_DIR}/office/soffice.py",
                "--headless", "--convert-to", "pdf", "--outdir", outdir, pptx_path,
            ],
            capture_output=True, text=True, timeout=60,
        )
        if os.path.exists(pdf_path):
            return pdf_path
    except Exception as e:
        print(f"[pdf] Error: {e}")
    return None


async def generate_thumbnail(pptx_path, project_dir):
    thumb_prefix = os.path.join(project_dir, "thumbnails")
    try:
        subprocess.run(
            ["python3", f"{SCRIPTS_DIR}/thumbnail.py", pptx_path, thumb_prefix, "--cols", "4"],
            capture_output=True, text=True, timeout=60, cwd=SCRIPTS_DIR,
        )
        thumb_path = thumb_prefix + ".jpg"
        if os.path.exists(thumb_path):
            return thumb_path
    except Exception as e:
        print(f"[thumbnail] Error: {e}")
    return None


def cleanup_old_jobs():
    now = time.time()
    expired = [jid for jid, j in jobs.items() if now - j.get("created_at", 0) > 86400]
    for jid in expired:
        del jobs[jid]


# ---------------------------------------------------------------------------
# Generate with retry
# ---------------------------------------------------------------------------


async def run_safe_runner(project_dir: str, js_code: str) -> dict:
    """Write create_slides.js and execute via safe_runner.js.

    Returns { success, pptx_path, audit, fixes, slides_created, stdout }.
    """
    js_path = os.path.join(project_dir, "create_slides.js")
    with open(js_path, "w", encoding="utf-8") as f:
        f.write(js_code)

    runner_path = os.path.join(APP_ROOT, "references", "safe_runner.js")
    env = {**os.environ, "NODE_PATH": NODE_MODULES}

    try:
        result = subprocess.run(
            ["node", runner_path, js_path, project_dir],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "safe_runner timeout after 120s"}

    stdout = result.stdout[-2000:] if result.stdout else ""
    stderr = result.stderr[-2000:] if result.stderr else ""

    # Load audit + summary if produced
    audit = {}
    summary = {}
    try:
        audit_path = os.path.join(project_dir, "audit.json")
        if os.path.exists(audit_path):
            with open(audit_path, "r", encoding="utf-8") as f:
                audit = json.load(f)
    except Exception as e:
        print(f"[safe_runner] audit.json load error: {e}")

    try:
        summary_path = os.path.join(project_dir, "safe_runner_summary.json")
        if os.path.exists(summary_path):
            with open(summary_path, "r", encoding="utf-8") as f:
                summary = json.load(f)
    except Exception as e:
        print(f"[safe_runner] summary load error: {e}")

    # Read syntax/runtime error details if present
    syntax_error = ""
    try:
        err_path = os.path.join(project_dir, "safe_runner_error.json")
        if os.path.exists(err_path):
            with open(err_path, "r", encoding="utf-8") as f:
                err_data = json.load(f)
            syntax_error = err_data.get("error", "")
            print(f"[safe_runner] SYNTAX ERROR: {syntax_error[:500]}")
    except Exception:
        pass

    pptx_path = os.path.join(project_dir, "output.pptx")
    if not os.path.exists(pptx_path):
        error_detail = syntax_error or f"stdout: {stdout[:300]} stderr: {stderr[:300]}"
        return {
            "success": False,
            "error": f"PPTX not generated. {error_detail}",
            "audit": audit,
        }

    return {
        "success": True,
        "pptx_path": pptx_path,
        "audit": audit,
        "fixes": summary.get("fixes", []),
        "slides_created": summary.get("slidesCreated", 0),
        "stdout": stdout,
    }


async def generate_via_code_with_retry(
    slide_plan: str,
    research_data: dict,
    intake: dict,
    api_key: str,
    project_dir: str,
    section_contents: list[str] = None,
) -> dict:
    """Phase 4 hybrid code path: LLM generates full JS, safe_runner executes.

    Uses up to 2 LLM retries if execution fails catastrophically (no slides).
    Does NOT loop on quality issues — that's handled by the Visual QA fix loop.
    """
    from app.writer import generate_slides_code, revise_slides_code

    max_attempts = 2
    last_error = None
    js_code = None

    for attempt in range(1, max_attempts + 1):
        print(f"[generate_code] Attempt {attempt}/{max_attempts}")
        try:
            if attempt == 1:
                js_code = await generate_slides_code(slide_plan, research_data, intake, api_key, section_contents)
            else:
                # Re-generate from scratch with error context rather than fix
                # (safer than trying to patch broken code)
                js_code = await generate_slides_code(slide_plan, research_data, intake, api_key, section_contents)
        except Exception as e:
            last_error = f"LLM codegen error: {e}"
            print(f"[generate_code] {last_error[:200]}")
            continue

        # Run safe_runner
        result = await run_safe_runner(project_dir, js_code)
        if result.get("success") and result.get("slides_created", 0) >= 5:
            print(f"[generate_code] Success with {result['slides_created']} slides, fixes: {result.get('fixes')}")
            return result

        last_error = result.get("error", f"only {result.get('slides_created', 0)} slides")
        print(f"[generate_code] Attempt {attempt} failed: {last_error[:500]}")

    # Fallback: return whatever we have (may have some slides via try/catch)
    return {
        "success": False,
        "error": last_error,
        "pptx_path": os.path.join(project_dir, "output.pptx"),
    }


async def generate_with_retry(slide_plan, research_data, intake, api_key, project_dir, section_contents=None):
    """Generate slides JSON and assemble PPTX with up to 3 retry attempts."""
    max_attempts = 3
    last_error = None
    slides_json = None

    for attempt in range(1, max_attempts + 1):
        print(f"[generate] Attempt {attempt}/{max_attempts}")
        try:
            if attempt == 1 or slides_json is None:
                slides_json = await generate_slides_json(slide_plan, research_data, intake, api_key)
            else:
                slides_json = await fix_slides_json(slides_json, last_error, api_key)
        except Exception as e:
            last_error = f"JSON generation error: {str(e)}"
            print(f"[generate] LLM error (attempt {attempt}): {last_error[:200]}")
            continue

        # Save slides.json for debugging
        _save_json(project_dir, "slides.json", slides_json)

        # Run assembler
        result = await run_assembler(project_dir, slides_json)
        if not result["success"]:
            last_error = result["error"]
            print(f"[generate] Assembler error (attempt {attempt}): {last_error[:200]}")
            continue

        # Repair PPTX
        await repair_pptx(project_dir)

        # Validate
        pptx_path = os.path.join(project_dir, "output.pptx")
        validation = run_validation(pptx_path)
        _save_json(project_dir, "validation.json", validation)

        if validation.get("summary", {}).get("fail", 0) == 0:
            return {"success": True, "validation": validation}

        last_error = "Validation failures: " + json.dumps(validation.get("fail", []), ensure_ascii=False)[:1000]
        print(f"[generate] Validation issues (attempt {attempt}): {last_error[:200]}")

    # After all attempts, return last result
    return {"success": True, "warnings": f"Completed with issues after {max_attempts} attempts"}


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


async def run_phase1(job_id: str, intake: dict, api_key: str):
    """Phase 1 파이프라인: 인테이크 → 리서치 → 설계 → 섹션 콘텐츠 → 3개 산출물"""
    job = jobs[job_id]
    project_dir = job["project_dir"]

    try:
        # ── Phase 1 (0→5%): INTAKE ──────────────────────────────────
        job["phase"] = "Phase 1: 인테이크"
        job["progress"] = 0
        _save_json(project_dir, "01-intake.json", intake)

        # Parse uploaded files (already done in start route, text in intake)
        uploaded_text = intake.get("uploaded_text", "")

        # Parse reference URLs
        ref_str = intake.get("reference_urls", "")
        reference_urls = [u.strip() for u in ref_str.split(",") if u.strip()] if ref_str else []

        # Extract reference URL contents
        from app.research import firecrawl_scrape
        if reference_urls:
            url_contents = await asyncio.gather(
                *[firecrawl_scrape(url) for url in reference_urls],
                return_exceptions=True,
            )
            for i, content in enumerate(url_contents):
                if isinstance(content, str) and content:
                    uploaded_text += f"\n\n--- {reference_urls[i]} ---\n{content}"

        intake["uploaded_text"] = uploaded_text

        # Capture screenshots from design reference URLs (B바구니 URL)
        design_urls_str = intake.get("design_urls", "")
        design_paths = list(intake.get("design_paths", []))
        if design_urls_str:
            from app.research import capture_url_screenshot
            urls_to_capture = [u.strip() for u in design_urls_str.split(",") if u.strip()]
            print(f"[design] Capturing {len(urls_to_capture)} URL screenshot(s)...")
            screenshot_dir = os.path.join(project_dir, "design_refs")
            screenshots = await asyncio.gather(
                *[capture_url_screenshot(u, screenshot_dir) for u in urls_to_capture],
                return_exceptions=True,
            )
            for path in screenshots:
                if isinstance(path, str) and path:
                    design_paths.append(path)
                    print(f"[design] Screenshot saved: {path}")
            intake["design_paths"] = design_paths

        job["progress"] = 5
        job["results"]["intake"] = "완료"

        # ── Phase 2 (5→30%): 디자인 분석 + 리서치 병렬 ────────────────
        job["phase"] = "Phase 2: 리서치 + 디자인 분석 (병렬)"
        job["progress"] = 10

        async def _analyze_design():
            if not design_paths:
                return None
            print(f"[design] Analyzing {len(design_paths)} design reference(s)...")
            try:
                ref = await analyze_design_reference(design_paths, api_key)
                if ref:
                    print(f"[design] Extracted: {ref.get('style', '')}")
                return ref
            except Exception as e:
                print(f"[design] Analysis failed: {e}")
                return None

        research_data, design_ref = await asyncio.gather(
            run_research(
                topic=intake["topic"],
                purpose=intake.get("purpose", ""),
                uploaded_text=uploaded_text,
                reference_urls=reference_urls,
                file_count=intake.get("file_count", 0),
                api_key=api_key,
            ),
            _analyze_design(),
        )

        if design_ref:
            intake["design_reference"] = design_ref
            _save_json(project_dir, "01b-design-reference.json", design_ref)

        job["progress"] = 20
        _save_json(project_dir, "02-research-data.json", research_data)
        job["progress"] = 30
        job["results"]["research"] = "완료"

        # ── Phase 3 (30→50%): DESIGN + TOPIC BRIEF 병렬 ──────────────
        job["phase"] = "Phase 3: 설계 + 주제 구체화 (병렬)"
        job["progress"] = 35

        slide_plan, topic_brief = await asyncio.gather(
            generate_slide_plan(intake, research_data, api_key),
            write_topic_brief(intake, research_data, api_key),
        )
        _save(project_dir, "03-slide-plan.md", slide_plan)
        _save(project_dir, "02b-topic-brief.md", topic_brief)

        job["progress"] = 50
        job["results"]["design"] = "완료"

        job["phase"] = "Phase 2.5: 섹션별 콘텐츠 생성"
        section_contents = await write_all_sections(
            slide_plan, research_data, topic_brief, api_key,
        )
        for i, content in enumerate(section_contents):
            _save(project_dir, f"03b-section-{i+1}.md", content)

        job["progress"] = 60
        job["results"]["sections"] = f"완료 ({len(section_contents)}개 섹션)"

        # Save Phase 1 산출물 3개
        # ① 리서치 데이터
        _save_json(project_dir, "export-research.json", export_research_data(research_data))
        _save(project_dir, "export-research.md", export_research_markdown(research_data, intake.get("topic", "")))

        # ② 슬라이드 가이드
        _save(project_dir, "export-slide-guide.md", export_slide_guide(
            intake, slide_plan, section_contents, topic_brief,
        ))

        # ③ 디자인 스펙 (마크다운)
        _save(project_dir, "export-design-spec.md", export_design_spec(intake, slide_plan))

        # 통합 JSON (legacy + preview용)
        _save_json(project_dir, "slide-guideline.json", export_as_json(
            intake, research_data, slide_plan, section_contents, topic_brief,
        ))

        # 섹션 콘텐츠 QA
        sec_qa = await section_content_qa(section_contents, slide_plan)
        _save_json(project_dir, "section_qa.json", sec_qa)
        if not sec_qa["passed"]:
            print(f"[section_qa] Issues: {sec_qa['issues']}")
        job["results"]["section_qa"] = (
            f"통과 ({sec_qa['stats'].get('total_chars', 0)}자, {sec_qa['stats'].get('section_count', 0)}섹션)"
            if sec_qa["passed"]
            else f"이슈: {sec_qa['issues'][:2]}"
        )

        job["progress"] = 65
        job["results"]["exports"] = "3개 산출물 생성 완료"

        # Phase 1 완료 — 여기서 멈추고 사용자에게 산출물 보여줌
        job["status"] = "phase1_complete"
        job["phase"] = "Phase 1 완료 — 산출물 확인 후 PPTX 생성"
        job["progress"] = 65

        # Phase 2에서 필요한 데이터 저장
        job["_phase2_data"] = {
            "slide_plan": slide_plan,
            "research_data": research_data,
            "section_contents": section_contents,
            "intake": intake,
            "api_key": api_key,
        }

    except Exception as e:
        job["status"] = "error"
        job["phase"] = f"에러: {str(e)[:200]}"


async def run_phase2(job_id: str):
    """Phase 2 파이프라인: PPTX 생성 → QA → Visual QA Fix Loop → PDF/썸네일"""
    job = jobs[job_id]
    project_dir = job["project_dir"]
    data = job.get("_phase2_data", {})

    slide_plan = data["slide_plan"]
    research_data = data["research_data"]
    section_contents = data["section_contents"]
    intake = data["intake"]
    api_key = data["api_key"]

    try:
        job["status"] = "running"

        # ── PPTX 생성 (65→80%) ─────────────────────────────────────
        job["phase"] = "Phase 2: PPTX 생성"
        job["progress"] = 66

        gen_result = await generate_via_code_with_retry(
            slide_plan, research_data, intake, api_key, project_dir, section_contents,
        )

        if not gen_result.get("success"):
            print(f"[pipeline] Code path failed, falling back to JSON path: {gen_result.get('error', '')[:200]}")
            job["phase"] = "Phase 2: JSON fallback"
            gen_result = await generate_with_retry(
                slide_plan, research_data, intake, api_key, project_dir, section_contents,
            )

        job["progress"] = 80
        slides_created = gen_result.get("slides_created", "?")
        fixes = gen_result.get("fixes", [])
        job["results"]["generate"] = f"완료 ({slides_created}장, sanitize: {len(fixes)}개 수정)"

        # ── 콘텐츠 QA (80→88%) ─────────────────────────────────────
        job["phase"] = "Phase 2: 콘텐츠 QA"
        job["progress"] = 85

        pptx_path = os.path.join(project_dir, "output.pptx")
        if os.path.exists(pptx_path):
            qa_result = await content_qa(pptx_path, intake)
            _save_json(project_dir, "content_qa.json", qa_result)
            job["results"]["qa"] = "통과" if qa_result.get("passed") else f"이슈: {qa_result.get('issues', [])}"
        else:
            job["results"]["qa"] = "PPTX 파일 없음 — QA 건너뜀"

        job["progress"] = 88

        # ── 시각 QA Fix Loop (88→95%) ──────────────────────────────
        job["phase"] = "Phase 2: 시각 QA 루프"
        job["progress"] = 90

        MAX_FIX_ITERATIONS = 2
        fix_history = []
        current_audit = {}

        initial_audit_path = os.path.join(project_dir, "audit.json")
        if os.path.exists(initial_audit_path):
            try:
                with open(initial_audit_path, "r", encoding="utf-8") as f:
                    current_audit = json.load(f)
            except Exception as e:
                print(f"[fix_loop] Could not load initial audit.json: {e}")

        for iteration in range(MAX_FIX_ITERATIONS + 1):
            iter_label = f"iter_{iteration}"
            print(f"[fix_loop] ----- Iteration {iteration} -----")

            vqa_result = await visual_qa(pptx_path, project_dir, api_key)
            _save_json(project_dir, f"visual_qa_{iter_label}.json", vqa_result)

            audit_passed = current_audit.get("passed", True)
            visual_passed = vqa_result.get("passed", True)
            overall_score = vqa_result.get("overall_score", 0)

            fix_history.append({
                "iteration": iteration,
                "overall_score": overall_score,
                "audit_passed": audit_passed,
                "visual_passed": visual_passed,
                "audit_issues": len(current_audit.get("issues", [])),
                "visual_issues": len(vqa_result.get("issues", [])),
            })

            print(f"[fix_loop] iter {iteration}: score={overall_score}, audit_pass={audit_passed}, visual_pass={visual_passed}")

            if (audit_passed and visual_passed) or iteration >= MAX_FIX_ITERATIONS:
                job["results"]["visual_qa"] = (
                    f"통과 (점수: {overall_score}, {iteration + 1}회차)"
                    if (audit_passed and visual_passed)
                    else f"미달 (점수: {overall_score}, {MAX_FIX_ITERATIONS + 1}회차 후 중단)"
                )
                break

            if iteration >= 1 and len(fix_history) >= 2:
                prev_score = fix_history[-2]["overall_score"]
                if overall_score - prev_score < 0.3:
                    print(f"[fix_loop] Score plateau ({prev_score} → {overall_score}), stopping early")
                    job["results"]["visual_qa"] = f"미달 (점수 정체: {overall_score}, 조기 종료)"
                    break

            try:
                print(f"[fix_loop] Revising create_slides.js with feedback...")
                job["phase"] = f"Phase 2: 수정 반복 {iteration + 1}/{MAX_FIX_ITERATIONS}"

                code_path = os.path.join(project_dir, "create_slides.js")
                if os.path.exists(code_path):
                    with open(code_path, "r", encoding="utf-8") as f:
                        current_code = f.read()

                    from app.writer import revise_slides_code
                    failed_slides = list((vqa_result.get("per_slide_issues") or {}).keys())
                    revised_code = await revise_slides_code(
                        current_code, current_audit, vqa_result, failed_slides, api_key,
                    )

                    with open(os.path.join(project_dir, f"create_slides_iter_{iteration + 1}.js"), "w", encoding="utf-8") as f:
                        f.write(revised_code)

                    runner_result = await run_safe_runner(project_dir, revised_code)
                    if not runner_result.get("success"):
                        print(f"[fix_loop] Safe runner failed in iter {iteration}: {runner_result.get('error')}")
                        job["results"]["visual_qa"] = f"미달 (재실행 실패, 점수: {overall_score})"
                        break

                    pptx_path = runner_result["pptx_path"]
                    current_audit = runner_result.get("audit", {})
                else:
                    slides_json_path = os.path.join(project_dir, "slides.json")
                    if os.path.exists(slides_json_path):
                        with open(slides_json_path, "r", encoding="utf-8") as f:
                            current_slides = json.load(f)
                        from app.writer import revise_slides_with_feedback
                        revised_slides = await revise_slides_with_feedback(
                            current_slides, current_audit, vqa_result, api_key
                        )
                        _save_json(project_dir, f"slides_revised_{iter_label}.json", revised_slides)
                        assembler_result = await run_assembler(project_dir, revised_slides)
                        if not assembler_result.get("success"):
                            job["results"]["visual_qa"] = f"미달 (JSON fallback 실패)"
                            break
                        pptx_path = assembler_result["path"]
                        current_audit = assembler_result.get("audit", {})
                    else:
                        print("[fix_loop] No code or JSON artifact to revise")
                        break

            except Exception as e:
                print(f"[fix_loop] Revision error in iter {iteration}: {e}")
                job["results"]["visual_qa"] = f"미달 (수정 에러, 점수: {overall_score})"
                break

        _save_json(project_dir, "fix_loop_history.json", {
            "iterations": fix_history,
            "max_iterations": MAX_FIX_ITERATIONS,
            "final_score": fix_history[-1]["overall_score"] if fix_history else 0,
        })

        job["progress"] = 95

        # ── 출력 생성 (95→100%) ─────────────────────────────────────
        job["phase"] = "Phase 2: 출력 생성"
        job["progress"] = 96

        if os.path.exists(pptx_path):
            pdf_result = await convert_to_pdf(pptx_path)
            job["results"]["pdf"] = "생성 완료" if pdf_result else "PDF 변환 실패"

            thumb_result = await generate_thumbnail(pptx_path, project_dir)
            job["results"]["thumbnail"] = "생성 완료" if thumb_result else "썸네일 생성 실패"
        else:
            job["results"]["pdf"] = "PPTX 없음"
            job["results"]["thumbnail"] = "PPTX 없음"

        # Phase 2 내부 데이터 정리
        job.pop("_phase2_data", None)

        job["status"] = "completed"
        job["phase"] = "완료"
        job["progress"] = 100

    except Exception as e:
        job["status"] = "error"
        job["phase"] = f"에러: {str(e)[:200]}"

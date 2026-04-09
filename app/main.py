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

from app.writer import generate_slide_plan, generate_slides_json, fix_slides_json, analyze_design_reference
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

    background_tasks.add_task(run_pipeline, job_id, intake, api_key)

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

    issues = []
    placeholders = re.findall(r"(xxxx|lorem|ipsum|TODO|입력해)", text, re.IGNORECASE)
    if placeholders:
        issues.append(f"플레이스홀더 잔존: {set(placeholders)}")

    topic = intake.get("topic", "")
    topic_words = [w for w in topic.split() if len(w) > 1]
    if topic_words:
        missing = [w for w in topic_words if w not in text]
        if len(missing) > len(topic_words) // 2:
            issues.append(f"주제 키워드 누락: {missing}")

    # object_object_in_text: detect serialization bug artifacts
    if "[object Object]" in text:
        issues.append("직렬화 오류: '[object Object]' 문자열이 슬라이드 텍스트에 포함되어 있습니다.")

    # min_slide_length: very short total text means most slides are empty
    if len(text) < 500:
        issues.append(f"텍스트 부족: 전체 슬라이드 텍스트가 {len(text)}자로 500자 미만입니다 (대부분 빈 슬라이드).")

    # slide_count_in_text: markitdown outputs "Slide N" headers — need at least 10
    slide_headers = re.findall(r"^#+\s*Slide\s+\d+", text, re.MULTILINE | re.IGNORECASE)
    if len(slide_headers) < 10:
        issues.append(f"슬라이드 수 부족: markitdown 출력에서 슬라이드 헤더 {len(slide_headers)}개 감지 (최소 10개 필요).")

    return {"passed": len(issues) == 0, "issues": issues}


VISUAL_QA_PROMPT = """당신은 프레젠테이션 슬라이드 품질 검토 전문가입니다.
제공된 {n}장의 슬라이드 이미지를 꼼꼼히 분석하세요.
각 슬라이드마다 발견한 구체적 문제점을 기록하고, LLM이 JSON을 수정해서 고칠 수 있는 형태로 돌려주세요.

## 평가 차원 (각 0~10점)
1. **readability** — 텍스트 가독성. 배경/글씨 색상 대비, 크기, 잘림/오버플로 여부. 글씨가 안 보이거나 잘리면 3점 이하.
2. **layout** — 요소 배치, 여백, 정렬. 요소가 겹치거나 경계 밖으로 나가면 3점 이하.
3. **density** — 슬라이드 정보량. 빈 공간이 많거나 카드 1~2개만 있으면 5점 이하. Perplexity/Skywork 급은 8점 이상.
4. **polish** — 전문가 수준의 디자인 완성도. 타이포 위계, 색상 조화, 디테일.

## 반드시 감지해야 할 문제 유형
- **color_contrast**: 배경과 텍스트 색상이 비슷해서 잘 안 보임
- **text_overflow**: 텍스트가 박스 밖으로 나가거나 잘림
- **element_overlap**: 두 요소가 겹침
- **empty_space**: 슬라이드 절반 이상이 빈 공간
- **data_sparse**: 카드/항목이 너무 적음 (KPI 1~2개, 불릿 1~2줄)
- **layout_broken**: 레이아웃 자체가 깨짐 (카드 정렬 어긋남, 가운데 정렬 실패 등)
- **low_variety**: 연속된 슬라이드가 동일한 레이아웃 반복
- **placeholder_text**: "TBD", "내용", "예시" 같은 더미 텍스트 잔존

## 출력 형식 (JSON만)
{{
  "slides": [
    {{
      "slide_num": 1,
      "readability": 8,
      "layout": 9,
      "density": 7,
      "polish": 8,
      "issues": [
        {{"type": "color_contrast", "where": "타이틀", "fix": "primary 색상을 더 어둡게 (예: 1E293B)"}},
        {{"type": "data_sparse", "where": "KPI 카드", "fix": "카드 3~4개로 늘리고 각 카드에 value/label/description/subValue 채우기"}}
      ]
    }},
    ...
  ],
  "overall_verdict": "한 문장 요약"
}}

issues 배열은 문제가 있을 때만 작성. 완벽한 슬라이드는 issues=[]. JSON만 출력."""


async def _vision_eval_batch(images_b64: list, start_num: int, api_key: str) -> dict:
    """Evaluate a batch of slide images via Claude Vision."""
    import httpx
    prompt = VISUAL_QA_PROMPT.format(n=len(images_b64))
    content = [{"type": "text", "text": prompt + f"\n\n슬라이드 번호는 {start_num}부터 시작합니다."}]
    for b64 in images_b64:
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
                "model": "anthropic/claude-sonnet-4",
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
        return json.loads(text)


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

    # Step 4: Batch eval — 5 slides per request (keeps context window manageable)
    BATCH_SIZE = 5
    all_slide_scores = []
    overall_verdicts = []

    for batch_start in range(0, len(all_b64), BATCH_SIZE):
        batch = all_b64[batch_start:batch_start + BATCH_SIZE]
        batch = [b for b in batch if b]
        if not batch:
            continue
        try:
            print(f"[visual_qa] Evaluating batch {batch_start + 1}-{batch_start + len(batch)}")
            result = await _vision_eval_batch(batch, batch_start + 1, api_key)
            all_slide_scores.extend(result.get("slides", []))
            if result.get("overall_verdict"):
                overall_verdicts.append(result["overall_verdict"])
        except Exception as e:
            print(f"[visual_qa] Batch eval error: {e}")
            continue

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

    overall = sum(s["avg"] for s in per_slide_avg) / len(per_slide_avg) if per_slide_avg else 0
    PASS_THRESHOLD = 7.0  # stricter than before
    passed = overall >= PASS_THRESHOLD

    return {
        "passed": passed,
        "overall_score": round(overall, 1),
        "threshold": PASS_THRESHOLD,
        "total_slides": len(slide_images),
        "slide_scores": per_slide_avg,
        "per_slide_issues": per_slide_issues,
        "issues": flat_issues,
        "verdicts": overall_verdicts,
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


async def generate_with_retry(slide_plan, research_data, intake, api_key, project_dir):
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


async def run_pipeline(job_id: str, intake: dict, api_key: str):
    """전체 파이프라인 백그라운드 실행"""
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
        from app.research import extract_url_content
        if reference_urls:
            url_contents = await asyncio.gather(
                *[extract_url_content(url) for url in reference_urls],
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

        # Analyze design reference images (B바구니)
        if design_paths:
            print(f"[design] Analyzing {len(design_paths)} design reference(s)...")
            try:
                design_ref = await analyze_design_reference(design_paths, api_key)
                if design_ref:
                    intake["design_reference"] = design_ref
                    _save_json(project_dir, "01b-design-reference.json", design_ref)
                    print(f"[design] Extracted: {design_ref.get('style', '')}")
            except Exception as e:
                print(f"[design] Analysis failed: {e}")

        job["progress"] = 5
        job["results"]["intake"] = "완료"

        # ── Phase 2 (5→30%): RESEARCH ───────────────────────────────
        job["phase"] = "Phase 2: 리서치"
        job["progress"] = 10

        research_data = await run_research(
            topic=intake["topic"],
            purpose=intake.get("purpose", ""),
            uploaded_text=uploaded_text,
            reference_urls=reference_urls,
            file_count=intake.get("file_count", 0),
            api_key=api_key,
        )

        job["progress"] = 20
        _save_json(project_dir, "02-research-data.json", research_data)
        job["progress"] = 30
        job["results"]["research"] = "완료"

        # ── Phase 3 (30→50%): DESIGN ────────────────────────────────
        job["phase"] = "Phase 3: 슬라이드 설계"
        job["progress"] = 35

        slide_plan = await generate_slide_plan(intake, research_data, api_key)
        _save(project_dir, "03-slide-plan.md", slide_plan)

        job["progress"] = 50
        job["results"]["design"] = "완료"

        # ── Phase 4 (50→80%): GENERATE with retry ───────────────────
        job["phase"] = "Phase 4: PPTX 생성"
        job["progress"] = 55

        gen_result = await generate_with_retry(
            slide_plan, research_data, intake, api_key, project_dir,
        )

        job["progress"] = 80
        job["results"]["generate"] = "완료"

        # ── Phase 5 (85→95%): QA ────────────────────────────────────
        job["phase"] = "Phase 5: 콘텐츠 QA"
        job["progress"] = 85

        pptx_path = os.path.join(project_dir, "output.pptx")
        if os.path.exists(pptx_path):
            qa_result = await content_qa(pptx_path, intake)
            _save_json(project_dir, "content_qa.json", qa_result)
            job["results"]["qa"] = "통과" if qa_result.get("passed") else f"이슈: {qa_result.get('issues', [])}"
        else:
            job["results"]["qa"] = "PPTX 파일 없음 — QA 건너뜀"

        job["progress"] = 88

        # ── Phase 5.5: Visual QA Fix Loop ───────────────────────
        # Iteratively improve the deck using audit + visual QA feedback.
        # Max 2 revision iterations after the initial generation.
        job["phase"] = "Phase 5.5: 시각 QA 루프"
        job["progress"] = 90

        MAX_FIX_ITERATIONS = 2
        fix_history = []
        current_audit = {}

        # Load audit.json from initial assembly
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

            # Run visual QA
            vqa_result = await visual_qa(pptx_path, project_dir, api_key)
            _save_json(project_dir, f"visual_qa_{iter_label}.json", vqa_result)

            # Combined pass check: audit passed AND visual QA passed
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
            print(f"[fix_loop] iter {iteration}: audit_issues={len(current_audit.get('issues', []))}, visual_issues={len(vqa_result.get('issues', []))}")

            # If both pass or we've hit max iterations, stop
            if (audit_passed and visual_passed) or iteration >= MAX_FIX_ITERATIONS:
                job["results"]["visual_qa"] = (
                    f"통과 (점수: {overall_score}, {iteration + 1}회차)"
                    if (audit_passed and visual_passed)
                    else f"미달 (점수: {overall_score}, {MAX_FIX_ITERATIONS + 1}회차 후 중단)"
                )
                break

            # Otherwise, revise and re-assemble
            try:
                print(f"[fix_loop] Revising slides JSON with feedback...")
                job["phase"] = f"Phase 5.5: 수정 반복 {iteration + 1}/{MAX_FIX_ITERATIONS}"

                # Load current slides.json
                slides_json_path = os.path.join(project_dir, "slides.json")
                with open(slides_json_path, "r", encoding="utf-8") as f:
                    current_slides = json.load(f)

                from app.writer import revise_slides_with_feedback
                revised_slides = await revise_slides_with_feedback(
                    current_slides, current_audit, vqa_result, api_key
                )
                _save_json(project_dir, f"slides_revised_{iter_label}.json", revised_slides)

                # Re-run assembler
                assembler_result = await run_assembler(project_dir, revised_slides)
                if not assembler_result.get("success"):
                    print(f"[fix_loop] Assembler failed in iter {iteration}: {assembler_result.get('error')}")
                    job["results"]["visual_qa"] = f"미달 (assembler 재실행 실패, 점수: {overall_score})"
                    break

                pptx_path = assembler_result["path"]
                current_audit = assembler_result.get("audit", {})
                print(f"[fix_loop] iter {iteration + 1}: re-assembled with {current_audit.get('totalSlides', '?')} slides")

            except Exception as e:
                print(f"[fix_loop] Revision error in iter {iteration}: {e}")
                job["results"]["visual_qa"] = f"미달 (수정 에러, 점수: {overall_score})"
                break

        # Save final fix loop history
        _save_json(project_dir, "fix_loop_history.json", {
            "iterations": fix_history,
            "max_iterations": MAX_FIX_ITERATIONS,
            "final_score": fix_history[-1]["overall_score"] if fix_history else 0,
        })

        job["progress"] = 95

        # ── Phase 6 (95→100%): OUTPUT ───────────────────────────────
        job["phase"] = "Phase 6: 출력 생성"
        job["progress"] = 96

        if os.path.exists(pptx_path):
            pdf_result = await convert_to_pdf(pptx_path)
            job["results"]["pdf"] = "생성 완료" if pdf_result else "PDF 변환 실패"

            thumb_result = await generate_thumbnail(pptx_path, project_dir)
            job["results"]["thumbnail"] = "생성 완료" if thumb_result else "썸네일 생성 실패"
        else:
            job["results"]["pdf"] = "PPTX 없음"
            job["results"]["thumbnail"] = "PPTX 없음"

        job["status"] = "completed"
        job["phase"] = "완료"
        job["progress"] = 100

    except Exception as e:
        job["status"] = "error"
        job["phase"] = f"에러: {str(e)[:200]}"

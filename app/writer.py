"""writer.py — OpenRouter API로 슬라이드 플랜/슬라이드 JSON 생성"""

import json
import os
import re

import httpx

from app.prompts import (
    SYSTEM_PROMPT_CODEGEN,
    SYSTEM_PROMPT_PLAN,
)
from app.presets import (
    BUILTIN_PRESETS,
    COLOR_PALETTES,
    PALETTE_MATCHING_GUIDE,
    PURPOSE_STRUCTURES,
)

_DEFAULT_MODEL = "anthropic/claude-sonnet-4"
_DEFAULT_MAX_TOKENS = 8000
_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT_JSON = """당신은 프레젠테이션 구조 설계 전문가입니다.
슬라이드 플랜과 리서치 데이터를 바탕으로 풍부하고 구체적인 구조화된 JSON을 생성합니다.
모든 슬라이드에 실제 데이터, 수치, 통계를 반영합니다.
JSON만 출력합니다. 코드나 설명을 포함하지 않습니다."""


async def analyze_design_reference(
    image_paths: list,
    api_key: str = "",
) -> dict:
    """디자인 참고 이미지를 Claude Sonnet Vision으로 분석하여 색상/스타일 추출."""
    import base64
    import mimetypes

    if not image_paths:
        return {}

    key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        return {}

    # Build content array with images
    content = [
        {
            "type": "text",
            "text": (
                "이 이미지들은 사용자가 원하는 프레젠테이션 디자인 스타일의 참고 자료입니다.\n"
                "다음을 JSON으로 추출하세요:\n"
                "{\n"
                '  "colors": {"primary": "1A2B3C", "accent": "FF5733", "bg": "F5F5F5", "textDark": "222222", "textMid": "555555"},\n'
                '  "style": "디자인 톤 한 줄 설명 (예: 모던 미니멀 네이비, 큰 여백, 산세리프)",\n'
                '  "layout_patterns": "주요 레이아웃 특징 (예: 2단 카드, 큰 통계 강조, 컬러 헤더)",\n'
                '  "feel": "전체 인상 (예: 차분하고 신뢰감 있는, 활기찬, 고급스러운)"\n'
                "}\n"
                "색상은 hex 6자리 (# 없이). JSON만 출력하세요."
            ),
        }
    ]
    for img_path in image_paths[:3]:  # max 3 images
        try:
            mime, _ = mimetypes.guess_type(img_path)
            if not mime or not mime.startswith("image/"):
                continue
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64}"},
            })
        except Exception as e:
            print(f"[design] image load error: {e}")
            continue

    if len(content) == 1:  # no images loaded
        return {}

    async with httpx.AsyncClient(timeout=120) as client:
        try:
            resp = await client.post(
                _OPENROUTER_URL,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={
                    "model": "anthropic/claude-sonnet-4",
                    "messages": [{"role": "user", "content": content}],
                    "max_tokens": 1000,
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
            # Strip code fences
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text)
        except Exception as e:
            print(f"[design] analysis error: {e}")
            return {}


async def call_openrouter(
    prompt: str,
    model: str = _DEFAULT_MODEL,
    system: str = "",
    api_key: str = "",
    max_tokens: int = _DEFAULT_MAX_TOKENS,
) -> str:
    """OpenRouter API를 호출하여 응답 텍스트를 반환한다."""
    key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise ValueError("OpenRouter API 키가 없습니다. OPENROUTER_API_KEY 환경변수를 설정하거나 api_key를 전달하세요.")

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    async with httpx.AsyncClient(timeout=300) as client:
        resp = await client.post(
            _OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


def build_plan_prompt(intake: dict, research_data: dict) -> str:
    """슬라이드 플랜 생성을 위한 프롬프트를 반환한다."""
    purpose = intake.get("purpose", "report")
    purpose_info = PURPOSE_STRUCTURES.get(purpose, PURPOSE_STRUCTURES["report"])
    purpose_label = purpose_info["label"]
    structure = purpose_info["structure"]

    theme = intake.get("theme", "auto")
    if theme == "auto":
        theme_instruction = f"테마를 주제에 맞게 자동 선택하라.\n\n{PALETTE_MATCHING_GUIDE}"
    elif theme in BUILTIN_PRESETS:
        preset = BUILTIN_PRESETS[theme]
        theme_instruction = (
            f"반드시 이 프리셋을 사용: {theme}\n"
            f"COLORS: {preset['COLORS']}"
        )
    elif theme in COLOR_PALETTES:
        palette = COLOR_PALETTES[theme]
        theme_instruction = (
            f"반드시 이 팔레트를 사용: {theme}\n"
            f"Colors: {palette}"
        )
    else:
        theme_instruction = f"테마를 주제에 맞게 자동 선택하라.\n\n{PALETTE_MATCHING_GUIDE}"

    # 디자인 참고 이미지가 있으면 우선 적용
    design_ref = intake.get("design_reference", {})
    if design_ref:
        ref_colors = design_ref.get("colors", {})
        theme_instruction = (
            f"사용자가 디자인 참고 이미지를 업로드했다. 다음 분석 결과를 반드시 반영하라:\n"
            f"- 색상: {ref_colors}\n"
            f"- 스타일: {design_ref.get('style', '')}\n"
            f"- 레이아웃 패턴: {design_ref.get('layout_patterns', '')}\n"
            f"- 인상: {design_ref.get('feel', '')}\n"
            f"위 색상 hex를 그대로 Design System에 사용하고, 스타일/레이아웃 특징을 슬라이드 구성에 반영하라."
        )

    research_str = str(research_data)[:6000]
    topic = intake.get("topic", "")
    audience = intake.get("audience", "")
    slide_count = intake.get("slide_count", purpose_info.get("slide_range", "10~15"))
    language = intake.get("language", "ko")

    return f"""다음 정보를 바탕으로 03-slide-plan.md를 작성하라.

## 인테이크 정보
- 주제: {topic}
- 목적: {purpose_label} ({purpose})
- 대상: {audience}
- 슬라이드 수: {slide_count}
- 언어: {language}

## 기본 슬라이드 구조 (목적: {purpose_label})
{structure}

## 리서치 데이터
{research_str}

## 테마 지시
{theme_instruction}

## 출력 형식 (반드시 이 순서로 작성)

### Palette Rationale
선택한 색상 팔레트와 그 이유를 설명하라.

### Design System
- Primary Color: #XXXXXX
- Secondary Color: #XXXXXX
- Accent Color: #XXXXXX
- Background: #XXXXXX
- Font: Pretendard (heading), Pretendard (body)

### Slide Sequence
| # | 제목 | 레이아웃 | 핵심 내용 | 시각 요소 |
|---|---|---|---|---|
| 1 | ... | ... | ... | ... |

## 사용 가능한 레이아웃 유형
- KPI 카드: 수치/지표 강조
- 2단 구성: 비교/대비 내용
- 아이콘+텍스트: 특징/기능 나열
- 2x2 그리드: 4개 항목 균등 배치
- 타임라인: 순서/흐름
- 풀블리드 이미지+오버레이: 섹션 구분
- 차트+인사이트: 데이터 시각화
- 인용+통계: 임팩트 강조
- 스텝 프로세스: 단계별 설명
- 비교표: 경쟁사/옵션 비교

## 규칙
- 동일 레이아웃 반복 금지 — 연속 2회 이상 같은 레이아웃 사용 불가
- 텍스트만 슬라이드 금지 — 모든 슬라이드에 시각 요소 필수
- 다크/라이트 교차 — 섹션 전환 슬라이드는 다크 배경, 내용 슬라이드는 라이트 배경

## 품질 필수 요건
- 최소 15장 이상 (슬라이드 수 범위: {slide_count}장)
- 반드시 포함: 타이틀 슬라이드, 목차, 섹션 디바이더(최소 3개), 클로징 슬라이드
- 각 섹션 디바이더 후 최소 2-3장의 내용 슬라이드
- 모든 슬라이드에 리서치 데이터의 구체적 수치/통계/사례 반영
- 빈 내용 금지 — 모든 슬라이드에 구체적 데이터 포함
- Layout Type 10개 중 최소 7개 이상 활용하여 시각적 다양성 확보

## ★ Design System 색상 규칙 (필수)
- Primary Color: 반드시 어두운 색 (1E293B, 0F172A 등) — 타이틀/클로징 배경에 사용
- Background: 반드시 밝은 색 (F8FAFC, F1F5F9, FFFFFF 등) — 콘텐츠 슬라이드 배경
- Accent: 중간 톤의 선명한 색 — 흰 카드 위에서 잘 보여야 함 (밝은 노랑/연두 금지)
- textDark: 222222 또는 1E293B — 절대 밝은 색 금지
"""


def build_slides_json_prompt(slide_plan: str, research_data: dict, intake: dict) -> str:
    """슬라이드 JSON 생성을 위한 프롬프트를 반환한다."""
    language = intake.get("language", "ko")
    if language == "ko":
        lang_instruction = "모든 텍스트는 한국어로 작성하라."
    elif language == "en":
        lang_instruction = "Write all text in English."
    elif language == "ko-en":
        lang_instruction = "타이틀과 주요 레이블은 한국어, 부연 설명은 영어로 작성하라."
    else:
        lang_instruction = "모든 텍스트는 한국어로 작성하라."

    theme = intake.get("theme", "auto")
    if theme in BUILTIN_PRESETS:
        preset = BUILTIN_PRESETS[theme]
        design_system_hint = f"디자인 시스템 색상: {preset['COLORS']}"
    elif theme in COLOR_PALETTES:
        palette = COLOR_PALETTES[theme]
        design_system_hint = f"디자인 시스템 색상: {palette}"
    else:
        design_system_hint = "슬라이드 플랜의 Design System 섹션에서 색상을 추출하여 사용하라."

    # 디자인 참고 이미지 분석 결과 주입 (B바구니)
    design_ref = intake.get("design_reference", {})
    design_ref_block = ""
    if design_ref:
        ref_colors = design_ref.get("colors", {})
        design_ref_block = (
            "\n## 디자인 참고 (사용자 업로드 이미지 분석 결과)\n"
            f"- 색상: {ref_colors}\n"
            f"- 스타일: {design_ref.get('style', '')}\n"
            f"- 레이아웃 패턴: {design_ref.get('layout_patterns', '')}\n"
            f"- 인상: {design_ref.get('feel', '')}\n"
            "**위 색상과 스타일을 designSystem.COLORS에 반영하라. 사용자가 원하는 디자인이다.**\n"
        )

    research_str = str(research_data)[:6000]

    return f"""다음 슬라이드 플랜과 리서치 데이터를 바탕으로 구조화된 JSON을 생성하라.

## 언어 지시
{lang_instruction}

## 디자인 시스템
{design_system_hint}
{design_ref_block}

## 사용 가능한 레이아웃과 데이터 형식
1. titleSlide: {{ title, subtitle, badge?, date? }}
2. tableOfContents: {{ title, items: [{{ number, text, description? }}] }}
3. sectionDivider: {{ number, title, subtitle? }}
4. kpiCards: {{ title, subtitle?, cards: [{{ value, label, description?, subValue? }}], sources?: [{{ name, url }}] }}
5. twoColumn: {{ title, subtitle?, left: {{ heading, items: [str] }}, right: {{ heading, items: [str] }}, sources? }}
6. chartBar: {{ title, subtitle?, chart: {{ labels: [], datasets: [{{ name, values: [] }}] }}, insight?, sources? }}
7. chartLine: {{ title, subtitle?, chart: {{ labels: [], datasets: [{{ name, values: [] }}] }}, insight?, sources? }}
8. chartPie: {{ title, subtitle?, chart: {{ labels: [], values: [] }}, insight?, sources? }}
9. iconGrid: {{ title, subtitle?, items: [{{ icon_text, heading, description, number? }}], sources? }}
10. comparison: {{ title, subtitle?, left: {{ heading, items: [str] }}, right: {{ heading, items: [str] }} }}
11. timeline: {{ title, subtitle?, events: [{{ year, text }}], sources? }}
12. closingSlide: {{ title, subtitle?, contact?, cta? }}
13. statsWithContext: {{ title, subtitle?, cards: [{{ value, label }}] (3~4개), context: {{ heading, items: [str] }} (4~6개 불릿), sources? }}
14. dualBulletCards: {{ title, subtitle?, left: {{ heading, color?, items: [str] (3~5개) }}, right: {{ heading, color?, items: [str] (3~5개) }}, sources? }}
15. brandCards: {{ title, subtitle?, brands: [{{ name, status, statusColor?, points: [str] (2~3개) }}] (3~4개 브랜드), sources? }}
16. dataTable: {{ title, subtitle?, headers: [str] (3~5개 열), rows: [[str]] (3~6개 행), caption?, sources? }}
17. chartWithCards: {{ title, subtitle?, chart: {{ labels: [], datasets: [{{ name, values: [] }}] }}, cards: [{{ heading, items: [str] }}] (2개 카드), sources? }}
18. processFlow: {{ title, subtitle?, steps: [{{ number, title, description }}] (3~5단계), sources? }}
19. quoteSlide: {{ quote, attribution, stat?: {{ value, label }}, sources? }}
20. mixedDataCard: {{ title, subtitle?, rows: [{{ name, data, sub }}] (4~6개 행), sources? }}
21. composite: {{ title, subtitle?, arrangement: "top-bottom"|"left-right"|"top-split-bottom"|"grid-2x2"|"top-bottom-bottom", zones: [{{ type: "kpiRow"|"bulletCard"|"chartBar"|"chartLine"|"dataTable"|"textBlock"|"quoteBlock", data: {{...}} }}], sources? }}
   - kpiRow data: {{ cards: [{{ value, label }}] }}
   - bulletCard data: {{ heading, items: [str], color? }}
   - chartBar/chartLine data: {{ labels: [], datasets: [{{ name, values: [] }}] }}
   - dataTable data: {{ headers: [str], rows: [[str]] }}
   - textBlock data: {{ heading, text }}
   - quoteBlock data: {{ quote, attribution }}

## 출력 JSON 스키마
{{
  "designSystem": {{
    "COLORS": {{
      "primary": "...",
      "secondary": "...",
      "accent": "...",
      "white": "FFFFFF",
      "bg": "...",
      "textDark": "...",
      "textMid": "...",
      "textLight": "..."
    }},
    "FONTS": {{
      "heading": "Pretendard",
      "body": "Pretendard"
    }}
  }},
  "slides": [
    {{ "layout": "titleSlide", "data": {{ "title": "...", "subtitle": "...", "date": "2026.04" }} }},
    {{ "layout": "kpiCards", "data": {{ "title": "...", "subtitle": "부제목", "cards": [{{ "value": "$19.5B", "label": "시장 규모", "description": "설명", "subValue": "CAGR 5.1%" }}] }} }},
    {{ "layout": "statsWithContext", "data": {{ "title": "한국 시장 핵심 지표", "subtitle": "2025년 기준", "cards": [{{ "value": "1,000만+", "label": "시장 인구" }}, {{ "value": "4조원", "label": "시장 규모" }}, {{ "value": "60%", "label": "전년 대비 성장" }}, {{ "value": "400+", "label": "주요 이벤트" }}], "context": {{ "heading": "주요 지표 인사이트", "items": ["전 연령대 170%+ 증가", "아시아 최대 성장 시장", "온라인 거래 38% 증가"] }} }} }},
    {{ "layout": "brandCards", "data": {{ "title": "주요 브랜드 비교", "brands": [{{ "name": "Brand A", "status": "1위", "points": ["글로벌 점유율 1위", "매출 $14B"] }}, {{ "name": "Brand B", "status": "급성장", "points": ["성장률 60%", "신흥 강자"] }}] }} }},
    {{ "layout": "composite", "data": {{ "title": "시장 핵심 지표", "subtitle": "2025 기준", "arrangement": "top-split-bottom", "zones": [{{ "type": "kpiRow", "data": {{ "cards": [{{ "value": "$30.5B", "label": "시장 규모" }}, {{ "value": "12.3%", "label": "CAGR" }}, {{ "value": "35%", "label": "아시아 점유율" }}] }} }}, {{ "type": "bulletCard", "data": {{ "heading": "성장 동력", "items": ["디지털 전환 가속화", "모바일 커머스 확대"] }} }}, {{ "type": "chartBar", "data": {{ "labels": ["2022", "2023", "2024"], "datasets": [{{ "name": "매출", "values": [20, 25, 30] }}] }} }}] }} }}
  ]
}}

## 슬라이드 플랜
{slide_plan}

## 리서치 데이터
{research_str}

## 품질 필수 요건 (반드시 지켜라)
- 슬라이드 수: 최소 {intake.get('slide_count', '15-20').split('-')[0]}장 이상
- 구조: titleSlide → tableOfContents → [sectionDivider → 내용 슬라이드 2~3장] × 3~4섹션 → closingSlide
- 반드시 포함: titleSlide(1), tableOfContents(1), sectionDivider(최소 3), closingSlide(1)
- **21개 레이아웃 중 최소 12개 이상 사용 — 동일 레이아웃 반복 절대 금지**
- **연속 2개 슬라이드가 같은 레이아웃이면 안 됨. 같은 레이아웃은 최대 2회까지만 사용**
- **statsWithContext / dualBulletCards / brandCards / chartWithCards 등 신규 레이아웃 적극 활용**
- **dataTable**: 비교 데이터/순위/통계가 있을 때 사용
- **processFlow**: 단계별 흐름/방법론 설명 시 사용
- **quoteSlide**: 임팩트 있는 인용/통계 강조 시 사용 (섹션 끝에 1번 정도)
- **brandCards**: 경쟁사/기업 비교 시 사용
- **mixedDataCard**: 여러 항목의 데이터를 한 카드에 정리할 때 사용
- **composite 레이아웃을 적극 활용** — 복합 구성이 필요한 슬라이드(KPI+불릿, 차트+인사이트, 표+카드 등)에는 composite 사용
- composite의 5가지 arrangement를 다양하게 활용 — 같은 arrangement 연속 사용 금지
- 모든 kpiCards는 3~4개 카드 포함 (1~2개는 부족)
- 모든 chartBar/chartLine은 실제 수치 데이터 포함 (더미 데이터 금지)
- 모든 twoColumn은 좌우 각 3~5개 항목 포함
- 모든 iconGrid는 4~6개 아이템 포함, number 필드로 순번 배지 사용 권장
- sources 배열에 리서치 출처 URL 포함 (있는 경우)
- 리서치 데이터의 통계, 수치, 트렌드를 최대한 많이 반영
- **모든 콘텐츠 슬라이드의 80% 이상에 subtitle 작성 — 부제목으로 슬라이드 맥락 명확화**
- **각 슬라이드에 최소 1개 이상의 구체적 숫자/통계/연도 포함 (titleSlide, sectionDivider, closingSlide 제외)**
- **객체나 배열을 문자열로 변환하지 말 것. 모든 텍스트 필드는 string이어야 함**
- kpiCards의 subValue 필드로 CAGR, 전망치 등 하이라이트 수치 표시
- tableOfContents의 items에 description으로 각 섹션 요약 한줄 추가
- chartBar/chartLine에 insight 필드로 차트 핵심 해석 1~2문장 추가
- JSON만 출력하라. 설명 없이 JSON만.
- 모든 hex 색상에 # 금지.

## ★ 색상 대비 필수 규칙 (위반 시 슬라이드 가독성 0)
- **bg(배경)는 반드시 밝은 색 사용** — F1F5F9, F8FAFC, FFFFFF 등 (luminance > 0.7)
- **textDark는 반드시 어두운 색** — 222222, 1E293B 등 (bg 위에서 대비 4.5:1 이상)
- **primary는 반드시 어두운 색** — 타이틀/클로징 슬라이드 배경으로 사용됨. 흰 텍스트가 보여야 함 (대비 4.5:1 이상)
- **accent는 중간~어두운 색** — 흰색 카드 위에서 잘 보여야 함 (대비 3:1 이상). 밝은 노랑(FFxx), 밝은 초록(90xx) 금지
- 절대 금지 조합: 초록 배경+검은 글씨, 밝은 accent+밝은 bg, 어두운 bg+어두운 텍스트
- 안전한 기본값: primary=1E293B, bg=F8FAFC, accent=3B82F6, textDark=222222

## ★ 콘텐츠 밀도 필수 규칙
- **kpiCards**: 반드시 3~4개 카드, 모든 카드에 value+label+description+subValue 전부 채워라
- **twoColumn/comparison**: 좌우 각 최소 4개 항목 (3개 미만 금지)
- **iconGrid**: 최소 4개 아이템, heading+description 모두 채워라
- **chartBar/chartLine**: 반드시 3개 이상 데이터 포인트 + insight 필드 작성
- **dataTable**: 최소 3행 이상
- **모든 슬라이드에 subtitle 작성** (titleSlide, closingSlide 제외)"""


def extract_json(raw: str) -> dict:
    """LLM 응답에서 JSON 추출"""
    # Try to find JSON block in markdown
    match = re.search(r'```(?:json)?\s*(.*?)```', raw, re.DOTALL)
    text = match.group(1).strip() if match else raw.strip()
    # Try to parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find { ... } in the text
        brace_match = re.search(r'\{.*\}', text, re.DOTALL)
        if brace_match:
            return json.loads(brace_match.group(0))
        raise ValueError(f"Failed to parse JSON from LLM response: {text[:200]}")


async def generate_slide_plan(
    intake: dict,
    research_data: dict,
    api_key: str = "",
) -> str:
    """슬라이드 플랜 텍스트를 생성하여 반환한다."""
    prompt = build_plan_prompt(intake, research_data)
    return await call_openrouter(
        prompt=prompt,
        model="anthropic/claude-opus-4.6",
        system=SYSTEM_PROMPT_PLAN,
        api_key=api_key,
        max_tokens=4000,
    )


async def generate_slides_json(slide_plan: str, research_data: dict,
                                intake: dict, api_key: str) -> dict:
    """슬라이드 구조화 JSON을 생성하여 반환한다."""
    prompt = build_slides_json_prompt(slide_plan, research_data, intake)
    raw = await call_openrouter(
        prompt, model="anthropic/claude-opus-4.6", system=SYSTEM_PROMPT_JSON,
        api_key=api_key, max_tokens=16000
    )
    return extract_json(raw)


async def fix_slides_json(slides_json: dict, error: str, api_key: str) -> dict:
    """에러가 발생한 slides JSON을 수정하여 반환한다."""
    prompt = f"""이전에 생성한 slides JSON에서 에러가 발생했다. 수정된 전체 JSON을 출력하라.

## 에러
{error[:2000]}

## 이전 JSON
{json.dumps(slides_json, ensure_ascii=False, indent=2)[:6000]}

수정된 전체 JSON만 출력하라. 설명 없이."""
    raw = await call_openrouter(prompt, system=SYSTEM_PROMPT_CODEGEN, api_key=api_key, max_tokens=8000)
    return extract_json(raw)


async def revise_slides_with_feedback(
    slides_json: dict,
    audit_feedback: dict,
    visual_feedback: dict,
    api_key: str,
) -> dict:
    """Revise slides JSON using combined audit + visual QA feedback.

    Merges structural issues (layout repetition, missing fields, sparse content)
    from the assembler audit with rendering issues (contrast, overflow, polish)
    from Claude Vision. Returns a revised slides JSON that the assembler will
    re-render in the next iteration of the fix loop.
    """
    # Build per-slide feedback string
    combined_per_slide = {}
    for num, msgs in (audit_feedback.get("perSlideIssues") or {}).items():
        combined_per_slide.setdefault(str(num), []).extend([f"[구조] {m}" for m in msgs])
    for num, issues in (visual_feedback.get("per_slide_issues") or {}).items():
        for issue in issues:
            if isinstance(issue, dict):
                t = issue.get("type", "")
                where = issue.get("where", "")
                fix = issue.get("fix", "")
                combined_per_slide.setdefault(str(num), []).append(f"[시각:{t}] {where} → {fix}")
            else:
                combined_per_slide.setdefault(str(num), []).append(f"[시각] {issue}")

    feedback_lines = []
    for num in sorted(combined_per_slide.keys(), key=lambda x: int(x) if str(x).isdigit() else 999):
        feedback_lines.append(f"\n### Slide {num}")
        for msg in combined_per_slide[num]:
            feedback_lines.append(f"- {msg}")

    feedback_block = "\n".join(feedback_lines) if feedback_lines else "(per-slide 이슈 없음)"

    # Overall hints
    overall_lines = []
    if audit_feedback.get("maxRepeat", 0) >= 3:
        overall_lines.append(
            f"- 레이아웃 '{audit_feedback.get('worstRepeatLayout')}'이(가) {audit_feedback.get('maxRepeat')}회 연속 반복됨 — 다른 레이아웃으로 교체"
        )
    if audit_feedback.get("diversityRatio", 1) < 0.5:
        overall_lines.append(
            f"- 전체 다양성 부족 ({int(audit_feedback.get('diversityRatio', 0) * 100)}%) — 21개 레이아웃 중 더 많이 활용"
        )
    if visual_feedback.get("overall_score") is not None:
        overall_lines.append(
            f"- 전체 시각 품질 점수: {visual_feedback['overall_score']}/10 (목표 {visual_feedback.get('threshold', 7)}+)"
        )
    for v in (visual_feedback.get("verdicts") or [])[:3]:
        overall_lines.append(f"- Vision 총평: {v}")

    overall_block = "\n".join(overall_lines) if overall_lines else "(특이사항 없음)"

    prompt = f"""이전에 생성한 슬라이드 JSON이 품질 검수에서 문제가 발견되었다.
아래 피드백을 **모두** 반영하여 전체 slides JSON을 수정하라.

## 전체 피드백
{overall_block}

## 슬라이드별 피드백
{feedback_block}

## 수정 규칙 (엄수)
1. 피드백이 있는 슬라이드는 **반드시** 수정하라. 문제가 없다고 판단되는 슬라이드는 그대로 유지해도 된다.
2. 레이아웃 반복이 지적되면 다른 레이아웃으로 교체하라 (21개 레이아웃 중 선택).
3. 콘텐츠가 부족하면 리서치 데이터의 수치/사실을 더 채워라. 더미 텍스트 금지.
4. 색상 대비 문제가 지적되면 designSystem.COLORS를 조정하라 (primary는 어둡게, accent는 흰 배경 위에서 보이게).
5. subtitle이 누락된 슬라이드는 subtitle을 추가하라.
6. 슬라이드 수는 최소 원본과 동일하게 유지하라.
7. 모든 텍스트는 string이어야 한다. 객체/배열을 문자열로 변환 금지.
8. hex 색상에 # 금지.

## 이전 슬라이드 JSON (이것을 수정)
{json.dumps(slides_json, ensure_ascii=False, indent=2)[:12000]}

## 출력
수정된 **전체** slides JSON만 출력하라. 설명/주석/마크다운 금지. JSON만."""

    raw = await call_openrouter(
        prompt,
        model="anthropic/claude-opus-4.6",
        system=SYSTEM_PROMPT_JSON,
        api_key=api_key,
        max_tokens=16000,
    )
    return extract_json(raw)

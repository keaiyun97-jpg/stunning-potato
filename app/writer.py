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

_DEFAULT_MODEL = os.environ.get("OPENROUTER_MODEL", "google/gemini-2.5-flash")
_PLAN_MODEL = "anthropic/claude-sonnet-4-6"  # 구조화 작업 — Sonnet이 빠르고 품질 충분
_CODEGEN_MODEL = "anthropic/claude-sonnet-4-6"  # JS 코드 생성은 Sonnet이 빠르고 안정적
_DEFAULT_MAX_TOKENS = 8000
_OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
_PLAN_MODEL = os.environ.get("OPENROUTER_PLAN_MODEL", _DEFAULT_MODEL)
_CODEGEN_MODEL = os.environ.get("OPENROUTER_CODEGEN_MODEL", _DEFAULT_MODEL)
_VISION_MODEL = os.environ.get("OPENROUTER_VISION_MODEL", _DEFAULT_MODEL)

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
                    "model": _VISION_MODEL,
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

### Slide Sequence (콘텐츠 브리프 수준 — 각 슬라이드가 코드 생성의 입력이 됨)
| # | 제목 | 레이아웃 유형 | 핵심 내용 (5줄 이상, 수치 3개+) | 시각 요소 (구체적: "BAR 차트 3개 기관 비교" 등) | 데이터 포인트 (정확한 수치 나열) |
|---|---|---|---|---|---|
| 1 | ... | ... | ... | ... | ... |

**Slide Sequence 작성 규칙 (★ 핵심 — 이것이 코드 생성의 유일한 입력):**
- "핵심 내용" 열: **슬라이드에 들어갈 정확한 텍스트를 그대로 작성**. 코드 생성 LLM이 이 텍스트를 복사-붙여넣기 할 수 있도록.
  - 카드 항목이면: "카드1: value=$10.6B, label=글로벌 시장규모, description=2026년 기준, subValue=CAGR 40.9%"
  - 불릿이면: "• 생성형 AI가 교육 콘텐츠 제작 비용 80% 절감\n• 에이전틱 AI로 자율적 학습 경로 설계"
  - 차트이면: "labels=[2022,2024,2026,2028,2030], values=[4,7.5,10.6,22,42.48]"
- "시각 요소" 열: **정확한 PptxGenJS 지시**. "BAR 차트: labels=기관3개, datasets=[{{name:'CAGR', values:[40.9,34.5,31.2]}}]" 수준.
- "데이터 포인트" 열: 코드에서 직접 사용할 **정확한 숫자/문자열** 나열
- 빈 칸 금지, 축약 금지 — **모든 텍스트가 최종 슬라이드에 그대로 나와야 함**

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

## ★ 콘텐츠 밀도 필수 기준 (이보다 적으면 빈 슬라이드로 판정)
- **Slide Sequence 테이블의 "핵심 내용" 열에 반드시 5줄 이상** 작성
  - 구체적 수치/통계 3개 이상 포함
  - 비교 대상 2개 이상 명시
  - 인사이트/시사점 1줄 이상
- **시각 요소 열에 구체적 지시** — "차트" "테이블" "카드 4개" "비교표" 등 명시 (단순히 "도형" "이미지"는 금지)
- **전체 발표 자료에 최소 차트 5개, 테이블 3개 포함되도록 슬라이드 구성**
  - BAR/LINE 차트: 시계열 데이터, 비교 데이터에 반드시 사용
  - PIE/DOUGHNUT 차트: 점유율/비중 데이터에 반드시 사용
  - 테이블: 기관별 비교, 지역별 비교, 기업별 비교에 사용
- **각 슬라이드의 빈 공간 30% 이하** — 공간이 남으면 불릿 추가, 차트 추가, 인사이트 카드 추가로 채워라
- **피치타이탄 40페이지 밀도 기준** — 15장에 압축하는 것이므로 각 장이 매우 밀도 높아야 함. 키워드 3줄이 아니라 문장 포함 5-7줄 + 보조 데이터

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


# =============================================================================
# PHASE 4: HYBRID CODE GENERATION
# LLM generates full PptxGenJS code; assembler runs it with safety rails.
# =============================================================================

SYSTEM_PROMPT_JS_CODEGEN = """당신은 세계 최고 수준의 PptxGenJS 개발자이자 프레젠테이션 디자이너입니다.
McKinsey, BCG, Perplexity, Skywork 수준의 극도로 세련된 슬라이드를 JavaScript 코드로 직접 생성합니다.

절대 규칙:
1. 완전한 실행 가능한 create_slides.js 파일을 출력합니다. require, deck 생성, 저장까지 전부.
2. 각 슬라이드는 반드시 IIFE로 감쌉니다 — (() => { const sl = deck.addSlide(); ... })();
3. 파일 저장은 마지막에 한 번: await deck.writeFile({ fileName: "output.pptx" });
4. 모든 hex 색상은 6자리 (# 없이): "1E293B" O, "#1E293B" X, "1E293B80" X
5. shadow offset 음수 금지 — 위쪽 그림자는 angle: 270 사용
6. 옵션 객체 재사용 금지 — 매번 새 객체 또는 팩토리 함수 (PptxGenJS가 mutate함)
7. 유니코드 "•" 사용 가능, 또는 bullet: true 사용
8. 타이틀/섹션 디바이더/클로징 = 다크 배경 + 흰 텍스트. 내용 슬라이드 = 밝은 배경 + 어두운 텍스트.
   섹션 디바이더의 큰 번호(01, 02...)는 반드시 FFFFFF 또는 밝은 accent로. 배경과 같은 톤의 어두운 색 금지.
9. 다크/라이트 대비 샌드위치 구조. textDark는 bg 위에서, white는 primary 위에서 명확히 읽혀야 함.
10. 레이아웃 반복 금지 — 각 슬라이드가 고유한 시각 구성.

코드만 출력하세요. 설명/마크다운/주석블록 없이 순수 JavaScript."""


JS_REFERENCE_HEADER = """// === REFERENCE PATTERN (반드시 따를 것) ===
const pptxgen = require("pptxgenjs");
const deck = new pptxgen();
deck.layout = "LAYOUT_16x9";  // 10" x 5.625"

const COLORS = {
  primary: "1E293B",     // 타이틀/섹션/클로징 배경 — 반드시 어둡게
  bg: "F8FAFC",          // 내용 슬라이드 배경 — 반드시 밝게
  white: "FFFFFF",
  accent: "3B82F6",      // 포인트/강조 — 흰 배경 위에서 대비 4:1 이상
  accentDark: "1E3A5F",
  textDark: "0F172A",    // 본문 텍스트
  textMid: "475569",
  textLight: "94A3B8",
  divider: "E2E8F0",
  chartTeal: "20808D",
  chartRust: "A84B2F",
  chartGold: "FFC553",
  success: "10B981",
  warning: "F59E0B",
};
const FONTS = { heading: "Pretendard", body: "Pretendard" };

// Fresh style factories (매번 새 객체)
const cardStyle = (extra = {}) => ({
  fill: { color: COLORS.white },
  shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
  rectRadius: 0.15, ...extra
});
const sourceText = (sources) => {
  const parts = [{ text: "Source: ", options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body } }];
  sources.forEach((s, i) => {
    parts.push({ text: s.name, options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body, hyperlink: { url: s.url } } });
    if (i < sources.length - 1) parts.push({ text: ", ", options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body } });
  });
  return parts;
};

// === 레이아웃 예시 ===

// 1) TITLE SLIDE — 다크 배경 + 흰 텍스트 + 큰 타이틀
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.primary };
  sl.addText("러닝 문화 트렌드 리포트", {
    x: 0.8, y: 1.4, w: 8.4, h: 1.2,
    fontSize: 40, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "left",
  });
  sl.addText("글로벌 시장 동향 및 한국 러닝 문화 심층 분석", {
    x: 0.8, y: 2.6, w: 8.4, h: 0.6,
    fontSize: 18, fontFace: FONTS.body, color: COLORS.white, align: "left",
  });
  sl.addText("2026.03", {
    x: 0.8, y: 4.4, w: 3, h: 0.5,
    fontSize: 16, fontFace: FONTS.body, color: COLORS.accent, align: "left",
  });
})();

// 2) KPI 카드 3개 — 흰 카드 + 큰 수치 + divider + sub
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("글로벌 러닝 시장 규모", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("2025년 기준 주요 시장 지표", {
    x: 0.7, y: 0.85, w: 8.6, h: 0.35,
    fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid,
  });
  const cards = [
    { value: "$19.5B", label: "러닝화 시장", sub: "CAGR 5.1%", subValue: "2034년 $30.5B" },
    { value: "$30.6B", label: "러닝 의류", sub: "CAGR 6.74%", subValue: "아시아태평양 최고" },
    { value: "$45.3B", label: "러닝 기어", sub: "CAGR 5.47%", subValue: "2032년 $69B" },
  ];
  cards.forEach((c, i) => {
    const x = 0.5 + i * 3.1;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x, y: 1.4, w: 2.9, h: 3, ...cardStyle() });
    sl.addText(c.value, { x, y: 1.6, w: 2.9, h: 0.9, fontSize: 36, fontFace: FONTS.heading, color: COLORS.accent, bold: true, align: "center", valign: "middle" });
    sl.addText(c.label, { x: x+0.2, y: 2.55, w: 2.5, h: 0.45, fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark, bold: true, align: "center", valign: "middle" });
    sl.addShape(deck.shapes.RECTANGLE, { x: x+0.4, y: 3.1, w: 2.1, h: 0.01, fill: { color: COLORS.divider } });
    sl.addText(c.sub, { x: x+0.2, y: 3.2, w: 2.5, h: 0.35, fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid, align: "center", valign: "middle" });
    sl.addText(c.subValue, { x: x+0.2, y: 3.55, w: 2.5, h: 0.35, fontSize: 11, fontFace: FONTS.body, color: COLORS.accent, align: "center", valign: "middle", bold: true });
  });
})();

// 3) 섹션 디바이더 — 큰 번호 + 제목
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.primary };
  sl.addText("01", { x: 0.8, y: 1.6, w: 2, h: 1, fontSize: 72, fontFace: FONTS.heading, color: COLORS.accent, bold: true });
  sl.addText("글로벌 러닝 시장 현황", { x: 0.8, y: 2.6, w: 8, h: 0.8, fontSize: 32, fontFace: FONTS.heading, color: COLORS.white, bold: true });
  sl.addText("시장 규모, 성장률, 지역별 동향", { x: 0.8, y: 3.4, w: 8, h: 0.5, fontSize: 14, fontFace: FONTS.body, color: COLORS.textLight });
})();

// 4) 차트 + 인사이트 카드 (좌: 차트, 우: 카드)
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("글로벌 시장 성장 전망", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addChart(deck.charts.BAR, [{
    name: "매출", labels: ["2022","2023","2024","2025","2026"],
    values: [19.5, 22.1, 25.4, 28.9, 32.7]
  }], {
    x: 0.5, y: 1.2, w: 5.5, h: 3.5, barDir: "col",
    chartColors: [COLORS.accent],
    showValue: true, dataLabelFontSize: 9,
    catAxisLabelFontSize: 10, valAxisLabelFontSize: 9,
    catGridLine: { style: "none" },
    valGridLine: { color: COLORS.divider, style: "dash" },
  });
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 6.2, y: 1.2, w: 3.3, h: 3.5, ...cardStyle() });
  sl.addText("핵심 인사이트", { x: 6.4, y: 1.35, w: 2.9, h: 0.4, fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true });
  sl.addText("아시아태평양이 전세계 성장을 주도하며, 2026년까지 $32.7B 달성이 예상됨. 특히 한국/일본/중국이 핵심 성장 엔진.", {
    x: 6.4, y: 1.85, w: 2.9, h: 2.7, fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark, align: "left", valign: "top"
  });
})();

// 5) CLOSING
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.primary };
  sl.addText("감사합니다", { x: 0.8, y: 2.0, w: 8.4, h: 1.2, fontSize: 44, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "center" });
  sl.addText("Q&A", { x: 0.8, y: 3.3, w: 8.4, h: 0.5, fontSize: 18, fontFace: FONTS.body, color: COLORS.accent, align: "center" });
})();

// 파일 저장 — 맨 마지막
(async () => { await deck.writeFile({ fileName: "output.pptx" }); })();

// === END REFERENCE ==="""


def _load_example_reference() -> str:
    """Load the example_create_slides.js file to inject as few-shot reference."""
    try:
        example_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "references",
            "example_create_slides.js",
        )
        with open(example_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        print(f"[writer] Could not load example reference: {e}")
        return JS_REFERENCE_HEADER


def build_codegen_prompt(slide_plan: str, research_data: dict, intake: dict, section_contents: list[str] = None) -> str:
    language = intake.get("language", "ko")
    lang_rule = {
        "ko": "모든 텍스트는 한국어로 작성하라.",
        "en": "Write all text in English.",
        "ko-en": "타이틀/레이블은 한국어, 부연 설명은 영어로.",
    }.get(language, "모든 텍스트는 한국어로 작성하라.")

    # Theme hint
    theme = intake.get("theme", "auto")
    theme_hint = ""
    if theme in BUILTIN_PRESETS:
        theme_hint = f"권장 색상 팔레트 (수정 가능): {BUILTIN_PRESETS[theme]['COLORS']}"
    elif theme in COLOR_PALETTES:
        theme_hint = f"권장 색상 팔레트: {COLOR_PALETTES[theme]}"

    # Design reference
    design_ref = intake.get("design_reference", {})
    design_block = ""
    if design_ref:
        design_block = (
            f"\n## 디자인 참고 (사용자 업로드)\n"
            f"- 색상: {design_ref.get('colors', {})}\n"
            f"- 스타일: {design_ref.get('style', '')}\n"
            f"- 레이아웃: {design_ref.get('layout_patterns', '')}\n"
            f"- 인상: {design_ref.get('feel', '')}\n"
            "위 색상/스타일을 COLORS에 반영하고, 레이아웃 특징을 시각에 적용하라.\n"
        )

    # codegen에는 구조화된 research_data JSON만 주입 (한국어 자유형 텍스트 주입 시 Syntax Error 유발)
    research_str = json.dumps(research_data, ensure_ascii=False)[:8000]
    slide_count_hint = intake.get("slide_count", "15-20")

    # Load full 981-line example as few-shot reference
    example_code = _load_example_reference()

    return f"""다음 슬라이드 플랜과 리서치 데이터를 바탕으로 **완전한 PptxGenJS JavaScript 코드**를 생성하라.

## 철학
당신은 Perplexity Computer / Skywork 급 프레젠테이션 생성기다.
각 슬라이드는 **맥킨지/BCG 컨설팅 덱 수준**의 시각 품질이어야 한다.
"기본적인" 슬라이드는 금지. 모든 슬라이드에 **시각적 위계, 데이터, 디자인 디테일**이 있어야 한다.

## 언어 지시
{lang_rule}

## 슬라이드 수
최소 {slide_count_hint}장. 각 슬라이드는 반드시 **고유한 시각 구성** (동일 패턴 반복 절대 금지).

## 테마
{theme_hint}
{design_block}

## 슬라이드 플랜
{slide_plan}

## 리서치 데이터 (구체적 수치/통계를 슬라이드에 반드시 반영)
{research_str}

## 필수 구성
- 타이틀 슬라이드 (1장, 다크 배경, 40pt+ 헤드라인)
- 목차 (1장, 번호 + 제목 + 한줄 설명)
- 섹션 디바이더 (주제별 3~5장, 다크 배경 + 큰 번호 60pt+)
- 콘텐츠 슬라이드 (8~15장, 레이아웃 전부 다름)
- 클로징 슬라이드 (1장)

## 콘텐츠 밀도 (이보다 적으면 재생성) — ★ 가장 중요
- **슬라이드 플랜의 모든 데이터를 코드에 반영하라. 축소/요약/압축 절대 금지.**
  - 플랜에 "불릿 5개"가 있으면 코드에도 5개 전부 넣어라
  - 플랜에 "차트 데이터 labels/values"가 있으면 그대로 addChart에 넣어라
  - 플랜에 "카드 4개"가 있으면 4개 전부 구현하라
  - 데이터를 빼거나 줄이는 것은 품질 저하이다
- **빈 공간 30% 이상인 슬라이드 절대 금지** — 공간이 남으면 불릿/차트/카드를 추가로 채워라
- KPI 카드: **반드시 3~4개**, value + label + description + subValue **전부** 채우기
- 불릿 리스트: 좌우 각 **5~6개** (4개 미만 금지)
- 차트: **최소 4개 데이터 포인트** + insight 카드
- 데이터 테이블: **최소 4행**
- 2단 비교 슬라이드: 좌우 각 **5~6줄** (3줄이면 빈 공간이 남아서 아마추어 티)
- 인용 슬라이드: 인용문 + 출처 + stat 카드 + **하단에 추가 context 불릿 3~4줄**
- 모든 슬라이드에 subtitle (title/divider/closing 제외)
- 모든 슬라이드에 **리서치의 구체적 수치** 반드시 인용
- **전체 덱에 addChart 최소 5회 사용** (BAR, LINE, PIE/DOUGHNUT 포함)
- **전체 덱에 addTable 최소 3회 사용**
- **피치타이탄 밀도 기준**: 키워드 3줄이 아니라 문장 5~7줄 + 보조 데이터 + 시각 요소

## 레이아웃 다양성 (21가지 중 10가지 이상 사용)
매 슬라이드마다 완전히 다른 시각 구성 — 카드 그리드, 2단 비교, VS 비교, 차트+인사이트, 풀블리드 차트,
퍼널, 타임라인, 프로세스 플로우, 벤 다이어그램, 스텝, 인용, 데이터 테이블, 아이콘 그리드, 브랜드 비교 카드,
통계+맥락, 2개 카드 불릿, 복합 배치(KPI+차트+카드), 믹스드 데이터 카드, 인포그래픽 블록 등.

각 레이아웃은 addShape/addText/addChart/addTable을 자유롭게 조합하여 구현. 좌표는 10"×5.625" 범위 내.

## 색상 규칙 (위반 시 가독성 0)
- **bg**는 밝아야 함 — F8FAFC, F1F5F9, FFFFFF (luminance > 0.7)
- **primary**는 어두워야 함 — 1E293B, 0F172A (흰 텍스트 대비 4.5:1 이상)
- **accent**는 흰 카드 위에서 대비 3:1 이상 — 3B82F6, 0D9488, CC2027
- **textDark**는 bg 위에서 대비 4.5:1 이상 — 0F172A, 222222

## Common Pitfalls (스킬 이식)
1. `#` 없는 hex만 사용 — "FF0000" O, "#FF0000" X (파일 손상)
2. 8자리 hex 금지 — `opacity` 별도 속성: `{{ color: "000000", opacity: 0.12 }}`
3. 옵션 객체 재사용 금지 — **팩토리 함수 필수** (PptxGenJS가 mutate함)
4. 유니코드 "•" 금지 — `bullet: true` 사용
5. `breakLine: true` — 텍스트 배열 항목 사이에 필수
6. shadow offset 음수 금지 — 위쪽 그림자는 `angle: 270`
7. ROUNDED_RECTANGLE + 액센트 바 금지 — RECTANGLE 사용
8. 타이틀 아래 악센트 라인 절대 금지 — AI 슬롭 특징
9. bullets에 `lineSpacing` 금지 — `paraSpaceAfter` 사용
10. 프레젠테이션 인스턴스 재사용 금지 — `new pptxgen()`
11. 고정 박스에 긴 텍스트 → `shrinkText: true` 필수
12. 요소 간 y 겹침 검증 — A의 y+h+0.3 ≤ B의 y

## 디자인 원칙 (스킬 이식)
- 모든 슬라이드에 시각 요소 — 이미지/차트/아이콘/도형. 텍스트만은 금지
- 60-70% 주색 지배 — 1~2 보조색 + 1 강조색
- 다크/라이트 대비 — 타이틀/섹션/클로징은 다크, 내용은 라이트 (샌드위치)
- 시각 모티프 통일 — 라운드 카드, 원형 배지 등 하나 선택 후 유지
- 여백 최소 0.5인치, 블록 간 0.3-0.5인치
- 본문 왼쪽 정렬 — 타이틀만 중앙 가능
- 출처는 반드시 하이퍼링크로

## 참고 코드 (반드시 이 품질 수준을 따라라 — 레이아웃 패턴, 색상 체계, 카드 구조, 차트 스타일링 전부)
```javascript
{example_code[:15000]}
```

## 출력
완전한 create_slides.js 파일을 출력하라. `const pptxgen = require("pptxgenjs")` 부터 `await deck.writeFile({{ fileName: "output.pptx" }})` 까지.
**순수 JavaScript 코드만**. 설명/마크다운/코드펜스 없이. `node create_slides.js`로 즉시 실행 가능해야 한다."""


def _build_boilerplate(intake: dict) -> str:
    """Template-based boilerplate: require + deck + COLORS + FONTS + helpers.
    No LLM needed — deterministic from theme/preset."""
    theme = intake.get("theme", "")

    # Resolve colors
    colors = {
        "primary": "1E293B", "secondary": "384455", "accent": "3B82F6",
        "white": "FFFFFF", "bg": "F8FAFC", "textDark": "1E293B",
        "textMid": "475569", "textLight": "94A3B8",
        "chart1": "3B82F6", "chart2": "10B981", "chart3": "F59E0B",
        "divider": "E2E8F0",
    }
    if theme in BUILTIN_PRESETS:
        colors.update(BUILTIN_PRESETS[theme].get("COLORS", {}))
    elif theme in COLOR_PALETTES:
        p = COLOR_PALETTES[theme]
        colors.update({"primary": p.get("primary", colors["primary"]),
                       "secondary": p.get("secondary", colors["secondary"]),
                       "accent": p.get("accent", colors["accent"])})

    colors_js = ", ".join(f'{k}: "{v}"' for k, v in colors.items())

    return f'''const pptxgen = require("pptxgenjs");
const deck = new pptxgen();
deck.layout = "LAYOUT_WIDE";

const COLORS = {{ {colors_js} }};
const FONTS = {{ heading: "Pretendard", body: "Pretendard" }};

const cardStyle = (extra = {{}}) => ({{
  fill: {{ color: COLORS.white }},
  shadow: {{ type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 }},
  rectRadius: 0.15, ...extra
}});

const sourceText = (sources) => {{
  const parts = [{{ text: "Source: ", options: {{ fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body }} }}];
  sources.forEach((s, i) => {{
    parts.push({{ text: s.name, options: {{ fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body, hyperlink: {{ url: s.url }} }} }});
    if (i < sources.length - 1) parts.push({{ text: ", ", options: {{ fontSize: 7, color: COLORS.textLight }} }});
  }});
  return parts;
}};

'''


def _parse_slide_plan_into_batches(slide_plan: str, batch_size: int = 5) -> list[str]:
    """슬라이드 플랜을 batch_size장씩 분할."""
    lines = slide_plan.split("\n")
    # Find slide entries (lines starting with | N |)
    slide_entries = []
    current_slide_lines = []
    header_lines = []
    in_slides = False

    for line in lines:
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) >= 3 and parts[0].isdigit():
            in_slides = True
            if current_slide_lines:
                slide_entries.append("\n".join(current_slide_lines))
            current_slide_lines = [line]
        elif in_slides and line.strip():
            current_slide_lines.append(line)
        elif not in_slides:
            header_lines.append(line)

    if current_slide_lines:
        slide_entries.append("\n".join(current_slide_lines))

    # Group into batches
    header = "\n".join(header_lines)
    batches = []
    for i in range(0, len(slide_entries), batch_size):
        batch = slide_entries[i:i + batch_size]
        batch_text = header + "\n\n" + "\n".join(batch)
        batches.append(batch_text)

    return batches if batches else [slide_plan]


_BATCH_SYSTEM = """당신은 PptxGenJS 전문가입니다. 주어진 슬라이드 플랜에 따라 IIFE 패턴의 JavaScript 코드를 생성합니다.

규칙:
1. 각 슬라이드는 (() => { const sl = deck.addSlide(); ... })(); 패턴
2. COLORS, FONTS, cardStyle, sourceText는 이미 선언됨 — require/deck 생성 금지
3. hex에 # 금지, 8자리 hex 금지, 옵션 객체 재사용 금지
4. 모든 텍스트는 한국어. 리서치 데이터의 수치를 반드시 인용
5. 슬라이드마다 시각 구성이 달라야 함 (카드/차트/테이블/불릿 등 혼합)
6. 빈 공간 30% 이상 금지. KPI 3-4개, 불릿 5-6개, 차트 4+ 데이터포인트
7. 순수 JavaScript만. 마크다운/설명/코드펜스 금지"""


async def _generate_slide_batch(
    batch_plan: str,
    section_content: str,
    example_snippet: str,
    api_key: str,
    batch_num: int,
    total_batches: int,
) -> str:
    """슬라이드 5장 배치 생성."""
    prompt = f"""## 배치 {batch_num}/{total_batches} 슬라이드 생성

## 슬라이드 플랜 (이 배치만)
{batch_plan}

## 콘텐츠 (구체적 수치/통계 반드시 반영)
{section_content[:4000]}

## 참고 패턴 (이 수준으로 생성)
```javascript
{example_snippet}
```

## 출력
위 플랜의 슬라이드들을 IIFE 패턴으로 생성하라.
COLORS, FONTS, cardStyle, sourceText, deck은 이미 존재한다 — 선언하지 마라.
순수 JavaScript만. 설명/코드펜스 없이."""

    raw = await call_openrouter(
        prompt=prompt,
        model=_CODEGEN_MODEL,
        system=_BATCH_SYSTEM,
        api_key=api_key,
        max_tokens=8000,
    )
    return extract_js_code(raw)


async def generate_slides_code(
    slide_plan: str,
    research_data: dict,
    intake: dict,
    api_key: str,
    section_contents: list[str] = None,
) -> str:
    """분할 생성: boilerplate(템플릿) + 슬라이드 배치(LLM) → 합치기.

    각 배치는 ~10K 프롬프트 + 8K 출력으로, Syntax Error 발생 확률이 크게 감소.
    """
    # 1. Boilerplate (템플릿, LLM 불필요)
    boilerplate = _build_boilerplate(intake)

    # 2. 플랜을 5장씩 배치 분할
    batches = _parse_slide_plan_into_batches(slide_plan, batch_size=5)
    print(f"[codegen_split] {len(batches)} batches from slide plan")

    # 3. 예제 코드 스니펫 (3K로 축소 — 핵심 패턴만)
    example_snippet = JS_REFERENCE_HEADER[:3000]

    # 4. 리서치 데이터를 배치에 분배 (구조화된 JSON만 — 자유형 텍스트 금지)
    research_str = json.dumps(research_data, ensure_ascii=False)[:4000]
    content_per_batch = [research_str] * len(batches)

    # 5. 배치별 병렬 생성
    tasks = [
        _generate_slide_batch(
            batch_plan=batches[i],
            section_content=content_per_batch[i],
            example_snippet=example_snippet,
            api_key=api_key,
            batch_num=i + 1,
            total_batches=len(batches),
        )
        for i in range(len(batches))
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 6. 합치기
    slide_code_parts = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            print(f"[codegen_split] Batch {i+1} failed: {result}")
            slide_code_parts.append(f"// Batch {i+1} failed: {str(result)[:100]}")
        else:
            # 배치 코드 후처리: 마크다운 잔여물 제거 + IIFE 종결 보장
            clean = result.strip()
            # require/deck 중복 선언 제거 (boilerplate에 이미 있음)
            for remove_pattern in ['const pptxgen = require("pptxgenjs");', 'const deck = new pptxgen();', 'deck.layout = "LAYOUT_WIDE";']:
                clean = clean.replace(remove_pattern, '')
            # writeFile 중복 제거 (마지막에 한번만)
            clean = re.sub(r'\(async\s*\(\)\s*=>\s*\{[^}]*writeFile[^}]*\}\s*\)\s*\(\s*\)\s*;?', '', clean)
            slide_code_parts.append(f"\n// === Batch {i+1} ===\n{clean}\n")

    # 7. 최종 조합: boilerplate + slides + writeFile
    final_code = boilerplate + "\n\n".join(slide_code_parts) + """

// === SAVE ===
(async () => { await deck.writeFile({ fileName: "output.pptx" }); })();
"""
    print(f"[codegen_split] Final code: {len(final_code)} bytes")
    return final_code


def extract_js_code(raw: str) -> str:
    """Strip markdown fences from LLM response, return raw JS."""
    text = raw.strip()
    # Remove markdown code fence if present
    match = re.search(r'```(?:javascript|js)?\s*(.*?)```', text, re.DOTALL)
    if match:
        text = match.group(1).strip()
    return text


async def revise_slides_code(
    current_code: str,
    audit_feedback: dict,
    visual_feedback: dict,
    failed_slide_indices: list,
    api_key: str,
) -> str:
    """Revise the generated JS code based on combined feedback.

    If failed_slide_indices is provided, focuses the LLM on fixing only
    those slides. Otherwise does a global revision.
    """
    # Build per-slide feedback
    per_slide = {}
    for num, issues in (visual_feedback.get("per_slide_issues") or {}).items():
        for issue in issues:
            if isinstance(issue, dict):
                t = issue.get("type", "")
                where = issue.get("where", "")
                fix = issue.get("fix", "")
                per_slide.setdefault(str(num), []).append(f"[{t}] {where} → {fix}")
            else:
                per_slide.setdefault(str(num), []).append(str(issue))

    feedback_lines = []
    target = failed_slide_indices or sorted(per_slide.keys(), key=lambda x: int(x) if str(x).isdigit() else 999)
    for num in target:
        issues = per_slide.get(str(num), [])
        if issues:
            feedback_lines.append(f"\n### Slide {num}")
            feedback_lines.extend(f"- {msg}" for msg in issues)

    feedback_block = "\n".join(feedback_lines) if feedback_lines else "(per-slide 이슈 없음)"

    overall_lines = []
    if visual_feedback.get("overall_score") is not None:
        overall_lines.append(f"- 전체 시각 품질: {visual_feedback['overall_score']}/10 (목표 {visual_feedback.get('threshold', 7)}+)")
    for v in (visual_feedback.get("verdicts") or [])[:3]:
        overall_lines.append(f"- Vision 총평: {v}")
    overall_block = "\n".join(overall_lines) if overall_lines else "(특이사항 없음)"

    target_hint = ""
    if failed_slide_indices:
        target_hint = f"\n\n**문제 있는 슬라이드만 수정하라**: {failed_slide_indices}. 나머지 슬라이드는 **절대 변경하지 말고** 그대로 유지하라."

    prompt = f"""이전에 생성한 PptxGenJS 코드에서 시각적 품질 문제가 발견되었다.
아래 피드백을 반영하여 **수정된 전체 코드**를 출력하라.

## 전체 피드백
{overall_block}

## 슬라이드별 피드백
{feedback_block}
{target_hint}

## 수정 규칙
1. 각 슬라이드 IIFE 구조 유지
2. deck.writeFile은 맨 마지막에 한 번만
3. 색상은 6자리 hex, # 금지
4. 레이아웃이 반복되면 다른 시각 구성으로 교체
5. 콘텐츠가 부족하면 리서치 데이터로 채워라
6. 색상 대비 문제는 COLORS 객체 조정

## 이전 코드
```javascript
{current_code[:15000]}
```

## 출력
수정된 **완전한** JavaScript 코드만 출력하라. 마크다운/설명 금지. 순수 JS."""

    raw = await call_openrouter(
        prompt=prompt,
        model=_CODEGEN_MODEL,
        system=SYSTEM_PROMPT_JS_CODEGEN,
        api_key=api_key,
        max_tokens=16000,
    )
    return extract_js_code(raw)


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
        model=_PLAN_MODEL,
        system=SYSTEM_PROMPT_PLAN,
        api_key=api_key,
        max_tokens=8000,  # 콘텐츠 브리프 수준이므로 넉넉하게
    )


async def generate_slides_json(slide_plan: str, research_data: dict,
                                intake: dict, api_key: str) -> dict:
    """슬라이드 구조화 JSON을 생성하여 반환한다."""
    prompt = build_slides_json_prompt(slide_plan, research_data, intake)
    raw = await call_openrouter(
        prompt, model=_DEFAULT_MODEL, system=SYSTEM_PROMPT_JSON,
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
        model=_DEFAULT_MODEL,
        system=SYSTEM_PROMPT_JSON,
        api_key=api_key,
        max_tokens=16000,
    )
    return extract_json(raw)


# =============================================================================
# PHASE 2.5: SECTION-BY-SECTION CONTENT WRITERS (biz-plan 방법론)
# 각 섹션별 전문 Writer가 8K 토큰으로 깊이 있는 콘텐츠 생성
# biz-plan의 write_market_analysis / write_target_customers 등 패턴
# =============================================================================

SYSTEM_PROMPT_SECTION_WRITER = """당신은 세계 최고 수준의 프레젠테이션 콘텐츠 작가입니다.
McKinsey, BCG 보고서 수준의 밀도 높은 슬라이드 콘텐츠를 작성합니다.

## 작성 원칙 (Perplexity Computer 수준)
- 모든 문장에 **구체적 수치/출처** 포함
- 추상적 설명 금지 — "시장이 성장하고 있다" → "시장은 2024년 $19.5B에서 2030년 $42.5B으로 CAGR 13.8% 성장 전망 (Statista, 2024)"
- 각 슬라이드의 콘텐츠는 **복사-붙여넣기** 가능한 수준으로 완성
- 한국어로 작성, 고유명사/금액/단위는 원문 유지

## 절대 금지
1. 빈 플레이스홀더 (XXX, TODO, 입력해) 금지
2. 데이터 없이 "~할 것으로 예상" 같은 막연한 문장 금지
3. 동일 데이터 중복 사용 금지 — 각 슬라이드마다 다른 데이터 포인트
4. 축약/요약 금지 — 데이터가 있으면 전부 활용"""


async def write_topic_brief(intake: dict, research_data: dict, api_key: str) -> str:
    """Phase 2.5-1: 주제 구체화 (biz-plan의 write_phase1 패턴).
    주제를 프레젠테이션 관점에서 구체화하고, 핵심 메시지와 스토리라인을 정의."""

    topic = intake.get("topic", "")
    purpose = intake.get("purpose", "report")
    audience = intake.get("audience", "")
    uploaded = intake.get("uploaded_text", "")[:3000]

    # 리서치 데이터에서 핵심 수치 추출
    stats_preview = json.dumps(
        {k: v for k, v in research_data.items()
         if k not in ("_raw_excerpts", "_brave_snippets", "_stream_data", "sources")},
        ensure_ascii=False,
    )[:4000]

    prompt = f"""다음 프레젠테이션 주제를 구체화하세요.

주제: {topic}
목적: {purpose}
청중: {audience}
업로드 자료: {uploaded[:1500] if uploaded else '없음'}

리서치 데이터 미리보기:
{stats_preview}

다음을 작성하세요:

### 1. 핵심 메시지 (Key Message)
이 프레젠테이션이 전달해야 할 핵심 메시지 3개 (각 1-2문장, 수치 포함)

### 2. 스토리라인 (Narrative Arc)
| 섹션 | 제목 | 핵심 질문 | 슬라이드 수 |
각 섹션이 답해야 할 질문과 예상 슬라이드 수

### 3. 데이터 하이라이트
리서치에서 발견된 가장 임팩트 있는 데이터 포인트 10개 (슬라이드에 반드시 활용)

### 4. 차별화 포인트
이 프레젠테이션만의 독특한 관점이나 인사이트"""

    return await call_openrouter(
        prompt=prompt,
        model=_PLAN_MODEL,
        system=SYSTEM_PROMPT_SECTION_WRITER,
        api_key=api_key,
        max_tokens=4000,
    )


async def write_section_content(
    section_num: int,
    section_title: str,
    section_slides: list[dict],
    research_data: dict,
    topic_brief: str,
    api_key: str,
) -> str:
    """Phase 2.5-2: 섹션별 콘텐츠 생성 (biz-plan의 write_market_analysis 패턴).
    각 섹션의 4-5장 슬라이드에 대해 8K 토큰으로 깊이 있는 콘텐츠 생성.

    Args:
        section_num: 섹션 번호 (1, 2, 3, ...)
        section_title: 섹션 제목
        section_slides: 이 섹션에 포함될 슬라이드 정보 리스트
        research_data: 전체 리서치 데이터
        topic_brief: 주제 구체화 결과
    """
    # 리서치 데이터에서 이 섹션에 관련된 부분 추출
    research_str = json.dumps(
        {k: v for k, v in research_data.items()
         if k not in ("_raw_excerpts", "_brave_snippets", "_stream_data")},
        ensure_ascii=False,
    )[:8000]

    # 원본 기사 발췌 포함 (더 풍부한 데이터)
    excerpts = research_data.get("_raw_excerpts", [])
    excerpts_text = "\n\n---\n".join(excerpts[:4])[:3000]

    slides_desc = "\n".join(
        f"  슬라이드 {s.get('num', '?')}: {s.get('title', '제목 미정')} (레이아웃: {s.get('layout', 'auto')})"
        for s in section_slides
    )

    prompt = f"""섹션 {section_num}: "{section_title}"

이 섹션에 포함될 슬라이드:
{slides_desc}

## 주제 브리프
{topic_brief[:2000]}

## 리서치 데이터 (이 데이터의 수치를 반드시 슬라이드에 반영)
{research_str}

## 원본 기사 발췌 (추가 데이터 소스)
{excerpts_text}

## 작성 지시

각 슬라이드에 대해 **완성된 콘텐츠**를 작성하세요:

각 슬라이드마다:
1. **제목** (20자 이내, 임팩트 있게)
2. **부제목** (한 줄 맥락 설명)
3. **핵심 내용** (5-7줄, 구체적 수치 포함 — 코드 생성 LLM이 그대로 복사할 수 있을 만큼 완성도 높게)
   - KPI 슬라이드: "카드1: value=$10.6B, label=글로벌 시장규모, description=2026년 기준, subValue=CAGR 40.9%"
   - 불릿 슬라이드: 각 불릿 2문장 이상, 수치 포함
   - 차트 슬라이드: "labels=[2022,2024,2026,2028], values=[4.2,7.5,10.6,22.0], insight=아시아태평양이 최고 성장"
4. **시각 요소 지시** (정확한 차트 타입, 데이터, 레이아웃)
5. **출처** (URL 포함)
6. **발표자 노트** (이 슬라이드에서 발표자가 말할 핵심 포인트 2-3문장)

빈 칸 금지, 축약 금지. 모든 텍스트가 최종 슬라이드에 그대로 나와야 합니다."""

    return await call_openrouter(
        prompt=prompt,
        model=_PLAN_MODEL,
        system=SYSTEM_PROMPT_SECTION_WRITER,
        api_key=api_key,
        max_tokens=8000,
    )


async def write_all_sections(
    slide_plan: str,
    research_data: dict,
    topic_brief: str,
    api_key: str,
) -> list[str]:
    """Phase 2.5 전체: 슬라이드 플랜을 파싱하여 섹션별 병렬 Writer 실행.
    biz-plan의 asyncio.gather(write_market, write_customers, ...) 패턴."""

    # 슬라이드 플랜에서 섹션 추출
    sections = _parse_sections_from_plan(slide_plan)

    if not sections:
        # 플랜 파싱 실패 시 전체를 1개 섹션으로
        sections = [{"num": 1, "title": "전체", "slides": []}]

    # 섹션별 병렬 실행 (biz-plan의 asyncio.gather 패턴)
    tasks = [
        write_section_content(
            section_num=s["num"],
            section_title=s["title"],
            section_slides=s.get("slides", []),
            research_data=research_data,
            topic_brief=topic_brief,
            api_key=api_key,
        )
        for s in sections
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    section_contents = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            print(f"[writer] Section {i+1} failed: {result}")
            section_contents.append(f"(섹션 {i+1} 생성 실패)")
        else:
            section_contents.append(result)

    return section_contents


def _parse_sections_from_plan(slide_plan: str) -> list[dict]:
    """슬라이드 플랜 마크다운에서 섹션 구조를 추출.

    Strategy:
    1. 먼저 "섹션 디바이더" 행이 있으면 그 기준으로 분할 (기존 방식)
    2. 없으면 마크다운 테이블에서 모든 슬라이드를 파싱 후 자동 그룹핑
       - 커버/목차/CTA 등 특수 슬라이드는 별도 섹션으로 분리
       - 나머지는 3-5장씩 균등 분할하여 섹션 생성
    """
    # Phase 1: 테이블에서 모든 슬라이드 행 파싱
    all_slides = []
    has_section_divider = False

    for line in slide_plan.split("\n"):
        if "섹션 디바이더" in line or "sectionDivider" in line:
            has_section_divider = True
            break
        if not line.strip().startswith("|"):
            continue
        parts = [p.strip() for p in line.split("|") if p.strip()]
        if len(parts) >= 3 and parts[0].isdigit():
            all_slides.append({
                "num": int(parts[0]),
                "title": parts[1],
                "layout": parts[2] if len(parts) > 2 else "auto",
            })

    # Phase 2A: 섹션 디바이더가 있으면 기존 로직
    if has_section_divider:
        sections = []
        current_section = None
        for line in slide_plan.split("\n"):
            if "섹션 디바이더" in line or "sectionDivider" in line:
                parts = [p.strip() for p in line.split("|") if p.strip()]
                if len(parts) >= 2:
                    title = parts[1] if len(parts) > 1 else f"섹션 {len(sections)+1}"
                    if current_section:
                        sections.append(current_section)
                    current_section = {
                        "num": len(sections) + 1,
                        "title": title,
                        "slides": [],
                    }
            elif current_section and line.strip().startswith("|"):
                parts = [p.strip() for p in line.split("|") if p.strip()]
                if len(parts) >= 3 and parts[0].isdigit():
                    current_section["slides"].append({
                        "num": int(parts[0]),
                        "title": parts[1],
                        "layout": parts[2] if len(parts) > 2 else "auto",
                    })
        if current_section:
            sections.append(current_section)
        if sections:
            return sections

    # Phase 2B: 섹션 디바이더 없음 — 자동 그룹핑
    if not all_slides:
        return []

    # 특수 슬라이드 감지 키워드
    _INTRO_KW = ("커버", "cover", "title slide", "타이틀")
    _TOC_KW = ("목차", "table of contents", "toc", "agenda")
    _OUTRO_KW = ("cta", "감사", "thank", "q&a", "마무리", "결론")

    def _is_special(title_lower, layout_lower):
        return (
            any(k in title_lower or k in layout_lower for k in _INTRO_KW)
            or any(k in title_lower or k in layout_lower for k in _TOC_KW)
            or any(k in title_lower or k in layout_lower for k in _OUTRO_KW)
        )

    # 본문 슬라이드만 추출
    body_slides = []
    intro_slides = []
    outro_slides = []

    for s in all_slides:
        tl = s["title"].lower()
        ll = s["layout"].lower()
        if any(k in tl or k in ll for k in _INTRO_KW + _TOC_KW):
            intro_slides.append(s)
        elif any(k in tl or k in ll for k in _OUTRO_KW):
            outro_slides.append(s)
        else:
            body_slides.append(s)

    sections = []

    # 인트로 섹션
    if intro_slides:
        sections.append({
            "num": len(sections) + 1,
            "title": "도입",
            "slides": intro_slides,
        })

    # 본문 자동 분할 — 3-5장씩
    if body_slides:
        target_size = 4  # 섹션당 목표 슬라이드 수
        n_sections = max(1, round(len(body_slides) / target_size))
        chunk_size = max(2, len(body_slides) // n_sections)

        for i in range(0, len(body_slides), chunk_size):
            chunk = body_slides[i:i + chunk_size]
            # 섹션 제목은 첫 슬라이드 제목에서 추출
            sec_title = chunk[0]["title"].split("—")[0].split(":")[0].split("–")[0].strip()
            sections.append({
                "num": len(sections) + 1,
                "title": sec_title,
                "slides": chunk,
            })

    # 아웃트로 섹션
    if outro_slides:
        sections.append({
            "num": len(sections) + 1,
            "title": "마무리",
            "slides": outro_slides,
        })

    return sections


# =============================================================================
# EXPORT: 마크다운 / JSON 내보내기
# =============================================================================


def export_research_data(research_data: dict) -> dict:
    """산출물 ①: 리서치 데이터 (JSON).
    4스트림 수집 결과를 깨끗하게 내보내기."""
    clean = {
        k: v for k, v in research_data.items()
        if not k.startswith("_")
    }
    return clean


def export_research_markdown(research_data: dict, topic: str) -> str:
    """산출물 ①: 리서치 데이터 (마크다운 읽기 버전)."""
    from datetime import datetime

    sources = research_data.get("sources", {})
    sources_md = "\n".join(f"- [{name}]({url})" for name, url in sources.items()) if sources else "- (출처 없음)"

    sections = []
    for key, value in research_data.items():
        if key.startswith("_") or key == "sources":
            continue
        if isinstance(value, list):
            items = "\n".join(
                f"- {json.dumps(item, ensure_ascii=False)}" if isinstance(item, dict)
                else f"- {item}"
                for item in value
            )
            sections.append(f"### {key}\n\n{items}")
        elif isinstance(value, dict):
            items = "\n".join(f"- **{k}**: {v}" for k, v in value.items())
            sections.append(f"### {key}\n\n{items}")

    body = "\n\n".join(sections)

    return f"""# {topic} — 리서치 데이터

> 생성일: {datetime.now().strftime('%Y-%m-%d %H:%M')}

{body}

---

## 출처

{sources_md}
"""


def export_slide_guide(
    intake: dict,
    slide_plan: str,
    section_contents: list[str],
    topic_brief: str = "",
) -> str:
    """산출물 ②: 슬라이드 가이드 (마크다운).
    섹션별 콘텐츠 브리프 + 슬라이드 시퀀스.
    Gamma, SkyWalk, PowerPoint 등에서 활용 가능."""
    from datetime import datetime

    topic = intake.get("topic", "제목 없음")
    purpose = intake.get("purpose", "report")
    audience = intake.get("audience", "일반")
    slide_count = intake.get("slide_count", "15-20")

    sections_md = "\n\n---\n\n".join(
        f"## 섹션 {i+1}\n\n{content}"
        for i, content in enumerate(section_contents)
    )

    return f"""# {topic} — 슬라이드 가이드

## 프레젠테이션 정보
- **주제**: {topic}
- **목적**: {purpose}
- **청중**: {audience}
- **슬라이드 수**: {slide_count}장
- **생성일**: {datetime.now().strftime('%Y-%m-%d %H:%M')}

---

## 주제 브리프

{topic_brief if topic_brief else '(주제 브리프 없음)'}

---

## 슬라이드 플랜

{slide_plan}

---

## 섹션별 상세 콘텐츠

{sections_md}

---

> Gamma, SkyWalk, PowerPoint 등 원하는 도구로 슬라이드를 제작하세요.
"""


def export_design_spec(intake: dict, slide_plan: str) -> str:
    """산출물 ③: 디자인 스펙 (마크다운).
    프리셋 색상 + 플랜 파싱 + B바구니 해체 결과."""
    import re
    from datetime import datetime

    topic = intake.get("topic", "제목 없음")
    purpose = intake.get("purpose", "report")
    theme = intake.get("theme", "")

    # 1. 프리셋/팔레트에서 색상 가져오기 (확실한 소스)
    preset_colors = {}
    preset_name = ""
    if theme in BUILTIN_PRESETS:
        preset_colors = BUILTIN_PRESETS[theme].get("COLORS", {})
        preset_name = theme
    elif theme in COLOR_PALETTES:
        preset_colors = COLOR_PALETTES[theme]
        preset_name = theme

    # 2. 슬라이드 플랜에서 추가 색상 파싱
    plan_colors = {}
    color_patterns = {
        "Primary": r"(?:Primary|primary)\s*(?:Color)?[:\s]+#?([A-Fa-f0-9]{6})",
        "Secondary": r"(?:Secondary|secondary)\s*(?:Color)?[:\s]+#?([A-Fa-f0-9]{6})",
        "Accent": r"(?:Accent|accent)\s*(?:Color)?[:\s]+#?([A-Fa-f0-9]{6})",
        "Background": r"(?:Background|bg)[:\s]+#?([A-Fa-f0-9]{6})",
        "TextDark": r"(?:textDark|Text Dark)[:\s]+#?([A-Fa-f0-9]{6})",
    }
    for label, pattern in color_patterns.items():
        match = re.search(pattern, slide_plan)
        if match:
            plan_colors[label] = match.group(1)

    # 3. 색상 마크다운 조합 (프리셋 우선, 플랜 보충)
    colors_sections = []
    if preset_colors:
        colors_sections.append(f"### 적용 프리셋: `{preset_name}`\n")
        for k, v in preset_colors.items():
            colors_sections.append(f"- **{k}**: `#{v}`")
    if plan_colors:
        colors_sections.append(f"\n### 플랜에서 추출한 색상\n")
        for k, v in plan_colors.items():
            colors_sections.append(f"- **{k}**: `#{v}`")
    if not preset_colors and not plan_colors:
        colors_sections.append("- (색상 정보 없음 — 목적 기반 자동 선택됨)")

    colors_md = "\n".join(colors_sections)

    # Palette Rationale 추출
    rationale = ""
    rationale_match = re.search(
        r"###?\s*Palette Rationale\s*\n(.*?)(?=\n###?\s|\n## |\Z)",
        slide_plan, re.DOTALL,
    )
    if rationale_match:
        rationale = rationale_match.group(1).strip()

    # 레이아웃 패턴 추출 (플랜에서)
    layout_types = re.findall(
        r"(?:3col|2col|bento|hero|kpi|timeline|fullImage|quote|comparison|funnel|splitHero|iconGrid)",
        slide_plan, re.IGNORECASE,
    )
    layout_md = ", ".join(sorted(set(layout_types))) if layout_types else "(플랜에서 레이아웃 미감지)"

    # B바구니 해체 결과
    design_ref = intake.get("design_reference", {})
    b_basket_md = ""
    if design_ref:
        b_basket_md = f"""## B바구니 해체 결과 (디자인 참고 분석)

- **스타일**: {design_ref.get('style', '없음')}
- **분위기**: {design_ref.get('feel', '없음')}
- **레이아웃 패턴**: {design_ref.get('layout_patterns', '없음')}
- **추출 색상**: {json.dumps(design_ref.get('colors', {}), ensure_ascii=False)}
"""

    # 목적별 구조 힌트
    purpose_info = PURPOSE_STRUCTURES.get(purpose, {})
    purpose_md = ""
    if purpose_info:
        purpose_md = f"""## 목적별 가이드

- **유형**: {purpose_info.get('label', '')}
- **추천 구조**: {purpose_info.get('structure', '')}
- **슬라이드 범위**: {purpose_info.get('slide_range', '')}장
- **톤**: {purpose_info.get('tone', '')}
"""

    return f"""# {topic} — 디자인 스펙

## 프레젠테이션 정보
- **주제**: {topic}
- **목적**: {purpose}
- **생성일**: {datetime.now().strftime('%Y-%m-%d %H:%M')}

---

## 색상 팔레트

{colors_md}

{('### Palette Rationale' + chr(10) + chr(10) + rationale + chr(10)) if rationale else ''}
---

## 타이포그래피

- **Heading**: Pretendard
- **Body**: Pretendard

## 레이아웃 패턴

- **사용된 레이아웃**: {layout_md}

{purpose_md}
{b_basket_md}
---

> 이 스펙을 Figma, Canva, PowerPoint 등 디자인 도구에 적용하세요.
"""


# Legacy wrappers for backward compatibility
def export_as_markdown(intake, research_data, slide_plan, section_contents, topic_brief=""):
    """Legacy: 전체 가이드라인 마크다운 (slide_guide와 동일)."""
    return export_slide_guide(intake, slide_plan, section_contents, topic_brief)


def export_as_json(intake, research_data, slide_plan, section_contents, topic_brief=""):
    """Legacy: 전체 가이드라인 JSON (3개 산출물 통합)."""
    return {
        "research_data": export_research_data(research_data),
        "slide_guide": {
            "topic_brief": topic_brief,
            "slide_plan": slide_plan,
            "section_contents": section_contents,
        },
        "design_spec_md": export_design_spec(intake, slide_plan),
    }


import asyncio  # ensure available for write_all_sections

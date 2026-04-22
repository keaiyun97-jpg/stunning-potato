"""research.py — biz-plan 방법론 기반 4스트림 병렬 리서치

biz-plan 앱 패턴:
- 4개 전문 스트림 병렬 실행 (overview/trends/cases/data)
- Brave Search (스니펫) + Firecrawl (딥 추출) 듀얼소스
- DuckDuckGo fallback
- 섹션별 Writer에 맞는 구조화된 리서치 데이터 출력
"""

import httpx
import asyncio
import os
import json
from typing import Optional

try:
    from app.writer import call_openrouter
except ImportError:
    async def call_openrouter(*args, **kwargs):
        raise RuntimeError("writer.py not available")

BRAVE_API_KEY = os.environ.get("BRAVE_API_KEY", "")
FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
FIRECRAWL_BASE = "https://api.firecrawl.dev/v1"


# ---------------------------------------------------------------------------
# Low-level search primitives
# ---------------------------------------------------------------------------


async def brave_search(query: str, count: int = 8) -> list[dict]:
    """Brave Web Search API — returns list of {title, url, description}."""
    if not BRAVE_API_KEY:
        return []
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                headers={"X-Subscription-Token": BRAVE_API_KEY},
                params={"q": query, "count": count},
            )
            resp.raise_for_status()
            data = resp.json()
            return [
                {
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "description": r.get("description", ""),
                }
                for r in data.get("web", {}).get("results", [])
            ]
    except Exception as e:
        print(f"[brave] {query[:40]}… error: {e}")
        return []


async def firecrawl_search(query: str, limit: int = 5) -> list[dict]:
    """Firecrawl search — Statista, PitchBook 등 프리미엄 소스 포함.
    실패 시 DuckDuckGo fallback."""
    if not FIRECRAWL_API_KEY:
        return await _duckduckgo_fallback(query, limit)
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                f"{FIRECRAWL_BASE}/search",
                headers={"Authorization": f"Bearer {FIRECRAWL_API_KEY}"},
                json={"query": query, "limit": limit},
            )
            if resp.status_code == 200:
                data = resp.json()
                results = data.get("data", data.get("web", []))
                if results:
                    return [
                        {
                            "title": r.get("title", ""),
                            "url": r.get("url", ""),
                            "description": r.get("description", r.get("snippet", "")),
                        }
                        for r in results
                    ]
    except Exception:
        pass
    return await _duckduckgo_fallback(query, limit)


async def _duckduckgo_fallback(query: str, limit: int = 5) -> list[dict]:
    """Firecrawl 실패 시 DuckDuckGo HTML 파싱."""
    try:
        import re as _re
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "Mozilla/5.0"},
            )
            if resp.status_code == 200:
                results = []
                for match in _re.finditer(
                    r'class="result__a"[^>]*href="([^"]*)"[^>]*>([^<]*)</a>.*?'
                    r'class="result__snippet"[^>]*>(.*?)</span>',
                    resp.text,
                    _re.DOTALL,
                ):
                    if len(results) >= limit:
                        break
                    url = match.group(1)
                    if url.startswith("//duckduckgo.com/l/?uddg="):
                        url = httpx.URL(url).params.get("uddg", url)
                    results.append({
                        "title": match.group(2).strip(),
                        "url": url,
                        "description": _re.sub(r"<[^>]+>", "", match.group(3)).strip(),
                    })
                return results
    except Exception:
        pass
    return []


async def firecrawl_scrape(url: str, max_chars: int = 5000) -> str:
    """Firecrawl URL 본문 추출 — 실패 시 httpx 직접 fetch."""
    if FIRECRAWL_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{FIRECRAWL_BASE}/scrape",
                    headers={"Authorization": f"Bearer {FIRECRAWL_API_KEY}"},
                    json={"url": url, "formats": ["markdown"]},
                )
                if resp.status_code == 200:
                    md = resp.json().get("data", {}).get("markdown", "")
                    if md:
                        return md[:max_chars]
        except Exception:
            pass

    # Fallback: 직접 fetch
    try:
        import re as _re
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200:
                text = _re.sub(r"<script[^>]*>.*?</script>", "", resp.text, flags=_re.DOTALL)
                text = _re.sub(r"<style[^>]*>.*?</style>", "", text, flags=_re.DOTALL)
                text = _re.sub(r"<[^>]+>", " ", text)
                text = _re.sub(r"\s+", " ", text).strip()
                return text[:max_chars]
    except Exception:
        pass
    return ""


async def capture_url_screenshot(url: str, save_dir: str) -> str:
    """Firecrawl로 URL 스크린샷 캡처."""
    if not FIRECRAWL_API_KEY:
        return ""
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{FIRECRAWL_BASE}/scrape",
                headers={"Authorization": f"Bearer {FIRECRAWL_API_KEY}"},
                json={"url": url, "formats": ["screenshot"]},
            )
            resp.raise_for_status()
            screenshot_url = resp.json().get("data", {}).get("screenshot", "")
            if not screenshot_url:
                return ""
            img_resp = await client.get(screenshot_url)
            img_resp.raise_for_status()
            os.makedirs(save_dir, exist_ok=True)
            safe_name = "".join(c if c.isalnum() else "_" for c in url)[:50]
            file_path = os.path.join(save_dir, f"{safe_name}.png")
            with open(file_path, "wb") as f:
                f.write(img_resp.content)
            return file_path
    except Exception as e:
        print(f"[screenshot] Error capturing {url}: {e}")
        return ""


# ---------------------------------------------------------------------------
# 4-Stream Specialized Research (biz-plan 방법론)
# ---------------------------------------------------------------------------


async def _search_and_extract(queries: list[str], max_articles: int = 4) -> dict:
    """공통 패턴: 쿼리별 Brave 검색 → 상위 URL Firecrawl 추출.
    Returns: {"snippets": [...], "articles": [...], "urls": [...]}
    """
    # 1. 모든 쿼리 Brave 병렬 검색
    all_results = await asyncio.gather(
        *[brave_search(q) for q in queries],
        return_exceptions=True,
    )
    snippets = []
    seen_urls = set()
    top_urls = []

    for results in all_results:
        if isinstance(results, Exception) or not results:
            continue
        for r in results:
            snippets.append(r)
            url = r.get("url", "")
            if url and url not in seen_urls and len(top_urls) < max_articles:
                seen_urls.add(url)
                top_urls.append(url)

    # 2. 상위 URL 본문 추출 (Firecrawl 병렬)
    articles = []
    if top_urls:
        extracted = await asyncio.gather(
            *[firecrawl_scrape(url) for url in top_urls],
            return_exceptions=True,
        )
        articles = [a for a in extracted if isinstance(a, str) and len(a) > 100]

    return {"snippets": snippets, "articles": articles, "urls": top_urls}


async def search_overview_stats(topic: str) -> dict:
    """스트림 1: 시장 규모, 산업 현황, 핵심 통계.
    biz-plan의 search_market_size() 패턴.
    공공기관/연구보고서 소스 포함."""
    queries = [
        f"{topic} market size 2025 2030 CAGR statistics",
        f"site:statista.com {topic} market",
        f"{topic} 시장 규모 통계 현황 2024 2025",
        f"{topic} industry overview key figures",
        # 공공기관/연구보고서 타겟
        f"{topic} 정부 보고서 연구 통계 site:go.kr OR site:kistep.re.kr OR site:kiet.re.kr",
        f"{topic} research report white paper PDF",
    ]
    return await _search_and_extract(queries, max_articles=6)


async def search_trends_forecasts(topic: str) -> dict:
    """스트림 2: 트렌드, 미래 전망, 변화 동인.
    biz-plan의 search_go_to_market() 패턴."""
    queries = [
        f"{topic} trends 2025 2026 forecast emerging",
        f"{topic} future outlook predictions",
        f"{topic} 트렌드 전망 2025 2026 변화",
        f"{topic} innovation disruption growth drivers",
    ]
    return await _search_and_extract(queries, max_articles=4)


async def search_case_studies(topic: str) -> dict:
    """스트림 3: 사례, 기업 분석, 성공 스토리.
    biz-plan의 search_competitors() 패턴."""
    queries = [
        f"{topic} case study success story example",
        f"{topic} leading companies brands analysis",
        f"{topic} 사례 분석 기업 성공",
        f"{topic} best practices benchmark",
    ]
    return await _search_and_extract(queries, max_articles=4)


async def search_data_deep_dive(topic: str) -> dict:
    """스트림 4: 세부 데이터, 비교, 지역별/세그먼트별 분석.
    biz-plan의 search_target_customers() 패턴.
    공공기관 통계/연구보고서 포함."""
    queries = [
        f"{topic} regional data comparison Asia Europe",
        f"{topic} segment analysis breakdown statistics",
        f"{topic} 지역별 세그먼트 비교 데이터",
        f"{topic} consumer behavior demographics survey",
        # 공공 통계/보고서
        f"{topic} 통계청 KOSIS 데이터 site:kostat.go.kr OR site:kosis.kr",
        f"{topic} 한국 정책 보고서 site:nrc.re.kr OR site:kdi.re.kr",
    ]
    return await _search_and_extract(queries, max_articles=6)


# ---------------------------------------------------------------------------
# Research orchestration
# ---------------------------------------------------------------------------


def decide_research_depth(uploaded_text: str, file_count: int) -> str:
    """업로드 자료량에 따라 리서치 깊이 결정."""
    text_length = len(uploaded_text)
    if text_length > 5000 and file_count >= 3:
        return "skip"
    if text_length > 2000 or file_count >= 2:
        return "minimal"
    return "full"


async def synthesize_research(
    streams: dict,
    topic: str,
    api_key: str,
) -> dict:
    """4개 스트림 결과를 LLM으로 구조화 (biz-plan의 write_market_analysis 패턴).
    각 스트림의 스니펫+기사를 통합하여 풍부한 구조화 데이터 생성."""

    # 각 스트림별 텍스트 정리
    stream_texts = {}
    for stream_name, data in streams.items():
        snippets_text = "\n".join(
            f"- [{s.get('title', '')}]({s.get('url', '')}): {s.get('description', '')}"
            for s in data.get("snippets", [])[:15]
        )
        articles_text = "\n\n---\n".join(data.get("articles", []))
        stream_texts[stream_name] = f"### {stream_name}\n\n검색 결과:\n{snippets_text}\n\n기사 본문:\n{articles_text}"

    all_text = "\n\n".join(stream_texts.values())
    # Truncate to fit context but keep as much as possible
    all_text = all_text[:30000]

    prompt = f"""주제: {topic}

아래는 4개 리서치 스트림에서 수집한 데이터입니다.

{all_text}

위 정보를 **극도로 풍부하게** 구조화된 JSON으로 정리하세요.

**중요: 데이터를 압축하거나 요약하지 마라. 발견된 모든 수치/통계/사실을 빠짐없이 보존.**

필수 카테고리 (배열 형태, 각 항목은 객체):
1. market_size: [{{value, year, region, source, context}}] — 최소 6개
2. growth_rates: [{{rate, period, segment, source}}] — 최소 4개
3. regional_data: [{{region, share, growth, notes, source}}] — 최소 4개
4. key_players: [{{name, share, revenue, strength, position}}] — 최소 5개
5. trends: [{{title, description, impact, evidence, timeframe}}] — 최소 6개
6. statistics: [{{label, value, context, year, source}}] — 최소 8개
7. consumer_data: [{{segment, behavior, stat, insight}}] — 최소 4개
8. case_studies: [{{company, what, result, lesson}}] — 최소 3개
9. expert_quotes: [{{quote, attribution, context}}] — 최소 2개
10. comparisons: [{{dimension, items: [{{name, value}}], insight}}] — 최소 3개
11. sources: {{source_name: url}} — 모든 출처 (최소 8개)

규칙:
- 발견된 모든 수치/통계/연도/금액을 빠짐없이 보존
- 각 객체에 최소 4개 이상의 필드
- 한국어로 작성하되 고유명사/금액/단위는 원문 유지
- 정보가 부족한 카테고리도 검색 결과에서 추론하여 최대한 채울 것
- **총 8000자 이상의 풍부한 데이터 생성**
- comparisons: 비교 가능한 데이터를 차트/표로 만들 수 있게 구조화
- expert_quotes: 전문가 발언이나 인사이트를 슬라이드 인용에 사용

JSON만 출력하세요."""

    response = await call_openrouter(
        prompt=prompt,
        model=os.environ.get("OPENROUTER_RESEARCH_MODEL", os.environ.get("OPENROUTER_MODEL", "google/gemini-2.5-flash")),
        api_key=api_key,
        max_tokens=16000,
    )

    text = response.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON block
        import re
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        return {"raw_summary": response, "sources": {}}


def validate_research_quality(research_data: dict) -> dict:
    """리서치 데이터 품질 검증."""
    sources = research_data.get("sources", {})
    has_sources = len(sources) >= 3

    # Check for any numeric data
    has_stats = False
    for k, v in research_data.items():
        if k in ("sources", "_raw_excerpts", "_brave_snippets", "_stream_data"):
            continue
        serialized = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
        if any(ch.isdigit() for ch in serialized):
            has_stats = True
            break

    serialized_size = len(json.dumps(research_data, ensure_ascii=False).encode("utf-8"))
    has_min_size = serialized_size >= 5 * 1024  # 5KB minimum (raised from 3KB)

    # Count total data points
    data_point_count = 0
    for k, v in research_data.items():
        if isinstance(v, list):
            data_point_count += len(v)

    has_enough_items = data_point_count >= 20  # 최소 20개 데이터 포인트

    checks = {
        "has_sources": has_sources,
        "has_stats": has_stats,
        "has_min_size": has_min_size,
        "has_enough_items": has_enough_items,
        "data_point_count": data_point_count,
        "serialized_size_kb": round(serialized_size / 1024, 1),
    }
    # has_sources는 soft check — 나머지 3개가 통과면 OK (LLM이 sources 키를 빠뜨릴 수 있음)
    core_passed = all([has_stats, has_min_size, has_enough_items])
    return {"passed": core_passed, "checks": checks}


async def run_research(
    topic: str,
    purpose: str,
    uploaded_text: str,
    reference_urls: list,
    file_count: int,
    api_key: str,
) -> dict:
    """전체 리서치 파이프라인 — biz-plan 방법론.

    1. 깊이 판단
    2. 참조 URL 본문 추출
    3. 4스트림 병렬 리서치
    4. LLM 구조화 합성
    5. 품질 검증 + 보충 서치
    """
    depth = decide_research_depth(uploaded_text, file_count)

    if depth == "skip":
        return {"_skipped": True, "uploaded_content": uploaded_text[:8000]}

    # 참조 URL 본문 추출
    ref_articles = []
    if reference_urls:
        extracted = await asyncio.gather(
            *[firecrawl_scrape(url) for url in reference_urls],
            return_exceptions=True,
        )
        ref_articles = [a for a in extracted if isinstance(a, str) and a]

    # 4스트림 병렬 리서치 실행 (biz-plan의 run_all_research 패턴)
    if depth == "minimal":
        # minimal: 2 streams only
        overview, trends = await asyncio.gather(
            search_overview_stats(topic),
            search_trends_forecasts(topic),
        )
        streams = {
            "overview_stats": overview,
            "trends_forecasts": trends,
        }
    else:
        # full: 4 streams 병렬
        overview, trends, cases, deep = await asyncio.gather(
            search_overview_stats(topic),
            search_trends_forecasts(topic),
            search_case_studies(topic),
            search_data_deep_dive(topic),
        )
        streams = {
            "overview_stats": overview,
            "trends_forecasts": trends,
            "case_studies": cases,
            "data_deep_dive": deep,
        }

    # 참조 URL 기사를 overview 스트림에 추가
    if ref_articles:
        streams.setdefault("overview_stats", {}).setdefault("articles", []).extend(ref_articles)

    # LLM 구조화 합성
    research_data = await synthesize_research(streams, topic, api_key)

    # 원본 데이터 보존 (downstream 활용)
    all_snippets = []
    all_articles = []
    for stream_data in streams.values():
        if isinstance(stream_data, dict):
            all_snippets.extend(stream_data.get("snippets", []))
            all_articles.extend(stream_data.get("articles", []))

    research_data["_raw_excerpts"] = [a[:2000] for a in all_articles[:12]]
    research_data["_brave_snippets"] = all_snippets[:30]
    research_data["_stream_data"] = {
        k: {"snippet_count": len(v.get("snippets", [])), "article_count": len(v.get("articles", []))}
        for k, v in streams.items()
        if isinstance(v, dict)
    }

    # 품질 검증 + 보충
    quality = validate_research_quality(research_data)
    if not quality["passed"] and depth == "full":
        print(f"[research] Quality check failed: {quality['checks']}. Running supplementary search...")
        # 보충: Firecrawl 검색 2건 추가
        supp_results = await asyncio.gather(
            firecrawl_search(f"{topic} statistics data 2025", limit=5),
            firecrawl_search(f"{topic} 통계 데이터 현황", limit=5),
            return_exceptions=True,
        )
        supp_snippets = []
        for r in supp_results:
            if isinstance(r, list):
                supp_snippets.extend(r)

        # 보충 데이터로 재합성
        streams["supplementary"] = {"snippets": supp_snippets, "articles": []}
        research_data = await synthesize_research(streams, topic, api_key)

        # 원본 데이터 재보존
        research_data["_raw_excerpts"] = [a[:2000] for a in all_articles[:12]]
        research_data["_brave_snippets"] = all_snippets[:30] + supp_snippets[:10]
        research_data["_stream_data"] = {
            k: {"snippet_count": len(v.get("snippets", [])), "article_count": len(v.get("articles", []))}
            for k, v in streams.items()
            if isinstance(v, dict)
        }

    return research_data

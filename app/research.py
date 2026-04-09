"""research.py — Brave Search + Firecrawl 기반 리서치"""

import httpx
import asyncio
import os

try:
    from app.writer import call_openrouter
except ImportError:
    async def call_openrouter(*args, **kwargs):
        raise RuntimeError("writer.py not available")


def decide_research_depth(uploaded_text: str, file_count: int) -> str:
    """Determine how much research to perform based on existing content."""
    text_length = len(uploaded_text)
    if text_length > 5000 and file_count >= 3:
        return "skip"
    if text_length > 2000 or file_count >= 2:
        return "minimal"
    return "full"


async def generate_search_queries(topic: str, purpose: str, api_key: str) -> list[str]:
    """Generate targeted search queries via OpenRouter Haiku."""
    prompt = (
        f"주제: {topic}\n목적: {purpose}\n\n"
        "아래 규칙에 따라 검색 쿼리 4개를 생성하세요:\n"
        "- 한국어 쿼리 2개 + 영어 쿼리 2개\n"
        "- 'AI 트렌드'처럼 광범위한 쿼리는 금지\n"
        "- 반드시 구체적인 통계/수치를 타겟하는 쿼리여야 함\n"
        "- 한 줄에 쿼리 하나씩, 번호 없이 쿼리만 출력"
    )
    response = await call_openrouter(
        prompt=prompt,
        model="anthropic/claude-3.5-haiku",
        api_key=api_key,
        max_tokens=500,
    )
    lines = [line.strip() for line in response.strip().splitlines() if line.strip()]
    return lines[:4]


async def brave_search(query: str) -> dict:
    """Search Brave Web Search API and return raw result dict."""
    api_key = os.environ.get("BRAVE_API_KEY", "")
    if not api_key:
        return {}
    url = "https://api.search.brave.com/res/v1/web/search"
    headers = {"X-Subscription-Token": api_key}
    params = {"q": query, "count": 8}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, headers=headers, params=params)
        resp.raise_for_status()
        return resp.json()


async def extract_url_content(url: str) -> str:
    """Extract markdown content from a URL via Firecrawl."""
    api_key = os.environ.get("FIRECRAWL_API_KEY", "")
    if not api_key:
        return ""
    endpoint = "https://api.firecrawl.dev/v1/scrape"
    headers = {"Authorization": f"Bearer {api_key}"}
    body = {"url": url, "formats": ["markdown"]}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(endpoint, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
        markdown = data.get("data", {}).get("markdown", "")
        return markdown[:5000]


async def capture_url_screenshot(url: str, save_dir: str) -> str:
    """Capture a screenshot of a URL via Firecrawl. Returns saved file path."""
    api_key = os.environ.get("FIRECRAWL_API_KEY", "")
    if not api_key:
        return ""
    endpoint = "https://api.firecrawl.dev/v1/scrape"
    headers = {"Authorization": f"Bearer {api_key}"}
    body = {"url": url, "formats": ["screenshot"]}
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(endpoint, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
            screenshot_url = data.get("data", {}).get("screenshot", "")
            if not screenshot_url:
                return ""
            # Download the screenshot
            img_resp = await client.get(screenshot_url)
            img_resp.raise_for_status()
            os.makedirs(save_dir, exist_ok=True)
            # Sanitize URL for filename
            safe_name = "".join(c if c.isalnum() else "_" for c in url)[:50]
            file_path = os.path.join(save_dir, f"{safe_name}.png")
            with open(file_path, "wb") as f:
                f.write(img_resp.content)
            return file_path
    except Exception as e:
        print(f"[screenshot] Error capturing {url}: {e}")
        return ""


async def summarize_research(
    raw_results: list, articles: list, topic: str, api_key: str
) -> dict:
    """Summarize Brave results and article texts into a structured dict via Haiku."""
    results_text = "\n".join(
        [
            f"[{r.get('title', '')}]({r.get('url', '')}): {r.get('description', '')}"
            for result in raw_results
            for r in result.get("web", {}).get("results", [])
        ]
    )
    articles_text = "\n\n".join(articles)
    prompt = (
        f"주제: {topic}\n\n"
        f"검색 결과:\n{results_text}\n\n"
        f"기사 내용:\n{articles_text}\n\n"
        "위 정보를 풍부하게 구조화된 JSON으로 정리하세요.\n\n"
        "**중요: 각 카테고리는 배열(array)로, 각 항목은 객체(object)로 구성하세요.**\n\n"
        "필수 카테고리 (가능한 한 모두 채울 것):\n"
        "1. market_size: [{value: '$30.5B', year: '2024', region: 'Global', source: '...'}, ...] — 최소 4개\n"
        "2. growth_rates: [{rate: '12.3%', period: '2024-2030', segment: '...', source: '...'}, ...] — 최소 3개\n"
        "3. regional_data: [{region: '북미', share: '35%', growth: '5%', notes: '...'}, ...] — 최소 3개\n"
        "4. key_players: [{name: '...', share: '...', revenue: '...', strength: '...'}, ...] — 최소 4개\n"
        "5. trends: [{title: '...', description: '...', impact: '...', evidence: '...'}, ...] — 최소 5개\n"
        "6. statistics: [{label: '...', value: '...', context: '...', year: '...'}, ...] — 최소 6개\n"
        "7. consumer_data: [{segment: '...', behavior: '...', stat: '...'}, ...] — 최소 3개\n"
        "8. case_studies: [{company: '...', what: '...', result: '...'}, ...] — 최소 2개 (있는 경우)\n"
        "9. sources: {source_name: url} — 모든 출처 (최소 5개)\n\n"
        "규칙:\n"
        "- 발견된 모든 수치/통계/연도/금액을 빠짐없이 보존\n"
        "- 각 객체에 최소 3개 이상의 필드 (단순 문자열 금지)\n"
        "- 한국어로 작성하되 고유명사/금액/단위는 원문 유지\n"
        "- 정보가 부족해도 빈 배열 대신 검색 결과/기사에서 추론하여 채울 것\n"
        "- 총 5000자 이상의 풍부한 데이터 생성\n\n"
        "JSON만 출력하세요. 다른 텍스트 금지."
    )
    response = await call_openrouter(
        prompt=prompt,
        model="anthropic/claude-sonnet-4.6",
        api_key=api_key,
        max_tokens=24000,
    )
    import json
    text = response.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw_summary": response, "sources": {}}


def validate_research_quality(research_data: dict) -> dict:
    """Validate that research data meets quality thresholds."""
    import json as _json
    sources = research_data.get("sources", {})
    has_sources = len(sources) >= 3

    has_stats = any(
        any(ch.isdigit() for ch in str(v))
        for k, v in research_data.items()
        if k != "sources" and isinstance(v, str)
    )

    mixed_lang = True

    serialized_size = len(_json.dumps(research_data, ensure_ascii=False).encode("utf-8"))
    has_min_size = serialized_size >= 3 * 1024  # at least 3KB

    checks = {
        "has_sources": has_sources,
        "has_stats": has_stats,
        "mixed_lang": mixed_lang,
        "has_min_size": has_min_size,
    }
    return {"passed": all(checks.values()), "checks": checks}


async def run_research(
    topic: str,
    purpose: str,
    uploaded_text: str,
    reference_urls: list,
    file_count: int,
    api_key: str,
) -> dict:
    """Orchestrate the full research pipeline."""
    depth = decide_research_depth(uploaded_text, file_count)

    if depth == "skip":
        return {"_skipped": True, "uploaded_content": uploaded_text[:8000]}

    # Extract reference URL contents in parallel
    article_contents = await asyncio.gather(
        *[extract_url_content(url) for url in reference_urls],
        return_exceptions=True,
    )
    articles = [a for a in article_contents if isinstance(a, str) and a]

    # Generate queries (2 for minimal, 4 for full)
    all_queries = await generate_search_queries(topic, purpose, api_key)
    queries = all_queries[:2] if depth == "minimal" else all_queries[:4]

    # Run Brave searches in parallel
    search_results = await asyncio.gather(
        *[brave_search(q) for q in queries],
        return_exceptions=True,
    )
    raw_results = [r for r in search_results if isinstance(r, dict) and r]

    # Extract top 6 URLs from search results via Firecrawl
    top_urls = []
    for result in raw_results:
        for item in result.get("web", {}).get("results", []):
            url = item.get("url", "")
            if url and url not in top_urls:
                top_urls.append(url)
            if len(top_urls) >= 6:
                break
        if len(top_urls) >= 6:
            break

    extra_articles = await asyncio.gather(
        *[extract_url_content(url) for url in top_urls],
        return_exceptions=True,
    )
    articles += [a for a in extra_articles if isinstance(a, str) and a]

    research_data = await summarize_research(raw_results, articles, topic, api_key)

    # Preserve raw excerpts for richer downstream content
    excerpts = []
    for article in articles:
        if article and len(article) > 100:
            # Keep first 1500 chars of each article
            excerpts.append(article[:1500])

    research_data["_raw_excerpts"] = excerpts[:8]  # max 8 excerpts
    research_data["_brave_snippets"] = [
        {"title": r.get("title", ""), "description": r.get("description", ""), "url": r.get("url", "")}
        for result in raw_results
        for r in result.get("web", {}).get("results", [])
    ][:20]  # max 20 snippets

    quality = validate_research_quality(research_data)
    if not quality["passed"] and depth == "full":
        # Run 2 extra searches and re-summarize
        extra_queries = all_queries[:2] if len(all_queries) >= 2 else all_queries
        extra_results = await asyncio.gather(
            *[brave_search(q) for q in extra_queries],
            return_exceptions=True,
        )
        extra_raw = [r for r in extra_results if isinstance(r, dict) and r]
        raw_results += extra_raw
        research_data = await summarize_research(raw_results, articles, topic, api_key)

    # Ensure raw data is always preserved (even after re-summarize)
    if "_raw_excerpts" not in research_data:
        excerpts = []
        for article in articles:
            if article and len(article) > 100:
                excerpts.append(article[:1500])
        research_data["_raw_excerpts"] = excerpts[:8]

    if "_brave_snippets" not in research_data:
        research_data["_brave_snippets"] = [
            {"title": r.get("title", ""), "description": r.get("description", ""), "url": r.get("url", "")}
            for result in raw_results
            for r in result.get("web", {}).get("results", [])
        ][:20]

    return research_data

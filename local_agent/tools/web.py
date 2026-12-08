"""Web tools: keyless search (Bing, DuckDuckGo fallback) and readable page extraction."""
from __future__ import annotations

import asyncio
import base64
import re
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx
from lxml import html as lxml_html

from ..documents import html_to_text
from . import ToolContext, ToolOutput, tool

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0 Safari/537.36 Edg/131.0",
    "Accept-Language": "en-US,en;q=0.9,fa;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _clean(text: str) -> str:
    return " ".join((text or "").split())


def _unwrap_bing(url: str) -> str:
    """Bing sometimes wraps results in /ck/a?...&u=a1<base64url>; decode the real target."""
    if "bing.com/ck/a" not in url:
        return url
    target = parse_qs(urlparse(url).query).get("u", [""])[0]
    if target.startswith("a1"):
        encoded = target[2:]
        try:
            return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8", "ignore")
        except ValueError:
            return url
    return url


async def _bing(client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    response = await client.get(f"https://www.bing.com/search?q={quote_plus(query)}&setlang=en&count=15")
    tree = lxml_html.fromstring(response.text)
    results = []
    for item in tree.xpath('//li[contains(@class, "b_algo")]'):
        link = item.xpath(".//h2//a")
        if not link:
            continue
        url = _unwrap_bing(link[0].get("href", ""))
        snippet = item.xpath('.//div[contains(@class, "b_caption")]//p | .//p[contains(@class, "b_lineclamp")]')
        if url.startswith("http"):
            text = _clean(snippet[0].text_content()) if snippet else ""
            results.append({
                "title": _clean(link[0].text_content()),
                "url": url,
                "snippet": re.sub(r"\s*…?\s*Read more$", "…", text),
            })
        if len(results) >= limit:
            break
    return results


async def _duckduckgo(client: httpx.AsyncClient, query: str, limit: int) -> list[dict]:
    response = await client.post("https://lite.duckduckgo.com/lite/", data={"q": query})
    tree = lxml_html.fromstring(response.text)
    results = []
    for link in tree.xpath('//a[contains(@class, "result-link")]'):
        url = link.get("href", "")
        if "uddg=" in url:
            url = unquote(parse_qs(urlparse(url).query).get("uddg", [url])[0])
        row = link.getparent().getparent()
        snippet_row = row.getnext().getnext() if row is not None and row.getnext() is not None else None
        snippet = _clean(snippet_row.text_content()) if snippet_row is not None else ""
        results.append({"title": _clean(link.text_content()), "url": url, "snippet": snippet})
        if len(results) >= limit:
            break
    return results


QUERY_STOPWORDS = {"the", "and", "for", "with", "what", "how", "why", "who", "when", "where", "which", "about",
                   "latest", "new", "is", "are", "of", "in", "on", "to", "a", "an", "it", "its", "does", "do"}


async def _excerpt(client: httpx.AsyncClient, url: str, words: set[str], limit: int = 900) -> str:
    """Fetch a result page and keep the paragraphs that best match the query."""
    try:
        response = await client.get(url, timeout=6.0)
        if response.status_code != 200 or "html" not in response.headers.get("content-type", ""):
            return ""
        paragraphs = [p.strip() for p in html_to_text(response.text).split("\n") if len(p.strip()) > 60]
    except Exception:
        return ""
    scored = []
    for index, paragraph in enumerate(paragraphs):
        lower = paragraph.lower()
        score = sum(1 for word in words if word in lower)
        if score:
            scored.append((score, index, paragraph))
    best = sorted(scored, key=lambda item: (-item[0], item[1]))[:4]
    chosen = [paragraph for _, _, paragraph in sorted(best, key=lambda item: item[1])] or paragraphs[:2]
    excerpt = " … ".join(chosen)
    return excerpt[:limit]


@tool(
    "web_search",
    "Search the internet for current information (news, documentation, facts you are unsure about, prices, "
    "events). Returns titles, URLs and snippets. Follow up with open_url to read a page.",
    group="web",
    params={
        "query": {"type": "string", "description": "Search query (English usually gives better results)"},
        "max_results": {"type": "integer", "description": "Number of results (default 6, max 10)"},
    },
    required=["query"],
    icon="globe",
    label="Searching the web",
)
async def web_search(ctx: ToolContext, query: str, max_results: int = 6) -> ToolOutput:
    limit = max(1, min(int(max_results or 6), 10))
    errors = []
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=12.0) as client:
        for engine in (_bing, _duckduckgo):
            try:
                results = await engine(client, query, limit)
            except Exception as error:
                errors.append(f"{engine.__name__.strip('_')}: {type(error).__name__}")
                continue
            if results:
                words = {w for w in re.findall(r"\w+", query.lower()) if len(w) > 2 and w not in QUERY_STOPWORDS}
                try:
                    excerpts = await asyncio.wait_for(
                        asyncio.gather(*[_excerpt(client, r["url"], words) for r in results[:5]]), timeout=9
                    )
                except asyncio.TimeoutError:
                    excerpts = []
                kept = 0
                lines = []
                for i, r in enumerate(results, start=1):
                    line = f"[{i}] {r['title']}\n{r['url']}\n{r['snippet']}"
                    if i <= len(excerpts) and excerpts[i - 1] and kept < 3:
                        line += f"\nFrom the page: {excerpts[i - 1]}"
                        kept += 1
                    lines.append(line)
                lines.append("Answer from these results and cite the URLs. If you need more detail, call open_url on the best link.")
                return ToolOutput(
                    "\n\n".join(lines),
                    display={"kind": "links", "items": [{"title": r["title"], "url": r["url"]} for r in results]},
                )
    detail = f" ({'; '.join(errors)})" if errors else ""
    return ToolOutput(f"Web search returned no results{detail}. The internet may be unavailable; answer from your own knowledge and say so.")


@tool(
    "open_url",
    "Open a web page (or online PDF) and return its readable text. Use after web_search, or when the user gives a link.",
    group="web",
    params={"url": {"type": "string", "description": "Full URL starting with http:// or https://"}},
    required=["url"],
    icon="link",
    label="Reading web page",
)
async def open_url(ctx: ToolContext, url: str) -> ToolOutput:
    url = url.strip()
    if not re.match(r"^https?://", url):
        url = "https://" + url
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=20.0) as client:
        response = await client.get(url)
    content_type = response.headers.get("content-type", "")
    if "pdf" in content_type or url.lower().endswith(".pdf"):
        import pymupdf

        with pymupdf.open(stream=response.content, filetype="pdf") as document:
            text = "\n".join(page.get_text() for page in document)
        title = url.rsplit("/", 1)[-1]
    else:
        page = response.text
        match = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
        title = _clean(match.group(1)) if match else url
        text = html_to_text(page)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    limit = 9000
    truncated = f"\n\n[Truncated: page has {len(text)} characters]" if len(text) > limit else ""
    return ToolOutput(
        f"Title: {title}\nURL: {response.url}\nHTTP {response.status_code}\n\n{text[:limit]}{truncated}",
        display={"kind": "links", "items": [{"title": title, "url": str(response.url)}]},
    )

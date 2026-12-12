"""Live web search through Tavily. Official sites and the wider web are searched in parallel."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

from tavily import TavilyClient

from .models import Need, SourceType
from .sources import EXCLUDED_DOMAINS, OFFICIAL_DOMAINS, RANK, source_type
from .tracing import span

log = logging.getLogger(__name__)
MAX_SOURCES = 8
MAX_CHARS = 5000  # per source, to keep Claude fast

QUERIES = {
    Need.food: [
        ("{city} food pantry locations address hours phone", None),
        ("{city} food assistance pantry locations", OFFICIAL_DOMAINS),
    ],
    Need.medicine: [
        ("{city} emergency prescription refill without doctor pharmacy rules", OFFICIAL_DOMAINS),
        ("{city} emergency prescription assistance pharmacy system outage", None),
        ("{city} free low cost clinic pharmacy address phone", None),
    ],
}


def search(city: str, need: Need) -> list[dict]:
    """Return ranked, de-duplicated sources. Raises only if every search failed."""
    client = TavilyClient()

    def run(item):
        query, domains = item
        options = {"include_domains": domains} if domains else {"exclude_domains": EXCLUDED_DOMAINS}
        query = query.format(city=city)
        scope = "official sites" if domains else "wider web"
        with span(f"Search {scope}", "tavily", query=query, credits=2) as info:  # advanced search = 2 credits
            results = client.search(
                query=query,
                search_depth="advanced",
                max_results=5,
                include_raw_content="text",
                timeout=20,
                **options,
            )["results"]
            info["results"] = len(results)
            return results

    found, errors = {}, []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for future in [pool.submit(copy_context().run, run, item) for item in QUERIES[need]]:
            try:
                for r in future.result():
                    if r["url"].startswith(("https://", "http://")):
                        found.setdefault(r["url"], r)
            except Exception as exc:  # one failed search should not lose the others
                log.warning("Tavily search failed: %s", type(exc).__name__)
                errors.append(exc)
    if errors and not found:
        raise errors[0]

    sources = [
        {
            "url": url,
            "title": r.get("title") or url,
            "date": r.get("published_date"),
            "type": source_type(url),
            "score": r.get("score", 0),
            "text": ((r.get("content") or "") + "\n\n" + (r.get("raw_content") or ""))[:MAX_CHARS],
        }
        for url, r in found.items()
    ]
    sources = [s for s in sources if s["score"] >= 0.3]
    sources.sort(key=lambda s: (RANK[s["type"]], -s["score"]))
    # Official pages explain the rules, local pages list the places. Keep room for both.
    official = [s for s in sources if s["type"] is SourceType.official]
    local = [s for s in sources if s["type"] is not SourceType.official]
    keep = min(len(official), max(MAX_SOURCES // 2, MAX_SOURCES - len(local)))
    return (official[:keep] + local)[:MAX_SOURCES]

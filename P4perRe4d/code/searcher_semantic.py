import requests
import time
import os
from typing import List, Dict, Optional

SEMANTIC_SCHOLAR_API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"


def _normalize_text(text: str) -> str:
    return " ".join((text or "").lower().split())


def _extract_venue(paper: Dict) -> str:
    venue_value = paper.get("venue", "")
    if isinstance(venue_value, dict):
        return str(venue_value.get("name", "") or "").strip()
    return str(venue_value or "").strip()


def _match_venue(candidate_venue: str, target_venue: str) -> bool:
    if not target_venue:
        return True
    candidate = _normalize_text(candidate_venue)
    target = _normalize_text(target_venue)
    return bool(candidate) and (target in candidate or candidate in target)

def search_semantic_scholar(query: str, max_results: int = 5, venue: Optional[str] = None):
    """
    用 Semantic Scholar API 搜索论文，可选按 venue 过滤。
    """
    params = {
        "query": query,
        "limit": max(max_results * 3, max_results),
        "fields": "title,authors,year,venue,url,abstract",
    }

    headers = {
        "User-Agent": "paper-finder/1.0",
    }
    semantic_api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()
    if semantic_api_key:
        headers["x-api-key"] = semantic_api_key

    data = None
    for attempt in range(3):
        response = requests.get(SEMANTIC_SCHOLAR_API_URL, params=params, headers=headers, timeout=20)
        if response.status_code == 429:
            time.sleep(2 * (attempt + 1))
            continue
        response.raise_for_status()
        data = response.json()
        break

    if data is None:
        return []

    papers = parse_semantic_response(data, query, venue=venue, max_results=max_results)

    if venue and not papers:
        fallback_params = {
            "query": query,
            "limit": max_results,
            "fields": "title,authors,year,venue,url,abstract",
        }
        for attempt in range(3):
            fallback_response = requests.get(
                SEMANTIC_SCHOLAR_API_URL,
                params=fallback_params,
                headers=headers,
                timeout=20,
            )
            if fallback_response.status_code == 429:
                time.sleep(2 * (attempt + 1))
                continue
            if fallback_response.status_code < 400:
                fallback_data = fallback_response.json()
                papers = parse_semantic_response(
                    fallback_data,
                    query,
                    venue=None,
                    max_results=max_results,
                )
            break

    time.sleep(1)  # 防限流
    return papers

def parse_semantic_response(
    data: Dict,
    original_query: str,
    venue: Optional[str] = None,
    max_results: int = 5,
) -> List[Dict]:
    papers = []
    for paper in data.get("data", []):
        title = paper.get("title", "")
        abstract = paper.get("abstract", "")
        year = paper.get("year", "")
        paper_venue = _extract_venue(paper)
        url = paper.get("url", "")

        authors = [author.get("name", "") for author in paper.get("authors", [])]

        if not _match_venue(paper_venue, venue or ""):
            continue

        papers.append({
            "Query": original_query,
            "Title": title,
            "Authors": ", ".join(authors),
            "Year": year,
            "Venue": paper_venue,
            "URL": url,
            "Abstract": abstract or "",
        })

        if len(papers) >= max_results:
            break

    return papers
import requests
import time
import xml.etree.ElementTree as ET
from typing import List, Dict


ARXIV_API_URL = "https://export.arxiv.org/api/query"


def search_arxiv(query: str, max_results: int = 5):

    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    response = requests.get(ARXIV_API_URL, params=params, timeout=20)
    response.raise_for_status()

    papers = parse_arxiv_response(response.text, query)

    # 防止 arXiv API 限流
    time.sleep(3)

    return papers


def parse_arxiv_response(xml_text: str, original_query: str) -> List[Dict]:
    """
    解析 arXiv 返回的 Atom XML。
    """
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
    }

    root = ET.fromstring(xml_text)
    entries = root.findall("atom:entry", ns)

    papers = []
    for entry in entries:
        title = get_text(entry, "atom:title", ns)
        summary = get_text(entry, "atom:summary", ns)
        published = get_text(entry, "atom:published", ns)
        paper_id = get_text(entry, "atom:id", ns)

        authors = []
        for author in entry.findall("atom:author", ns):
            name = get_text(author, "atom:name", ns)
            if name:
                authors.append(name)

        year = published[:4] if published else ""

        papers.append({
            "Query": original_query,
            "Title": clean_text(title),
            "Authors": ", ".join(authors),
            "Year": year,
            "Venue": "arXiv",
            "URL": paper_id,
            "Abstract": clean_text(summary),
        })

    return papers


def get_text(element, path: str, ns: dict) -> str:
    found = element.find(path, ns)
    if found is not None and found.text:
        return found.text.strip()
    return ""


def clean_text(text: str) -> str:
    return " ".join(text.split())

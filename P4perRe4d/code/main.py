import sys
import re
from collections import defaultdict
from query_planner import generate_queries_with_agent
from searcher import search_arxiv
from exporter import export_to_excel
from summarizer import summarize_paper_with_agent
from journal_selector import select_journals_with_agent
from searcher_semantic import search_semantic_scholar

# API 到 searcher 函数的映射
API_SEARCHER_MAP = {
    "arxiv": search_arxiv,
    "semantic_scholar": search_semantic_scholar,
}

API_TYPE_ALIASES = {
    "semantic scholar": "semantic_scholar",
    "semanticscholar": "semantic_scholar",
    "semantic_scholar": "semantic_scholar",
    "s2": "semantic_scholar",
    "arxiv": "arxiv",
}

TARGET_RESULTS_PER_QUERY = 20
MIN_KEYWORD_HITS = 1

STOPWORDS = {
    "a", "an", "and", "or", "the", "of", "for", "to", "in", "on", "with", "by",
    "from", "at", "is", "are", "be", "as", "using", "based", "via", "study",
    "survey", "review", "benchmark", "llm", "models", "model", "system", "systems",
}


def normalize_api_type(api_type: str, journal_name: str) -> str:
    normalized = " ".join((api_type or "").lower().split())
    normalized = normalized.replace("-", "_")
    if normalized in API_TYPE_ALIASES:
        return API_TYPE_ALIASES[normalized]

    journal_key = " ".join((journal_name or "").lower().split())
    if journal_key in {"icml", "cvpr", "aaai", "neurips", "acl", "emnlp", "kdd", "iclr"}:
        return "semantic_scholar"

    return normalized


def normalize_text(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def tokenize(text: str):
    return re.findall(r"[a-zA-Z0-9]+", (text or "").lower())


def extract_topic_keywords(user_input: str):
    keywords = []
    for token in tokenize(user_input):
        if len(token) < 3 or token in STOPWORDS:
            continue
        if token not in keywords:
            keywords.append(token)
    return keywords


def keyword_hit_count(paper: dict, keywords):
    content = normalize_text(f"{paper.get('Title', '')} {paper.get('Abstract', '')}")
    hits = 0
    for keyword in keywords:
        if keyword in content:
            hits += 1
    return hits


def filter_papers_by_relevance(papers, user_input: str):
    keywords = extract_topic_keywords(user_input)
    if not keywords:
        return papers, 0, 0

    kept = []
    removed = 0
    for paper in papers:
        if keyword_hit_count(paper, keywords) >= MIN_KEYWORD_HITS:
            kept.append(paper)
        else:
            removed += 1

    return kept, removed, len(keywords)


def paper_key(paper: dict) -> str:
    title_key = normalize_text(paper.get("Title", ""))
    url_key = normalize_text(paper.get("URL", ""))
    if title_key:
        return title_key
    return url_key


def merge_source_apis(existing: str, new_value: str) -> str:
    merged = []
    for item in [existing, new_value]:
        for api in str(item or "").split(","):
            api_name = api.strip()
            if api_name and api_name not in merged:
                merged.append(api_name)
    return ",".join(merged)


def distribute_evenly(total: int, bucket_count: int):
    if bucket_count <= 0:
        return []
    base = total // bucket_count
    remainder = total % bucket_count
    result = [base] * bucket_count
    for i in range(remainder):
        result[i] += 1
    return result


def deduplicate_papers(papers):
    key_to_index = {}
    result = []

    for paper in papers:
        key = paper_key(paper)
        if not key:
            continue

        if key in key_to_index:
            existing = result[key_to_index[key]]
            existing["SourceAPIs"] = merge_source_apis(
                existing.get("SourceAPIs", ""),
                paper.get("SourceAPIs", ""),
            )
            continue

        key_to_index[key] = len(result)
        result.append(paper)

    return result


def merge_balanced_sources(source_papers: dict):
    api_order = sorted(source_papers.keys())
    indices = {api: 0 for api in api_order}
    merged = []
    key_to_index = {}
    overlap_count = 0

    while True:
        progressed = False

        for api in api_order:
            papers = source_papers.get(api, [])
            while indices[api] < len(papers):
                candidate = papers[indices[api]]
                indices[api] += 1
                progressed = True

                key = paper_key(candidate)
                if not key:
                    continue

                if key in key_to_index:
                    existing = merged[key_to_index[key]]
                    before = set(str(existing.get("SourceAPIs", "")).split(","))
                    existing["SourceAPIs"] = merge_source_apis(existing.get("SourceAPIs", ""), api)
                    after = set(str(existing.get("SourceAPIs", "")).split(","))
                    if api not in before and api in after:
                        overlap_count += 1
                    continue

                item = dict(candidate)
                item["SourceAPIs"] = api
                key_to_index[key] = len(merged)
                merged.append(item)
                break

        if not progressed:
            break

    return merged, overlap_count


def main():
    if len(sys.argv) < 2:
        print('Usage: python main.py "your research idea"')
        return

    user_input = sys.argv[1].strip()
    print(f"User input: {user_input}")

    journals = select_journals_with_agent(user_input, max_journals=5)
    print(f"Selected journals: {[j['journal'] for j in journals]}")


    queries = generate_queries_with_agent(user_input, max_queries=5)
    print(f"Queries: {' | '.join(queries)}")

    all_papers = []
    skipped_apis = set()  # 记录已跳过的 API

    valid_journals_by_api = defaultdict(list)
    for journal in journals:
        journal_name = str(journal.get("journal", "")).strip()
        api_type_raw = str(journal.get("api_type", "")).strip()
        api_type = normalize_api_type(api_type_raw, journal_name)

        if journal.get("has_api") and api_type in API_SEARCHER_MAP:
            if api_type == "semantic_scholar":
                if journal_name and journal_name not in valid_journals_by_api[api_type]:
                    valid_journals_by_api[api_type].append(journal_name)
            elif "default" not in valid_journals_by_api[api_type]:
                valid_journals_by_api[api_type].append("default")
        elif api_type not in skipped_apis:
            print(f"Skipping {journal_name or 'Unknown venue'}: no API or searcher for {api_type_raw or 'N/A'}")
            skipped_apis.add(api_type)

    if not valid_journals_by_api:
        print("\nNo supported searchable sources found.")
        return

    if "arxiv" not in valid_journals_by_api and "arxiv" in API_SEARCHER_MAP:
        valid_journals_by_api["arxiv"].append("default")

    if "semantic_scholar" not in valid_journals_by_api and "semantic_scholar" in API_SEARCHER_MAP:
        valid_journals_by_api["semantic_scholar"].append("general")

    for q in queries:
        print(f"\nSearching for: {q}")
        try:
            source_papers = {}
            active_apis = sorted(valid_journals_by_api.keys())
            api_quotas = distribute_evenly(TARGET_RESULTS_PER_QUERY, len(active_apis))

            for api_index, api_type in enumerate(active_apis):
                searcher_func = API_SEARCHER_MAP[api_type]
                api_quota = api_quotas[api_index]
                venues = valid_journals_by_api[api_type]

                if api_quota <= 0:
                    source_papers[api_type] = []
                    continue

                if api_type == "semantic_scholar":
                    venue_quotas = distribute_evenly(api_quota, len(venues))
                    collected = []
                    for venue_index, venue in enumerate(venues):
                        venue_quota = venue_quotas[venue_index]
                        if venue_quota <= 0:
                            continue
                        collected.extend(searcher_func(q, max_results=venue_quota, venue=venue))

                    if len(collected) < api_quota:
                        need_more = api_quota - len(collected)
                        collected.extend(searcher_func(q, max_results=need_more, venue=None))

                    source_papers[api_type] = collected
                else:
                    source_papers[api_type] = searcher_func(q, max_results=api_quota)

            papers, cross_source_overlap = merge_balanced_sources(source_papers)
            source_stats = ", ".join(
                f"{api}:{len(items)}" for api, items in sorted(source_papers.items())
            )
            print(f"Found {len(papers)} papers (cross-source merged: {cross_source_overlap}; sources: {source_stats})")
            all_papers.extend(papers)
        except Exception as e:
            print(f"Search failed for query '{q}': {e}")

    all_papers = deduplicate_papers(all_papers)

    filtered_papers, removed_count, keyword_count = filter_papers_by_relevance(all_papers, user_input)
    if filtered_papers:
        all_papers = filtered_papers
        print(f"\nRelevance filter kept {len(all_papers)} papers (removed {removed_count}, topic keywords: {keyword_count}).")
    else:
        print("\nRelevance filter removed all papers; keep original set to avoid empty results.")

    if not all_papers:
        print("\nNo papers found.")
        return

    print("\nSummarizing papers with local Ollama agent...")
    summarized = []

    for index, paper in enumerate(all_papers, start=1):
        title = paper.get("Title", "Untitled")
        print(f"[{index}/{len(all_papers)}] {title}")
        summarized_paper = summarize_paper_with_agent(paper, user_input)
        summarized.append(summarized_paper)

    output_path = "outputs/papers.xlsx"
    export_to_excel(summarized, output_path)

    print(f"\nDone. Exported {len(summarized)} papers to: {output_path}")


if __name__ == "__main__":
    main()

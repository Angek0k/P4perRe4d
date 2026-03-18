import json
import re
import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "lfm2.5-thinking:latest"

KNOWN_VENUE_API_DEFAULTS = {
    "icml": "semantic_scholar",
    "cvpr": "semantic_scholar",
    "aaai": "semantic_scholar",
    "neurips": "semantic_scholar",
    "acl": "semantic_scholar",
    "emnlp": "semantic_scholar",
    "kdd": "semantic_scholar",
    "iclr": "semantic_scholar",
    "arxiv": "arxiv",
}


def _normalize_text(text: str) -> str:
    return " ".join((text or "").lower().split())


def _normalize_api_type(api_type: str, journal_name: str) -> str:
    normalized = _normalize_text(api_type).replace("-", "_").replace(" ", "_")
    if normalized in {"semantic_scholar", "semanticscholar", "s2"}:
        return "semantic_scholar"
    if normalized == "arxiv":
        return "arxiv"

    journal_key = _normalize_text(journal_name)
    return KNOWN_VENUE_API_DEFAULTS.get(journal_key, normalized)

def select_journals_with_agent(user_idea: str, max_journals: int = 3) -> list:
    """
    用 Agent 生成该方向的顶刊列表，并检查是否有公开 API。
    """
    prompt = build_journal_prompt(user_idea, max_journals)
    
    try:
        result = call_ollama(prompt)
        journals = parse_journal_response(result)
    except Exception as e:
        print(f"Journal selection failed: {e}")
        journals = fallback_journals()
    
    return journals

def build_journal_prompt(user_idea: str, max_journals: int) -> str:
    return f"""
You are a research assistant specializing in academic journals.

For the research topic: "{user_idea}"

Select up to {max_journals} top-tier or most relevant journals/conferences in this field.

For each journal:
- Name the journal/conference
- Specify the API type: "arxiv", "semantic_scholar", "crossref", etc. (only if it has a public API)
- has_api: true/false
- reason: ...

Return JSON array: [{{"journal": "Name", "api_type": "arxiv", "has_api": true, "reason": "..."}}]

Requirements:
- Focus on high-impact venues
- Prefer venues with public APIs to avoid large pools
- For venues like ICML/CVPR/AAAI (no official API), set api_type to "semantic_scholar"
- Use concise English
- Output only the JSON array, no extra text
""".strip()

def call_ollama(prompt: str) -> str:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
        },
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=600)
    response.raise_for_status()
    data = response.json()
    return data.get("response", "").strip()


def sanitize_model_output(text: str) -> str:
    cleaned = str(text or "").strip()
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = cleaned.replace("```json", "```")
    cleaned = cleaned.replace("```JSON", "```")
    cleaned = cleaned.replace("```", "")
    return cleaned.strip()


def extract_json_array(text: str) -> str:
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "[":
            continue
        try:
            parsed, end = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, list):
            return text[index:index + end]
    raise ValueError("No valid JSON array found.")

def parse_journal_response(text: str) -> list:
    cleaned = sanitize_model_output(text)
    json_text = extract_json_array(cleaned)
    data = json.loads(json_text)

    normalized_items = []
    for item in data:
        if isinstance(item, str):
            item = {
                "journal": item,
                "api_type": "",
                "has_api": False,
                "reason": "",
            }
        elif not isinstance(item, dict):
            continue

        journal_name = str(item.get("journal", "")).strip()
        if not journal_name:
            continue

        api_type = _normalize_api_type(str(item.get("api_type", "")), journal_name)
        has_api_raw = item.get("has_api", False)
        has_api = bool(has_api_raw)

        if journal_name and not has_api and api_type in {"arxiv", "semantic_scholar"}:
            has_api = True

        normalized_items.append({
            "journal": journal_name,
            "api_type": api_type,
            "has_api": has_api,
            "reason": str(item.get("reason", "")).strip(),
        })

    return normalized_items

def fallback_journals() -> list:
    # 默认回退：arXiv（肯定有 API）
    return [{
        "journal": "arXiv",
        "api_type": "arxiv",
        "has_api": True,
        "reason": "Default fallback for broad coverage",
    }]
# query_planner.py
import json
import re
import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "lfm2.5-thinking:latest"

def generate_queries_with_agent(user_idea: str, max_queries: int = 5) -> list:
    """
    用 Agent 生成搜索 queries。
    """
    prompt = build_query_prompt(user_idea, max_queries)
    
    try:
        result = call_ollama(prompt)
        queries = parse_query_response(result, max_queries=max_queries)
    except Exception as e:
        print(f"Query generation failed: {e}")
        queries = fallback_queries(user_idea)
    
    return queries

def build_query_prompt(user_idea: str, max_queries: int) -> str:
    return f"""
You are a research assistant.

For the research topic: "{user_idea}"

Generate up to {max_queries} effective search queries for academic paper search (e.g., arXiv, Semantic Scholar).

Requirements:
- Include the original topic as the first query.
- Generate variations: synonyms, related terms, subtopics.
- Focus on high-quality, relevant queries.
- Avoid duplicates.
- Output only a JSON array of strings: ["query1", "query2", ...]

No extra text.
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

def parse_query_response(text: str, max_queries: int = 5) -> list:
    cleaned = sanitize_model_output(text)
    json_text = extract_json_array(cleaned)
    raw_queries = json.loads(json_text)
    if not isinstance(raw_queries, list):
        raise ValueError("Parsed query payload is not a list.")

    result = []
    seen = set()
    for item in raw_queries:
        query = str(item).strip()
        key = query.lower()
        if query and key not in seen:
            seen.add(key)
            result.append(query)
        if len(result) >= max_queries:
            break

    if not result:
        raise ValueError("No valid query extracted from model output.")

    return result

def fallback_queries(user_idea: str) -> list:
    # 回退到原硬编码逻辑
    return [
        user_idea,
        f"{user_idea} survey",
        f"{user_idea} review",
        f"{user_idea} benchmark",
        f"{user_idea} llm",
    ]
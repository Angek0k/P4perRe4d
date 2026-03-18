import json
import requests


OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "lfm2.5-thinking:latest"   # 改成你本地真实模型名


def summarize_paper_with_agent(paper, user_idea):
    """
    使用本地 Ollama 模型，从论文标题和摘要中提取结构化信息
    """
    title = paper.get("Title", "")
    abstract = paper.get("Abstract", "")

    prompt = build_prompt(user_idea, title, abstract)

    try:
        result = call_ollama(prompt)
        parsed = parse_json_response(result)
    except Exception as e:
        print(f"Summarization failed for paper: {title}")
        print(f"Reason: {e}")
        parsed = fallback_result()

    paper["Problem"] = parsed.get("Problem", "")
    paper["Method"] = parsed.get("Method", "")
    paper["Contribution"] = parsed.get("Contribution", "")
    paper["Limitation"] = parsed.get("Limitation", "")
    paper["Relevance"] = parsed.get("Relevance", "")

    return paper


def build_prompt(user_idea, title, abstract):
    short_abstract = abstract[:1200]

    return f"""
You are an academic research assistant.

Read the paper title and abstract, then extract structured information.

User idea:
{user_idea}

Paper title:
{title}

Paper abstract:
{short_abstract}

Return one JSON object with exactly these keys:
{{
  "Problem": "",
  "Method": "",
  "Contribution": "",
  "Limitation": "",
  "Relevance": ""
}}

Requirements:
- Use concise English
- Each value should be 1 sentence if possible
- Do not include markdown code fences
- Do not include extra explanation before or after the JSON
""".strip()


def call_ollama(prompt):
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False
    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=600)
    response.raise_for_status()

    data = response.json()
    result = data.get("response", "")

    if result is None:
        result = ""

    result = result.strip()

    if not result:
        raise ValueError("Empty response from Ollama.")

    return result


def parse_json_response(text):
    """
    从模型输出中提取第一个 JSON 对象
    """
    if not text:
        raise ValueError("Empty response from Ollama.")

    json_text = extract_first_json_object(text)
    data = json.loads(json_text)

    return {
        "Problem": str(data.get("Problem", "")).strip(),
        "Method": str(data.get("Method", "")).strip(),
        "Contribution": str(data.get("Contribution", "")).strip(),
        "Limitation": str(data.get("Limitation", "")).strip(),
        "Relevance": str(data.get("Relevance", "")).strip(),
    }


def extract_first_json_object(text):
    """
    从混杂文本中提取第一个完整 JSON 对象
    例如前面有解释文字、后面有别的文字，也能抓出 {...}
    """
    start = text.find("{")
    if start == -1:
        raise ValueError("No JSON object found in model output.")

    brace_count = 0
    end = -1

    for i in range(start, len(text)):
        char = text[i]
        if char == "{":
            brace_count += 1
        elif char == "}":
            brace_count -= 1
            if brace_count == 0:
                end = i
                break

    if end == -1:
        raise ValueError("Incomplete JSON object in model output.")

    return text[start:end + 1]


def fallback_result():
    return {
        "Problem": "",
        "Method": "",
        "Contribution": "",
        "Limitation": "",
        "Relevance": "",
    }

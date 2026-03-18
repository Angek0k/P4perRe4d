# 文献自动调研工具（Agent + 多数据源）

## 1. 项目简介

这个项目用于把一个研究想法自动变成可读的文献调研结果。

当前流程是：

1. 输入研究主题
2. Agent 生成候选期刊
3. Agent 生成检索 queries
4. 均衡检索
5. 跨来源去重并合并来源标记
6. 过滤与主题弱相关论文
7. 对摘要做结构化总结
8. 导出到 Excel

输出文件默认在：`code/outputs/papers.xlsx`

---

## 2. 目录结构

```text
	code/
		main.py                # 主流程入口
		journal_selector.py    # 期刊/会议选择 Agent
		query_planner.py       # query 扩展 Agent
		searcher.py            # arXiv 检索
		searcher_semantic.py   # Semantic Scholar 检索
		summarizer.py          # Ollama 摘要提炼
		exporter.py            # Excel 导出
		outputs/               # 输出目录

	READLIST/
		README.md
		requirements.txt
```

---

## 3. 环境准备

### 3.1 Python 依赖

在项目根目录执行：

```powershell
python -m pip install -r .\READLIST\requirements.txt
```

`requirements.txt` 当前包含：

- requests
- pandas
- openpyxl

### 3.2 本地 Ollama

本项目依赖本地 Ollama 接口：

- 默认地址：`http://localhost:11434/api/generate`
- 默认模型：`输入你自己的本地模型`

请确保：

1. Ollama 服务已启动
2. 模型名称与 `code/summarizer.py`、`code/query_planner.py`、`code/journal_selector.py` 中配置一致

可选：如果有 Semantic Scholar API Key，可设置环境变量提升稳定性：

```powershell
$env:SEMANTIC_SCHOLAR_API_KEY="你的key"
```

---

## 4. 基本使用

进入代码目录后运行：

```powershell
cd .\code
python .\main.py "robot"
```

终端会输出：

- Selected journals（Agent 选择的来源）
- Queries（扩展后的检索词）
- 每个 query 的来源统计（如 `arxiv:10, semantic_scholar:7`）
- 去重/合并信息（`cross-source merged`）
- 相关性过滤结果
- 摘要进度与导出路径

---

## 5. 当前实现细节

### 5.1 检索来源

- arXiv：通过 Atom API 检索
- Semantic Scholar：通过 Graph API 检索

### 5.2 均衡策略

每个 query 会按来源均分配额，避免只偏向单一来源。

### 5.3 去重与来源合并

按论文标题/URL做去重；若同论文出现在多个来源，会合并成一条并记录 `SourceAPIs`。

### 5.4 相关性过滤

基于用户输入关键词，对标题+摘要做命中判断，过滤明显跑题论文。

---

## 6. 常见问题

### Q1: `Journal selection failed` / `Query generation failed` 是什么？

通常是模型输出不是合法 JSON（例如含 `<think>` 推理文本或空输出）。

系统会自动回退到默认策略，不会直接中断主流程。

### Q2: 为什么结果数量有时波动很大？

常见原因：

- Semantic Scholar 限流（429）
- 目标主题在某些 venue 命中较低
- 查询词质量波动

### Q3: 为什么会出现与主题无关论文？

检索阶段是高召回，后续有相关性过滤；如仍有噪声，可提高过滤阈值。

### Q4: `ConnectionRefusedError`（localhost:11434）怎么处理？

说明 Ollama 未启动或端口不可达。请先启动 Ollama 服务。

---


---

## 7. 快速检查命令

```powershell
cd .\code
python -m compileall .
python .\main.py "robot"
```


import os
import pandas as pd
from typing import List, Dict


def export_to_excel(papers: List[Dict], output_path: str) -> None:
    """
    导出论文结果到 Excel。
    """
    if not papers:
        raise ValueError("No papers to export.")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    df = pd.DataFrame(papers)

    # 固定列顺序，后续便于扩展
    columns = [
        "Query",
        "SourceAPIs",
        "Title",
        "Authors",
        "Year",
        "Venue",
        "URL",
        "Problem",
        "Method",
        "Contribution",
        "Limitation",
        "Relevance",
        "Abstract",
    ]

    for col in columns:
        if col not in df.columns:
            df[col] = ""

    df = df[columns]
    df.to_excel(output_path, index=False)

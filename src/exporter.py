"""
exporter.py
Export post lists to CSV or Excel (in-memory bytes for Streamlit download).
"""

import io
import csv
from typing import List, Dict, Any

COLUMNS = ["date", "author", "text", "likes", "comments", "shares",
           "mentions_you", "mentions_adya", "sentiment", "url", "source"]


def export_to_csv(posts: List[Dict[str, Any]]) -> str:
    """Return a UTF-8 CSV string."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(posts)
    return buf.getvalue()


def export_to_excel(posts: List[Dict[str, Any]]) -> bytes:
    """Return Excel file bytes. Requires openpyxl."""
    try:
        import pandas as pd
        df = pd.DataFrame(posts)[COLUMNS]
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="LinkedIn Mentions")
            # Auto-fit columns
            ws = writer.sheets["LinkedIn Mentions"]
            for col in ws.columns:
                max_len = max(len(str(cell.value or "")) for cell in col)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 60)
        return buf.getvalue()
    except ImportError:
        raise RuntimeError("openpyxl is required for Excel export. Run: pip install openpyxl")
import pandas as pd
import re
from config import DATE_FORMAT_DISPLAY


def parse_excel(filepath):
    raw = pd.read_excel(filepath, header=None, dtype=str)

    title_row_idx = None
    header_row_idx = None
    for i, row in raw.iterrows():
        vals = [str(v) for v in row.tolist() if pd.notna(v)]
        line = " ".join(vals)
        if "Participant wise Open Interest" in line:
            title_row_idx = i
            header_row_idx = i + 1
            break

    if title_row_idx is None:
        for i, row in raw.iterrows():
            vals = [str(v) for v in row.tolist() if pd.notna(v)]
            if "Client Type" in vals:
                header_row_idx = i
                title_row_idx = i - 1
                break

    if header_row_idx is None:
        return None, None, None

    if title_row_idx is not None:
        title_vals = [str(v) for v in raw.iloc[title_row_idx].tolist() if pd.notna(v)]
        title_line = " ".join(title_vals)
        date_match = re.search(r"(\w{3}\s+\d{1,2}[,\s]+\d{4})", title_line)
        if date_match:
            raw_date = date_match.group(1)
            try:
                from datetime import datetime

                dt = datetime.strptime(
                    re.sub(r"\s+", " ", raw_date.replace(",", " ")), "%b %d %Y"
                )
                trade_date = dt.strftime("%d-%b-%Y")
                display_date = dt.strftime(DATE_FORMAT_DISPLAY)
            except:
                trade_date = raw_date
                display_date = raw_date
        else:
            trade_date = "Unknown"
            display_date = "Unknown"
    else:
        trade_date = "Unknown"
        display_date = "Unknown"

    header_vals = [str(v).strip() for v in raw.iloc[header_row_idx].tolist()]
    header_vals = [re.sub(r"\s+", " ", h).strip() for h in header_vals]

    data_rows = []
    for i in range(header_row_idx + 1, len(raw)):
        vals = [str(v).strip() if pd.notna(v) else "" for v in raw.iloc[i].tolist()]
        if vals and vals[0] in ["Client", "DII", "FII", "Pro", "TOTAL"]:
            data_rows.append(vals)

    if not data_rows:
        return None, None, None

    df = pd.DataFrame(data_rows, columns=header_vals)
    numeric_cols = [c for c in df.columns if c != "Client Type"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df["Trade_Date"] = trade_date
    df["Display_Date"] = display_date
    return df, trade_date, display_date


def normalize_excel_df(df, trade_date, display_date):
    if df is None or df.empty:
        return None
    result = df[df["Client Type"].isin(["Client", "DII", "FII", "Pro"])].copy()
    keep = ["Client Type", "Trade_Date", "Display_Date"] + [
        c for c in df.columns if c != "Client Type"
    ]
    result = result[[c for c in keep if c in df.columns]].reset_index(drop=True)
    return result

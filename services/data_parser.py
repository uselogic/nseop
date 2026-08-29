import pandas as pd
import re
from config import COLUMNS, DATE_FORMAT_INPUT, DATE_FORMAT_DISPLAY


def parse_raw_csv(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.readlines()

    title_line = lines[0].strip()
    date_match = re.search(r"(\w{3}\s+\d{1,2}[,\s]+\d{4})", title_line)
    if date_match:
        raw_date = date_match.group(1)
    else:
        raw_date = "Unknown"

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

    header_line = lines[1].strip()
    headers = [h.strip() for h in header_line.split(",")]
    headers = [re.sub(r"\s+", " ", h).strip() for h in headers]

    data_rows = []
    for line in lines[2:]:
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        if parts and parts[0] in ["Client", "DII", "FII", "Pro", "TOTAL"]:
            data_rows.append(parts)

    if not data_rows:
        return None, None, None

    df = pd.DataFrame(data_rows, columns=headers)
    numeric_cols = [c for c in df.columns if c != "Client Type"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df["Trade_Date"] = trade_date
    df["Display_Date"] = display_date

    return df, trade_date, display_date


def normalize_participant_df(df, trade_date, display_date):
    if df is None or df.empty:
        return None
    result = df[df["Client Type"].isin(["Client", "DII", "FII", "Pro"])].copy()
    result = result[
        ["Client Type", "Trade_Date", "Display_Date"]
        + [c for c in COLUMNS if c != "Client Type"]
    ]
    result = result.reset_index(drop=True)
    return result


def get_latest_available_date(df_list):
    if not df_list:
        return None
    dates = [d for d in df_list if d is not None]
    if not dates:
        return None
    return max(dates, key=lambda x: x["Trade_Date"])


def get_previous_workdays(df_list, n=2):
    dates = sorted([d["Trade_Date"] for d in df_list if d is not None], reverse=True)
    return dates[1 : 1 + n] if len(dates) > 1 else []


def compute_net_position(row, long_col, short_col):
    return int(row[long_col]) - int(row[short_col])


def compute_net_fii_index_futures(df):
    fii = df[df["Client Type"] == "FII"]
    if fii.empty:
        return None
    r = fii.iloc[0]
    return {
        "fi_idx_long": int(r["Future Index Long"]),
        "fi_idx_short": int(r["Future Index Short"]),
        "fi_idx_net": int(r["Future Index Long"]) - int(r["Future Index Short"]),
        "fi_stk_long": int(r["Future Stock Long"]),
        "fi_stk_short": int(r["Future Stock Short"]),
        "fi_stk_net": int(r["Future Stock Long"]) - int(r["Future Stock Short"]),
        "fi_idx_call_long": int(r["Option Index Call Long"]),
        "fi_idx_put_long": int(r["Option Index Put Long"]),
        "fi_idx_call_short": int(r["Option Index Call Short"]),
        "fi_idx_put_short": int(r["Option Index Put Short"]),
        "fi_idx_call_oi": int(r["Option Index Call Long"])
        + int(r["Option Index Call Short"]),
        "fi_idx_put_oi": int(r["Option Index Put Long"])
        + int(r["Option Index Put Short"]),
        "fi_total_long": int(r["Total Long Contracts"]),
        "fi_total_short": int(r["Total Short Contracts"]),
        "fi_total_net": int(r["Total Long Contracts"])
        - int(r["Total Short Contracts"]),
    }


def compute_pcr(row):
    call_oi = int(row["Option Index Call Long"]) + int(row["Option Index Call Short"])
    put_oi = int(row["Option Index Put Long"]) + int(row["Option Index Put Short"])
    if call_oi == 0:
        return None
    return round(put_oi / call_oi, 3)

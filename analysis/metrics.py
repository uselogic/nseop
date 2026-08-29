import pandas as pd
import numpy as np
from config import CATEGORY_ORDER
from services.data_parser import compute_net_position, compute_pcr


def load_merged_data(data_list):
    all_rows = []
    for entry in data_list:
        df = entry["df"]
        if df is not None and not df.empty:
            for _, row in df.iterrows():
                if row["Client Type"] in CATEGORY_ORDER:
                    row_dict = row.to_dict()
                    row_dict["Trade_Date"] = entry["trade_date"]
                    row_dict["Display_Date"] = entry["display_date"]
                    all_rows.append(row_dict)
    if not all_rows:
        return pd.DataFrame()
    return pd.DataFrame(all_rows)


def get_three_latest(data_list):
    sorted_data = sorted(data_list, key=lambda x: x["trade_date"], reverse=True)
    return sorted_data[:3]


def compute_all_nets(df_row):
    result = {}
    result["fi_idx_net"] = int(df_row["Future Index Long"]) - int(
        df_row["Future Index Short"]
    )
    result["fi_stk_net"] = int(df_row["Future Stock Long"]) - int(
        df_row["Future Stock Short"]
    )
    result["fi_idx_call_oi"] = int(df_row["Option Index Call Long"]) + int(
        df_row["Option Index Call Short"]
    )
    result["fi_idx_put_oi"] = int(df_row["Option Index Put Long"]) + int(
        df_row["Option Index Put Short"]
    )
    result["fi_total_net"] = int(df_row["Total Long Contracts"]) - int(
        df_row["Total Short Contracts"]
    )
    result["fi_total_long"] = int(df_row["Total Long Contracts"])
    result["fi_total_short"] = int(df_row["Total Short Contracts"])
    result["fi_idx_pcr"] = compute_pcr(df_row)
    result["fi_idx_net_change"] = result["fi_idx_net"]
    return result


def compute_fii_day_over_day(current_df, previous_df):
    current_fii = current_df[current_df["Client Type"] == "FII"]
    prev_fii = previous_df[previous_df["Client Type"] == "FII"]
    if current_fii.empty or prev_fii.empty:
        return None
    c = current_fii.iloc[0]
    p = prev_fii.iloc[0]
    return {
        "idx_net_current": int(c["Future Index Long"]) - int(c["Future Index Short"]),
        "idx_net_previous": int(p["Future Index Long"]) - int(p["Future Index Short"]),
        "idx_net_change": (int(c["Future Index Long"]) - int(c["Future Index Short"]))
        - (int(p["Future Index Long"]) - int(p["Future Index Short"])),
        "total_net_current": int(c["Total Long Contracts"])
        - int(c["Total Short Contracts"]),
        "total_net_previous": int(p["Total Long Contracts"])
        - int(p["Total Short Contracts"]),
        "total_net_change": (
            int(c["Total Long Contracts"]) - int(c["Total Short Contracts"])
        )
        - (int(p["Total Long Contracts"]) - int(p["Total Short Contracts"])),
        "pcr_current": compute_pcr(c),
        "pcr_previous": compute_pcr(p),
        "pcr_change": None,
    }


def compute_fii_trend(data_list):
    fii_data = []
    for entry in data_list:
        fii = entry["df"][entry["df"]["Client Type"] == "FII"]
        if not fii.empty:
            r = fii.iloc[0]
            fii_data.append(
                {
                    "trade_date": entry["trade_date"],
                    "display_date": entry["display_date"],
                    "idx_net": int(r["Future Index Long"])
                    - int(r["Future Index Short"]),
                    "total_net": int(r["Total Long Contracts"])
                    - int(r["Total Short Contracts"]),
                    "pcr": compute_pcr(r),
                }
            )
    return sorted(fii_data, key=lambda x: x["trade_date"])


def compute_client_fii_divergence(current_df):
    fii = current_df[current_df["Client Type"] == "FII"]
    client = current_df[current_df["Client Type"] == "Client"]
    if fii.empty or client.empty:
        return None
    f = fii.iloc[0]
    c = client.iloc[0]
    fii_idx_net = int(f["Future Index Long"]) - int(f["Future Index Short"])
    client_idx_net = int(c["Future Index Long"]) - int(c["Future Index Short"])
    return {
        "fii_idx_net": fii_idx_net,
        "client_idx_net": client_idx_net,
        "divergence": client_idx_net - fii_idx_net,
        "client_bullish_fii_bearish": client_idx_net > 0 and fii_idx_net < 0,
        "fii_bullish_client_bearish": fii_idx_net > 0 and client_idx_net < 0,
    }


def compute_oi_price_matrix(current_df, previous_df):
    current_fii = current_df[current_df["Client Type"] == "FII"]
    prev_fii = previous_df[previous_df["Client Type"] == "FII"]
    if current_fii.empty or prev_fii.empty:
        return None
    c = current_fii.iloc[0]
    p = prev_fii.iloc[0]
    c_net = int(c["Future Index Long"]) - int(c["Future Index Short"])
    p_net = int(p["Future Index Long"]) - int(p["Future Index Short"])
    oi_change = c_net - p_net
    return {
        "fii_idx_net_current": c_net,
        "fii_idx_net_previous": p_net,
        "net_oi_change": oi_change,
    }


def build_comparison_table(data_list):
    rows = []
    for entry in data_list:
        fii = entry["df"][entry["df"]["Client Type"] == "FII"]
        if not fii.empty:
            r = fii.iloc[0]
            rows.append(
                {
                    "date": entry["display_date"],
                    "fi_idx_long": int(r["Future Index Long"]),
                    "fi_idx_short": int(r["Future Index Short"]),
                    "fi_idx_net": int(r["Future Index Long"])
                    - int(r["Future Index Short"]),
                    "fi_total_long": int(r["Total Long Contracts"]),
                    "fi_total_short": int(r["Total Short Contracts"]),
                    "fi_total_net": int(r["Total Long Contracts"])
                    - int(r["Total Short Contracts"]),
                    "fi_idx_call_oi": int(r["Option Index Call Long"])
                    + int(r["Option Index Call Short"]),
                    "fi_idx_put_oi": int(r["Option Index Put Long"])
                    + int(r["Option Index Put Short"]),
                    "pcr": compute_pcr(r),
                }
            )
    return rows

from config import CATEGORY_ORDER

ASSET_GROUPS = {
    "Future Index": ["Future Index Long", "Future Index Short"],
    "Future Stock": ["Future Stock Long", "Future Stock Short"],
    "Option Index Call": ["Option Index Call Long", "Option Index Call Short"],
    "Option Index Put": ["Option Index Put Long", "Option Index Put Short"],
    "Option Stock Call": ["Option Stock Call Long", "Option Stock Call Short"],
    "Option Stock Put": ["Option Stock Put Long", "Option Stock Put Short"],
    "Total": ["Total Long Contracts", "Total Short Contracts"],
}


def _get_row(df, participant):
    r = df[df["Client Type"] == participant]
    return r.iloc[0] if not r.empty else None


def _net(long_v, short_v):
    return long_v - short_v


def build_comparison_summary(ordered_data):
    if not ordered_data or len(ordered_data) < 2:
        return None

    days = ordered_data  # oldest -> newest
    display_dates = [d["display_date"] for d in days]

    comparison = {}
    net_summary = {}
    for participant in CATEGORY_ORDER:
        comparison[participant] = {}
        net_summary[participant] = {}
        for group, cols in ASSET_GROUPS.items():
            comparison[participant][group] = {}
            day_values = []
            for d in days:
                row = _get_row(d["df"], participant)
                if row is None:
                    day_values.append({c: 0 for c in cols})
                else:
                    day_values.append({c: int(row[c]) for c in cols if c in row})

            per_col = {}
            for ci, col in enumerate(cols):
                vals = [dv.get(col, 0) for dv in day_values]
                per_col[col] = {
                    "values": vals,
                    "chg_old_to_prev": vals[1] - vals[0] if len(vals) > 1 else 0,
                    "chg_prev_to_new": vals[-1] - vals[-2] if len(vals) > 1 else 0,
                    "chg_old_to_new": vals[-1] - vals[0] if len(vals) > 1 else 0,
                }
            comparison[participant][group] = per_col

            long_col = cols[0]
            short_col = cols[1] if len(cols) > 1 else None
            nets = []
            for dv in day_values:
                if short_col and short_col in dv:
                    nets.append(_net(dv.get(long_col, 0), dv.get(short_col, 0)))
                else:
                    nets.append(dv.get(long_col, 0))
            net_summary[participant][group] = {
                "nets": nets,
                "chg_old_to_prev": nets[1] - nets[0] if len(nets) > 1 else 0,
                "chg_prev_to_new": nets[-1] - nets[-2] if len(nets) > 1 else 0,
                "chg_old_to_new": nets[-1] - nets[0] if len(nets) > 1 else 0,
            }

    return {
        "display_dates": display_dates,
        "comparison": comparison,
        "net_summary": net_summary,
    }


def build_summary_dataframe(summary):
    if summary is None:
        return None
    rows = []
    for participant in CATEGORY_ORDER:
        for group, col_data in summary["net_summary"][participant].items():
            nets = col_data["nets"]
            rows.append(
                {
                    "Participant": participant,
                    "Asset Type": group,
                    "Net Day3 (Old)": nets[0] if len(nets) > 0 else 0,
                    "Net Day2": nets[1] if len(nets) > 1 else 0,
                    "Net Day1 (New)": nets[-1] if len(nets) > 0 else 0,
                    "Change D3->D2": col_data["chg_old_to_prev"],
                    "Change D2->D1": col_data["chg_prev_to_new"],
                    "Change D3->D1": col_data["chg_old_to_new"],
                }
            )
    return rows


def build_detailed_cell_dataframe(summary):
    if summary is None:
        return None
    rows = []
    for participant in CATEGORY_ORDER:
        for group, col_data in summary["comparison"][participant].items():
            for col, cdata in col_data.items():
                vals = cdata["values"]
                rows.append(
                    {
                        "Participant": participant,
                        "Asset Type": group,
                        "Cell": col,
                        "Day3 (Old)": vals[0] if len(vals) > 0 else 0,
                        "Day2": vals[1] if len(vals) > 1 else 0,
                        "Day1 (New)": vals[-1] if len(vals) > 0 else 0,
                        "Change D3->D1": cdata["chg_old_to_new"],
                    }
                )
    return rows

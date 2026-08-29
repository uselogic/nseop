import csv
import os

import pandas as pd

try:
    import nsepython

    _HAS_NSEPYTHON = True
except Exception:
    _HAS_NSEPYTHON = False


def fetch_live_option_chain(symbol="NIFTY"):
    """Attempt a live NSE option-chain fetch via nsepython.

    Returns (records, error). records is a list of dicts with keys
    strike/ce_oi/pe_oi/ce_chg_oi/pe_chg_oi, or None when unavailable.
    """
    if not _HAS_NSEPYTHON:
        return None, "nsepython library is not installed."
    try:
        df = nsepython.oi_chain_builder(symbol, expiry="latest", oi_mode="full")
    except Exception as e:  # pragma: no cover - network dependent
        return None, f"Live fetch failed: {e}"
    if df is None or len(df) == 0:
        return (
            None,
            "Live fetch returned no data (NSE may be blocking automated access). "
            "Use the file upload instead.",
        )
    return _df_to_records(df), None


def _df_to_records(df):
    records = []
    for _, row in df.iterrows():
        strike = _to_num(row.get("Strike Price"))
        if strike is None or strike == 0:
            continue
        records.append(
            {
                "strike": float(strike),
                "ce_oi": float(_to_num(row.get("CALLS_OI")) or 0),
                "pe_oi": float(_to_num(row.get("PUTS_OI")) or 0),
                "ce_chg_oi": float(_to_num(row.get("CALLS_Chng in OI")) or 0),
                "pe_chg_oi": float(_to_num(row.get("PUTS_Chng in OI")) or 0),
            }
        )
    return records


def _to_num(v):
    if v is None:
        return 0
    if isinstance(v, (int, float)):
        return v
    s = str(v).replace(",", "").strip()
    if s in ("", "-", "nan", "None", "null"):
        return 0
    try:
        return float(s)
    except ValueError:
        return 0


def parse_option_chain_file(path):
    """Parse a NSE option-chain export (CSV/XLSX) or a simplified CSV.

    Supports two layouts:
      1. NSE download: a marker row (CALLS/PUTS) above a sub-header row.
      2. Simplified single-header CSV with strike + CE/PE OI columns.
    Returns (records, error).
    """
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".xlsx", ".xls"):
            raw = pd.read_excel(path, header=None)
        else:
            rows = []
            with open(path, newline="", encoding="utf-8-sig") as f:
                for line in csv.reader(f):
                    rows.append(line)
            if not rows:
                return None, "File is empty."
            width = max(len(r) for r in rows)
            rows = [r + [""] * (width - len(r)) for r in rows]
            raw = pd.DataFrame(rows)
    except Exception as e:
        return None, f"Could not read file: {e}"

    if raw.shape[0] < 2 or raw.shape[1] < 2:
        return None, "File appears empty or malformed."

    # Detect NSE two-row layout (a row with standalone CALLS / PUTS markers)
    marker_row = None
    for i in range(min(3, raw.shape[0])):
        cells = [str(x).strip().upper() for x in raw.iloc[i].tolist()]
        if "CALLS" in cells and "PUTS" in cells:
            marker_row = i
            break

    if marker_row is not None:
        records = _parse_nse_two_row(raw, marker_row)
    else:
        records = _parse_simple(raw)

    if not records:
        return None, "Could not find strike / OI columns in the file."
    return records, None


def _parse_nse_two_row(raw, marker_row):
    sub_row = marker_row + 1
    if sub_row >= raw.shape[0]:
        return []
    subs = [str(x).strip().lower() for x in raw.iloc[sub_row].tolist()]

    strike_col = None
    for j, s in enumerate(subs):
        if s == "strike" or s == "strike price":
            strike_col = j
            break
    if strike_col is None:
        return []

    def find_in_side(lo, hi, *needles):
        for j in range(lo, hi):
            s = subs[j]
            if "chng" in needles and "oi" in s and "chng" in s:
                return j
            if s in needles:
                return j
        return None

    ce_oi_col = find_in_side(0, strike_col, "oi")
    ce_chg_col = find_in_side(0, strike_col, "chng in oi")
    pe_oi_col = find_in_side(strike_col + 1, len(subs), "oi")
    pe_chg_col = find_in_side(strike_col + 1, len(subs), "chng in oi")

    if ce_oi_col is None and pe_oi_col is None:
        return []

    records = []
    for r in range(sub_row + 1, raw.shape[0]):
        strike = _to_num(raw.iloc[r, strike_col])
        if strike == 0:
            continue
        records.append(
            {
                "strike": float(strike),
                "ce_oi": float(
                    _to_num(raw.iloc[r, ce_oi_col]) if ce_oi_col is not None else 0
                ),
                "pe_oi": float(
                    _to_num(raw.iloc[r, pe_oi_col]) if pe_oi_col is not None else 0
                ),
                "ce_chg_oi": float(
                    _to_num(raw.iloc[r, ce_chg_col]) if ce_chg_col is not None else 0
                ),
                "pe_chg_oi": float(
                    _to_num(raw.iloc[r, pe_chg_col]) if pe_chg_col is not None else 0
                ),
            }
        )
    return records


def _parse_simple(raw):
    header = [str(x).strip().lower() for x in raw.iloc[0].tolist()]
    idx = {name: i for i, name in enumerate(header)}

    def find(*keys):
        for i, name in enumerate(header):
            if any(k in name for k in keys):
                return i
        return None

    strike_col = find("strike")
    if strike_col is None:
        # try second row as header
        if raw.shape[0] > 1:
            header2 = [str(x).strip().lower() for x in raw.iloc[1].tolist()]
            for i, name in enumerate(header2):
                if "strike" in name:
                    strike_col = i
                    break
        if strike_col is None:
            return []

    ce_oi_col = find("calls_oi", "ce oi", "call oi", "ce_oi")
    pe_oi_col = find("puts_oi", "pe oi", "put oi", "pe_oi")
    ce_chg_col = find("calls_chng", "ce chng", "call chng")
    pe_chg_col = find("puts_chng", "pe chng", "put chng")

    start = 1
    if (
        raw.shape[0] > 1
        and strike_col is not None
        and "strike" not in header[strike_col]
    ):
        start = 2

    records = []
    for r in range(start, raw.shape[0]):
        strike = _to_num(raw.iloc[r, strike_col])
        if strike == 0:
            continue
        records.append(
            {
                "strike": float(strike),
                "ce_oi": float(
                    _to_num(raw.iloc[r, ce_oi_col]) if ce_oi_col is not None else 0
                ),
                "pe_oi": float(
                    _to_num(raw.iloc[r, pe_oi_col]) if pe_oi_col is not None else 0
                ),
                "ce_chg_oi": float(
                    _to_num(raw.iloc[r, ce_chg_col]) if ce_chg_col is not None else 0
                ),
                "pe_chg_oi": float(
                    _to_num(raw.iloc[r, pe_chg_col]) if pe_chg_col is not None else 0
                ),
            }
        )
    return records


def compute_option_chain_metrics(records, current_price=None):
    """Compute S/R and sentiment metrics from option-chain records."""
    if not records:
        return None

    total_ce_oi = sum(r["ce_oi"] for r in records)
    total_pe_oi = sum(r["pe_oi"] for r in records)
    pcr = (total_pe_oi / total_ce_oi) if total_ce_oi else None

    max_ce = max(records, key=lambda r: r["ce_oi"])
    max_pe = max(records, key=lambda r: r["pe_oi"])

    resistance_strike = max_ce["strike"] if max_ce["ce_oi"] > 0 else None
    support_strike = max_pe["strike"] if max_pe["pe_oi"] > 0 else None

    # Max pain: strike minimizing total writer payout
    strikes = sorted(r["strike"] for r in records)
    max_pain = None
    if strikes:
        best = None
        for k in strikes:
            pain = 0.0
            for r in records:
                if r["ce_oi"] and r["strike"] > k:
                    pain += r["ce_oi"] * (r["strike"] - k)
                if r["pe_oi"] and r["strike"] < k:
                    pain += r["pe_oi"] * (k - r["strike"])
            if best is None or pain < best[1]:
                best = (k, pain)
        max_pain = best[0]

    # OI buildup: strikes with strongest recent OI change
    buildup = sorted(
        records,
        key=lambda r: r["ce_chg_oi"] + r["pe_chg_oi"],
        reverse=True,
    )[:5]

    return {
        "total_ce_oi": total_ce_oi,
        "total_pe_oi": total_pe_oi,
        "pcr": pcr,
        "support_strike": support_strike,
        "resistance_strike": resistance_strike,
        "max_pain": max_pain,
        "top_buildup": [
            {
                "strike": r["strike"],
                "ce_chg": r["ce_chg_oi"],
                "pe_chg": r["pe_chg_oi"],
            }
            for r in buildup
        ],
        "current_price": current_price,
    }


def build_sr_report(records, current_price=None):
    """Prebuilt support/resistance + sentiment report from the option chain.

    Returns a dict with computed levels and a plain-text summary suitable for
    both display and for sending to the AI model.
    """
    m = compute_option_chain_metrics(records, current_price)
    if not m:
        return None

    pcr = m.get("pcr")
    max_pain = m.get("max_pain")
    support = m.get("support_strike")
    resistance = m.get("resistance_strike")

    # PCR interpretation
    if pcr is None:
        pcr_stance = "n/a"
    elif pcr > 1.2:
        pcr_stance = "bearish (high put OI -> hedging/negative bias)"
    elif pcr < 0.8:
        pcr_stance = "bullish (low put OI -> call writers dominant)"
    else:
        pcr_stance = "neutral"

    # Max-pain magnet relative to current price
    magnet = "n/a"
    if max_pain and current_price:
        if current_price < max_pain:
            magnet = f"upward magnet (current {current_price:,.0f} below max pain {max_pain:,.0f})"
        elif current_price > max_pain:
            magnet = f"downward magnet (current {current_price:,.0f} above max pain {max_pain:,.0f})"
        else:
            magnet = "at max pain (consolidation likely)"

    # Overall prebuilt stance
    bull = 0
    bear = 0
    if pcr is not None:
        if pcr > 1.2:
            bear += 1
        elif pcr < 0.8:
            bull += 1
    if max_pain and current_price:
        if current_price < max_pain:
            bull += 1
        elif current_price > max_pain:
            bear += 1
    if bull > bear:
        stance = "BULLISH"
    elif bear > bull:
        stance = "BEARISH"
    else:
        stance = "NEUTRAL"

    buildup_txt = "; ".join(
        f"{b['strike']:,.0f} (CE +{b['ce_chg']:,.0f}, PE +{b['pe_chg']:,.0f})"
        for b in m["top_buildup"]
    )

    summary = (
        f"Option Chain S/R (prebuilt logic):\n"
        f"- Max Pain: {max_pain:,.0f}\n"
        f"- PCR (Put/Call OI): {pcr:.3f} -> {pcr_stance}\n"
        f"- Support (highest Put OI strike): {support:,.0f}\n"
        f"- Resistance (highest Call OI strike): {resistance:,.0f}\n"
        f"- Max-pain magnet: {magnet}\n"
        f"- Top OI buildup: {buildup_txt}\n"
        f"- Prebuilt stance: {stance}\n"
    )

    return {
        "max_pain": max_pain,
        "pcr": pcr,
        "pcr_stance": pcr_stance,
        "support": support,
        "resistance": resistance,
        "magnet": magnet,
        "stance": stance,
        "buildup": m["top_buildup"],
        "summary_text": summary,
    }


def build_option_chain_dataframe(records):
    rows = []
    for r in sorted(records, key=lambda x: x["strike"]):
        rows.append(
            {
                "Strike": r["strike"],
                "CE OI": int(r["ce_oi"]),
                "PE OI": int(r["pe_oi"]),
                "CE Chg OI": int(r["ce_chg_oi"]),
                "PE Chg OI": int(r["pe_chg_oi"]),
            }
        )
    return pd.DataFrame(rows)

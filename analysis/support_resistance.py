import numpy as np


def compute_pivot_support_resistance(high, low, close):
    pivot = (high + low + close) / 3
    resistance_1 = (2 * pivot) - low
    support_1 = (2 * pivot) - high
    resistance_2 = pivot + (high - low)
    support_2 = pivot - (high - low)
    resistance_3 = high + 2 * (pivot - low)
    support_3 = low - 2 * (high - pivot)
    return {
        "pivot": round(pivot, 50),
        "r3": round(resistance_3, 50),
        "r2": round(resistance_2, 50),
        "r1": round(resistance_1, 50),
        "s1": round(support_1, 50),
        "s2": round(support_2, 50),
        "s3": round(support_3, 50),
    }


def compute_max_pain_and_sr_from_oi(ce_oi_by_strike, pe_oi_by_strike):
    all_strikes = set(ce_oi_by_strike.keys()) | set(pe_oi_by_strike.keys())
    max_pain_strike = None
    max_pain_val = -1
    max_call_strike = None
    max_call_val = -1
    max_put_strike = None
    max_put_val = -1
    for strike in all_strikes:
        ce = ce_oi_by_strike.get(strike, 0)
        pe = pe_oi_by_strike.get(strike, 0)
        total = ce + pe
        if total > max_pain_val:
            max_pain_val = total
            max_pain_strike = strike
        if ce > max_call_val:
            max_call_val = ce
            max_call_strike = strike
        if pe > max_put_val:
            max_put_val = pe
            max_put_strike = strike
    return {
        "resistance": max_call_strike,
        "support": max_put_strike,
        "max_pain": max_pain_strike,
        "max_call_oi": max_call_val,
        "max_put_oi": max_put_val,
        "max_pain_oi": max_pain_val,
    }


def estimate_fii_sr_zones(
    fii_idx_call_oi, fii_idx_put_oi, current_nifty, strike_step=50
):
    atm = round(current_nifty / strike_step) * strike_step
    call_strikes = range(atm, atm + 500, strike_step)
    put_strikes = range(atm - 500, atm + 1, strike_step)
    call_zones = {}
    for s in call_strikes:
        distance = s - current_nifty
        call_zones[s] = (
            fii_idx_call_oi * max(0, 1 - distance / 1000)
            if distance <= 0
            else fii_idx_call_oi * 0.3
        )
    put_zones = {}
    for s in put_strikes:
        distance = current_nifty - s
        put_zones[s] = (
            fii_idx_put_oi * max(0, 1 - distance / 1000)
            if distance <= 0
            else fii_idx_put_oi * 0.3
        )
    return {
        "call_zones": sorted(call_zones.items(), key=lambda x: x[1], reverse=True)[:3],
        "put_zones": sorted(put_zones.items(), key=lambda x: x[1], reverse=True)[:3],
    }


def determine_sr_levels(fii_data, current_nifty=None):
    sr = {}
    if "max_pain" in fii_data:
        sr["max_pain"] = fii_data["max_pain"]
    if "resistance" in fii_data:
        sr["resistance"] = fii_data["resistance"]
    if "support" in fii_data:
        sr["support"] = fii_data["support"]
    if current_nifty:
        sr["current"] = current_nifty
    if "pivot_levels" in fii_data:
        sr["pivot"] = fii_data["pivot_levels"]
    return sr


def compute_option_chain_sr(oc_metrics, current_price=None):
    """Build a support/resistance dict from option-chain metrics.

    Convention: highest Put OI strike = support, highest Call OI strike =
    resistance, plus the max-pain magnet level. Falls back to pivot-based
    levels when option-chain data is unavailable.
    """
    sr = {}
    if not oc_metrics:
        return sr

    support = oc_metrics.get("support_strike")
    resistance = oc_metrics.get("resistance_strike")
    max_pain = oc_metrics.get("max_pain")

    if current_price and support and resistance:
        # Keep only the side that is plausibly outside the current price;
        # if both are on the same side, still report the raw OI levels.
        if support > current_price:
            support = None
        if resistance < current_price:
            resistance = None

    if support:
        sr["support"] = support
    if resistance:
        sr["resistance"] = resistance
    if max_pain:
        sr["max_pain"] = max_pain
    if oc_metrics.get("pcr") is not None:
        sr["pcr"] = oc_metrics["pcr"]
    if current_price:
        sr["current"] = current_price
    sr["source"] = "option_chain"
    return sr


def blend_sr(pivot_sr, option_chain_sr, current_price=None):
    """Prefer option-chain levels, fall back to pivot levels per side."""
    result = {}
    if current_price:
        result["current"] = current_price

    if option_chain_sr:
        result["support"] = option_chain_sr.get("support")
        result["resistance"] = option_chain_sr.get("resistance")
        result["max_pain"] = option_chain_sr.get("max_pain")
        result["pcr"] = option_chain_sr.get("pcr")

    pivot_support = pivot_sr.get("s1")
    pivot_resistance = pivot_sr.get("r1")
    if result.get("support") is None and pivot_support:
        result["support"] = pivot_support
    if result.get("resistance") is None and pivot_resistance:
        result["resistance"] = pivot_resistance
    if result.get("max_pain") is None and current_price:
        result["max_pain"] = round(current_price / 50) * 50

    result["source"] = "option_chain" if option_chain_sr else "pivot"
    return result

from config import PREDICTION_WEIGHTS, SCENARIO_THRESHOLDS
from analysis.support_resistance import compute_pivot_support_resistance


def score_signal(score, weight, condition_met, value=0):
    if condition_met:
        return score + weight * value
    return score


def generate_prediction(metrics_data, sr_data, current_nifty=None):
    signals = {}
    total_score = 0
    max_score = 0

    # 1. FII Index Futures Net (25%)
    w = PREDICTION_WEIGHTS["fii_index_futures_net"]
    max_score += w * 100
    fii_net = metrics_data.get("fii_idx_net", 0)
    fii_net_change = metrics_data.get("fii_idx_net_change", 0)
    if fii_net > 0 and fii_net_change >= 0:
        signals["fii_index_futures"] = {
            "score": w * 100,
            "direction": "bullish",
            "detail": f"FII net long {fii_net:,} contracts, increasing by {fii_net_change:,}",
        }
        total_score += w * 100
    elif fii_net < 0 and fii_net_change <= 0:
        signals["fii_index_futures"] = {
            "score": w * 100,
            "direction": "bearish",
            "detail": f"FII net short {abs(fii_net):,} contracts, increasing short by {abs(fii_net_change):,}",
        }
        total_score += w * 100
    elif fii_net > 0 and fii_net_change < 0:
        signals["fii_index_futures"] = {
            "score": w * 40,
            "direction": "neutral",
            "detail": f"FII net long {fii_net:,} but reducing ({fii_net_change:,} change)",
        }
        total_score += w * 40
    elif fii_net < 0 and fii_net_change > 0:
        signals["fii_index_futures"] = {
            "score": w * 40,
            "direction": "neutral",
            "detail": f"FII net short {abs(fii_net):,} but covering ({fii_net_change:,} change)",
        }
        total_score += w * 40
    else:
        signals["fii_index_futures"] = {
            "score": w * 20,
            "direction": "neutral",
            "detail": f"FII flat at {fii_net:,} net",
        }
        total_score += w * 20

    # 2. FII Net Trend 3-day (20%)
    w = PREDICTION_WEIGHTS["fii_net_trend_3day"]
    max_score += w * 100
    trend = metrics_data.get("fii_trend", [])
    if len(trend) >= 2:
        lastn = [t["idx_net"] for t in trend[-3:]]
        increasing = all(lastn[i] <= lastn[i + 1] for i in range(len(lastn) - 1))
        decreasing = all(lastn[i] >= lastn[i + 1] for i in range(len(lastn) - 1))
        if increasing:
            signals["fii_trend"] = {
                "score": w * 100,
                "direction": "bullish",
                "detail": "FII net position consistently increasing over 2+ days",
            }
            total_score += w * 100
        elif decreasing:
            signals["fii_trend"] = {
                "score": w * 100,
                "direction": "bearish",
                "detail": "FII net position consistently decreasing over 2+ days",
            }
            total_score += w * 100
        else:
            signals["fii_trend"] = {
                "score": w * 30,
                "direction": "neutral",
                "detail": "FII trend inconsistent over 2+ days",
            }
            total_score += w * 30
    else:
        signals["fii_trend"] = {
            "score": w * 25,
            "direction": "neutral",
            "detail": "Insufficient trend data",
        }
        total_score += w * 25

    # 3. Client vs FII Divergence (15%)
    w = PREDICTION_WEIGHTS["client_fii_divergence"]
    max_score += w * 100
    div = metrics_data.get("client_fii_divergence")
    if div:
        if div.get("client_bullish_fii_bearish"):
            signals["client_fii_divergence"] = {
                "score": w * 90,
                "direction": "bearish",
                "detail": f"Clients bullish (+{div['client_idx_net']:,}) but FII bearish ({div['fii_idx_net']:,}) — smart money vs retail",
            }
            total_score += w * 90
        elif div.get("fii_bullish_client_bearish"):
            signals["client_fii_divergence"] = {
                "score": w * 90,
                "direction": "bullish",
                "detail": f"FII bullish ({div['fii_idx_net']:,}) while Clients bearish ({div['client_idx_net']:,}) — smart money leading",
            }
            total_score += w * 90
        else:
            signals["client_fii_divergence"] = {
                "score": w * 50,
                "direction": "neutral",
                "detail": "FII and Client alignment",
            }
            total_score += w * 50
    else:
        signals["client_fii_divergence"] = {
            "score": w * 25,
            "direction": "neutral",
            "detail": "Divergence data unavailable",
        }
        total_score += w * 25

    # 4. FII Options PCR (15%)
    w = PREDICTION_WEIGHTS["fii_options_pcr"]
    max_score += w * 100
    pcr = metrics_data.get("fii_idx_pcr")
    pcr_change = metrics_data.get("pcr_change")
    if pcr is not None:
        if pcr < 0.8:
            signals["fii_pcr"] = {
                "score": w * 90,
                "direction": "bullish",
                "detail": f"PCR {pcr} — call-heavy, bullish positioning",
            }
            total_score += w * 90
        elif pcr > 1.5:
            signals["fii_pcr"] = {
                "score": w * 85,
                "direction": "bearish",
                "detail": f"PCR {pcr} — put-heavy, bearish positioning",
            }
            total_score += w * 85
        elif 0.9 <= pcr <= 1.2:
            signals["fii_pcr"] = {
                "score": w * 60,
                "direction": "neutral",
                "detail": f"PCR {pcr} — balanced positioning",
            }
            total_score += w * 60
        else:
            signals["fii_pcr"] = {
                "score": w * 40,
                "direction": "neutral",
                "detail": f"PCR {pcr} — moderate skew",
            }
            total_score += w * 40
        if pcr_change is not None:
            if pcr_change < -0.1:
                signals["fii_pcr"]["score"] = min(
                    w * 100, signals["fii_pcr"]["score"] + w * 20
                )
                signals["fii_pcr"]["detail"] += f" | PCR falling (bullish shift)"
                if signals["fii_pcr"]["direction"] == "neutral":
                    signals["fii_pcr"]["direction"] = "bullish"
            elif pcr_change > 0.1:
                signals["fii_pcr"]["score"] = min(
                    w * 100, signals["fii_pcr"]["score"] + w * 20
                )
                signals["fii_pcr"]["detail"] += f" | PCR rising (bearish shift)"
                if signals["fii_pcr"]["direction"] == "neutral":
                    signals["fii_pcr"]["direction"] = "bearish"
    else:
        signals["fii_pcr"] = {
            "score": w * 25,
            "direction": "neutral",
            "detail": "PCR data unavailable",
        }
        total_score += w * 25

    # 5. S/R Position (10%)
    w = PREDICTION_WEIGHTS["sr_position"]
    max_score += w * 100
    support = sr_data.get("support")
    resistance = sr_data.get("resistance")
    if current_nifty and support and resistance:
        dist_to_support = current_nifty - support
        dist_to_resistance = resistance - current_nifty
        total_range = resistance - support
        if total_range > 0:
            position_pct = dist_to_support / total_range
            if position_pct < 0.2:
                signals["sr_position"] = {
                    "score": w * 85,
                    "direction": "bullish",
                    "detail": f"Near support ({support}), upside potential to resistance ({resistance})",
                }
                total_score += w * 85
            elif position_pct > 0.8:
                signals["sr_position"] = {
                    "score": w * 85,
                    "direction": "bearish",
                    "detail": f"Near resistance ({resistance}), downside risk to support ({support})",
                }
                total_score += w * 85
            else:
                signals["sr_position"] = {
                    "score": w * 55,
                    "direction": "neutral",
                    "detail": f"Mid-range, support {support}, resistance {resistance}",
                }
                total_score += w * 55
        else:
            signals["sr_position"] = {
                "score": w * 40,
                "direction": "neutral",
                "detail": "S/R levels too close",
            }
            total_score += w * 40
    else:
        signals["sr_position"] = {
            "score": w * 30,
            "direction": "neutral",
            "detail": "S/R data incomplete",
        }
        total_score += w * 30

    # 6. Max Pain Magnet (10%)
    w = PREDICTION_WEIGHTS["max_pain_magnet"]
    max_score += w * 100
    max_pain = sr_data.get("max_pain")
    if current_nifty and max_pain:
        diff = current_nifty - max_pain
        if abs(diff) <= 100:
            signals["max_pain"] = {
                "score": w * 60,
                "direction": "neutral",
                "detail": f"Near max pain {max_pain} — range-bound likely",
            }
            total_score += w * 60
        elif diff > 0:
            signals["max_pain"] = {
                "score": w * 70,
                "direction": "bullish",
                "detail": f"Above max pain {max_pain} — magnet pulls upward",
            }
            total_score += w * 70
        else:
            signals["max_pain"] = {
                "score": w * 70,
                "direction": "bearish",
                "detail": f"Below max pain {max_pain} — magnet pulls downward",
            }
            total_score += w * 70
    else:
        signals["max_pain"] = {
            "score": w * 25,
            "direction": "neutral",
            "detail": "Max pain data unavailable",
        }
        total_score += w * 25

    # 7. OI Price Matrix (5%)
    w = PREDICTION_WEIGHTS["oi_price_matrix"]
    max_score += w * 100
    oi_matrix = metrics_data.get("oi_price_matrix")
    if oi_matrix:
        net_change = oi_matrix.get("net_oi_change", 0)
        if net_change > 0:
            signals["oi_matrix"] = {
                "score": w * 80,
                "direction": "bullish",
                "detail": f"FII increasing net long by {net_change:,} contracts — long buildup",
            }
            total_score += w * 80
        elif net_change < 0:
            signals["oi_matrix"] = {
                "score": w * 80,
                "direction": "bearish",
                "detail": f"FII increasing net short by {abs(net_change):,} contracts — short buildup",
            }
            total_score += w * 80
        else:
            signals["oi_matrix"] = {
                "score": w * 40,
                "direction": "neutral",
                "detail": "No significant OI change",
            }
            total_score += w * 40
    else:
        signals["oi_matrix"] = {
            "score": w * 25,
            "direction": "neutral",
            "detail": "OI matrix data unavailable",
        }
        total_score += w * 25

    confidence = round((total_score / max_score) * 100, 1) if max_score > 0 else 0

    # Determine dominant direction
    bullish_score = sum(
        s["score"] for s in signals.values() if s["direction"] == "bullish"
    )
    bearish_score = sum(
        s["score"] for s in signals.values() if s["direction"] == "bearish"
    )
    neutral_score = sum(
        s["score"] for s in signals.values() if s["direction"] == "neutral"
    )

    max_dir_score = max(bullish_score, bearish_score, neutral_score)
    if max_dir_score == bullish_score:
        overall_direction = "bullish"
    elif max_dir_score == bearish_score:
        overall_direction = "bearish"
    else:
        overall_direction = "sideways"

    # Build scenarios
    scenarios = build_scenarios(
        signals, sr_data, current_nifty, overall_direction, confidence
    )

    return {
        "direction": overall_direction,
        "confidence": confidence,
        "bullish_score": round(bullish_score, 1),
        "bearish_score": round(bearish_score, 1),
        "neutral_score": round(neutral_score, 1),
        "signals": signals,
        "scenarios": scenarios,
    }


def build_scenarios(signals, sr_data, current_nifty, overall_direction, confidence):
    scenarios = []
    support = sr_data.get("support")
    resistance = sr_data.get("resistance")
    max_pain = sr_data.get("max_pain")
    pivot = sr_data.get("pivot", {})

    if overall_direction == "bullish":
        if support and current_nifty:
            scenarios.append(
                {
                    "type": "bullish",
                    "title": "Bullish Scenario",
                    "condition": f"If Nifty holds {support} support",
                    "target": f"Move toward {resistance}",
                    "confidence": min(95, confidence + 10),
                    "detail": "FII positioning supports upside. Hold above support for continuation.",
                }
            )
        scenarios.append(
            {
                "type": "bullish_extended",
                "title": "Bullish Extended",
                "condition": "Break above resistance with volume",
                "target": f"Target {resistance + (resistance - support) if resistance and support else 'next resistance'}",
                "confidence": confidence - 10,
                "detail": "Breakout above resistance opens next leg up.",
            }
        )
    elif overall_direction == "bearish":
        if resistance and current_nifty:
            scenarios.append(
                {
                    "type": "bearish",
                    "title": "Bearish Scenario",
                    "condition": f"If Nifty fails at {resistance} resistance",
                    "target": f"Fall to {support} support",
                    "confidence": min(95, confidence + 10),
                    "detail": "FII bearish positioning suggests downside. Failure at resistance confirms.",
                }
            )
        scenarios.append(
            {
                "type": "bearish_extended",
                "title": "Bearish Extended",
                "condition": f"Break below {support} support",
                "target": f"Target {support - (resistance - support) if resistance and support else 'next support'}",
                "confidence": confidence - 10,
                "detail": "Breakdown below support accelerates selling.",
            }
        )
    else:
        if support and resistance:
            scenarios.append(
                {
                    "type": "sideways_bull",
                    "title": "Sideways — Upside",
                    "condition": f"Bounce from {support}",
                    "target": f"Test {resistance}",
                    "confidence": confidence,
                    "detail": "Range-bound with upward bias.",
                }
            )
            scenarios.append(
                {
                    "type": "sideways_bear",
                    "title": "Sideways — Downside",
                    "condition": f"Break below {support}",
                    "target": f"Fall to {support - 100}",
                    "confidence": confidence - 5,
                    "detail": "Range breakdown leads to lower levels.",
                }
            )

    return scenarios

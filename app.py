import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import tempfile
import os

from config import (
    CATEGORY_ORDER,
    DATE_FORMAT_DISPLAY,
    OPENROUTER_MODEL,
)

# Resolve the OpenRouter API key from Streamlit secrets, then env var.
try:
    OPENROUTER_API_KEY = st.secrets["OPENROUTER_API_KEY"]
except Exception:
    OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
from services.excel_parser import parse_excel
from services.data_parser import parse_raw_csv
from analysis.comparison import (
    build_comparison_summary,
    build_summary_dataframe,
    build_detailed_cell_dataframe,
)
from analysis.metrics import (
    compute_all_nets,
    compute_fii_day_over_day,
    compute_fii_trend,
    compute_client_fii_divergence,
    compute_oi_price_matrix,
)
from analysis.support_resistance import (
    compute_pivot_support_resistance,
    blend_sr,
    compute_option_chain_sr,
)
from analysis.predictor import generate_prediction
from services.option_chain import (
    fetch_live_option_chain,
    parse_option_chain_file,
    compute_option_chain_metrics,
    build_option_chain_dataframe,
    build_sr_report,
)
from services.nifty_chart import (
    fetch_nifty_history,
    parse_nifty_history_file,
    compute_trend,
)
from services.ai_analysis import (
    analyze_with_openrouter,
    POPULAR_MODELS,
    DEFAULT_MODEL,
)

st.set_page_config(page_title="NSE F&O Dashboard", page_icon="📊", layout="wide")


def process_uploads(files):
    entries = []
    for f in files:
        if f is None:
            continue
        ext = os.path.splitext(f.name)[1].lower()
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                tmp.write(f.getbuffer())
                tmp_path = tmp.name
            if ext in (".csv", ".txt"):
                df, trade_date, display_date = parse_raw_csv(tmp_path)
            else:
                df, trade_date, display_date = parse_excel(tmp_path)
            if df is not None:
                entries.append(
                    {"df": df, "trade_date": trade_date, "display_date": display_date}
                )
            else:
                st.error(f"Could not parse {f.name}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)
    return entries


def main():
    st.title("📊 NSE F&O Participant Open Interest Analyzer")
    st.markdown(
        "### Upload 3 Excel files (latest to oldest) and click Submit for analysis"
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        file_latest = st.file_uploader(
            "Day 1 — Latest", type=["xlsx", "xls", "csv"], key="f1"
        )
    with c2:
        file_mid = st.file_uploader(
            "Day 2 — Middle", type=["xlsx", "xls", "csv"], key="f2"
        )
    with c3:
        file_oldest = st.file_uploader(
            "Day 3 — Oldest", type=["xlsx", "xls", "csv"], key="f3"
        )

    st.markdown("#### 🤖 AI Analysis Options (auto-runs on Submit)")
    ai_news = st.text_area(
        "📰 News / Sentiment Notes (optional)",
        placeholder="Paste recent market news, global cues, FII flows, earnings, etc.",
        key="ai_news",
        height=100,
    )
    ai_model = st.selectbox(
        "Model",
        options=POPULAR_MODELS,
        index=POPULAR_MODELS.index(OPENROUTER_MODEL)
        if OPENROUTER_MODEL in POPULAR_MODELS
        else 0,
        key="ai_model",
    )

    submit = st.button("🚀 Submit & Analyze", type="primary")
    if submit:
        st.session_state["submitted"] = True

    if not (submit or st.session_state.get("submitted", False)):
        st.info(
            "Upload the 3 participant-wise OI Excel files in order (latest, middle, oldest), then click Submit."
        )
        return

    files = [file_latest, file_mid, file_oldest]
    if all(f is None for f in files):
        st.warning("Please upload at least one Excel file.")
        return

    entries = process_uploads(files)
    if not entries:
        st.error("No valid Excel files could be parsed.")
        return

    # Order oldest -> newest (reverse of upload order: latest, mid, oldest)
    ordered = list(reversed(entries))
    ordered = sorted(ordered, key=lambda x: x["trade_date"])

    st.success(
        "Loaded "
        + " → ".join(e["display_date"] for e in reversed(ordered))
        + "  (oldest → newest)"
    )

    # ---- Cell-by-cell comparison ----
    summary = build_comparison_summary(ordered)
    if summary is None:
        st.error("Need at least 2 valid days to compare.")
        return

    st.subheader("📋 Net Position Comparison (Old → New)")
    net_df = pd.DataFrame(build_summary_dataframe(summary))
    st.dataframe(net_df, use_container_width=True, hide_index=True)

    st.subheader("🔬 Detailed Cell-by-Cell Comparison")
    detail_df = pd.DataFrame(build_detailed_cell_dataframe(summary))
    st.dataframe(detail_df, use_container_width=True, hide_index=True)

    # ---- FII focus ----
    st.subheader("🎯 FII Focus")
    latest = ordered[-1]["df"]
    prev = ordered[-2]["df"] if len(ordered) >= 2 else None
    fii_latest = latest[latest["Client Type"] == "FII"]
    nets = {
        "fi_idx_net": 0,
        "fi_stk_net": 0,
        "fi_total_net": 0,
        "fi_idx_pcr": None,
        "fi_total_long": 0,
    }
    dod = {
        "idx_net_change": 0,
        "total_net_change": 0,
        "pcr_current": None,
        "pcr_previous": None,
        "pcr_change": None,
    }
    div = None
    if not fii_latest.empty:
        nets = compute_all_nets(fii_latest.iloc[0])
        fc1, fc2, fc3, fc4, fc5 = st.columns(5)
        fc1.metric("FII Net Index Futures", f"{nets['fi_idx_net']:,}")
        fc2.metric("FII Net Stock Futures", f"{nets['fi_stk_net']:,}")
        fc3.metric("FII Net Total", f"{nets['fi_total_net']:,}")
        fc4.metric(
            "FII Index PCR",
            f"{nets['fi_idx_pcr']:.3f}" if nets["fi_idx_pcr"] else "N/A",
        )
        fc5.metric("FII Total Long", f"{nets['fi_total_long']:,}")

    if prev is not None:
        dod = compute_fii_day_over_day(latest, prev)
        if dod:
            dc1, dc2, dc3, dc4 = st.columns(4)
            dc1.metric(
                "Index Net Change",
                f"{dod['idx_net_change']:,}",
                delta=int(dod["idx_net_change"]),
            )
            dc2.metric(
                "Total Net Change",
                f"{dod['total_net_change']:,}",
                delta=int(dod["total_net_change"]),
            )
            dc3.metric(
                "PCR Change",
                f"{dod['pcr_change']:.3f}" if dod["pcr_change"] is not None else "N/A",
            )
            dc4.metric(
                "Current PCR",
                f"{dod['pcr_current']:.3f}" if dod["pcr_current"] else "N/A",
            )

        div = compute_client_fii_divergence(latest)
        if div:
            if div["client_bullish_fii_bearish"]:
                st.warning(
                    f"🚨 Divergence: Clients bullish (+{div['client_idx_net']:,}) but FII bearish ({div['fii_idx_net']:,})"
                )
            elif div["fii_bullish_client_bearish"]:
                st.success(
                    f"✅ FII bullish ({div['fii_idx_net']:,}) while Clients bearish ({div['client_idx_net']:,})"
                )

    # ---- Prediction ----
    st.subheader("🧠 Nifty Tomorrow Prediction")
    current_nifty = st.number_input(
        "Current Nifty Level",
        value=None,
        placeholder="Enter for S/R analysis",
        key="nifty_input",
    )

    # ---- Option Chain (live fetch, fallback to file upload) ----
    st.subheader("📉 Nifty Option Chain (Support / Resistance)")
    oc_file = st.file_uploader(
        "Option Chain file (optional — NSE export CSV/XLSX)",
        type=["csv", "xlsx", "xls"],
        key="oc_file",
    )

    oc_records = None
    oc_metrics = None
    oc_err = None
    oc_summary_text = None
    chart_levels = {}
    if oc_file is not None:
        import tempfile as _tf
        import os as _os

        _ext = _os.path.splitext(oc_file.name)[1].lower()
        with _tf.NamedTemporaryFile(delete=False, suffix=_ext) as _tmp:
            _tmp.write(oc_file.getbuffer())
            _tmp_path = _tmp.name
        try:
            oc_records, oc_err = parse_option_chain_file(_tmp_path)
        finally:
            _os.unlink(_tmp_path)
        if oc_records:
            st.success(f"Parsed option chain: {len(oc_records)} strikes from file.")
        elif oc_err:
            st.error(f"Option chain parse failed: {oc_err}")
    else:
        with st.spinner("Fetching live Nifty option chain from NSE…"):
            oc_records, oc_err = fetch_live_option_chain("NIFTY")
        if oc_records:
            st.success("Fetched live Nifty option chain from NSE.")
        else:
            st.warning(
                f"Live option-chain fetch unavailable ({oc_err}). "
                "You can still upload an NSE option-chain export above."
            )

    if oc_records:
        oc_metrics = compute_option_chain_metrics(oc_records, current_nifty)
        oc_df = build_option_chain_dataframe(oc_records)
        oc1, oc2, oc3, oc4 = st.columns(4)
        oc1.metric(
            "PCR (OI)",
            f"{oc_metrics['pcr']:.3f}" if oc_metrics.get("pcr") else "N/A",
        )
        oc2.metric(
            "Max Pain",
            f"{oc_metrics['max_pain']:,.0f}" if oc_metrics.get("max_pain") else "N/A",
        )
        oc3.metric(
            "Support (Max Put OI)",
            f"{oc_metrics['support_strike']:,.0f}"
            if oc_metrics.get("support_strike")
            else "N/A",
        )
        oc4.metric(
            "Resistance (Max Call OI)",
            f"{oc_metrics['resistance_strike']:,.0f}"
            if oc_metrics.get("resistance_strike")
            else "N/A",
        )
        with st.expander("View Option Chain OI"):
            st.dataframe(oc_df, use_container_width=True, hide_index=True)

        sr_report = build_sr_report(oc_records, current_nifty)
        if sr_report:
            st.markdown("#### 🧮 Prebuilt Option-Chain S/R")
            rs1, rs2, rs3 = st.columns(3)
            rs1.metric("Support", f"{sr_report['support']:,.0f}")
            rs2.metric("Resistance", f"{sr_report['resistance']:,.0f}")
            rs3.metric("Prebuilt Stance", sr_report["stance"])
            st.markdown(
                f"**Max Pain:** {sr_report['max_pain']:,.0f} &nbsp;|&nbsp; "
                f"**PCR:** {sr_report['pcr']:.3f} ({sr_report['pcr_stance']})  \n"
                f"**Max-Pain Magnet:** {sr_report['magnet']}"
            )
            oc_summary_text = sr_report["summary_text"]
            chart_levels = {
                "support": sr_report["support"],
                "resistance": sr_report["resistance"],
                "max_pain": sr_report["max_pain"],
                "current": current_nifty,
            }

    # ---- Nifty Chart Snapshot ----
    st.subheader("📈 Nifty Chart Snapshot (with S/R levels)")
    nifty_file = st.file_uploader(
        "Nifty OHLC file (optional — auto-fetched via Yahoo if omitted)",
        type=["csv", "xlsx", "xls"],
        key="nifty_file",
    )

    @st.cache_data(show_spinner=False)
    def _get_nifty(symbol="^NSEI", period="3mo"):
        return fetch_nifty_history(period=period, symbol=symbol)

    nifty_df = None
    if nifty_file is not None:
        import tempfile as _tf2
        import os as _os2

        _ext = _os2.path.splitext(nifty_file.name)[1].lower()
        with _tf2.NamedTemporaryFile(delete=False, suffix=_ext) as _tmp:
            _tmp.write(nifty_file.getbuffer())
            _tmp_path = _tmp.name
        try:
            nifty_df, _nf_err = parse_nifty_history_file(_tmp_path)
        finally:
            _os2.unlink(_tmp_path)
        if nifty_df is None:
            st.warning("Could not parse Nifty file; using auto-fetch.")
            nifty_df = _get_nifty()
    else:
        with st.spinner("Fetching Nifty daily chart…"):
            nifty_df = _get_nifty()

    if nifty_df is not None and len(nifty_df) > 0:
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=nifty_df.index,
                    open=nifty_df["Open"],
                    high=nifty_df["High"],
                    low=nifty_df["Low"],
                    close=nifty_df["Close"],
                    name="Nifty",
                    increasing_line_color="green",
                    decreasing_line_color="red",
                )
            ]
        )
        if len(nifty_df) >= 20:
            sma20 = nifty_df["Close"].rolling(20).mean()
            fig.add_scatter(
                x=nifty_df.index,
                y=sma20,
                mode="lines",
                name="SMA20",
                line=dict(color="orange", width=1),
            )
        if len(nifty_df) >= 50:
            sma50 = nifty_df["Close"].rolling(50).mean()
            fig.add_scatter(
                x=nifty_df.index,
                y=sma50,
                mode="lines",
                name="SMA50",
                line=dict(color="blue", width=1, dash="dot"),
            )

        level_lines = []
        if chart_levels.get("support"):
            level_lines.append(("Support", chart_levels["support"], "green"))
        if chart_levels.get("resistance"):
            level_lines.append(("Resistance", chart_levels["resistance"], "red"))
        if chart_levels.get("max_pain"):
            level_lines.append(("Max Pain", chart_levels["max_pain"], "purple"))
        if chart_levels.get("current"):
            level_lines.append(("Current", chart_levels["current"], "yellow"))

        for name, lvl, color in level_lines:
            fig.add_hline(
                y=lvl,
                line_color=color,
                line_dash="dash",
                annotation_text=name,
                annotation_position="right",
            )

        trend_dir, last_close = compute_trend(nifty_df)
        trend_color = (
            "🟢" if "UP" in trend_dir else ("🔴" if "DOWN" in trend_dir else "🟡")
        )
        fig.update_layout(
            title=f"Nifty Trend: {trend_color} {trend_dir}",
            xaxis_title="Date",
            yaxis_title="Nifty",
            xaxis_rangeslider_visible=False,
            height=480,
            margin=dict(l=40, r=40, t=50, b=30),
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            f"Last close: {last_close:,.2f} | Trend (SMA20/50): {trend_dir}. "
            "Green = Support, Red = Resistance, Purple = Max Pain, Yellow = Current."
        )
    else:
        st.warning("Nifty chart data unavailable.")

    if prev is not None:
        trend = compute_fii_trend(ordered)
        fii_prev = prev[prev["Client Type"] == "FII"]
        nets_prev = (
            compute_all_nets(fii_prev.iloc[0])
            if not fii_prev.empty
            else {"fi_idx_pcr": None}
        )
        metrics = {
            "fii_idx_net": nets["fi_idx_net"],
            "fii_idx_net_change": dod["idx_net_change"] if dod else 0,
            "fii_trend": trend,
            "fii_idx_pcr": nets["fi_idx_pcr"],
            "pcr_change": round(nets["fi_idx_pcr"] - nets_prev["fi_idx_pcr"], 3)
            if nets["fi_idx_pcr"] and nets_prev["fi_idx_pcr"]
            else None,
            "client_fii_divergence": div,
            "oi_price_matrix": compute_oi_price_matrix(latest, prev),
        }
        sr_data = {}
        pivot = None
        if current_nifty:
            pivot = compute_pivot_support_resistance(
                current_nifty + 150, current_nifty - 150, current_nifty
            )
            sr_data = {
                "support": pivot["s1"],
                "resistance": pivot["r1"],
                "max_pain": round(current_nifty / 50) * 50,
                "current": current_nifty,
                "pivot": pivot,
            }
        if oc_metrics:
            oc_sr = compute_option_chain_sr(oc_metrics, current_nifty)
            sr_data = blend_sr(pivot or {}, oc_sr, current_nifty)
            sr_data["pivot"] = pivot or {}
        prediction = generate_prediction(metrics, sr_data, current_nifty)
        dir_color = (
            "🟢"
            if prediction["direction"] == "bullish"
            else ("🔴" if prediction["direction"] == "bearish" else "🟡")
        )
        pc1, pc2, pc3 = st.columns(3)
        pc1.metric("Prediction", f"{dir_color} {prediction['direction'].upper()}")
        pc2.metric("Confidence", f"{prediction['confidence']}%")
        pc3.metric("Bullish Score", f"{prediction['bullish_score']}")

        st.markdown("#### Signal Breakdown")
        sig_rows = [
            {
                "Signal": k.replace("_", " ").title(),
                "Direction": v["direction"].upper(),
                "Score": round(v["score"], 1),
                "Detail": v["detail"],
            }
            for k, v in prediction["signals"].items()
        ]
        st.dataframe(pd.DataFrame(sig_rows), use_container_width=True, hide_index=True)

        st.markdown("#### 📋 Scenario Analysis")
        for s in prediction["scenarios"]:
            if s["type"].startswith("bullish"):
                st.success(f"**{s['title']}** ({s['confidence']}%)")
            elif s["type"].startswith("bearish"):
                st.error(f"**{s['title']}** ({s['confidence']}%)")
            else:
                st.info(f"**{s['title']}** ({s['confidence']}%)")
            st.markdown(f"**Condition:** {s['condition']}")
            st.markdown(f"**Target:** {s['target']}")
            st.markdown(f"*{s['detail']}*")
            st.divider()

        prediction_text = (
            f"Direction: {prediction['direction']} | "
            f"Confidence: {prediction['confidence']}% | "
            f"Bullish Score: {prediction['bullish_score']}\n"
            + "\n".join(
                f"- {k.replace('_', ' ').title()}: {v['direction'].upper()} "
                f"(score {round(v['score'], 1)}) - {v['detail']}"
                for k, v in prediction["signals"].items()
            )
        )
    else:
        prediction_text = None

    # ---- AI Analysis (OpenRouter) ----
    st.subheader("🤖 AI Analysis (OpenRouter)")
    st.markdown(
        "Analysis runs automatically using the embedded API key and the news notes "
        "you entered above."
    )

    with st.spinner("Contacting OpenRouter for AI analysis…"):
        net_table_text = net_df.to_string(index=False)
        result, err = analyze_with_openrouter(
            OPENROUTER_API_KEY,
            ai_model or DEFAULT_MODEL,
            net_table_text,
            ai_news,
            prediction_text,
            oc_summary_text,
        )
    if err:
        st.error(f"AI analysis failed: {err}")
    elif result:
        st.markdown("### 🧾 AI Analysis")
        st.markdown(result)


if __name__ == "__main__":
    main()

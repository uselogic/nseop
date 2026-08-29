import os

import pandas as pd

try:
    import yfinance as yf

    _HAS_YFINANCE = True
except Exception:
    _HAS_YFINANCE = False


def fetch_nifty_history(period="3mo", interval="1d", symbol="^NSEI"):
    """Fetch Nifty daily OHLC from Yahoo Finance.

    Returns a DataFrame with columns Open/High/Low/Close/Volume (Date index),
    or None when unavailable.
    """
    if not _HAS_YFINANCE:
        return None
    try:
        df = yf.download(
            symbol, period=period, interval=interval, progress=False, auto_adjust=True
        )
    except Exception:
        return None
    if df is None or len(df) == 0:
        return None
    # Flatten MultiIndex columns if present (field level)
    if isinstance(df.columns, pd.MultiIndex):
        for lvl in range(df.columns.nlevels):
            vals = df.columns.get_level_values(lvl)
            if any(str(v).lower() in ("close", "open", "high", "low") for v in vals):
                df.columns = vals
                break
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    df = df.dropna(subset=["Close"])
    df.index = pd.to_datetime(df.index)
    return df


def parse_nifty_history_file(path):
    """Parse a manual Nifty OHLC CSV/XLSX.

    Expected columns: Date, Open, High, Low, Close (Volume optional).
    """
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".xlsx", ".xls"):
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path)
    except Exception as e:
        return None, f"Could not read file: {e}"

    df.columns = [str(c).strip().lower() for c in df.columns]
    colmap = {}
    for src, targets in {
        "date": ["date", "timestamp", "time", "day"],
        "open": ["open", "o"],
        "high": ["high", "h"],
        "low": ["low", "l"],
        "close": ["close", "c", "ltp", "last"],
    }.items():
        for t in targets:
            if t in df.columns:
                colmap[src] = t
                break
    if "date" not in colmap or "close" not in colmap:
        return None, "File must contain Date and Close (OHLC) columns."

    out = pd.DataFrame()
    out["Open"] = (
        pd.to_numeric(df[colmap["open"]], errors="coerce") if "open" in colmap else None
    )
    out["High"] = (
        pd.to_numeric(df[colmap["high"]], errors="coerce") if "high" in colmap else None
    )
    out["Low"] = (
        pd.to_numeric(df[colmap["low"]], errors="coerce") if "low" in colmap else None
    )
    out["Close"] = pd.to_numeric(df[colmap["close"]], errors="coerce")
    out["Volume"] = (
        pd.to_numeric(df[colmap.get("volume", "")], errors="coerce")
        if "volume" in colmap
        else 0
    )
    out.index = pd.to_datetime(df[colmap["date"]])
    out = out.dropna(subset=["Close"])
    return out, None


def compute_trend(df):
    """Simple trend read from 20/50 SMA of close price."""
    if df is None or len(df) < 25:
        return "UNKNOWN", None
    close = df["Close"]
    sma20 = close.rolling(20).mean().iloc[-1]
    sma50 = close.rolling(50).mean().iloc[-1] if len(df) >= 50 else sma20
    last = close.iloc[-1]
    if last > sma20 > sma50:
        return "UP", last
    if last < sma20 < sma50:
        return "DOWN", last
    if last > sma20:
        return "UP (weak)", last
    if last < sma20:
        return "DOWN (weak)", last
    return "FLAT", last

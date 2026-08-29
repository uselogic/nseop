import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PARTICIPANT_DIR = os.path.join(DATA_DIR, "participant")
OPTION_CHAIN_DIR = os.path.join(DATA_DIR, "option_chain")
HISTORY_DB = os.path.join(DATA_DIR, "history.db")

NSE_BASE_URL = "https://www.nseindia.com"
NSE_PARTICIPANT_API = f"{NSE_BASE_URL}/api/equity-derivatives"
NSE_OPTION_CHAIN_API = f"{NSE_BASE_URL}/api/option-chain-indices?symbol=NIFTY"
NSE_OPTION_CHAIN_EQ = f"{NSE_BASE_URL}/api/option-chain-equities"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": f"{NSE_BASE_URL}/market-data/derivatives",
}

NSE_DATES = ["today", "yesterday", "day_before_yesterday"]

ROLLING_DAYS = 28

PREDICTION_WEIGHTS = {
    "fii_index_futures_net": 0.25,
    "fii_net_trend_3day": 0.20,
    "client_fii_divergence": 0.15,
    "fii_options_pcr": 0.15,
    "sr_position": 0.10,
    "max_pain_magnet": 0.10,
    "oi_price_matrix": 0.05,
}

SCENARIO_THRESHOLDS = {
    "high_confidence": 0.70,
    "medium_confidence": 0.45,
}

CATEGORY_ORDER = ["FII", "DII", "Pro", "Client"]

COLUMNS = [
    "Client Type",
    "Future Index Long",
    "Future Index Short",
    "Future Stock Long",
    "Future Stock Short",
    "Option Index Call Long",
    "Option Index Put Long",
    "Option Index Call Short",
    "Option Index Put Short",
    "Option Stock Call Long",
    "Option Stock Put Long",
    "Option Stock Call Short",
    "Option Stock Put Short",
    "Total Long Contracts",
    "Total Short Contracts",
]

DATE_FORMAT_INPUT = "%d-%b-%Y"
DATE_FORMAT_FILENAME = "%d%m%Y"
DATE_FORMAT_DISPLAY = "%d %b %Y"

# The OpenRouter API key is NOT stored here. It is resolved at runtime from
# Streamlit secrets (st.secrets["OPENROUTER_API_KEY"]) with an env-var fallback.
# On Streamlit Community Cloud, add the key in the app's Secrets settings.
# Locally you can set the OPENROUTER_API_KEY environment variable, or create
# .streamlit/secrets.toml (see .streamlit/secrets.toml.example).
OPENROUTER_API_KEY = ""
OPENROUTER_MODEL = "minimax/minimax-m3:free"

import requests

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_MODEL = "minimax/minimax-m3:free"

POPULAR_MODELS = [
    "minimax/minimax-m3:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
    "z-ai/glm-5.2:free",
    "google/gemma-4-31b-it:free",
    "minimax/minimax-m2.7:free",
    "anthropic/claude-3.5-haiku",
    "openai/gpt-4o-mini",
]

SYSTEM_PROMPT = (
    "You are an expert Indian equity-derivatives market analyst specializing in NSE F&O "
    "participant open-interest data and Nifty option-chain analysis. You may be given:\n"
    "1) A 'Net Position Comparison' table showing, for each participant (FII, DII, Pro, Client) "
    "and each asset type, the net contracts held on three consecutive trading days (oldest -> newest) "
    "plus the change between days. Net = Long - Short; positive = long bias, negative = short bias.\n"
    "2) An 'Option Chain S/R' block with Max Pain, PCR (Put/Call OI), highest Put OI strike (support), "
    "highest Call OI strike (resistance), and top OI buildup.\n"
    "3) Optional recent news / sentiment notes.\n"
    "Your job: write a clear, easy-to-understand analysis for a regular trader that covers:\n"
    "(1) Overall market sentiment in plain language.\n"
    "(2) FII / smart-money bias and what it implies.\n"
    "(3) Any divergence between smart money (FII/Pro) and retail (Client).\n"
    "(4) Nifty SUPPORT and RESISTANCE levels derived from the option chain (quote the actual strike numbers).\n"
    "(5) Tomorrow's probable Nifty direction with an explicit BULLISH % vs BEARISH % probability and a "
    "short, simple explanation a beginner can follow.\n"
    "(6) Key risks to the view.\n"
    "Be specific, reference the actual numbers, and keep it concise and jargon-light."
)


def build_user_prompt(
    net_table_text, news_text, prediction_text=None, option_chain_text=None
):
    parts = []
    parts.append(
        "Below is the Net Position Comparison table (oldest -> newest trading day). "
        "Each row is a participant x asset type with net contracts and day-over-day changes:\n\n"
        f"{net_table_text}"
    )
    if option_chain_text and option_chain_text.strip():
        parts.append(f"\n{option_chain_text.strip()}")
    if prediction_text:
        parts.append(f"\nRule-based model prediction for reference:\n{prediction_text}")
    if news_text and news_text.strip():
        parts.append(
            f"\nRecent news / sentiment notes provided by the user:\n{news_text.strip()}"
        )
    parts.append(
        "\nProvide the structured analysis (sentiment, FII bias, divergence, SUPPORT/RESISTANCE levels, "
        "tomorrow's BULLISH% vs BEARISH% probability with a simple explanation, and key risks)."
    )
    return "\n".join(parts)


def analyze_with_openrouter(
    api_key,
    model,
    net_table_text,
    news_text,
    prediction_text=None,
    option_chain_text=None,
):
    if not api_key or not api_key.strip():
        return None, "OpenRouter API key is missing."

    system = SYSTEM_PROMPT
    user = build_user_prompt(
        net_table_text, news_text, prediction_text, option_chain_text
    )

    payload = {
        "model": model or DEFAULT_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
        "max_tokens": 1200,
    }
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://localhost",
        "X-Title": "NSE F&O Dashboard",
    }

    try:
        resp = requests.post(OPENROUTER_URL, json=payload, headers=headers, timeout=90)
        if resp.status_code == 401:
            return None, "Authentication failed (401). Check your OpenRouter API key."
        if resp.status_code == 402:
            return (
                None,
                "Payment required (402). Add credits to your OpenRouter account.",
            )
        if resp.status_code == 429:
            return None, "Rate limited (429). Try again shortly."
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return text, None
    except requests.exceptions.Timeout:
        return None, "Request timed out (90s). Try a smaller model or retry."
    except requests.exceptions.RequestException as e:
        return None, f"Request error: {e}"
    except (KeyError, IndexError, ValueError) as e:
        return None, f"Unexpected response format: {e}"

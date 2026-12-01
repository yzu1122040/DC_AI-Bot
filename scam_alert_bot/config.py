import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from .risk import RiskAnalyzer


def load_environment() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(env_path, interpolate=False)


def load_config() -> tuple[str, int]:
    load_environment()

    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("請在專案根目錄的 .env 填入 DISCORD_BOT_TOKEN。")

    channel_id = os.getenv("DISCORD_TEST_CHANNEL_ID", "").strip()
    if (
        not channel_id.isascii()
        or not channel_id.isdecimal()
        or len(channel_id) > 20
        or not 0 < int(channel_id) < 2**64
    ):
        raise ValueError("請在 .env 填入有效的 DISCORD_TEST_CHANNEL_ID。")

    return token, int(channel_id)


def load_risk_analyzer() -> RiskAnalyzer | None:
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    if not api_key and not model:
        return None
    if not api_key or not model:
        raise ValueError("請在 .env 同時填入 LLM_API_KEY 和 LLM_MODEL。")

    url = os.getenv("LLM_CHAT_COMPLETIONS_URL", "").strip()
    url = url or "https://api.openai.com/v1/chat/completions"
    try:
        target = urlsplit(url)
        valid = target.scheme == "https" and target.hostname and target.username is None
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("LLM_CHAT_COMPLETIONS_URL 必須是有效的 HTTPS 網址。")
    return RiskAnalyzer(api_key=api_key, model=model, url=url)

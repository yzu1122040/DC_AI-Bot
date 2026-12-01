import discord

from .client import ScamAlertClient
from .config import load_config, load_risk_analyzer
from .storage import AlertStore


def main() -> None:
    try:
        token, test_channel_id = load_config()
        analyzer = load_risk_analyzer()
        store = AlertStore.from_env()
    except ValueError as error:
        raise SystemExit(str(error)) from None

    try:
        ScamAlertClient(test_channel_id, analyzer, store).run(token)
    except discord.LoginFailure:
        raise SystemExit("Discord 登入失敗。請檢查 .env 裡的 Bot Token。") from None
    except discord.PrivilegedIntentsRequired:
        raise SystemExit("請在 Discord Developer Portal 啟用 Message Content Intent。") from None


if __name__ == "__main__":
    main()

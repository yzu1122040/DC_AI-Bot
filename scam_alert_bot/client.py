import asyncio
import logging
from collections import deque
from time import monotonic

import discord
from mysql.connector import Error as MySQLError

from .risk import RiskAnalyzer, WARNING_LABELS
from .storage import AlertStore


logger = logging.getLogger(__name__)
CONTEXT_SIZE = 8
CONTEXT_AGE_SECONDS = 300
WARNING_COOLDOWN_SECONDS = 300
MAX_PENDING_ANALYSES = 10


class ScamAlertClient(discord.Client):
    def __init__(self, test_channel_id: int, analyzer: RiskAnalyzer | None = None,
                 store: AlertStore | None = None) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.guild_messages = True
        intents.message_content = True
        super().__init__(
            intents=intents,
            allowed_mentions=discord.AllowedMentions.none(),
            max_messages=None,
        )
        self.test_channel_id = test_channel_id
        self.analyzer = analyzer
        self.store = store
        self.recent_messages = deque(maxlen=CONTEXT_SIZE)
        self.recent_warnings: dict[tuple[int, str], float] = {}
        self.analysis_lock = asyncio.Lock()
        self.pending_analyses = 0

    async def on_ready(self) -> None:
        logger.info("Bot 已上線：%s", self.user)
        logger.info("AI 風險判讀：%s", "已啟用" if self.analyzer else "未設定")
        channel = self.get_channel(self.test_channel_id)
        if not isinstance(channel, discord.TextChannel):
            logger.warning("找不到測試文字頻道。請確認頻道 ID 及 Bot 的檢視頻道權限。")
            return

        permissions = channel.permissions_for(channel.guild.me)
        if not (
            permissions.view_channel
            and permissions.send_messages
            and permissions.read_message_history
        ):
            logger.warning("請確認測試頻道的檢視、傳送及讀取訊息歷史權限。")

    async def on_message(self, message: discord.Message) -> None:
        if message.guild is None or message.channel.id != self.test_channel_id:
            return
        if message.author.bot or message.webhook_id is not None:
            return

        logger.info("收到測試頻道訊息（ID：%s）", message.id)
        content = message.content.strip()
        if content.casefold() == "!ping":
            await message.reply("Pong！Bot 已收到測試訊息。", mention_author=False)
            return
        if not content or self.analyzer is None:
            return

        now = monotonic()
        while self.recent_messages and now - self.recent_messages[0][0] >= CONTEXT_AGE_SECONDS:
            self.recent_messages.popleft()
        previous = [(author_id, text) for _, author_id, text in self.recent_messages]
        self.recent_messages.append((now, message.author.id, content))

        if self.pending_analyses >= MAX_PENDING_ANALYSES:
            logger.warning("判讀待處理訊息已滿，略過本次判讀")
            return

        # 同一請求內用代號區分說話者，避免傳送 Discord 帳號 ID。
        speakers = {message.author.id: 1}
        history = [
            {"speaker": speakers.setdefault(author_id, len(speakers) + 1), "text": text}
            for author_id, text in previous
        ]
        current = {"speaker": 1, "text": content}
        self.pending_analyses += 1
        try:
            async with self.analysis_lock:
                if monotonic() - now >= CONTEXT_AGE_SECONDS:
                    return
                category = await self.analyzer.classify(history, current)
                if category is None:
                    return
                await self.warn_once(message, category)
        finally:
            self.pending_analyses -= 1

    async def warn_once(self, message: discord.Message, category: str) -> None:
        now = monotonic()
        self.recent_warnings = {
            key: expires for key, expires in self.recent_warnings.items() if expires > now
        }
        key = (message.author.id, category)
        if key in self.recent_warnings:
            return

        warning = await message.reply(
            f"⚠️ 防詐提醒：{WARNING_LABELS[category]}。請先透過官方管道查證。",
            mention_author=False,
        )
        self.recent_warnings[key] = monotonic() + WARNING_COOLDOWN_SECONDS
        if self.store is not None:
            try:
                await asyncio.to_thread(
                    self.store.record, warning.id, message.guild.id, message.channel.id,
                    message.id, category, warning.created_at,
                )
            except MySQLError as error:
                logger.error("警告已發送，但未能寫入 MySQL（錯誤代碼 %s）", error.errno)

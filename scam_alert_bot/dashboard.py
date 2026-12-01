from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from mysql.connector import Error as MySQLError

from .config import load_environment
from .risk import WARNING_LABELS
from .storage import AlertStore


def parse_time_bound(value: str | None) -> datetime | None:
    if value is None:
        return None
    bound = datetime.fromisoformat(value)
    if bound.tzinfo is None:
        raise ValueError("Missing timezone")
    utc = bound.astimezone(timezone.utc).replace(tzinfo=None)
    if utc.year < 1000:
        raise ValueError("Date outside MySQL DATETIME range")
    return utc


def create_app(store: AlertStore | None = None) -> Flask:
    load_environment()
    if store is None:
        store = AlertStore.from_env()
    frontend = Path(__file__).resolve().parents[1] / "dashboard" / "dist"
    app = Flask(__name__, static_folder=str(frontend / "assets"), static_url_path="/assets")

    @app.get("/")
    def index():
        if not (frontend / "index.html").is_file():
            return "請依 README 的指令建置 React 頁面。", 503
        return send_from_directory(frontend, "index.html")

    @app.get("/api/categories")
    def categories():
        return jsonify(WARNING_LABELS)

    @app.get("/api/alerts")
    def alerts():
        category = request.args.get("category")
        try:
            page = int(request.args.get("page", "1"))
        except ValueError:
            return jsonify(error="頁碼必須是整數。"), 400
        if not 1 <= page <= 10000 or (category is not None and category not in WARNING_LABELS):
            return jsonify(error="頁碼或分類不合法。"), 400
        try:
            start = parse_time_bound(request.args.get("start"))
            before = parse_time_bound(request.args.get("before"))
        except (ValueError, OverflowError):
            return jsonify(error="請提供包含時區的有效日期時間。"), 400
        if start is not None and before is not None and start >= before:
            return jsonify(error="開始時間必須早於結束範圍的上限。"), 400
        if store is None:
            return jsonify(error="請先設定 MySQL 連線。"), 503

        page_size = 20
        try:
            rows = store.list_alerts(
                category, page_size + 1, (page - 1) * page_size, start=start, before=before
            )
        except MySQLError as error:
            app.logger.error("MySQL 查詢失敗（錯誤代碼 %s）", error.errno)
            return jsonify(error="無法讀取警示紀錄，請確認 MySQL 已啟動並完成初始化。"), 503
        return jsonify(items=rows[:page_size], page=page, hasNext=len(rows) > page_size)

    @app.cli.command("init-db")
    def init_db():
        if store is None:
            raise SystemExit("請先在 .env 設定 MYSQL_PASSWORD。")
        try:
            store.initialize()
        except MySQLError as error:
            raise SystemExit(f"MySQL 初始化失敗（錯誤代碼 {error.errno}）") from None
        print("警示資料表已就緒。")

    return app

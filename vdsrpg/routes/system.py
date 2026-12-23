"""Статика, webhook, служебные ручки."""
from flask import (
    jsonify, request, send_from_directory,
)
from .. import (
    config, tgapi, bot, data as D,
)
from ..bot import (
    handle_update,
)
from .core import (
    WEBAPP_DIR, app,
)


# ---------------------------------------------------------------------------
# Статика мини-аппа
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    # Отдаём мини-апп напрямую (без redirect — в WebView Telegram redirect иногда не срабатывает)
    return send_from_directory(WEBAPP_DIR, "index.html")


@app.get("/app/")
def webapp_index():
    return send_from_directory(WEBAPP_DIR, "index.html")


@app.get("/app/<path:path>")
def webapp_static(path):
    return send_from_directory(WEBAPP_DIR, path)


# ---------------------------------------------------------------------------
# Webhook Telegram
# ---------------------------------------------------------------------------
@app.post("/webhook")
def webhook():
    try:
        update = request.get_json(force=True, silent=True) or {}
        app.logger.info("update: %s", str(update)[:500])
        handle_update(update)
    except Exception as e:  # не роняем webhook
        app.logger.exception("webhook error: %s", e)
    return jsonify({"ok": True})


@app.get("/webhookinfo")
def webhook_info():
    """Диагностика webhook: GET /webhookinfo?secret=<SETUP_SECRET>
    Покажет, зарегистрирован ли webhook и последнюю ошибку от Telegram."""
    if request.args.get("secret") != config.SETUP_SECRET:
        return jsonify({"ok": False, "error": "bad secret"}), 403
    try:
        info = tgapi.get_webhook_info(config.BOT_TOKEN)
    except tgapi.TgApiError as e:
        return jsonify({"ok": False, "error": str(e)}), 502
    return jsonify({"ok": True, "webhook": info})


@app.get("/setup")
def setup():
    """Установить webhook и команды бота. Вызвать один раз после деплоя:
    GET /setup?secret=<SETUP_SECRET>
    """
    if request.args.get("secret") != config.SETUP_SECRET:
        return jsonify({"ok": False, "error": "bad secret"}), 403
    from .. import tgapi
    url = config.PUBLIC_URL + "/webhook"
    tgapi.set_webhook(config.BOT_TOKEN, url)
    tgapi.set_my_commands(config.BOT_TOKEN, bot.COMMANDS)
    me = tgapi.get_me(config.BOT_TOKEN)
    return jsonify({"ok": True, "webhook": url, "bot": me.get("username")})


@app.get("/api/meta")
def api_meta():
    """Константы игры для фронтенда (без авторизации)."""
    return jsonify({
        "ok": True,
        "aff_cycles": D.AFF_CYCLES, "cycle_names": D.CYCLE_NAMES, "meta_cycle": D.META_CYCLE,
        "characters": D.CHARACTERS, "start_character": D.START_CHARACTER,
        "milestones": D.MILESTONES, "slot_names": D.SLOT_NAMES,
        "chances": D.BASE_CHANCES, "chance_names": D.CHANCE_NAMES,
        "pack_cost": D.PACK_COST, "materials": D.MATERIALS,
        "chances_from_round": D.CHANCES_FROM_ROUND,
    })


@app.get("/health")
def health():
    return jsonify({"ok": True, "service": "VDS RPG : Между Мирами"})

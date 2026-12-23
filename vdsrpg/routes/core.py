"""Общее: Flask-приложение и проверки доступа."""
import os
from flask import (
    Flask, jsonify, request,
)
from .. import (
    config, engine, data as D,
)
from ..security import (
    parse_user,
)
from ..store import (
    get_player, save_player, get_flag,
)


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


WEBAPP_DIR = os.path.join(BASE_DIR, "webapp")


app = Flask(__name__, static_folder=None)


# ---------------------------------------------------------------------------
# Авторизация мини-аппа
# ---------------------------------------------------------------------------
def _auth_player():
    """Вернуть (player, error_response)."""
    body = request.get_json(force=True, silent=True) or {}
    init_data = body.get("initData", "")
    user = parse_user(init_data, config.BOT_TOKEN, allow_unsafe=config.ALLOW_UNSAFE_INIT)
    if not user:
        return None, (jsonify({"ok": False, "error": "auth failed"}), 401)
    tg_id = int(user["id"])
    name = user.get("first_name") or user.get("username") or "Тень"
    player = get_player(config.DB_PATH, tg_id)
    if player is None:
        player = engine.new_player(tg_id, name)
        engine.add_character(player, D.START_CHARACTER)
        save_player(config.DB_PATH, tg_id, player)
    return player, None


def _save(player):
    save_player(config.DB_PATH, player["tg_id"], player)


def api_ok(payload=None):
    out = {"ok": True}
    if payload:
        out.update(payload)
    return jsonify(out)


def maintenance_on() -> bool:
    return get_flag(config.DB_PATH, "maintenance", False)


def _maintenance_err(player=None):
    """Если включён техперерыв — вернуть ответ-ошибку для игровых действий.
    Админы (ADMIN_IDS) проходят всегда — чтобы могли тестить и искать баги."""
    if player and player["tg_id"] in config.ADMIN_IDS:
        return None
    if maintenance_on():
        return jsonify({"ok": False, "error": "[[tools]] ТЕХ ПЕРЕРЫВ — игра временно недоступна. Загляните позже!", "maintenance": True})
    return None

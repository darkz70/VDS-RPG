"""Вход, регистрация, профиль игрока."""
import re
from flask import (
    jsonify, request,
)
from .. import (
    config, engine, data as D,
)
from ..store import (
    name_taken, redeem_promo,
)
from .core import (
    _auth_player, _maintenance_err, _save, api_ok, app, maintenance_on,
)


# ---------------------------------------------------------------------------
# API игры
# ---------------------------------------------------------------------------
@app.post("/api/auth")
def api_auth():
    player, err = _auth_player()
    if err:
        return err
    _save(player)
    return api_ok({"state": engine.public_state(player), "admin": player["tg_id"] in config.ADMIN_IDS,
                   "maintenance": maintenance_on()})


@app.post("/api/state")
def api_state():
    player, err = _auth_player()
    if err:
        return err
    return api_ok({"state": engine.public_state(player), "admin": player["tg_id"] in config.ADMIN_IDS,
                   "maintenance": maintenance_on()})


NAME_RE = re.compile(r"^[\w\- ]{3,16}$", re.UNICODE)


@app.post("/api/register")
def api_register():
    """Первый заход: выбрать никнейм раз и навсегда (уникальный)."""
    player, err = _auth_player()
    if err:
        return err
    if player.get("registered", True):
        return jsonify({"ok": False, "error": "Имя уже выбрано и не может быть изменено"}), 400
    body = request.get_json(force=True, silent=True) or {}
    name = str(body.get("name", "")).strip()
    if not NAME_RE.match(name):
        return jsonify({"ok": False, "error": "Ник: 3–16 символов (буквы, цифры, '-', '_', пробел)"}), 400
    if name_taken(config.DB_PATH, name, exclude_tg_id=player["tg_id"]):
        return jsonify({"ok": False, "error": "Этот ник уже занят — выбери другой"}), 409
    player["name"] = name
    player["registered"] = True
    _save(player)
    return api_ok({"name": name, "state": engine.public_state(player)})


@app.post("/api/promo")
def api_promo():
    """Использовать промокод."""
    player, err = _auth_player()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    code = str(body.get("code", "")).strip()
    if not code:
        return jsonify({"ok": False, "error": "Введите промокод"}), 400
    ok, res = redeem_promo(config.DB_PATH, code, player["tg_id"])
    if not ok:
        return jsonify({"ok": False, "error": res}), 400
    reward = res
    player["darkness"] += int(reward.get("darkness", 0))
    player["egez"] += int(reward.get("egez", 0))
    player["scrolls"] += int(reward.get("scrolls", 0))
    if reward.get("character"):
        engine.add_character(player, str(reward["character"]))
    _save(player)
    return api_ok({"reward": reward, "state": engine.public_state(player)})


@app.post("/api/player/rename")
def api_rename():
    player, err = _auth_player()
    if err:
        return err
    if player.get("registered", True):
        return jsonify({"ok": False, "error": "Имя выбрано при первом заходе и не меняется"}), 400
    body = request.get_json(force=True, silent=True) or {}
    name = str(body.get("name", "")).strip()[:24]
    if not name:
        return jsonify({"ok": False, "error": "Имя не может быть пустым"}), 400
    player["name"] = name
    _save(player)
    return api_ok({"name": name})


@app.post("/api/player/allocate")
def api_allocate():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.allocate_point(player, body.get("chance", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/player/pet")
def api_pet():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    name = str(body.get("name", "")).strip()[:24] or player["pet"]["name"]
    player["pet"]["name"] = name
    player["max_hp"] = engine.player_max_hp(player)
    player["hp"] = min(player["hp"], player["max_hp"])
    _save(player)
    return api_ok({"pet": player["pet"], "max_hp": player["max_hp"]})


@app.post("/api/profile/customize")
def api_profile_customize():
    player, err = _auth_player()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    prof = player.setdefault("profile", {"icon": "[[moon]]", "frame": "none", "title": "Новичок", "bg": "default"})
    if "icon" in body:
        icon = body["icon"]
        if isinstance(icon, str):
            icon = D.LEGACY_PROFILE_ICONS.get(icon, icon)
        if icon not in D.PROFILE_ICONS:
            return jsonify({"ok": False, "error": "Недопустимая иконка"}), 400
        prof["icon"] = icon
    if "frame" in body:
        keys = [f["key"] for f in D.PROFILE_FRAMES]
        if body["frame"] not in keys:
            return jsonify({"ok": False, "error": "Недопустимая рамка"}), 400
        prof["frame"] = body["frame"]
    if "title" in body:
        if body["title"] not in D.PROFILE_TITLES:
            return jsonify({"ok": False, "error": "Недопустимый титул"}), 400
        prof["title"] = body["title"]
    if "bg" in body:
        keys = [b["key"] for b in D.PROFILE_BACKGROUNDS]
        if body["bg"] not in keys:
            return jsonify({"ok": False, "error": "Недопустимый фон"}), 400
        prof["bg"] = body["bg"]
    _save(player)
    return api_ok({"profile": prof, "state": engine.public_state(player)})

"""Админ-панель."""
from flask import (
    jsonify, request,
)
from .. import (
    config, engine, tgapi, data as D,
)
from ..store import (
    get_player, save_player, list_players, delete_player, set_flag, create_promo, list_promos, delete_promo,
)
from .core import (
    _auth_player, api_ok, app, maintenance_on,
)


# ---------------------------------------------------------------------------
# Админ-панель (только для ID из ADMIN_IDS; проверка — по валидированному initData)
# ---------------------------------------------------------------------------
def _auth_admin():
    player, err = _auth_player()
    if err:
        return None, err
    if player["tg_id"] not in config.ADMIN_IDS:
        return None, (jsonify({"ok": False, "error": "[[no]] нет доступа"}), 403)
    return player, None


@app.post("/api/admin/players")
def admin_players():
    _, err = _auth_admin()
    if err:
        return err
    players = list_players(config.DB_PATH)
    return api_ok({"players": players, "total": len(players), "admin_ids": sorted(config.ADMIN_IDS),
                   "maintenance": maintenance_on(), "promos": list_promos(config.DB_PATH)})


@app.post("/api/admin/player")
def admin_player():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    target = get_player(config.DB_PATH, int(body.get("tg_id", 0)))
    if not target:
        return jsonify({"ok": False, "error": "Игрок не найден"}), 404
    return api_ok({"state": engine.public_state(target)})


@app.post("/api/admin/give")
def admin_give():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    target = get_player(config.DB_PATH, int(body.get("tg_id", 0)))
    if not target:
        return jsonify({"ok": False, "error": "Игрок не найден"}), 404
    for field in ("darkness", "egez", "scrolls"):
        val = int(body.get(field, 0) or 0)
        if val:
            target[field] = target.get(field, 0) + val
    exp = int(body.get("exp", 0) or 0)
    if exp:
        target["exp"] += exp
        while target["exp"] >= D.exp_needed(target["level"]) and target["level"] < 100:
            target["exp"] -= D.exp_needed(target["level"])
            target["level"] += 1
            target["pending_points"] += 1
            target["max_hp"] = engine.player_max_hp(target)
            target["hp"] = target["max_hp"]
    if body.get("character"):
        engine.add_character(target, str(body["character"]))
    save_player(config.DB_PATH, target["tg_id"], target)
    return api_ok({"state": engine.public_state(target)})


@app.post("/api/admin/reset")
def admin_reset():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    tg_id = int(body.get("tg_id", 0))
    delete_player(config.DB_PATH, tg_id)
    return api_ok({"reset": tg_id})


@app.post("/api/admin/broadcast")
def admin_broadcast():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    text = str(body.get("text", "")).strip()
    if not text:
        return jsonify({"ok": False, "error": "Пустое сообщение"}), 400
    if not config.BOT_TOKEN:
        return jsonify({"ok": False, "error": "BOT_TOKEN не задан"}), 400
    sent, failed = 0, 0
    for p in list_players(config.DB_PATH):
        try:
            tgapi.send_message(config.BOT_TOKEN, p["tg_id"], f"<b>VDS RPG</b>: {text}")
            sent += 1
        except tgapi.TgApiError:
            failed += 1
    return api_ok({"sent": sent, "failed": failed})


@app.post("/api/admin/maintenance")
def admin_maintenance():
    """Включить/выключить техперерыв (кнопка админа)."""
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    on = bool(body.get("on", False))
    set_flag(config.DB_PATH, "maintenance", on)
    return api_ok({"maintenance": on})


@app.post("/api/admin/promo/create")
def admin_promo_create():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    code = str(body.get("code", "")).strip().upper()
    if not code:
        return jsonify({"ok": False, "error": "Нужен код"}), 400
    reward = {
        "darkness": int(body.get("darkness", 0) or 0),
        "egez": int(body.get("egez", 0) or 0),
        "scrolls": int(body.get("scrolls", 0) or 0),
        "character": str(body.get("character", "")).strip() or None,
    }
    max_uses = int(body.get("max_uses", 1) or 1)
    create_promo(config.DB_PATH, code, reward, max_uses)
    return api_ok({"code": code, "reward": reward, "max_uses": max_uses})


@app.post("/api/admin/promo/delete")
def admin_promo_delete():
    _, err = _auth_admin()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    delete_promo(config.DB_PATH, str(body.get("code", "")))
    return api_ok({"deleted": str(body.get("code", "")).upper()})

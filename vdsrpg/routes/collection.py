"""Персонажи, снаряжение, колоды, зелья."""
import time
from flask import (
    jsonify, request,
)
from .. import (
    engine, data as D,
)
from .core import (
    _auth_player, _maintenance_err, _save, api_ok, app,
)


@app.post("/api/character/upgrade_cost")
def api_upgrade_cost():
    player, err = _auth_player()
    if err:
        return err
    body = request.get_json(force=True, silent=True) or {}
    char = next((c for c in player["characters"] if c["id"] == body.get("char_id", "")), None)
    if not char:
        return jsonify({"ok": False, "error": "Персонаж не найден"}), 404
    if char["level"] >= 20:
        return api_ok({"cost": D.EVO_COST_DARKNESS, "evo": True})
    return api_ok({"cost": engine.upgrade_cost(char, char["level"] + 1), "evo": False})


@app.post("/api/character/upgrade")
def api_upgrade():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.upgrade_character(player, body.get("char_id", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/character/evolve")
def api_evolve():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.evolve_character(player, body.get("char_id", ""), body.get("bonus_aff"))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/character/team")
def api_team():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.set_team(player, body.get("char_ids", []))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/equip")
def api_equip():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.equip(player, body.get("char_id", ""), body.get("item_id", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/unequip")
def api_unequip():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.unequip(player, body.get("char_id", ""), body.get("slot", ""), body.get("index"))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/loot")
def api_loot():
    """Выдать лут (например, награду вне боя)."""
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    engine.add_loot(player, 1)
    _save(player)
    return api_ok({"items": player["items"]})


@app.post("/api/gacha/open")
def api_gacha():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    if body.get("dry"):
        return api_ok({"cost": D.PACK_COST})
    times = min(int(body.get("times", 1) or 1), 10)
    free = bool(body.get("free"))
    all_res, chars, last_err = [], [], None
    dups, dup_gain = [], 0
    for i in range(times):
        is_free = free and i == 0
        r = engine.open_pack(player, free=is_free)
        if not r.get("ok"):
            last_err = r.get("error")
            if i == 0 and not all_res:
                return jsonify(r), 400
            break
        all_res.append(r)
        if r.get("character"):
            chars.append(r["character"])
        if r.get("duplicate"):
            dups.append(r.get("name", ""))
            dup_gain += int(r.get("egez_gain", 0))
    if all_res:
        _save(player)
    if times > 1:
        return api_ok({"characters": chars, "count": len(all_res),
                       "duplicates": dups, "dup_egez": dup_gain, "last_error": last_err,
                       "state": engine.public_state(player)})
    out = all_res[0] if all_res else {"ok": False, "error": last_err or "Не хватает Э Gez"}
    if all_res:
        out["state"] = engine.public_state(player)
    return jsonify(out), (200 if all_res else 400)


@app.post("/api/brewing")
def api_brewing():
    player, err = _auth_player()
    if err:
        return err
    return api_ok({
        "potions": D.POTIONS,
        "brews": player["brews"],
        "potions_ready": player["potions"],
        "materials": player["materials"],
        "now": int(time.time()),
    })


@app.post("/api/brew/start")
def api_brew_start():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.start_brew(player, body.get("potion_id", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/brew/claim")
def api_brew_claim():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.claim_brew(player, body.get("brew_id", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)


@app.post("/api/potion/use")
def api_potion_use():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    res = engine.use_potion(player, body.get("potion_id", ""))
    if res.get("ok"):
        _save(player)
    return jsonify(res)

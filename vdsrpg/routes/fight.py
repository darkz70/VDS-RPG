"""Кампания, бои, разломы, ранкед."""
from flask import (
    jsonify, request,
)
from .. import (
    config, engine, data as D,
)
from ..store import (
    find_ranked_opponent, count_ranked_opponents,
)
from .core import (
    _auth_player, _maintenance_err, _save, api_ok, app,
)


@app.post("/api/campaign")
def api_campaign():
    player, err = _auth_player()
    if err:
        return err
    chapters = []
    for ch in range(1, D.MAX_CHAPTERS + 1):
        locs = []
        for loc in D.gen_locations(ch):
            key = f"{ch}:{loc['n']}"
            clears = player["progress"].get(key, 0)
            locs.append({
                "n": loc["n"], "mobs": loc["mobs"], "theme": loc["theme"]["name"],
                "theme_id": loc["theme"]["id"], "theme_desc": loc["theme"]["desc"], "darkness": loc["darkness"],
                "is_boss": loc["is_boss"], "materials": loc["materials"],
                "clears": clears,
                # Локации внутри главы проходятся по порядку
                "locked": loc["n"] > 1 and player["progress"].get(f"{ch}:{loc['n'] - 1}", 0) == 0,
            })
        unlocked = engine.chapter_unlocked(player, ch)
        chapters.append({"chapter": ch, "name": D.CHAPTER_NAMES.get(ch, f"Глава {ch}"),
                         "mult": D.chapter_mult(ch), "locations": locs, "unlocked": unlocked})
    return api_ok({"chapters": chapters, "max_chapter": D.MAX_CHAPTERS})


@app.post("/api/battle")
def api_battle():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    chapter = int(body.get("chapter", 1))
    loc = int(body.get("loc", 1))
    # Главы проходятся по очереди: нужен босс предыдущей главы (lock'и — для всех)
    if chapter > 1 and player["progress"].get(f"{chapter - 1}:{D.LOCS_PER_CHAPTER}", 0) == 0:
        return jsonify({"ok": False, "error": f"Глава {chapter} закрыта — сначала пройдите босса главы {chapter - 1} (локация {D.LOCS_PER_CHAPTER})"})
    if loc > 1 and player["progress"].get(f"{chapter}:{loc - 1}", 0) == 0:
        return jsonify({"ok": False, "error": f"Локация {loc} закрыта — сначала пройдите локацию {loc - 1}"})
    res = engine.battle(player, chapter, loc)
    if res.get("ok"):
        _save(player)
    return jsonify(res)


def _battle_lock_check(player, chapter, loc):
    """Те же lock'и прогрессии, что в /api/battle — для всех игроков."""
    if chapter > 1 and player["progress"].get(f"{chapter - 1}:{D.LOCS_PER_CHAPTER}", 0) == 0:
        return jsonify({"ok": False, "error": f"Глава {chapter} закрыта — сначала пройдите босса главы {chapter - 1} (локация {D.LOCS_PER_CHAPTER})"})
    if loc > 1 and player["progress"].get(f"{chapter}:{loc - 1}", 0) == 0:
        return jsonify({"ok": False, "error": f"Локация {loc} закрыта — сначала пройдите локацию {loc - 1}"})
    return None


@app.post("/api/battle/start")
def api_battle_start():
    """Начать ПОШАГОВЫЙ бой (реальная боёвка, не заглушка)."""
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    chapter = int(body.get("chapter", 1))
    loc = int(body.get("loc", 1))
    lock = _battle_lock_check(player, chapter, loc)
    if lock:
        return lock
    r = engine.start_battle(player, chapter, loc)
    if not r.get("ok"):
        return jsonify(r), 400
    _save(player)
    return api_ok({"battle": r["battle"], "state": engine.public_state(player)})


@app.post("/api/rifts/status")
def api_rifts_status():
    player, err = _auth_player()
    if err:
        return err
    rifts = engine.rift_today(player)
    _save(player)
    session = player.get("battle_session")
    return api_ok({
        "rifts": {"date": rifts["date"], "closed": rifts["closed"]},
        "per_day": D.RIFTS_PER_DAY,
        "unlocked_chapters": engine.unlocked_chapters(player),
        "pending": bool(rifts.get("pending")),
        "active_battle": bool(session and session.get("mode") == "rift"),
        "other_battle": bool(session and session.get("mode") != "rift"),
    })


@app.post("/api/rifts/start")
def api_rifts_start():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    r = engine.start_rift_battle(player)
    if not r.get("ok"):
        return jsonify(r), 400
    _save(player)
    return api_ok({"battle": r["battle"], "state": engine.public_state(player), "resumed": r.get("resumed", False)})


@app.post("/api/rifts/close")
def api_rifts_close():
    # Старый клиентский вызов больше не выдаёт награды без боя.
    return jsonify({"ok": False, "error": "Разлом закрывается только победой в бою — начните бой в разломе"}), 400


@app.post("/api/ranked/online")
def api_ranked_online():
    player, err = _auth_player()
    if err:
        return err
    return api_ok({"count": count_ranked_opponents(config.DB_PATH, player["tg_id"])})


@app.post("/api/ranked/start")
def api_ranked_start():
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    # подбор реального соперника по близкому MMR
    my_mmr = player.get("ranked", {}).get("mmr", D.RANK_START_MMR)
    opp = find_ranked_opponent(config.DB_PATH, player["tg_id"], my_mmr, 200)
    body = request.get_json(silent=True) or {}
    bans = body.get("bans") or []
    r = engine.ranked_start(player, opponent=opp, bans=bans)
    if not r.get("ok"):
        return jsonify(r), 400
    _save(player)
    return api_ok(r)


@app.post("/api/battle/abandon")
def api_battle_abandon():
    player, err = _auth_player()
    if err:
        return err
    sess = player.get("battle_session")
    if not sess:
        return jsonify({"ok": False, "error": "Нет активного боя"}), 400
    if sess.get("ranked"):
        engine._apply_ranked_lose(player, sess, abandoned=True)
        player["battle_session"] = None
        _save(player)
        return api_ok({"abandoned": True, "ban_min": 30, "state": engine.public_state(player)})
    player["battle_session"] = None
    _save(player)
    return api_ok({"abandoned": True, "state": engine.public_state(player)})


@app.post("/api/battle/turn")
def api_battle_turn():
    """Сделать один ход в пошаговом бою: actions = [{char_id, type: attack|defend, target: enemy_idx}]."""
    player, err = _auth_player()
    if err:
        return err
    m = _maintenance_err(player)
    if m:
        return m
    body = request.get_json(force=True, silent=True) or {}
    r = engine.battle_turn(player, body.get("actions") or [])
    if r.get("ok"):
        _save(player)
    else:
        return jsonify(r), 400
    out = {"ok": True, "battle": r["battle"]}
    if r["battle"]["over"]:
        out["rewards"] = r.get("rewards")
        out["levelups"] = r.get("levelups", [])
        out["state"] = engine.public_state(player)
    return jsonify(out)

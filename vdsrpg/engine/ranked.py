"""Ранкед."""
import random
import time

from .. import data as D
from .session import _sess_public
from .hero import char_damage, char_stats, team_size


RANK_BOT_NAMES = ["Тень Арены", "Зеркальный Воин", "Эхо Чемпиона", "Двойник", "Фантом Ранга"]


def rank_for_mmr(mmr: int) -> dict:
    r = D.RANKS[0]
    for rk in D.RANKS:
        if mmr >= rk["min"]:
            r = rk
    return r


def ranked_start(player: dict, opponent: dict | None = None, bans: list | None = None) -> dict:
    """Начать ранговый бой. Если передан opponent (другой игрок) — зеркало его отряда и его ник; иначе бот."""
    if player.get("battle_session"):
        return {"ok": False, "error": "Бой уже идёт"}
    ban_until = player.get("ranked_ban_until", 0)
    if time.time() < ban_until:
        left = int((ban_until - time.time()) / 60) + 1
        return {"ok": False, "error": f"[[no]] Вы покинули бой — бан на {left} мин"}
    mmr = player.get("ranked", {}).get("mmr", D.RANK_START_MMR)
    rk = rank_for_mmr(mmr)
    rule = D.RANK_RULES.get(rk["key"], {})
    need_chars = rule.get("req_chars", 0)
    need_lvl = rule.get("req_lvl", 0)
    if need_chars:
        strong = [c for c in player["characters"] if c.get("level", 1) >= need_lvl]
        if len(strong) < need_chars:
            return {"ok": False, "error": f"Для лиги «{rk['group']}» нужно {need_chars} персонажей {need_lvl}+ ур. (у вас {len(strong)})"}
    size = team_size(player)
    team_ids = player["team"][:size]
    if not team_ids:
        return {"ok": False, "error": "В команде нет персонажей"}
    chars = {c["id"]: c for c in player["characters"]}
    fighters = []
    for cid in team_ids:
        c = chars[cid]
        st = char_stats(c, player)
        fighters.append({
            "kind": "player", "ref": c, "char_id": cid, "name": c["name"], "stats": st,
            "hp": st["hp"], "max_hp": st["hp"], "def": st["def"], "max_def": st["def"],
            "affs": list(c["affinities"]), "dmg_type": c["dmg_type"],
            "level": c["level"], "evo": c["evo"], "defending": False,
        })
    mmr = player.get("ranked", {}).get("mmr", D.RANK_START_MMR)
    opp_name = None
    enemies = []
    if opponent and opponent.get("characters"):
        opp_chars = {c["id"]: c for c in opponent["characters"]}
        opp_team = opponent.get("team", [])[:team_size(opponent)]
        opp_name = opponent.get("name", "Соперник")
        for i, cid in enumerate(opp_team):
            oc = opp_chars.get(cid)
            if not oc:
                continue
            st = char_stats(oc, opponent)
            enemies.append({
                "kind": "enemy", "idx": i,
                "name": oc["name"], "mtype": "rank",
                "hp": st["hp"], "max_hp": st["hp"], "def": st["def"], "max_def": st["def"], "dmg": char_damage(oc, st),
                "affs": list(oc["affinities"]), "exp": 0,
            })
        title = f"[[trophy]] Ранговый бой! Соперник: {opp_name}"
    else:
        bot_mult = 0.85 + min(1.15, mmr / 1500.0)
        opp_name = random.choice(RANK_BOT_NAMES)
        for i, cid in enumerate(team_ids):
            c = chars[cid]
            st = char_stats(c, player)
            enemies.append({
                "kind": "enemy", "idx": i,
                "name": opp_name, "mtype": "rank",
                "hp": int(st["hp"] * bot_mult), "max_hp": int(st["hp"] * bot_mult),
                "def": int(st["def"] * bot_mult), "max_def": int(st["def"] * bot_mult), "dmg": char_damage(c, st) * bot_mult,
                "affs": list(c["affinities"]), "exp": 0,
            })
        title = f"[[trophy]] Ранговый бой! Бот: {opp_name}"
    if bans:
        ban_set = set(str(b) for b in bans)
        enemies = [e for e in enemies if e["name"] not in ban_set]
    if not enemies:
        return {"ok": False, "error": "Соперник не найден"}
    # серия по рангу
    series = player.setdefault("ranked_series", {"key": rk["key"], "wins": 0, "games": 0})
    if series.get("key") != rk["key"]:
        series = player["ranked_series"] = {"key": rk["key"], "wins": 0, "games": 0}
    sess = {
        "chapter": 1, "loc": 1, "theme": "Ранговая арена", "ranked": True,
        "opponent": opp_name, "opponent_is_bot": not (opponent and opponent.get("characters")),
        "fighters": fighters, "enemies": enemies,
        "chances": dict(player["chances"]),
        "round": 1, "log": [title + f" · Ранг: {rk['name']} · MMR {mmr} · серия {series['wins']}/{rule.get('wins', 1)} побед"],
        "over": False, "win": None, "exp_buff": 0.0, "dark_buff": 0.0,
        "rank_key": rk["key"], "rank_rule": rule, "ban_count": rule.get("ban", 0),
    }
    player["battle_session"] = sess
    return {"ok": True, "battle": _sess_public(sess), "ban_count": rule.get("ban", 0)}


def _apply_ranked_win(player: dict, sess: dict):
    r = player.setdefault("ranked", {"mmr": D.RANK_START_MMR, "wins": 0, "losses": 0})
    rule = sess.get("rank_rule") or {}
    rng = rule.get("win", (30, 50))
    gain = random.randint(rng[0], rng[1])
    r["wins"] += 1
    r["mmr"] += gain
    egez = 20
    player["egez"] += egez
    # серия
    series = player.setdefault("ranked_series", {"key": sess.get("rank_key"), "wins": 0, "games": 0})
    series["wins"] += 1
    series["games"] += 1
    series_done = series["wins"] >= rule.get("wins", 1)
    sess["rewards"] = {"exp": 0, "darkness": 0, "materials": {}, "scroll": False, "egez": egez,
                       "rank_mmr": gain, "rank_name": rank_for_mmr(r["mmr"])["name"],
                       "series_wins": series["wins"], "series_need": rule.get("wins", 1),
                       "series_done": series_done}
    sess["levelups"] = []


def _apply_ranked_lose(player: dict, sess: dict, abandoned: bool = False):
    r = player.setdefault("ranked", {"mmr": D.RANK_START_MMR, "wins": 0, "losses": 0})
    rule = sess.get("rank_rule") or {}
    rng = rule.get("lose", (5, 10))
    loss = random.randint(rng[0], rng[1])
    r["losses"] += 1
    r["mmr"] = max(0, r["mmr"] - loss)
    series = player.setdefault("ranked_series", {"key": sess.get("rank_key"), "wins": 0, "games": 0})
    series["games"] += 1
    if abandoned:
        player["ranked_ban_until"] = time.time() + 30 * 60
    sess["rewards"] = {"exp": 0, "darkness": 0, "materials": {}, "scroll": False, "egez": 0,
                       "rank_mmr": -loss, "rank_name": rank_for_mmr(r["mmr"])["name"],
                       "series_wins": series["wins"], "series_need": rule.get("wins", 1),
                       "series_done": False, "abandoned": abandoned,
                       "ban_min": 30 if abandoned else 0}
    sess["levelups"] = []

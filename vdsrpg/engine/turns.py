"""Пошаговый бой: ход и награды за победу."""
import random
import time

from .. import data as D
from .ranked import _apply_ranked_lose, _apply_ranked_win
from .rifts import _apply_rift_win
from .auto import _roll
from .session import _sess_damage, _sess_public, _sess_unit_ref
from .hero import player_max_hp


def battle_turn(player: dict, actions: list) -> dict:
    """Один ход пошагового боя. actions: [{char_id, type: attack|defend, target: enemy_idx}]."""
    sess = player.get("battle_session")
    if not sess or sess["over"]:
        return {"ok": False, "error": "Нет активного боя"}
    acts = {a.get("char_id"): a for a in (actions or [])}
    sess["events"] = []
    alive_f = [f for f in sess["fighters"] if f["hp"] > 0]
    alive_e = [e for e in sess["enemies"] if e["hp"] > 0]
    sess["log"].append(f"— Раунд {sess['round']} —")
    # Ход игрока
    for f in alive_f:
        if not any(e["hp"] > 0 for e in sess["enemies"]):
            break
        f["defending"] = False
        a = acts.get(f["char_id"], {"type": "attack"})
        if a.get("type") == "defend":
            f["defending"] = True
            sess["log"].append(f"Р{sess['round']}: [[shield]] {f['name']} в защите")
            sess["events"].append({
                "kind": "guard", "animation": "guard",
                "attacker": _sess_unit_ref(f), "target": _sess_unit_ref(f),
                "damage": 0, "target_hp": max(0, int(f["hp"])), "blocked": True, "flags": [],
            })
            continue
        tgt = None
        for e in sess["enemies"]:
            if e["idx"] == a.get("target") and e["hp"] > 0:
                tgt = e
                break
        if tgt is None:
            tgt = random.choice([e for e in sess["enemies"] if e["hp"] > 0])
        mult = 1.0
        tag = ""
        flags = []
        if sess["round"] >= D.CHANCES_FROM_ROUND and _roll(sess["chances"]["crit"]):
            mult *= 1.5; sess["chances"]["crit"] /= 2; tag += " [[spark]] КРИТ ×1.5"; flags.append("critical")
        if f["level"] >= 10 and sess["round"] % 4 == 0:
            mult *= 2; tag += " [[tools]] Тяжёлый удар ×2"; flags.append("heavy")
        animation = "critical-slash" if "critical" in flags else ("heavy-slash" if "heavy" in flags else "slash")
        _sess_damage(sess, f, tgt, mult, tag, animation=animation, flags=flags)
        if tgt["hp"] > 0 and sess["round"] >= D.CHANCES_FROM_ROUND and _roll(sess["chances"]["combo"]):
            sess["chances"]["combo"] /= 2
            _sess_damage(sess, f, tgt, 1.0, "[[fire]] КОМБО", animation="combo-slash", flags=["combo"])
    # Ход врагов
    for e in [e for e in sess["enemies"] if e["hp"] > 0]:
        if not any(f["hp"] > 0 for f in sess["fighters"]):
            break
        tgt = random.choice([f for f in sess["fighters"] if f["hp"] > 0])
        if sess["round"] >= D.CHANCES_FROM_ROUND and _roll(sess["chances"]["dodge"]):
            sess["chances"]["dodge"] /= 2
            sess["log"].append(f"Р{sess['round']}: [[wind]] {tgt['name']} уклонился от атаки {e['name']}!")
            sess["events"].append({
                "kind": "dodge", "animation": "dodge",
                "attacker": _sess_unit_ref(e), "target": _sess_unit_ref(tgt),
                "damage": 0, "target_hp": max(0, int(tgt["hp"])), "blocked": False, "flags": [],
            })
            continue
        _sess_damage(sess, e, tgt, 1.0)
    sess["round"] += 1

    alive_f = [f for f in sess["fighters"] if f["hp"] > 0]
    alive_e = [e for e in sess["enemies"] if e["hp"] > 0]
    if not alive_e or not alive_f or sess["round"] > 41:
        sess["over"] = True
        sess["win"] = bool(alive_f) and not alive_e
        if sess.get("ranked"):
            if sess["win"]:
                _apply_ranked_win(player, sess)
            else:
                _apply_ranked_lose(player, sess)
        elif sess.get("mode") == "rift":
            if sess["win"]:
                _apply_rift_win(player, sess)
        elif sess["win"]:
            _apply_battle_win(player, sess)
    out = {"ok": True, "battle": _sess_public(sess)}
    if sess["over"]:
        out["rewards"] = sess.get("rewards")
        out["levelups"] = sess.get("levelups", [])
        player["battle_session"] = None
    return out


def _apply_battle_win(player: dict, sess: dict):
    """Награды за победу в пошаговом бою (зеркало логики battle())."""
    chapter, loc_n = sess["chapter"], sess["loc"]
    loc = D.gen_locations(chapter)[loc_n - 1]
    key = f"{chapter}:{loc_n}"
    clears = player["progress"].get(key, 0)
    replay = 1.0 if clears == 0 else (0.5 if clears == 1 else 0.0)
    player["progress"][key] = clears + 1
    base_exp = sum(e["exp"] for e in sess["enemies"])
    exp_gain = int(base_exp * D.chapter_mult(chapter) * replay * (1 + sess["exp_buff"]))
    darkness = int(loc["darkness"] * (1 + sess["dark_buff"]))
    if replay < 1:
        darkness = int(darkness * (0.5 if clears == 1 else 0.25))
    rewards = {"exp": exp_gain, "darkness": darkness, "materials": {}, "scroll": False, "egez": 0}
    if loc_n in D.MATERIAL_LOCS:
        last = player["material_cd"].get(key, 0)
        if time.time() - last >= D.MATERIAL_COOLDOWN_SEC:
            mat = random.choice(D.MATERIALS)
            player["materials"][mat] += 1
            player["material_cd"][key] = time.time()
            rewards["materials"][mat] = 1
    if loc["is_boss"]:
        ck = key
        claimed = player.setdefault("boss_scroll_claimed", [])
        if ck not in claimed:
            claimed.append(ck)
            player["scrolls"] += 1
            rewards["scroll"] = True
        rewards["egez"] = 50
        player["egez"] += 50
    if loc_n == D.LOCS_PER_CHAPTER:
        chapter_bonus = D.DARKNESS_FIRST_CHAPTER if chapter == 1 else D.DARKNESS_CHAPTER_CLEAR
        player["darkness"] += chapter_bonus
        rewards["darkness"] += chapter_bonus
        rewards["chapter_clear"] = chapter_bonus
    player["darkness"] += darkness
    player["exp"] += exp_gain
    levelups = []
    while player["exp"] >= D.exp_needed(player["level"]) and player["level"] < 100:
        player["exp"] -= D.exp_needed(player["level"])
        player["level"] += 1
        player["pending_points"] += 1
        player["max_hp"] = player_max_hp(player)
        player["hp"] = player["max_hp"]
        levelups.append(player["level"])
    for b in player["buffs"]:
        b["battles_left"] -= 1
    player["buffs"] = [b for b in player["buffs"] if b["battles_left"] > 0]
    sess["rewards"] = rewards
    sess["levelups"] = levelups

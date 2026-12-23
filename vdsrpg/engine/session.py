"""Пошаговый бой: подготовка и состояние."""
import random

from .. import data as D
from .hero import char_damage, char_stats, suppress_mult, team_size


def _battle_setup(player, chapter, loc_n):
    """Общая инициализация боя (как в battle): возвращает (loc, fighters, enemies) или (None, error)."""
    locs = D.gen_locations(chapter)
    if not (1 <= chapter <= D.MAX_CHAPTERS) or not (1 <= loc_n <= D.LOCS_PER_CHAPTER):
        return None, "Локация не найдена"
    loc = locs[loc_n - 1]
    size = team_size(player)
    team_ids = player["team"][:size]
    if not team_ids:
        return None, "В команде нет персонажей"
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
    enemies = []
    for i, m in enumerate(loc["mobs"]):
        s = D.mob_stats(m, chapter)
        enemies.append({
            "kind": "enemy", "idx": i, "name": D.mob_name(loc["theme"]["id"], m, i, len(loc["mobs"])), "mtype": m,
            "hp": s["hp"], "max_hp": s["hp"], "def": s["def"], "max_def": s["def"], "dmg": s["dmg"],
            "affs": [s["aff"]], "exp": s["exp"],
        })
    return (loc, fighters, enemies), None


def _sess_public(sess):
    return {
        "mode": sess.get("mode", "ranked" if sess.get("ranked") else "campaign"),
        "chapter": sess["chapter"], "loc": sess["loc"], "round": sess["round"],
        "rift_number": sess.get("rift_number"), "rift_sources": sess.get("rift_sources", []),
        "theme": sess["theme"], "log": sess["log"][-30:], "opponent": sess.get("opponent"), "opponent_is_bot": sess.get("opponent_is_bot"),
        "rank_key": sess.get("rank_key"), "ban_count": sess.get("ban_count", 0),
        "events": sess.get("events", []),
        "fighters": [
            {"char_id": f["char_id"], "name": f["name"], "hp": max(0, f["hp"]), "max_hp": f["max_hp"],
             "armor": max(0, round(f.get("def", 0))),
             "max_armor": max(0, round(f.get("max_def", f.get("def", 0)))),
             "level": f["level"], "defending": f["defending"]}
            for f in sess["fighters"]
        ],
        "enemies": [
            {"idx": e["idx"], "name": e["name"], "mtype": e["mtype"], "hp": max(0, e["hp"]), "max_hp": e["max_hp"],
             "armor": max(0, round(e.get("def", 0))),
             "max_armor": max(0, round(e.get("max_def", e.get("def", 0)))),
             **({"source_chapter": e["source_chapter"], "source_loc": e["source_loc"], "source_theme": e["source_theme"]}
                if "source_chapter" in e else {})}
            for e in sess["enemies"]
        ],
        "over": sess["over"], "win": sess.get("win"),
    }


def start_battle(player: dict, chapter: int, loc_n: int) -> dict:
    """Начать пошаговый бой. Сессия сохраняется в player["battle_session"]."""
    packed, err = _battle_setup(player, chapter, loc_n)
    if err:
        return {"ok": False, "error": err}
    loc, fighters, enemies = packed
    exp_buff = sum(b.get("exp_buff", 0) for b in player["buffs"])
    dark_buff = sum(b.get("darkness_buff", 0) for b in player["buffs"])
    chance_buff = sum(b.get("chances_buff", 0) for b in player["buffs"])
    chances = {k: v + chance_buff for k, v in player["chances"].items()}
    fx = loc["theme"]["fx"]
    chances["crit"] += fx.get("crit_add", 0)
    chances["dodge"] *= fx.get("dodge_mult", 1)
    chances["combo"] *= fx.get("combo_mult", 1)
    sess = {
        "chapter": chapter, "loc": loc_n, "theme": loc["theme"]["name"],
        "fighters": fighters, "enemies": enemies, "chances": chances,
        "round": 1, "log": [f"[[sword]] Бой начался: {loc['theme']['name']} — локация {loc_n}"], "events": [],
        "over": False, "win": None, "exp_buff": exp_buff, "dark_buff": dark_buff,
    }
    player["battle_session"] = sess
    return {"ok": True, "battle": _sess_public(sess)}


def _sess_unit_ref(unit):
    """Короткий стабильный адрес бойца для клиентских анимаций."""
    is_player = unit.get("kind") == "player"
    return {
        "side": "ally" if is_player else "enemy",
        "id": str(unit.get("char_id") if is_player else unit.get("idx")),
    }


def _sess_damage(sess, att, target, mult, tag="", animation="slash", flags=None):
    aff = random.choice(att["affs"])
    base = att.get("dmg")
    if base is None:
        base = char_damage(att["ref"], att["stats"])
    dmg = base * mult * random.uniform(0.9, 1.1)
    sm = suppress_mult(aff, target["affs"][0], att.get("evo", 0))
    if sess.get("mode") == "rift":
        source = target if target.get("kind") == "enemy" else att if att.get("kind") == "enemy" else None
        theme_id = source.get("source_theme_id") if source else None
        theme = next((item for item in D.THEMES if item["id"] == theme_id), None)
        fx = theme.get("fx", {}) if theme else {}
    else:
        fx = D.gen_locations(sess["chapter"])[sess["loc"] - 1]["theme"]["fx"]
    weak = fx.get("aff_weak", {}).get(aff)
    strong = fx.get("aff_strong", {}).get(aff)
    if weak:
        dmg *= weak
    if strong:
        dmg *= strong
    raw = int(round(dmg * sm))
    mitigated = max(1, raw - int(target["def"]))
    blocked = bool(target.get("defending"))
    if blocked:
        mitigated = max(1, mitigated // 2)
        tag += " [[shield]]"
    target["def"] = max(0, target["def"] - raw // 10)
    target["hp"] -= mitigated
    sess["log"].append(f"Р{sess['round']}: {att['name']} ({aff}) → {target['name']}: урон {mitigated} (HP: {max(0, target['hp'])})" + (f" {tag}" if tag else ""))
    sess.setdefault("events", []).append({
        "kind": "hit", "animation": animation,
        "attacker": _sess_unit_ref(att), "target": _sess_unit_ref(target), "affinity": aff,
        "damage": mitigated, "target_hp": max(0, int(target["hp"])),
        "blocked": blocked, "flags": list(flags or []),
    })
    return mitigated

"""Игрок, персонажи и их характеристики."""
import time
import uuid

from .. import data as D


def _profile_view(prof):
    prof = dict(prof or {"frame": "none", "title": "Новичок", "bg": "default"})
    icon = prof.get("icon")
    if isinstance(icon, str):
        prof["icon"] = D.LEGACY_PROFILE_ICONS.get(icon, icon)
    if prof.get("icon") not in D.PROFILE_ICONS:
        prof["icon"] = "[[moon]]"
    return prof


def new_player(tg_id: int, name: str) -> dict:
    return {
        "tg_id": tg_id,
        "name": name or "Безымянная Тень",
        "registered": False,    # ник выбирается один раз при первом заходе (в мини-аппе)
        "level": 1,
        "exp": 0,
        "hp": 21,               # 20 + 1 за уровень
        "max_hp": 21,
        "pet": {"name": "Теневой щенок", "bonus_hp": 5},
        "chances": dict(D.BASE_CHANCES),
        "pending_points": 0,    # очки повышения шансов за уровни
        "darkness": D.START_DARKNESS,
        "egez": D.START_EGEZ,   # валюта открытия колод
        "gacha_free_claimed": False,  # одна бесплатная крутка навсегда
        "ranked": {"mmr": D.RANK_START_MMR, "wins": 0, "losses": 0},
        "profile": {"icon": "[[moon]]", "frame": "none", "title": "Новичок", "bg": "default"},
        "scrolls": 0,
        "team": [],             # id персонажей в команде
        "characters": [],       # список персонажей игрока
        "items": [],            # инвентарь
        "progress": {},         # "ch:loc" -> кол-во зачисток
        "boss_scroll_claimed": [],  # "ch:loc" боссов, с которых уже получен свиток (единоразово)
        "material_cd": {},      # "ch:loc" -> timestamp последнего дропа
        "buffs": [],            # активные зелья {effect..., battles_left}
        "brews": [],            # варки {id, potion_id, ready_at}
        "potions": {},          # сваренные зелья {potion_id: count}
        "materials": {m: 0 for m in D.MATERIALS},
        "created_at": int(time.time()),
    }


def add_character(player: dict, key: str, level: int = 1) -> dict:
    base = D.CHAR_BY_KEY[key]
    char = {
        "id": uuid.uuid4().hex[:12],
        "key": key,
        "name": base["name"],
        "rarity": base["rarity"],
        "affinities": [base["aff"]],
        "dmg_type": base["dmg_type"],
        "level": level,
        "evo": 0,
        "gear": {slot: None for slot in D.GEAR_SLOTS},
        "artifacts": [None, None, None],
        "bonus": [None] * 10,
    }
    player["characters"].append(char)
    if not player["team"]:
        player["team"].append(char["id"])
    return char


def player_max_hp(player: dict) -> int:
    return 20 + player["level"] + player.get("pet", {}).get("bonus_hp", 0)


def team_size(player: dict) -> int:
    n = 1
    if player["level"] >= 3:
        n += 1
    if player["level"] >= 5:
        n += 1
    return n


def bonus_slots(char: dict) -> int:
    """10 бонусных слотов + 1 за каждый уровень персонажа."""
    return 10 + char["level"]


def char_base(char: dict) -> dict:
    return D.CHAR_BY_KEY[char["key"]]


def char_stats(char: dict, player: dict | None = None) -> dict:
    """Итоговые характеристики персонажа: база +10% за уровень +15% за эволюцию + снаряжение."""
    b = char_base(char)
    lvl_mult = 1 + 0.10 * (char["level"] - 1)     # каждый уровень +10% от начальных
    evo_mult = 1 + 0.15 * char["evo"]             # каждая эволюция +15% от начальных
    mult = lvl_mult * evo_mult
    stats = {
        "hp": int(b["hp"] * mult),
        "str": b["str"] * mult,
        "will": b["will"] * mult,
        "agi": b["agi"] * mult,
        "def": b["def"] * mult,
    }
    weapon_dmg = 0.0
    armor_def = 0.0
    for slot in ("armor", "off_armor", "gloves", "amulet", "weapon", "off_weapon"):
        item = char["gear"].get(slot)
        if item:
            stats["hp"] += item.get("hp", 0)
            stats["str"] += item.get("str", 0)
            stats["will"] += item.get("will", 0)
            stats["agi"] += item.get("agi", 0)
            stats["def"] += item.get("def", 0)
            if slot == "weapon":
                weapon_dmg += item.get("dmg", 0)
            if slot == "armor":
                armor_def += item.get("def", 0)
    for item in char["artifacts"]:
        if item:
            stats["hp"] += item.get("hp", 0)
            stats["str"] += item.get("str", 0)
            stats["will"] += item.get("will", 0)
            stats["agi"] += item.get("agi", 0)
            stats["def"] += item.get("def", 0)
    for item in char["bonus"]:
        if item:
            stats["hp"] += item.get("hp", 0)
            stats["str"] += item.get("str", 0)
            stats["will"] += item.get("will", 0)
            stats["agi"] += item.get("agi", 0)
            stats["def"] += item.get("def", 0)
    # Доп. броня: 50% защиты брони +0.1 за каждую эволюцию (на 5-й — 100%),
    # -20% ловкости на 0 эволюции, +4% за каждую эволюцию (на 5-й — 0%)
    off_armor = char["gear"].get("off_armor")
    if off_armor:
        eff = 0.5 + 0.1 * char["evo"]
        stats["def"] += armor_def * eff
        stats["agi"] *= (1 - 0.20 + 0.04 * char["evo"])
    # Доп. оружие: 50% урона оружия +0.1 за эволюцию (на 5-й — 100%)
    off_weapon = char["gear"].get("off_weapon")
    if off_weapon:
        weapon_dmg += weapon_dmg * (0.5 + 0.1 * char["evo"])
    stats["weapon_dmg"] = weapon_dmg
    return stats


def char_damage(char: dict, stats: dict) -> float:
    if char["dmg_type"] == "phys":
        return stats["str"] * 2 + stats["weapon_dmg"]
    return stats["will"] * 2 + stats["weapon_dmg"]


def suppress_mult(attacker_aff: str, defender_aff: str, attacker_evo: int) -> float:
    """Множитель подавления с учётом эволюции атакующего."""
    if not D.suppresses(attacker_aff, defender_aff):
        return 1.0
    return min(D.MAX_SUPPRESS_MULT, D.BASE_SUPPRESS_MULT + D.EVO_SUPPRESS_STEP * attacker_evo)


def allocate_point(player: dict, chance: str) -> dict:
    if chance not in D.BASE_CHANCES:
        return {"ok": False, "error": "Неизвестный шанс"}
    if player["pending_points"] <= 0:
        return {"ok": False, "error": "Нет очков повышения (получаются за каждый уровень)"}
    player["pending_points"] -= 1
    player["chances"][chance] += D.CHANCE_LEVEL_STEP
    return {"ok": True, "chances": player["chances"], "pending_points": player["pending_points"]}


def set_team(player: dict, char_ids: list[str]) -> dict:
    ids = [c["id"] for c in player["characters"]]
    team = [i for i in char_ids if i in ids][:team_size(player)]
    if not team:
        return {"ok": False, "error": "Команда не может быть пустой"}
    player["team"] = team
    return {"ok": True, "team": team}

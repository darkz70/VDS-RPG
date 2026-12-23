"""Прокачка, эволюция и колоды."""
import random

from .. import data as D
from .hero import add_character, bonus_slots
from .views import public_character


def upgrade_cost(char: dict, to_level: int) -> int:
    return D.DARKNESS_UPGRADE_COSTS.get(to_level, 1000)


def can_upgrade(player: dict, char: dict) -> tuple[bool, str]:
    if char["level"] >= 20:
        return False, "Достигнут максимальный уровень (20). Доступна эволюция."
    to = char["level"] + 1
    cost = upgrade_cost(char, to)
    if player["darkness"] < cost:
        return False, f"Не хватает Тьмы: нужно {cost:,}"
    if char["level"] in D.SCROLL_LEVELS and player["scrolls"] < 1:
        return False, f"Нужен свиток прокачки ({D.SCROLL_LEVELS[char['level']]})"
    req = D.PLAYER_LEVEL_REQ.get(char["level"])
    if req and player["level"] < req:
        return False, f"Нужен {req} уровень игрока"
    return True, ""


def upgrade_character(player: dict, char_id: str) -> dict:
    char = next((c for c in player["characters"] if c["id"] == char_id), None)
    if not char:
        return {"ok": False, "error": "Персонаж не найден"}
    ok, err = can_upgrade(player, char)
    if not ok:
        return {"ok": False, "error": err}
    to = char["level"] + 1
    cost = upgrade_cost(char, to)
    player["darkness"] -= cost
    if char["level"] in D.SCROLL_LEVELS:
        player["scrolls"] -= 1
    char["level"] = to
    # Больше бонусных слотов за уровень
    while len(char["bonus"]) < bonus_slots(char):
        char["bonus"].append(None)
    return {"ok": True, "level": char["level"], "darkness": player["darkness"]}


def evolve_character(player: dict, char_id: str, bonus_aff: str | None = None) -> dict:
    char = next((c for c in player["characters"] if c["id"] == char_id), None)
    if not char:
        return {"ok": False, "error": "Персонаж не найден"}
    if char["level"] < 20:
        return {"ok": False, "error": "Эволюция доступна с 20 уровня"}
    if char["evo"] >= 5:
        return {"ok": False, "error": "Достигнута максимальная эволюция (5)"}
    cost = D.EVO_COST_DARKNESS
    if player["darkness"] < cost:
        return {"ok": False, "error": f"Не хватает Тьмы: нужно {cost:,}"}
    # На 3-й и 5-й эволюции можно выбрать доп. особенность
    if char["evo"] + 1 in (3, 5):
        if bonus_aff and bonus_aff not in char["affinities"]:
            aff = bonus_aff
        else:
            aff = random.choice([a for c in D.AFF_CYCLES.values() for a in c if a not in char["affinities"]])
        char["affinities"].append(aff)
    player["darkness"] -= cost
    char["evo"] += 1
    return {"ok": True, "evo": char["evo"], "affinities": char["affinities"], "darkness": player["darkness"]}


def open_pack(player: dict, free: bool = False) -> dict:
    if free:
        if player.get("gacha_free_claimed"):
            return {"ok": False, "error": "Бесплатная колода уже использована"}
        player["gacha_free_claimed"] = True
    else:
        if player["egez"] < D.PACK_COST:
            return {"ok": False, "error": f"Не хватает Э Gez: нужно {D.PACK_COST}"}
        player["egez"] -= D.PACK_COST
    # Взвешенный выбор среди существующих персонажей по весу их редкости
    weights = [D.RARITY_WEIGHTS.get(c["rarity"], 1) for c in D.CHARACTERS]
    pick = random.choices(D.CHARACTERS, weights=weights, k=1)[0]
    rarity = pick["rarity"]
    existing = next((c for c in player["characters"] if c["key"] == pick["key"]), None)
    if existing:
        gain = D.DUPLICATE_EGEZ[rarity]
        player["egez"] += gain
        return {"ok": True, "duplicate": True, "name": pick["name"], "rarity": rarity, "egez_gain": gain}
    char = add_character(player, pick["key"])
    return {"ok": True, "duplicate": False, "character": public_character(char), "rarity": rarity}

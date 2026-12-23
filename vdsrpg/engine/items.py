"""Снаряжение, добыча и зелья."""
import random
import time
import uuid

from .. import data as D
from .hero import bonus_slots, player_max_hp


def start_brew(player: dict, potion_id: str) -> dict:
    p = D.POTION_BY_ID.get(potion_id)
    if not p:
        return {"ok": False, "error": "Зелье не найдено"}
    for mat, cnt in p["materials"].items():
        if player["materials"].get(mat, 0) < cnt:
            return {"ok": False, "error": f"Не хватает материала: {mat} ({cnt} шт.)"}
    for mat, cnt in p["materials"].items():
        player["materials"][mat] -= cnt
    brew = {"id": uuid.uuid4().hex[:10], "potion_id": potion_id, "ready_at": time.time() + p["minutes"] * 60}
    player["brews"].append(brew)
    return {"ok": True, "brew": brew, "minutes": p["minutes"]}


def claim_brew(player: dict, brew_id: str) -> dict:
    brew = next((b for b in player["brews"] if b["id"] == brew_id), None)
    if not brew:
        return {"ok": False, "error": "Варка не найдена"}
    if time.time() < brew["ready_at"]:
        return {"ok": False, "error": "Зелье ещё не готово", "ready_in": int(brew["ready_at"] - time.time())}
    player["brews"].remove(brew)
    player["potions"][brew["potion_id"]] = player["potions"].get(brew["potion_id"], 0) + 1
    return {"ok": True, "potion_id": brew["potion_id"]}


def use_potion(player: dict, potion_id: str) -> dict:
    p = D.POTION_BY_ID.get(potion_id)
    if not p or player["potions"].get(potion_id, 0) <= 0:
        return {"ok": False, "error": "Зелья нет в инвентаре"}
    player["potions"][potion_id] -= 1
    eff = p["effect"]
    if "heal_player" in eff:
        player["max_hp"] = player_max_hp(player)
        player["hp"] = min(player["max_hp"], player["hp"] + int(player["max_hp"] * eff["heal_player"]))
    if "battles" in eff:
        player["buffs"].append({**eff, "battles_left": eff["battles"], "potion": p["name"]})
    return {"ok": True, "effect": eff, "hp": player["hp"]}


def gen_item(player: dict, slot: str, rarity: int | None = None) -> dict:
    rarity = rarity or random.choices([1, 2, 3, 4, 5], weights=[40, 28, 18, 10, 4])[0]
    item = {"id": uuid.uuid4().hex[:10], "slot": slot, "rarity": rarity, "name": f"{D.SLOT_NAMES[slot]} [[spark]]{rarity}"}
    points = rarity * 3
    stats = ["hp", "str", "will", "agi", "def", "dmg"]
    for _ in range(points):
        s = random.choice(stats)
        item[s] = item.get(s, 0) + random.randint(1, 2 + rarity)
    if slot == "weapon":
        item["dmg"] = item.get("dmg", 0) + rarity * 4
    if slot == "armor":
        item["def"] = item.get("def", 0) + rarity * 3
    return item


def add_loot(player: dict, count: int = 1):
    for _ in range(count):
        slot = random.choice(D.GEAR_SLOTS)
        player["items"].append(gen_item(player, slot))


def equip(player: dict, char_id: str, item_id: str) -> dict:
    char = next((c for c in player["characters"] if c["id"] == char_id), None)
    item = next((i for i in player["items"] if i["id"] == item_id), None)
    if not char or not item:
        return {"ok": False, "error": "Персонаж или предмет не найдены"}
    slot = item["slot"]
    if slot == "artifact":
        free = next((i for i, v in enumerate(char["artifacts"]) if v is None), None)
        if free is None:
            return {"ok": False, "error": "Нет свободных слотов артефактов"}
        player["items"].remove(item)
        char["artifacts"][free] = item
    elif slot == "bonus":
        if len(char["bonus"]) < bonus_slots(char):
            char["bonus"].extend([None] * (bonus_slots(char) - len(char["bonus"])))
        free = next((i for i, v in enumerate(char["bonus"]) if v is None), None)
        if free is None:
            return {"ok": False, "error": "Нет свободных бонусных слотов"}
        player["items"].remove(item)
        char["bonus"][free] = item
    else:
        old = char["gear"].get(slot)
        if old:
            player["items"].append(old)
        player["items"].remove(item)
        char["gear"][slot] = item
    return {"ok": True}


def unequip(player: dict, char_id: str, slot: str, index: int | None = None) -> dict:
    char = next((c for c in player["characters"] if c["id"] == char_id), None)
    if not char:
        return {"ok": False, "error": "Персонаж не найден"}
    if slot == "artifact":
        item = char["artifacts"][index]
        char["artifacts"][index] = None
    elif slot == "bonus":
        item = char["bonus"][index]
        char["bonus"][index] = None
    else:
        item = char["gear"].get(slot)
        char["gear"][slot] = None
    if item:
        player["items"].append(item)
    return {"ok": True}

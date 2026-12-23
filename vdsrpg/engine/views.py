"""Данные для клиента."""

from .. import data as D
from .hero import _profile_view, char_stats, player_max_hp, team_size


def public_character(char: dict, player: dict | None = None) -> dict:
    st = char_stats(char, player)
    return {
        "id": char["id"], "key": char["key"], "name": char["name"],
        "face": char.get("face") or D.CHAR_BY_KEY.get(char["key"], {}).get("face", "[[hero]]"),
        "desc": char.get("desc") or D.CHAR_BY_KEY.get(char["key"], {}).get("desc", ""),
        "rarity": char["rarity"], "level": char["level"], "evo": char["evo"],
        "affinities": char["affinities"], "dmg_type": char["dmg_type"],
        "stats": {k: round(v, 2) if isinstance(v, float) else v for k, v in st.items()},
        "milestones": {lvl: txt for lvl, txt in D.MILESTONES.items() if char["level"] >= lvl},
        "gear": char["gear"], "artifacts": char["artifacts"], "bonus": char["bonus"],
    }


def public_state(player: dict) -> dict:
    return {
        "name": player["name"], "registered": player.get("registered", True),
        "level": player["level"], "exp": player["exp"],
        "exp_needed": D.exp_needed(player["level"]),
        "hp": player["hp"], "max_hp": player_max_hp(player),
        "pet": player["pet"], "chances": player["chances"], "pending_points": player["pending_points"],
        "darkness": player["darkness"], "egez": player["egez"], "scrolls": player["scrolls"],
        "team_size": team_size(player), "team": player["team"],
        "characters": [public_character(c, player) for c in player["characters"]],
        "items": player["items"], "progress": player["progress"],
        "materials": player["materials"], "potions": player["potions"],
        "brews": player["brews"], "buffs": player["buffs"],
        "material_cd": player["material_cd"],
        "ranked": player.get("ranked", {"mmr": D.RANK_START_MMR, "wins": 0, "losses": 0}),
        "ranked_series": player.get("ranked_series"),
        "profile": _profile_view(player.get("profile")),
        "gacha_free_used": bool(player.get("gacha_free_claimed")),
    }

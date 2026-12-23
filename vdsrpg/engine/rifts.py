"""Разломы."""
import random

from .. import data as D
from .session import _battle_setup, _sess_public
from .chapters import unlocked_chapters


def rift_today(player: dict) -> dict:
    import datetime
    today = datetime.date.today().isoformat()
    rifts = player.setdefault("rifts", {"date": today, "closed": 0})
    if not isinstance(rifts, dict) or rifts.get("date") != today:
        # Не переносим незаконченный бой между игровыми днями.
        sess = player.get("battle_session")
        if sess and sess.get("mode") == "rift":
            player["battle_session"] = None
        rifts = player["rifts"] = {"date": today, "closed": 0}
    try:
        rifts["closed"] = max(0, min(int(rifts.get("closed", 0)), D.RIFTS_PER_DAY))
    except (TypeError, ValueError):
        rifts["closed"] = 0
    return rifts


def _rift_source_locations(chapters: list[int], count: int = 3) -> list[tuple[int, int]]:
    """Выбирает разные локации; если открыто несколько глав, смешивает их в одной встрече."""
    chapters = sorted(set(chapters)) or [1]
    selected_chapters = []
    if len(chapters) > 1:
        latest = chapters[-1]
        selected_chapters.append(latest)
        previous = [chapter for chapter in chapters if chapter != latest]
        selected_chapters.extend(random.sample(previous, min(count - 1, len(previous))))

    sources = []
    used = set()
    for chapter in selected_chapters:
        loc = random.randint(1, D.LOCS_PER_CHAPTER)
        sources.append((chapter, loc))
        used.add((chapter, loc))
    while len(sources) < count:
        source = (random.choice(chapters), random.randint(1, D.LOCS_PER_CHAPTER))
        if source not in used:
            sources.append(source)
            used.add(source)
    return sources


def _rift_pending_valid(pending: dict, number: int, chapters: list[int]) -> bool:
    if not isinstance(pending, dict) or pending.get("number") != number:
        return False
    picks = pending.get("enemies")
    if not isinstance(picks, list) or len(picks) != 3:
        return False
    used = set()
    for pick in picks:
        try:
            chapter, loc_n = int(pick["chapter"]), int(pick["loc"])
            mob_idx = int(pick["mob_idx"])
            mtype = pick["mtype"]
        except (KeyError, TypeError, ValueError):
            return False
        if chapter not in chapters or not (1 <= loc_n <= D.LOCS_PER_CHAPTER):
            return False
        loc = D.gen_locations(chapter)[loc_n - 1]
        if not (0 <= mob_idx < len(loc["mobs"])) or loc["mobs"][mob_idx] != mtype:
            return False
        if (chapter, loc_n) in used:
            return False
        used.add((chapter, loc_n))
    return True


def start_rift_battle(player: dict) -> dict:
    """Начать/возобновить следующий разлом; победа засчитывает дневную попытку."""
    rifts = rift_today(player)
    active = player.get("battle_session")
    if active:
        if active.get("mode") == "rift" and active.get("rift_date") == rifts["date"]:
            allowed = unlocked_chapters(player)
            sources = active.get("enemies", [])
            if (len(sources) == 3 and active.get("rift_number") == rifts["closed"] + 1 and
                    all(enemy.get("source_chapter") in allowed for enemy in sources)):
                return {"ok": True, "battle": _sess_public(active), "resumed": True}
            # Например, после сброса прогресса администратором: очищаем недоступных мобов.
            player["battle_session"] = None
            rifts.pop("pending", None)
        else:
            return {"ok": False, "error": "Сначала завершите текущий бой"}
    if rifts["closed"] >= D.RIFTS_PER_DAY:
        return {"ok": False, "error": "Все разломы закрыты"}

    number = rifts["closed"] + 1
    chapters = unlocked_chapters(player)
    pending = rifts.get("pending")
    if not _rift_pending_valid(pending, number, chapters):
        picks = []
        for chapter, loc_n in _rift_source_locations(chapters):
            loc = D.gen_locations(chapter)[loc_n - 1]
            mob_idx = random.randrange(len(loc["mobs"]))
            picks.append({"chapter": chapter, "loc": loc_n, "mtype": loc["mobs"][mob_idx], "mob_idx": mob_idx})
        pending = {"number": number, "enemies": picks}
        rifts["pending"] = pending

    first = pending["enemies"][0]
    packed, err = _battle_setup(player, first["chapter"], first["loc"])
    if err:
        return {"ok": False, "error": err}
    _, fighters, _ = packed

    enemies = []
    sources = []
    for idx, pick in enumerate(pending["enemies"]):
        chapter, loc_n = int(pick["chapter"]), int(pick["loc"])
        loc = D.gen_locations(chapter)[loc_n - 1]
        mtype = pick["mtype"]
        stats = D.mob_stats(mtype, chapter)
        theme = loc["theme"]
        enemies.append({
            "kind": "enemy", "idx": idx,
            "name": D.mob_name(theme["id"], mtype, int(pick["mob_idx"]), len(loc["mobs"])),
            "mtype": mtype, "hp": stats["hp"], "max_hp": stats["hp"],
            "def": stats["def"], "max_def": stats["def"], "dmg": stats["dmg"],
            "affs": [stats["aff"]], "exp": stats["exp"],
            "source_chapter": chapter, "source_loc": loc_n,
            "source_theme": theme["name"], "source_theme_id": theme["id"],
        })
        sources.append({"chapter": chapter, "loc": loc_n, "theme": theme["name"]})

    chance_buff = sum(b.get("chances_buff", 0) for b in player.get("buffs", []))
    chances = {key: value + chance_buff for key, value in player["chances"].items()}
    sess = {
        "mode": "rift", "rift_number": number, "rift_date": rifts["date"],
        "rift_sources": sources,
        "chapter": first["chapter"], "loc": first["loc"], "theme": "Смешанные территории",
        "fighters": fighters, "enemies": enemies, "chances": chances,
        "round": 1, "log": [f"[[rift]] Разлом {number}: враги из разных локаций открытых глав"], "events": [],
        "over": False, "win": None,
        "exp_buff": sum(b.get("exp_buff", 0) for b in player.get("buffs", [])),
        "dark_buff": sum(b.get("darkness_buff", 0) for b in player.get("buffs", [])),
    }
    player["battle_session"] = sess
    return {"ok": True, "battle": _sess_public(sess), "resumed": False}


def _apply_rift_win(player: dict, sess: dict):
    """Разлом считается закрытым только после победы; прогресс кампании не меняется."""
    rifts = rift_today(player)
    if sess.get("rift_date") != rifts["date"] or sess.get("rift_number") != rifts["closed"] + 1:
        sess["rewards"] = {"exp": 0, "darkness": 0, "scrolls": 0, "materials": {}, "scroll": False, "egez": 0}
        sess["levelups"] = []
        return

    rifts["closed"] += 1
    rifts.pop("pending", None)
    player["darkness"] += D.RIFT_DARKNESS
    scrolls = 0
    if rifts["closed"] == D.RIFTS_PER_DAY:
        scrolls = D.RIFT_ALL_SCROLLS
        player["scrolls"] += scrolls
    for buff in player.get("buffs", []):
        buff["battles_left"] -= 1
    player["buffs"] = [buff for buff in player.get("buffs", []) if buff["battles_left"] > 0]
    sess["rewards"] = {
        "exp": 0, "darkness": D.RIFT_DARKNESS, "scrolls": scrolls,
        "materials": {}, "scroll": False, "egez": 0,
    }
    sess["levelups"] = []

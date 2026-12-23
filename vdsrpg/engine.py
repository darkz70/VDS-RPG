"""Игровой движок VDS RPG : Между Мирами."""
import random
import time
import uuid

from . import data as D


# ---------------------------------------------------------------------------
# Создание игрока
# ---------------------------------------------------------------------------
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
        "profile": {"icon": "🌒", "frame": "none", "title": "Новичок", "bg": "default"},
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


# ---------------------------------------------------------------------------
# Характеристики
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Бой
# ---------------------------------------------------------------------------
def _roll(chance: float) -> bool:
    return random.random() * 100 < chance


def battle(player: dict, chapter: int, loc_n: int) -> dict:
    locs = D.gen_locations(chapter)
    if not (1 <= chapter <= D.MAX_CHAPTERS) or not (1 <= loc_n <= D.LOCS_PER_CHAPTER):
        return {"ok": False, "error": "Локация не найдена"}
    loc = locs[loc_n - 1]

    size = team_size(player)
    team_ids = player["team"][:size]
    if not team_ids:
        return {"ok": False, "error": "В команде нет персонажей"}
    chars = {c["id"]: c for c in player["characters"]}

    # Баффы от зелий
    exp_buff = sum(b.get("exp_buff", 0) for b in player["buffs"])
    dark_buff = sum(b.get("darkness_buff", 0) for b in player["buffs"])
    chance_buff = sum(b.get("chances_buff", 0) for b in player["buffs"])

    chances = {k: v + chance_buff for k, v in player["chances"].items()}
    fx = loc["theme"]["fx"]
    chances["crit"] += fx.get("crit_add", 0)
    chances["dodge"] *= fx.get("dodge_mult", 1)
    chances["combo"] *= fx.get("combo_mult", 1)

    fighters = []
    for cid in team_ids:
        c = chars[cid]
        st = char_stats(c, player)
        fighters.append({
            "kind": "player", "ref": c, "name": c["name"], "stats": st,
            "hp": st["hp"], "max_hp": st["hp"], "def": st["def"],
            "affs": list(c["affinities"]), "dmg_type": c["dmg_type"],
            "level": c["level"], "evo": c["evo"], "last_stand": 0, "ls_rounds": 0,
        })
    enemies = []
    for i, m in enumerate(loc["mobs"]):
        s = D.mob_stats(m, chapter)
        enemies.append({
            "kind": "enemy", "name": D.mob_name(loc["theme"]["id"], m, i, len(loc["mobs"])), "mtype": m,
            "hp": s["hp"], "max_hp": s["hp"], "def": s["def"], "dmg": s["dmg"],
            "affs": [s["aff"]], "exp": s["exp"],
        })

    log = []
    round_no = 1
    MAX_ROUNDS = 40

    def alive(lst):
        return [x for x in lst if x["hp"] > 0]

    def deal_damage(att, target, mult, log, round_no, tag=""):
        aff = random.choice(att["affs"])
        base = att.get("dmg", None)
        if base is None:
            base = char_damage(att["ref"], att["stats"])
        dmg = base * mult
        dmg *= random.uniform(0.9, 1.1)
        # Подавление особенности урона
        sm = suppress_mult(aff, target["affs"][0], att.get("evo", 0))
        ege = False
        if round_no >= D.CHANCES_FROM_ROUND and att["kind"] == "player" and _roll(chances["suppression"]):
            sm = max(sm, min(D.MAX_SUPPRESS_MULT, D.BASE_SUPPRESS_MULT + D.EVO_SUPPRESS_STEP * att.get("evo", 0)))
            chances["suppression"] /= 2
            ege = True
        dmg *= sm
        # Усиление/ослабление особенности от карты
        weak = fx.get("aff_weak", {}).get(aff)
        strong = fx.get("aff_strong", {}).get(aff)
        if weak:
            dmg *= weak
        if strong:
            dmg *= strong
        raw = int(round(dmg))
        mitigated = max(1, raw - int(target["def"]))
        target["def"] = max(0, target["def"] - raw // 10)  # защита падает: урон/10
        target["hp"] -= mitigated
        log.append(f"Р{round_no}: {att['name']} ({aff}) → {target['name']}: урон {mitigated} (HP: {max(0, target['hp'])})"
                   + (f" 🧿 ПОДАВЛЕНИЕ ×{sm:.2f}" if sm > 1 else "")
                   + (" [ЭГЕ]" if ege else "")
                   + (f" {tag}" if tag else ""))
        return mitigated

    while alive(enemies) and alive(fighters) and round_no <= MAX_ROUNDS:
        log.append(f"— Раунд {round_no} —")
        for f in alive(fighters):
            if not alive(enemies):
                break
            target = random.choice(alive(enemies))
            mult = 1.0
            tag = ""
            # Режим последнего шанса
            if f["level"] >= 18 and f["last_stand"] == 0 and f["hp"] <= f["max_hp"] * 0.3:
                f["last_stand"] = f["hp"]
                f["ls_rounds"] = 3
                f["hp"] += f["max_hp"]  # +100% временных HP
                log.append(f"⚡ {f['name']} активирует РЕЖИМ ПОСЛЕДНЕГО ШАНСА!")
            if f["ls_rounds"] > 0:
                mult *= 1.5
                f["ls_rounds"] -= 1
                if f["ls_rounds"] == 0 and f["last_stand"]:
                    f["hp"] = max(1, int(f["last_stand"] * 0.10))  # после режима — 10% от HP до активации
                    f["last_stand"] = -1
                    log.append(f"💀 {f['name']}: режим окончен, HP = 10% от прежнего")
            # Активная способность I (10 ур.): тяжёлый удар ×2 каждый 4-й раунд
            if f["level"] >= 10 and round_no % 4 == 0:
                mult *= 2
                tag = "⚒ Тяжёлый удар ×2"
            # Активная способность II (15 ур.): удар по всем врагам каждый 5-й раунд
            if f["level"] >= 15 and round_no % 5 == 0:
                for e in alive(enemies):
                    deal_damage(f, e, 0.8, log, round_no, "🌪 Мультиудар")
                continue
            # Крит
            if round_no >= D.CHANCES_FROM_ROUND and _roll(chances["crit"]):
                mult *= 1.5
                chances["crit"] /= 2
                tag += " 💥 КРИТ ×1.5"
            deal_damage(f, target, mult, log, round_no, tag)
            # Комбо — второй удар по той же цели
            if target["hp"] > 0 and round_no >= D.CHANCES_FROM_ROUND and _roll(chances["combo"]):
                chances["combo"] /= 2
                deal_damage(f, target, 1.0, log, round_no, "🔥 КОМБО")
        for e in alive(enemies):
            if not alive(fighters):
                break
            target = random.choice(alive(fighters))
            if round_no >= D.CHANCES_FROM_ROUND and _roll(chances["dodge"]):
                chances["dodge"] /= 2
                log.append(f"Р{round_no}: 💨 {target['name']} уклонился от атаки {e['name']}!")
                continue
            deal_damage(e, target, 1.0, log, round_no)
        round_no += 1

    win = bool(alive(fighters)) and not alive(enemies)
    result = {"ok": True, "win": win, "rounds": round_no - 1, "log": log,
              "chapter": chapter, "loc": loc_n, "theme": loc["theme"]["name"],
              "theme_desc": loc["theme"]["desc"],
              "enemies": [{"name": e["name"], "mtype": e["mtype"]} for e in enemies],
              "rewards": None, "levelups": []}
    if not win:
        return result

    # --- Награды ---
    key = f"{chapter}:{loc_n}"
    clears = player["progress"].get(key, 0)
    replay = 1.0 if clears == 0 else (0.5 if clears == 1 else 0.0)  # первое перерождение — половина, далее 0
    player["progress"][key] = clears + 1

    base_exp = sum(e["exp"] for e in enemies)
    exp_gain = int(base_exp * D.chapter_mult(chapter) * replay * (1 + exp_buff))
    darkness = int(loc["darkness"] * (1 + dark_buff))
    if replay < 1:
        darkness = int(darkness * (0.5 if clears == 1 else 0.25))

    rewards = {"exp": exp_gain, "darkness": darkness, "materials": {}, "scroll": False, "egez": 0}

    # Материалы с локаций 12, 15, 30 (кд 30 минут)
    if loc_n in D.MATERIAL_LOCS:
        last = player["material_cd"].get(key, 0)
        if time.time() - last >= D.MATERIAL_COOLDOWN_SEC:
            mat = random.choice(D.MATERIALS)
            player["materials"][mat] += 1
            player["material_cd"][key] = time.time()
            rewards["materials"][mat] = 1

    # Свиток прокачки: с ЛЮБОГО босса (11/23/35 любой главы) падает всегда, но единоразово (первая победа)
    if loc["is_boss"]:
        ck = f"{chapter}:{loc_n}"
        claimed = player.setdefault("boss_scroll_claimed", [])
        if ck not in claimed:
            claimed.append(ck)
            player["scrolls"] += 1
            rewards["scroll"] = True
        rewards["egez"] = 50
        player["egez"] += 50
    # бонус за прохождение главы (после локации 35)
    if loc_n == D.LOCS_PER_CHAPTER:
        bonus = D.DARKNESS_FIRST_CHAPTER if chapter == 1 else D.DARKNESS_CHAPTER_CLEAR
        player["darkness"] += bonus
        rewards["darkness"] += bonus
        rewards["chapter_clear"] = bonus

    player["darkness"] += darkness
    player["exp"] += exp_gain

    # Повышение уровня игрока
    while player["exp"] >= D.exp_needed(player["level"]) and player["level"] < 100:
        player["exp"] -= D.exp_needed(player["level"])
        player["level"] += 1
        player["pending_points"] += 1
        player["max_hp"] = player_max_hp(player)
        player["hp"] = player["max_hp"]
        result["levelups"].append(player["level"])

    # Истратить баффы боёв
    for b in player["buffs"]:
        b["battles_left"] -= 1
    player["buffs"] = [b for b in player["buffs"] if b["battles_left"] > 0]

    result["rewards"] = rewards
    return result


# ---------------------------------------------------------------------------
# Разломы: отдельные пошаговые бои из локаций доступных глав
# ---------------------------------------------------------------------------
def chapter_unlocked(player: dict, chapter: int) -> bool:
    """Глава доступна после победы над боссом предыдущей главы."""
    try:
        chapter = int(chapter)
    except (TypeError, ValueError):
        return False
    if not 1 <= chapter <= D.MAX_CHAPTERS:
        return False
    if chapter == 1:
        return True
    return player.get("progress", {}).get(f"{chapter - 1}:{D.LOCS_PER_CHAPTER}", 0) > 0


def unlocked_chapters(player: dict) -> list[int]:
    return [chapter for chapter in range(1, D.MAX_CHAPTERS + 1) if chapter_unlocked(player, chapter)]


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
        "round": 1, "log": [f"🌀 Разлом {number}: враги из разных локаций открытых глав"], "events": [],
        "over": False, "win": None,
        "exp_buff": sum(b.get("exp_buff", 0) for b in player.get("buffs", [])),
        "dark_buff": sum(b.get("darkness_buff", 0) for b in player.get("buffs", [])),
    }
    player["battle_session"] = sess
    return {"ok": True, "battle": _sess_public(sess), "resumed": False}


# ---------------------------------------------------------------------------
# Ранговый бой (бот-соперник на основе вашего отряда)
# ---------------------------------------------------------------------------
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
        return {"ok": False, "error": f"🚫 Вы покинули бой — бан на {left} мин"}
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
        title = f"🏆 Ранговый бой! Соперник: {opp_name}"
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
        title = f"🏆 Ранговый бой! Бот: {opp_name}"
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


# ---------------------------------------------------------------------------
# Прокачка персонажа
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Колоды (гача)
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Зельеварение
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Прочее
# ---------------------------------------------------------------------------
def allocate_point(player: dict, chance: str) -> dict:
    if chance not in D.BASE_CHANCES:
        return {"ok": False, "error": "Неизвестный шанс"}
    if player["pending_points"] <= 0:
        return {"ok": False, "error": "Нет очков повышения (получаются за каждый уровень)"}
    player["pending_points"] -= 1
    player["chances"][chance] += D.CHANCE_LEVEL_STEP
    return {"ok": True, "chances": player["chances"], "pending_points": player["pending_points"]}


def gen_item(player: dict, slot: str, rarity: int | None = None) -> dict:
    rarity = rarity or random.choices([1, 2, 3, 4, 5], weights=[40, 28, 18, 10, 4])[0]
    item = {"id": uuid.uuid4().hex[:10], "slot": slot, "rarity": rarity, "name": f"{D.SLOT_NAMES[slot]} ★{rarity}"}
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


def set_team(player: dict, char_ids: list[str]) -> dict:
    ids = [c["id"] for c in player["characters"]]
    team = [i for i in char_ids if i in ids][:team_size(player)]
    if not team:
        return {"ok": False, "error": "Команда не может быть пустой"}
    player["team"] = team
    return {"ok": True, "team": team}


# ---------------------------------------------------------------------------
# Публичное представление
# ---------------------------------------------------------------------------
def public_character(char: dict, player: dict | None = None) -> dict:
    st = char_stats(char, player)
    return {
        "id": char["id"], "key": char["key"], "name": char["name"],
        "face": char.get("face") or D.CHAR_BY_KEY.get(char["key"], {}).get("face", "🦸"),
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
        "profile": player.get("profile", {"icon": "🌒", "frame": "none", "title": "Новичок", "bg": "default"}),
        "gacha_free_used": bool(player.get("gacha_free_claimed")),
    }


# ---------------------------------------------------------------------------
# Интерактивная (пошаговая) боёвка: сессия хранится в player["battle_session"]
# ---------------------------------------------------------------------------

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
        "round": 1, "log": [f"⚔️ Бой начался: {loc['theme']['name']} — локация {loc_n}"], "events": [],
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
        tag += " 🛡"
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
            sess["log"].append(f"Р{sess['round']}: 🛡 {f['name']} в защите")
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
            mult *= 1.5; sess["chances"]["crit"] /= 2; tag += " 💥 КРИТ ×1.5"; flags.append("critical")
        if f["level"] >= 10 and sess["round"] % 4 == 0:
            mult *= 2; tag += " ⚒ Тяжёлый удар ×2"; flags.append("heavy")
        animation = "critical-slash" if "critical" in flags else ("heavy-slash" if "heavy" in flags else "slash")
        _sess_damage(sess, f, tgt, mult, tag, animation=animation, flags=flags)
        if tgt["hp"] > 0 and sess["round"] >= D.CHANCES_FROM_ROUND and _roll(sess["chances"]["combo"]):
            sess["chances"]["combo"] /= 2
            _sess_damage(sess, f, tgt, 1.0, "🔥 КОМБО", animation="combo-slash", flags=["combo"])
    # Ход врагов
    for e in [e for e in sess["enemies"] if e["hp"] > 0]:
        if not any(f["hp"] > 0 for f in sess["fighters"]):
            break
        tgt = random.choice([f for f in sess["fighters"] if f["hp"] > 0])
        if sess["round"] >= D.CHANCES_FROM_ROUND and _roll(sess["chances"]["dodge"]):
            sess["chances"]["dodge"] /= 2
            sess["log"].append(f"Р{sess['round']}: 💨 {tgt['name']} уклонился от атаки {e['name']}!")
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

"""Автоматический бой."""
import random
import time

from .. import data as D
from .hero import char_damage, char_stats, player_max_hp, suppress_mult, team_size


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
                   + (f" [[orb]] ПОДАВЛЕНИЕ ×{sm:.2f}" if sm > 1 else "")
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
                log.append(f"[[bolt]] {f['name']} активирует РЕЖИМ ПОСЛЕДНЕГО ШАНСА!")
            if f["ls_rounds"] > 0:
                mult *= 1.5
                f["ls_rounds"] -= 1
                if f["ls_rounds"] == 0 and f["last_stand"]:
                    f["hp"] = max(1, int(f["last_stand"] * 0.10))  # после режима — 10% от HP до активации
                    f["last_stand"] = -1
                    log.append(f"[[skull]] {f['name']}: режим окончен, HP = 10% от прежнего")
            # Активная способность I (10 ур.): тяжёлый удар ×2 каждый 4-й раунд
            if f["level"] >= 10 and round_no % 4 == 0:
                mult *= 2
                tag = "[[tools]] Тяжёлый удар ×2"
            # Активная способность II (15 ур.): удар по всем врагам каждый 5-й раунд
            if f["level"] >= 15 and round_no % 5 == 0:
                for e in alive(enemies):
                    deal_damage(f, e, 0.8, log, round_no, "[[wind]] Мультиудар")
                continue
            # Крит
            if round_no >= D.CHANCES_FROM_ROUND and _roll(chances["crit"]):
                mult *= 1.5
                chances["crit"] /= 2
                tag += " [[spark]] КРИТ ×1.5"
            deal_damage(f, target, mult, log, round_no, tag)
            # Комбо — второй удар по той же цели
            if target["hp"] > 0 and round_no >= D.CHANCES_FROM_ROUND and _roll(chances["combo"]):
                chances["combo"] /= 2
                deal_damage(f, target, 1.0, log, round_no, "[[fire]] КОМБО")
        for e in alive(enemies):
            if not alive(fighters):
                break
            target = random.choice(alive(fighters))
            if round_no >= D.CHANCES_FROM_ROUND and _roll(chances["dodge"]):
                chances["dodge"] /= 2
                log.append(f"Р{round_no}: [[wind]] {target['name']} уклонился от атаки {e['name']}!")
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

"""Игровые данные VDS RPG : Между Мирами.

Лор: мы — существа Тени, раса без формы, умеющая подражать другим и их способностям.
"""

# ---------------------------------------------------------------------------
# Особенность урона: 40 особенностей в 4 циклах по 10 + мета-цикл циклов.
# Внутри цикла: следующая подавляет предыдущую, последний подавляет первого.
# Мета-цикл: Цикл1 > Цикл4 > Цикл3 > Цикл2 > Цикл1
# ---------------------------------------------------------------------------
AFF_CYCLES = {
    1: ["Огонь", "Лёд", "Вода", "Пар", "Воздух", "Песок", "Кристалл", "Кислота", "Металл", "Земля"],
    2: ["Порядок", "Хаос", "Время", "Скорость", "Пространство", "Гравитация", "Магнит", "Молния", "Энергия", "Пустота"],
    3: ["Жизнь", "Смерть", "Кровь", "Яд", "Природа", "Дыхание", "Сон", "Страх", "Плазма", "Кость"],
    4: ["Свет", "Иллюзия", "Пси", "Связь", "Память", "Катапси", "Тень", "Звук", "Руны", "Механика"],
}
CYCLE_NAMES = {1: "Стихии и материя", 2: "Энергия и поля", 3: "Живое и телесное", 4: "Разум и восприятие"}
META_CYCLE = {1: 4, 4: 3, 3: 2, 2: 1}  # цикл 1 подавляет 4, 4 подавляет 3, 3 подавляет 2, 2 подавляет 1

_AFF_TO_CYCLE = {}
_AFF_TO_INDEX = {}
for _c, _lst in AFF_CYCLES.items():
    for _i, _a in enumerate(_lst):
        _AFF_TO_CYCLE[_a] = _c
        _AFF_TO_INDEX[_a] = _i


def cycle_of(affinity: str) -> int:
    return _AFF_TO_CYCLE.get(affinity, 1)


def suppresses(a: str, b: str) -> bool:
    """True, если особенность a подавляет особенность b.

    Сначала проверяется подавление внутри цикла, затем мета-подавление циклов.
    """
    ca, cb = cycle_of(a), cycle_of(b)
    if ca == cb:
        return (_AFF_TO_INDEX[a] + 1) % 10 == _AFF_TO_INDEX[b]
    return META_CYCLE.get(ca) == cb


# Множитель урона при подавлении: 1.25, каждая эволюция +0.05 (на 5-й эволюции 1.5)
BASE_SUPPRESS_MULT = 1.25
EVO_SUPPRESS_STEP = 0.05
MAX_SUPPRESS_MULT = 1.5

# ---------------------------------------------------------------------------
# Опыт игрока
# ---------------------------------------------------------------------------
_BASE_EXP = {1: 30, 2: 100, 3: 500, 4: 675}


def exp_needed(level: int) -> int:
    """Опыт, нужный для перехода с `level` на следующий уровень."""
    if level < 1:
        return _BASE_EXP[1]
    if level in _BASE_EXP:
        return _BASE_EXP[level]
    v = _BASE_EXP[4]
    for L in range(5, level + 1):
        if L <= 25:
            v = v * 1.1265
        elif L <= 50:
            v = v * 1.04
        else:
            v = v * 1.015
    return int(v)


def chapter_mult(chapter: int) -> int:
    """Множитель опыта от главы: 1:×1, 2:×12, 3:×18 ... 9:×54 (далее ×6*глава)."""
    return 1 if chapter == 1 else 6 * chapter


MAX_CHAPTERS = 9
CHAPTER_NAMES = {
    1: "Войд: Правление Скалка",
    2: "Майнкилд: Античность",
    3: "Браслетия",
    4: "Бравл Таун",
    5: "Ангелы против Демонов",
    6: "Войд 3 сезон: старые цивилизации",
    7: "Чето (скоро)",
    8: "Чето (скоро)",
    9: "Чето (скоро)",
}
LOCS_PER_CHAPTER = 35

# ---------------------------------------------------------------------------
# Мобы
# ---------------------------------------------------------------------------
MOB_EXP = {"weak": 10, "medium": 25, "strong": 50, "boss": 500}
MOB_NAMES = {"weak": "Слабый", "medium": "Средний", "strong": "Сильный", "boss": "Босс"}

# Тематические имена врагов по темам локаций (чтобы бой читался, а не «Средний #2»)
MOB_NAME_POOLS = {
    "swamp": {
        "weak": ["Тинный слизень", "Болотная мошка", "Квакуша"],
        "medium": ["Туманный полоз", "Гнилой пень", "Пиявка-великан"],
        "strong": ["Хозяин трясины", "Костяной стриж", "Водяной"],
        "boss": ["Царица топей"],
    },
    "icecave": {
        "weak": ["Ледяной осколок", "Морозный жук", "Снежная мошка"],
        "medium": ["Ледяной паук", "Снежный волк", "Ледяной гуль"],
        "strong": ["Йети", "Ледяной страж", "Хладнокровный"],
        "boss": ["Повелитель льдов"],
    },
    "wastes": {
        "weak": ["Пепельная крыса", "Угольная мошка", "Жаркий камешек"],
        "medium": ["Пепельный волк", "Огненный скорпион", "Лавовый ползун"],
        "strong": ["Пепельный страж", "Магмовый голем", "Огненный ястреб"],
        "boss": ["Владыка выжженной пустоши"],
    },
    "forest": {
        "weak": ["Теневая белка", "Листовой клещ", "Ночная бабочка"],
        "medium": ["Теневой лис", "Корневой страж", "Тенистый ворон"],
        "strong": ["Древний энт", "Ночной охотник", "Теневой олень"],
        "boss": ["Хранитель теневого леса"],
    },
    "ruins": {
        "weak": ["Осколок статуи", "Ржавый гвоздь", "Каменная крошка"],
        "medium": ["Скелет воина", "Глиняный голем", "Руинный дух"],
        "strong": ["Падший паладин", "Каменный страж", "Древний механизм"],
        "boss": ["Разрушитель руин"],
    },
    "abyss": {
        "weak": ["Пустотная мошка", "Теневая искра", "Бездненный осколок"],
        "medium": ["Щупальце бездны", "Теневой пожиратель", "Глаз бездны"],
        "strong": ["Кошмар из глубин", "Пустотный пожиратель", "Теневой пожиратель"],
        "boss": ["Владыка бездны"],
    },
}


def mob_name(theme_id: str, kind: str, idx: int, total: int) -> str:
    """Имя врага из тематического пула; если врагов больше, чем имён — добавляем номер."""
    pool = MOB_NAME_POOLS.get(theme_id, {}).get(kind) or [MOB_NAMES[kind]]
    base = pool[idx % len(pool)]
    return base if total <= len(pool) else f"{base} #{idx // len(pool) + 1}"


def mob_stats(kind: str, chapter: int) -> dict:
    ch = chapter
    if kind == "weak":
        return {"hp": 15 + ch * 5, "dmg": 4 + ch, "def": 0, "aff": "Тень", "exp": MOB_EXP[kind]}
    if kind == "medium":
        return {"hp": 30 + ch * 8, "dmg": 7 + ch * 2, "def": 1, "aff": "Кровь", "exp": MOB_EXP[kind]}
    if kind == "strong":
        return {"hp": 60 + ch * 12, "dmg": 12 + ch * 3, "def": 2, "aff": "Молния", "exp": MOB_EXP[kind]}
    return {"hp": 150 + ch * 30, "dmg": 20 + ch * 5, "def": 4, "aff": "Пустота", "exp": MOB_EXP[kind]}


# ---------------------------------------------------------------------------
# Локации и особенности карты
# ---------------------------------------------------------------------------
THEMES = [
    {"id": "swamp", "name": "Болото", "desc": "Шанс уклонения и комбо снижены вдвое",
     "fx": {"dodge_mult": 0.5, "combo_mult": 0.5}},
    {"id": "icecave", "name": "Ледяная пещера", "desc": "Особенность «Вода» ослаблена (×0.75 урона)",
     "fx": {"aff_weak": {"Вода": 0.75}}},
    {"id": "wastes", "name": "Выжженная пустошь", "desc": "Особенность «Огонь» усилена (×1.25 урона)",
     "fx": {"aff_strong": {"Огонь": 1.25}}},
    {"id": "forest", "name": "Теневой лес", "desc": "Особенность «Природа» усилена (×1.25 урона)",
     "fx": {"aff_strong": {"Природа": 1.25}}},
    {"id": "ruins", "name": "Руины", "desc": "Шанс крита повышен на 5%",
     "fx": {"crit_add": 5.0}},
    {"id": "abyss", "name": "Бездна", "desc": "Особенность «Пустота» усилена (×1.25 урона)",
     "fx": {"aff_strong": {"Пустота": 1.25}}},
]

BOSS_LOCS = {11, 23, 35}  # позиции боссов в каждой главе
DARKNESS_PER_NORMAL = 100
DARKNESS_PER_BOSS = 1500
DARKNESS_PER_BONUS = 500
DARKNESS_CHAPTER_CLEAR = 1100
DARKNESS_FIRST_CHAPTER = 2600
MATERIAL_LOCS = {12, 15, 30}       # локации, с которых падают материалы

# Свитки прокачки падают с боссов: 1-й босс главы 4, 2-й босс главы 8, 3-й (и 4-й) босс главы 12
SCROLL_BOSSES = {4: 1, 8: 2, 12: 3}


def darkness_for_loc(chapter: int, loc: int) -> int:
    """Награда за саму локацию; бонус главы начисляется отдельно в движке."""
    darkness = DARKNESS_PER_BOSS if loc in BOSS_LOCS else DARKNESS_PER_NORMAL
    if loc % 6 == 0:
        darkness += DARKNESS_PER_BONUS
    return darkness


def gen_locations(chapter: int) -> list[dict]:
    """35 локаций главы."""
    locs = []
    for n in range(1, LOCS_PER_CHAPTER + 1):
        theme = THEMES[(n - 1) % len(THEMES)]
        if chapter == 1:
            if n <= 5:
                mobs = ["weak"] * 5
            elif n <= 10:
                mobs = ["weak"] * 6 + ["medium"] * 2
            elif n == 11:
                mobs = ["boss"]
            elif n in (23, 35):
                mobs = ["boss"]
            else:
                mobs = ["medium"] * 3
        else:
            if n in BOSS_LOCS:
                mobs = ["boss"]
            elif n <= 17:
                mobs = ["strong"] * 3
            else:
                mobs = ["strong"] * 5
        locs.append({
            "n": n,
            "mobs": mobs,
            "theme": theme,
            "darkness": darkness_for_loc(chapter, n),
            "is_boss": n in BOSS_LOCS,
            "materials": n in MATERIAL_LOCS,
        })
    return locs


# ---------------------------------------------------------------------------
# Персонажи (существа Тени, подражающие другим)
# ---------------------------------------------------------------------------
CHARACTERS = [
    {"key": "shadow_seeker", "face": "[[moon]]", "name": "Тень-Искатель", "rarity": 3, "aff": "Тень", "dmg_type": "phys",
     "hp": 90, "str": 12, "will": 8, "agi": 10, "def": 3},
    {"key": "crimson_echo", "face": "[[blood]]", "name": "Кровавый Отзвук", "rarity": 4, "aff": "Кровь", "dmg_type": "mag",
     "hp": 100, "str": 8, "will": 15, "agi": 9, "def": 4},
    {"key": "flame_echo", "face": "[[fire]]", "name": "Пламенное Эхо", "rarity": 4, "aff": "Огонь", "dmg_type": "phys",
     "hp": 110, "str": 15, "will": 8, "agi": 11, "def": 4},
    {"key": "ice_visage", "face": "[[ice]]", "name": "Ледяной Лик", "rarity": 5, "aff": "Лёд", "dmg_type": "mag",
     "hp": 130, "str": 10, "will": 19, "agi": 10, "def": 5},
    {"key": "void_wanderer", "face": "[[void]]", "name": "Пустотный Странник", "rarity": 6, "aff": "Пустота", "dmg_type": "mag",
     "hp": 160, "str": 12, "will": 24, "agi": 13, "def": 6},
    {"key": "chaos_image", "face": "[[rift]]", "name": "Хаос-Образ", "rarity": 5, "aff": "Хаос", "dmg_type": "phys",
     "hp": 150, "str": 20, "will": 10, "agi": 14, "def": 6},
    {"key": "death_whisper", "face": "[[skull]]", "name": "Смертный Шёпот", "rarity": 6, "aff": "Смерть", "dmg_type": "mag",
     "hp": 150, "str": 11, "will": 26, "agi": 12, "def": 6},
    {"key": "light_shadow", "face": "[[spark]]", "name": "Светоносная Тень", "rarity": 7, "aff": "Свет", "dmg_type": "mag",
     "hp": 190, "str": 14, "will": 32, "agi": 15, "def": 8},
    {"key": "storm_shard", "face": "[[bolt]]", "name": "Грозовой Осколок", "rarity": 4, "aff": "Молния", "dmg_type": "phys",
     "hp": 105, "str": 16, "will": 9, "agi": 16, "def": 4},
    {"key": "nature_horror", "face": "[[leaf]]", "name": "Природный Ужас", "rarity": 5, "aff": "Природа", "dmg_type": "mag",
     "hp": 140, "str": 11, "will": 20, "agi": 11, "def": 6},
    {"key": "crystal_blade", "face": "[[crystal]]", "name": "Кристальный Клинок", "rarity": 3, "aff": "Кристалл", "dmg_type": "phys",
     "hp": 95, "str": 13, "will": 8, "agi": 12, "def": 5},
    {"key": "metal_predator", "face": "[[gear]]", "name": "Металлический Хищник", "rarity": 5, "aff": "Металл", "dmg_type": "phys",
     "hp": 150, "str": 21, "will": 9, "agi": 10, "def": 9},
]
CHAR_BY_KEY = {c["key"]: c for c in CHARACTERS}

# Вехи уровней персонажа
MILESTONES = {
    5: "Пассивная способность",
    10: "Активная способность I",
    15: "Активная способность II",
    17: "Активная способность III",
    18: "Пассивная II + Режим последнего шанса",
    19: "Пассивная III",
    20: "Эволюция",
}

# Прокачка: стоимость перехода с уровня n на n+1
# базовая (с 1 уровня): 1-4[[spark]] = 200, 5-7[[spark]] = 500; далее cost(n) = cost(n-1)*2 + cost(1)
SCROLL_LEVELS = {4: "Свиток для 4→5", 9: "Свиток для 9→10", 14: "Свиток для 14→15 (нужен 22 ур. игрока)", 19: "Свиток для 19→20 (нужен 33 ур. игрока)"}
PLAYER_LEVEL_REQ = {14: 22, 19: 33}

# ---------------------------------------------------------------------------
# Снаряжение: слоты
# ---------------------------------------------------------------------------
GEAR_SLOTS = ["armor", "off_armor", "gloves", "amulet", "weapon", "off_weapon", "artifact", "bonus"]
SLOT_NAMES = {
    "armor": "Броня", "off_armor": "Доп. броня", "gloves": "Перчатки", "amulet": "Амулет",
    "weapon": "Оружие", "off_weapon": "Доп. оружие", "artifact": "Артефакт", "bonus": "Бонусное снаряжение",
}

# ---------------------------------------------------------------------------
# Зельеварение
# ---------------------------------------------------------------------------
POTIONS = [
    {"id": "minor_elixir", "name": "Малый эликсир", "rarity": "Обычное", "minutes": 10,
     "materials": {"Теневой корень": 1}, "effect": {"heal_player": 0.25},
     "desc": "Восстанавливает 25% HP игрока"},
    {"id": "dark_elixir", "name": "Эликсир тьмы", "rarity": "Необычное", "minutes": 30,
     "materials": {"Теневой корень": 2, "Эфирная эссенция": 1}, "effect": {"darkness_buff": 0.15, "battles": 5},
     "desc": "+15% тьмы в следующих 5 боях"},
    {"id": "exp_potion", "name": "Зелье опыта", "rarity": "Редкое", "minutes": 60,
     "materials": {"Эфирная эссенция": 2, "Кристалл пустоты": 1}, "effect": {"exp_buff": 0.20, "battles": 5},
     "desc": "+20% опыта в следующих 5 боев"},
    {"id": "fate_potion", "name": "Зелье судьбы", "rarity": "Мифическое", "minutes": 120,
     "materials": {"Теневой корень": 2, "Эфирная эссенция": 2, "Кристалл пустоты": 2},
     "effect": {"chances_buff": 3.0, "battles": 5},
     "desc": "+3% ко всем шансам в следующих 5 боях"},
    {"id": "rebirth_potion", "name": "Зелье перерождения", "rarity": "Легендарное", "minutes": 300,
     "materials": {"Теневой корень": 3, "Эфирная эссенция": 3, "Кристалл пустоты": 3},
     "effect": {"exp_buff": 0.5, "darkness_buff": 0.5, "battles": 3},
     "desc": "+50% опыта и тьмы в следующих 3 боях"},
]
POTION_BY_ID = {p["id"]: p for p in POTIONS}
MATERIALS = ["Теневой корень", "Эфирная эссенция", "Кристалл пустоты"]
MATERIAL_COOLDOWN_SEC = 30 * 60  # раз в 30 минут с одной локации

# ---------------------------------------------------------------------------
# Колоды (гача)
# ---------------------------------------------------------------------------
PACK_COST = 100  # Э Gez
RARITY_WEIGHTS = {1: 30, 2: 25, 3: 20, 4: 12, 5: 8, 6: 4, 7: 1}
DUPLICATE_EGEZ = {1: 25, 2: 30, 3: 40, 4: 60, 5: 90, 6: 140, 7: 250}

# Стартовые ресурсы
START_DARKNESS = 1_000
START_EGEZ = 300
START_CHARACTER = "shadow_seeker"

# Базовые шансы игрока (%)
BASE_CHANCES = {"crit": 10.0, "dodge": 8.0, "combo": 7.0, "suppression": 6.0}
CHANCE_NAMES = {"crit": "Шанс крита", "dodge": "Шанс уклонения", "combo": "Шанс комбо", "suppression": "Шанс Эге-подавления"}
CHANCE_LEVEL_STEP = 0.1  # за каждый уровень игрока можно +0.1% к одному шансу

# Шансы работают с 4 раунда включительно; после каждого срабатывания шанс падает в 2 раза
CHANCES_FROM_ROUND = 4

# ---------------------------------------------------------------------------
# Ранговый бой
# ---------------------------------------------------------------------------
RANKS = [
    {"key": "wood",     "name": "Деревянный",        "img": "/app/img/ranks/wood.png",     "group": "Начальная",        "min": 0,
     "marks": [(0, 20), (20, 50), (50, 100), (100, 150), (150, 250)]},
    {"key": "stone",    "name": "Каменный",          "img": "/app/img/ranks/stone.png",    "group": "Начальная",        "min": 250,
     "marks": [(250, 300), (300, 350), (350, 500), (500, 600), (600, 700)]},
    {"key": "iron",     "name": "Железный",          "img": "/app/img/ranks/iron.png",     "group": "Начальная",        "min": 700,
     "marks": [(700, 800), (800, 900), (900, 1100), (1100, 1300), (1300, 1500)]},
    {"key": "gold",     "name": "Золотой",           "img": "/app/img/ranks/gold.png",     "group": "Продвинутая",      "min": 1500,
     "marks": [(1500, 1600), (1600, 1800), (1800, 2000), (2000, 2200), (2200, 2500)]},
    {"key": "diamond",  "name": "Алмазный",          "img": "/app/img/ranks/diamond.png",  "group": "Продвинутая",      "min": 2500,
     "marks": [(2500, 2600), (2600, 2800), (2800, 3500), (3500, 3800), (3800, 4000)]},
    {"key": "emerald",  "name": "Изумрудный",        "img": "/app/img/ranks/emerald.png",  "group": "Продвинутая",      "min": 4000,
     "marks": [(4000, 4200), (4200, 4400), (4400, 4600), (4600, 4800), (4800, 5000)]},
    {"key": "pro",      "name": "Профессиональный",  "img": "/app/img/ranks/pro.png",      "group": "Профессиональный", "min": 5000,
     "marks": []},
]
RANK_START_MMR = 0

# Правила рангов по Лёше: (wins_needed, ban_count, mmr_win_min..max, mmr_lose_min..max, требования)
RANK_RULES = {
    "wood":     {"wins": 1, "ban": 0,  "win": (30, 50), "lose": (5, 10),  "req_chars": 0,  "req_lvl": 0},
    "stone":    {"wins": 1, "ban": 0,  "win": (30, 50), "lose": (10, 15), "req_chars": 0,  "req_lvl": 0},
    "iron":     {"wins": 2, "ban": 0,  "win": (20, 50), "lose": (15, 30), "req_chars": 0,  "req_lvl": 0},
    "gold":     {"wins": 2, "ban": 3,  "win": (20, 40), "lose": (15, 30), "req_chars": 20, "req_lvl": 15},
    "diamond":  {"wins": 2, "ban": 5,  "win": (20, 40), "lose": (20, 30), "req_chars": 20, "req_lvl": 15},
    "emerald":  {"wins": 3, "ban": 10, "win": (10, 40), "lose": (20, 40), "req_chars": 20, "req_lvl": 15},
    "pro":      {"wins": 3, "ban": 15, "win": (10, 20), "lose": (15, 20), "req_chars": 25, "req_lvl": 18},
}

# ---------------------------------------------------------------------------
# Кастомизация профиля (как в Brawl Stars)
# ---------------------------------------------------------------------------
PROFILE_ICONS = ["[[moon]]","[[blood]]","[[fire]]","[[ice]]","[[void]]","[[rift]]","[[skull]]","[[spark]]","[[bolt]]","[[leaf]]","[[crystal]]","[[gear]]","[[crown]]","[[dragon]]","[[scorpion]]","[[wolf]]","[[eagle]]","[[target]]","[[dice]]","[[card]]","[[trophy]]","[[sword]]"]
# Keep saved profiles and cached clients from the former emoji-based API working.
_LEGACY_PROFILE_EMOJIS = ["🌒","🩸","🔥","🧊","🕳️","🌀","💀","✨","⚡","🌿","💎","⚙️","👑","🐉","🦂","🐺","🦅","🎯","🎲","🃏","🏆","⚔️"]
LEGACY_PROFILE_ICONS = dict(zip(_LEGACY_PROFILE_EMOJIS, PROFILE_ICONS))
PROFILE_FRAMES = [
    {"key": "none",   "name": "Без рамки",   "cls": ""},
    {"key": "bronze", "name": "Бронза",      "cls": "frame-bronze"},
    {"key": "silver", "name": "Серебро",     "cls": "frame-silver"},
    {"key": "gold",   "name": "Золото",      "cls": "frame-gold"},
    {"key": "dark",   "name": "Тьма",        "cls": "frame-dark"},
    {"key": "neon",   "name": "Неон",        "cls": "frame-neon"},
    {"key": "fire",   "name": "Пламя",       "cls": "frame-fire"},
    {"key": "frost",  "name": "Лёд",         "cls": "frame-frost"},
]
PROFILE_TITLES = ["Новичок", "Воин Тьмы", "Искатель", "Разрушитель", "Повелитель", "Легенда Арены", "Мастер Клинка", "Хранитель Пустоты", "Чемпион", "Неуязвимый"]
PROFILE_BACKGROUNDS = [
    {"key": "default", "name": "По умолчанию", "cls": ""},
    {"key": "space",   "name": "Космос",       "cls": "bg-space"},
    {"key": "ember",   "name": "Угли",         "cls": "bg-ember"},
    {"key": "abyss",   "name": "Бездна",       "cls": "bg-abyss"},
    {"key": "royal",   "name": "Королевский",  "cls": "bg-royal"},
]

# ---------------------------------------------------------------------------
# Прокачка и тьма (по Лёше)
# ---------------------------------------------------------------------------
DARKNESS_UPGRADE_COSTS = {1: 15, 2: 25, 3: 50, 4: 100, 5: 110, 6: 200, 7: 250, 8: 450, 9: 500, 10: 800,
                          11: 15, 12: 25, 13: 50, 14: 100, 15: 110, 16: 200, 17: 250, 18: 450, 19: 500, 20: 1000}
EVO_COST_DARKNESS = 1500
RIFTS_PER_DAY = 8
RIFT_DARKNESS = 250
RIFT_ALL_SCROLLS = 2

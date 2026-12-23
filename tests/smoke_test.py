"""Смоук-тест движка и API: python tests/smoke_test.py"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ALLOW_UNSAFE_INIT", "1")
os.environ.setdefault("DB_PATH", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "test.db"))
if os.path.exists(os.environ["DB_PATH"]):
    os.remove(os.environ["DB_PATH"])

from vdsrpg import bot, config, engine, data as D, tgapi
from vdsrpg.api import app
from vdsrpg.store import get_player, save_player

fails = []


def check(name, cond):
    print(("PASS" if cond else "FAIL"), "-", name)
    if not cond:
        fails.append(name)


# --- affinity cycles ---
check("Огонь подавляет Лёд", D.suppresses("Огонь", "Лёд"))
check("Земля подавляет Огонь (последний подавляет первый)", D.suppresses("Земля", "Огонь"))
check("Лёд подавляет Воду (внутри цикла)", D.suppresses("Лёд", "Вода"))
check("Лёд подавляет Свет (мета: цикл1>цикл4)", D.suppresses("Лёд", "Свет"))
check("Лёд НЕ подавляет Порядок", not D.suppresses("Лёд", "Порядок"))
check("Лёд НЕ подавляет Жизнь", not D.suppresses("Лёд", "Жизнь"))
check("40 особенностей", sum(len(v) for v in D.AFF_CYCLES.values()) == 40)

# --- exp curve ---
check("exp: ур1=30", D.exp_needed(1) == 30)
check("exp: ур2=100", D.exp_needed(2) == 100)
check("exp: ур3=500", D.exp_needed(3) == 500)
check("exp: ур4=675", D.exp_needed(4) == 675)
check("exp: ур5 ~ 675*1.1265", abs(D.exp_needed(5) - 675 * 1.1265) < 1)
check("множитель главы 1 = 1", D.chapter_mult(1) == 1)
check("множитель главы 9 = 54", D.chapter_mult(9) == 54)

# --- locations ---
locs1 = D.gen_locations(1)
check("35 локаций в главе", len(locs1) == 35)
check("лок 1-5: 5 слабых", all(l["mobs"] == ["weak"] * 5 for l in locs1[:5]))
check("лок 6-10: 6 слабых + 2 средних", all(l["mobs"] == ["weak"] * 6 + ["medium"] * 2 for l in locs1[5:10]))
check("лок 11 — босс", locs1[10]["mobs"] == ["boss"])
check("в главе 1 три босса (11, 23, 35)", [l["n"] for l in locs1 if l["is_boss"]] == [11, 23, 35])
check("обычная локация дает 100 тьмы", locs1[0]["darkness"] == 100)
check("босс дает 1500 тьмы", locs1[10]["darkness"] == 1500)
check("каждая шестая локация дает 100 + 500 бонуса",
      all(locs1[loc - 1]["darkness"] == 600 for loc in range(6, D.LOCS_PER_CHAPTER + 1, 6)))
check("награда за локации не растет от номера главы", D.gen_locations(2)[0]["darkness"] == 100)
locs2 = D.gen_locations(2)
check("глава 2: первая половина — 3 сильных", locs2[0]["mobs"] == ["strong"] * 3)
check("глава 2: вторая половина — 5 сильных", locs2[20]["mobs"] == ["strong"] * 5)

# --- player & battle ---
p = engine.new_player(1, "Тестер")
engine.add_character(p, "shadow_seeker")
check("HP игрока 1 ур = 20+1 (+5 от питомца)", engine.player_max_hp(p) == 20 + 1 + 5)
check("команда 1 человек на 1 ур.", engine.team_size(p) == 1)
p["level"] = 5
check("команда 3 человека на 5 ур.", engine.team_size(p) == 3)

p = engine.new_player(1, "Тестер")
engine.add_character(p, "shadow_seeker")
p["darkness"] = 10**12
r = engine.battle(p, 1, 1)
check("бой на лок 1 проходит", r["ok"] and r["win"])
check("обычная первая локация награждает 100 тьмы", r["rewards"]["darkness"] == 100)
check("есть награды", r["rewards"] and r["rewards"]["exp"] > 0 and r["rewards"]["darkness"] > 0)
r2 = engine.battle(p, 1, 1)
check("первое перерождение даёт половину опыта", abs(r2["rewards"]["exp"] - r["rewards"]["exp"] / 2) <= 1)
r3 = engine.battle(p, 1, 1)
check("дальнейшие перерождения не дают опыта", r3["rewards"]["exp"] == 0)

# боссовая локация (персонажа предварительно усиливаем)
bc = p["characters"][0]
bc["level"] = 12
p["level"] = 12
rb = engine.battle(p, 1, 11)
check("бой с боссом", rb["ok"] and rb["win"] and rb["rewards"]["exp"] >= 500)
check("босс награждает 1500 тьмы", rb["rewards"]["darkness"] == 1500)
r_clear1 = engine.battle(p, 1, 35)
check("первая глава дает 2600 вместо 1100 за главу", r_clear1["win"] and r_clear1["rewards"].get("chapter_clear") == 2600 and r_clear1["rewards"]["darkness"] == 4100)

# материалы на лок 12 с кд
p2 = engine.new_player(2, "Зельевар")
c2 = engine.add_character(p2, "shadow_seeker")
c2["level"] = 12
p2["level"] = 12
p2["team"] = [c2["id"]]
p2["darkness"] = 10**12
rm = engine.battle(p2, 1, 12)
check("каждая шестая локация начисляет 500 бонусных тьмы", rm["rewards"]["darkness"] == 600)
check("материал падает с локации 12", sum(rm["rewards"]["materials"].values()) == 1)
rm2 = engine.battle(p2, 1, 12)
check("кд 30 минут на материалы", sum(rm2["rewards"]["materials"].values()) == 0)

# --- leveling & chances ---
p3 = engine.new_player(3, "Ап")
engine.add_character(p3, "shadow_seeker")
p3["exp"] = D.exp_needed(1)
engine.battle(p3, 1, 1)
check("levelup сработал", p3["level"] >= 2 and p3["pending_points"] >= 1)
ok = engine.allocate_point(p3, "crit")
check("+0.1% к crit", ok["ok"] and abs(p3["chances"]["crit"] - (D.BASE_CHANCES["crit"] + 0.1)) < 1e-9)

# --- character upgrade & scrolls ---
expected_upgrade_costs = [15, 25, 50, 100, 110, 200, 250, 450, 500, 800, 15, 25, 50, 100, 110, 200, 250, 450, 500, 1000]
check("стоимость прокачки по уровням совпадает с заданной таблицей",
      [D.DARKNESS_UPGRADE_COSTS.get(level) for level in range(1, 21)] == expected_upgrade_costs)
p4 = engine.new_player(4, "Прокачка")
c = engine.add_character(p4, "light_shadow")  # 7★
p4["darkness"] = 10**9
p4["level"] = 40
ok, _ = engine.can_upgrade(p4, c)
check("прокачка 1→2 доступна", ok)
r = engine.upgrade_character(p4, c["id"])
check("уровень персонажа вырос", r["ok"] and c["level"] == 2)
c["level"] = 4
p4["scrolls"] = 0
ok, err = engine.can_upgrade(p4, c)
check("4→5 требует свиток", not ok and "свиток" in err.lower())
p4["scrolls"] = 1
c["level"] = 14
ok, err = engine.can_upgrade(p4, c)
check("14→15 при 40 ур. игрока и свитке — доступно", ok)
p4["level"] = 10
ok, err = engine.can_upgrade(p4, c)
check("14→15 при 10 ур. игрока запрещено (нужен 22)", not ok and "22" in err)

# --- evolution ---
c["level"] = 20
r = engine.evolve_character(p4, c["id"])
check("эволюция 0→1", r["ok"] and c["evo"] == 1)
for _ in range(4):
    engine.evolve_character(p4, c["id"])
check("эволюция до 5 с доп. особенностями", c["evo"] == 5 and len(c["affinities"]) == 3)
check("подавление на 5-й эволюции = 1.5", abs(engine.suppress_mult("Огонь", "Лёд", 5) - 1.5) < 1e-9)

# --- gacha ---
p5 = engine.new_player(5, "Гача")
p5["egez"] = 1000
r = engine.open_pack(p5)
check("колода открывается", r["ok"])

# --- brewing ---
p6 = engine.new_player(6, "Алхимик")
engine.add_character(p6, "shadow_seeker")
p6["materials"] = {m: 10 for m in D.MATERIALS}
r = engine.start_brew(p6, "minor_elixir")
check("варка началась", r["ok"])
p6["brews"][-1]["ready_at"] = 0
r = engine.claim_brew(p6, p6["brews"][0]["id"] if p6["brews"] else "x")
p6["potions"]["minor_elixir"] = 1
p6["hp"] = 1
r = engine.use_potion(p6, "minor_elixir")
check("зелье лечит игрока", r["ok"] and p6["hp"] > 1)

# --- gear equip ---
p7 = engine.new_player(7, "Лутер")
c7 = engine.add_character(p7, "flame_echo")
engine.add_loot(p7, 5)
item = p7["items"][0]
r = engine.equip(p7, c7["id"], item["id"])
check("экипировка работает", r["ok"] and len(p7["items"]) == 4)
check("публичная карточка бойца содержит поле описания", "desc" in engine.public_character(c7, p7))

# --- rift encounters ---
rift_player = engine.new_player(70, "Разлом")
engine.add_character(rift_player, "shadow_seeker")
check("новому игроку доступна только первая глава для разломов", engine.unlocked_chapters(rift_player) == [1])
rift_player["progress"][f"1:{D.LOCS_PER_CHAPTER}"] = 1
check("после босса главы 1 для разломов открыты главы 1 и 2", engine.unlocked_chapters(rift_player) == [1, 2])
rift_start = engine.start_rift_battle(rift_player)
rift_battle = rift_start.get("battle", {})
rift_enemies = rift_battle.get("enemies", [])
rift_sources = [(e.get("source_chapter"), e.get("source_loc")) for e in rift_enemies]
check("разлом запускает пошаговый бой с тремя врагами", rift_start.get("ok") and rift_battle.get("mode") == "rift" and len(rift_enemies) == 3)
check("враги разлома взяты из разных локаций открытых глав", len(set(rift_sources)) == 3 and {1, 2}.issubset({ch for ch, _ in rift_sources}) and all(ch in [1, 2] for ch, _ in rift_sources))
rift_resume = engine.start_rift_battle(rift_player)
check("активный бой в разломе можно возобновить", rift_resume.get("ok") and rift_resume.get("resumed") is True and len(rift_resume.get("battle", {}).get("enemies", [])) == 3)
rift_pending_before = [(e.get("source_chapter"), e.get("source_loc"), e.get("mtype")) for e in rift_enemies]
rift_player["battle_session"]["fighters"][0]["hp"] = 0
rift_loss = engine.battle_turn(rift_player, [])
check("поражение не тратит разлом и сохраняет ту же встречу", rift_loss.get("battle", {}).get("win") is False and rift_player["rifts"]["closed"] == 0 and rift_player["rifts"].get("pending"))
rift_retry = engine.start_rift_battle(rift_player)
retry_enemies = rift_retry.get("battle", {}).get("enemies", [])
check("после поражения можно повторить тот же состав врагов", [(e.get("source_chapter"), e.get("source_loc"), e.get("mtype")) for e in retry_enemies] == rift_pending_before)

def win_rift_quickly(player):
    result = None
    for _ in range(4):
        sess = player.get("battle_session")
        if not sess:
            break
        fighter = sess["fighters"][0]
        fighter["hp"] = 10**9
        fighter["stats"]["str"] = 10**6
        fighter["stats"]["will"] = 10**6
        target = next((e for e in sess["enemies"] if e["hp"] > 0), None)
        if not target:
            break
        result = engine.battle_turn(player, [{"char_id": fighter["char_id"], "type": "attack", "target": target["idx"]}])
    return result

rift_progress_before = dict(rift_player["progress"])
rift_darkness_before = rift_player["darkness"]
rift_win = win_rift_quickly(rift_player)
check("победа закрывает разлом за 250 тьмы без изменения кампании",
      rift_win and rift_win.get("battle", {}).get("win") is True and rift_player["rifts"]["closed"] == 1 and
      rift_player["darkness"] == rift_darkness_before + D.RIFT_DARKNESS and rift_player["progress"] == rift_progress_before)
rift_rewards = (rift_win or {}).get("rewards", {})
check("победа в разломе не выдает кампанийные награды",
      rift_rewards.get("exp") == 0 and rift_rewards.get("egez") == 0 and
      not rift_rewards.get("materials") and not rift_rewards.get("scroll") and
      rift_rewards.get("scrolls", 0) == 0 and "chapter_clear" not in rift_rewards and
      not (rift_win or {}).get("levelups"))
rift_player["rifts"]["closed"] = D.RIFTS_PER_DAY - 1
rift_player["scrolls"] = 0
rift_start_last = engine.start_rift_battle(rift_player)
rift_last = win_rift_quickly(rift_player)
check("последняя из восьми побед выдаёт два свитка прокачки",
      rift_start_last.get("ok") and rift_last and rift_last.get("battle", {}).get("win") is True and
      rift_player["rifts"]["closed"] == D.RIFTS_PER_DAY and rift_player["scrolls"] == D.RIFT_ALL_SCROLLS)
check("после восьми побед нельзя начать девятый разлом", not engine.start_rift_battle(rift_player).get("ok"))

# --- API через тестовый клиент ---
app.config["TESTING"] = True
client = app.test_client()
init = "tg_id=42&first_name=API"
rv = client.post("/api/auth", json={"initData": init})
check("API auth (unsafe dev mode)", rv.get_json()["ok"])

# Telegram main menu: exercise send/edit paths without making network calls.
bot_calls = {"sent": [], "edited": [], "answered": [], "menu": []}
_original_token = config.BOT_TOKEN
_original_tgapi = {name: getattr(tgapi, name) for name in ("send_message", "edit_message", "answer_callback", "set_chat_menu_button")}
try:
    config.BOT_TOKEN = "test-token"
    tgapi.send_message = lambda *args, **kwargs: bot_calls["sent"].append((args, kwargs))
    tgapi.edit_message = lambda *args, **kwargs: bot_calls["edited"].append((args, kwargs))
    tgapi.answer_callback = lambda *args, **kwargs: bot_calls["answered"].append((args, kwargs))
    tgapi.set_chat_menu_button = lambda *args, **kwargs: bot_calls["menu"].append((args, kwargs))
    bot.handle_update({"message": {"message_id": 1, "chat": {"id": 50, "type": "private"},
                        "from": {"id": 50, "first_name": "BotTester"}, "text": "/start"}})
    bot.handle_update({"callback_query": {"id": "cb-1", "data": "profile", "from": {"id": 50, "first_name": "BotTester"},
                        "message": {"message_id": 2, "chat": {"id": 50, "type": "private"}}}})
finally:
    config.BOT_TOKEN = _original_token
    for name, fn in _original_tgapi.items():
        setattr(tgapi, name, fn)
check("бот показывает главное меню и кнопку запуска", len(bot_calls["sent"]) == 1 and "VDS RPG" in bot_calls["sent"][0][0][2] and bool(bot_calls["menu"]))
check("бот переключает профиль в том же сообщении по callback", len(bot_calls["edited"]) == 1 and "Уровень" in bot_calls["edited"][0][0][3] and len(bot_calls["answered"]) == 1)
check("команды бота включают переход к отряду", any(item["command"] == "team" for item in bot.COMMANDS))

_setup_config = {name: getattr(config, name) for name in ("BOT_TOKEN", "PUBLIC_URL", "SETUP_SECRET")}
_setup_tgapi = {name: getattr(tgapi, name) for name in ("set_webhook", "set_my_commands", "get_me")}
_setup_calls = {}
try:
    config.BOT_TOKEN, config.PUBLIC_URL, config.SETUP_SECRET = "test-token", "https://example.invalid", "setup-test"
    tgapi.set_webhook = lambda token, url: _setup_calls.update(webhook=(token, url))
    tgapi.set_my_commands = lambda token, commands: _setup_calls.update(commands=(token, commands))
    tgapi.get_me = lambda token: {"username": "test_bot"}
    setup_response = client.get("/setup?secret=setup-test")
    setup_bad_secret = client.get("/setup?secret=wrong")
finally:
    for name, value in _setup_config.items():
        setattr(config, name, value)
    for name, fn in _setup_tgapi.items():
        setattr(tgapi, name, fn)
check("setup регистрирует webhook и актуальные команды бота", setup_response.status_code == 200 and
      _setup_calls.get("webhook") == ("test-token", "https://example.invalid/webhook") and
      _setup_calls.get("commands") == ("test-token", bot.COMMANDS))
check("setup требует секрет", setup_bad_secret.status_code == 403)

cutscene_init = "tg_id=44&first_name=Cutscene"
cutscene_start = client.post("/api/battle/start", json={"initData": cutscene_init, "chapter": 1, "loc": 1}).get_json()
cutscene_turn = {}
if cutscene_start.get("ok"):
    start_battle_view = cutscene_start.get("battle", {})
    first_fighter = (start_battle_view.get("fighters") or [{}])[0]
    first_enemy = (start_battle_view.get("enemies") or [{}])[0]
    cutscene_turn = client.post("/api/battle/turn", json={"initData": cutscene_init, "actions": [{
        "char_id": first_fighter.get("char_id"), "type": "attack", "target": first_enemy.get("idx", 0)
    }]}).get_json()
check("API пошагового боя передает события катсцен в клиент",
      cutscene_start.get("ok") and any(e.get("kind") == "hit" and e.get("attacker", {}).get("side") == "ally" for e in cutscene_turn.get("battle", {}).get("events", [])))
if cutscene_turn.get("battle", {}).get("over") is False:
    client.post("/api/battle/abandon", json={"initData": cutscene_init})
rv = client.post("/api/brewing", json={"initData": init})
brewing = rv.get_json()
check("API алхимии отдает рецепты, ингредиенты и варки",
      brewing.get("ok") and len(brewing.get("potions", [])) == len(D.POTIONS) and brewing.get("materials") is not None and brewing.get("brews") is not None)
rv = client.post("/api/battle", json={"initData": init, "chapter": 1, "loc": 1})
j = rv.get_json()
check("API бой", j["ok"] and j["win"])
rv = client.post("/api/campaign", json={"initData": init})
check("API campaign: 9 глав", len(rv.get_json()["chapters"]) == 9)
chapters = rv.get_json()["chapters"]
check("API campaign: открыта только глава 1", chapters[0]["unlocked"] and not any(c["unlocked"] for c in chapters[1:]))
rv = client.post("/api/battle", json={"initData": init, "chapter": 2, "loc": 1})
check("API: бой в закрытой главе 2 отклонён", rv.get_json()["ok"] is False)
lock_init = "tg_id=43&first_name=Lock"
rv = client.post("/api/campaign", json={"initData": lock_init})
locs1 = rv.get_json()["chapters"][0]["locations"]
check("API campaign: лок 1 открыт, лок 2 закрыт", locs1[0]["locked"] is False and locs1[1]["locked"] is True)
rv = client.post("/api/battle", json={"initData": lock_init, "chapter": 1, "loc": 2})
check("API: бой на закрытой локации 2 отклонён", rv.get_json()["ok"] is False)
rift_api_init = "tg_id=47&first_name=RiftAPI"
rift_status = client.post("/api/rifts/status", json={"initData": rift_api_init}).get_json()
check("API разломов показывает только открытую главу 1", rift_status.get("unlocked_chapters") == [1] and rift_status.get("rifts", {}).get("closed") == 0)
rift_api_start = client.post("/api/rifts/start", json={"initData": rift_api_init}).get_json()
rift_api_battle = rift_api_start.get("battle", {})
rift_api_enemies = rift_api_battle.get("enemies", [])
check("API запускает бой в разломе с адресами исходных глав и локаций",
      rift_api_start.get("ok") and rift_api_battle.get("mode") == "rift" and len(rift_api_enemies) == 3 and
      all(e.get("source_chapter") == 1 and e.get("source_loc") for e in rift_api_enemies))
legacy_close = client.post("/api/rifts/close", json={"initData": rift_api_init})
rift_status_after_close = client.post("/api/rifts/status", json={"initData": rift_api_init}).get_json()
check("старый endpoint не выдаёт награду без победы в бою",
      legacy_close.status_code == 400 and rift_status_after_close.get("rifts", {}).get("closed") == 0)
rift_api_sources = [(e.get("source_chapter"), e.get("source_loc"), e.get("mtype")) for e in rift_api_enemies]
client.post("/api/battle/abandon", json={"initData": rift_api_init})
rift_api_retry = client.post("/api/rifts/start", json={"initData": rift_api_init}).get_json()
check("API сохраняет состав разлома после выхода из незавершённого боя",
      [(e.get("source_chapter"), e.get("source_loc"), e.get("mtype")) for e in rift_api_retry.get("battle", {}).get("enemies", [])] == rift_api_sources)
client.post("/api/battle/abandon", json={"initData": rift_api_init})

rift_unlock_init = "tg_id=48&first_name=RiftUnlock"
client.post("/api/auth", json={"initData": rift_unlock_init})
rift_unlock_player = get_player(os.environ["DB_PATH"], 48)
rift_unlock_player["progress"][f"1:{D.LOCS_PER_CHAPTER}"] = 1
save_player(os.environ["DB_PATH"], 48, rift_unlock_player)
rift_unlock_status = client.post("/api/rifts/status", json={"initData": rift_unlock_init}).get_json()
rift_unlock_start = client.post("/api/rifts/start", json={"initData": rift_unlock_init}).get_json()
rift_unlock_enemies = rift_unlock_start.get("battle", {}).get("enemies", [])
check("API разлома смешивает мобов глав 1 и 2, но не закрытой главы 3",
      rift_unlock_status.get("unlocked_chapters") == [1, 2] and
      {e.get("source_chapter") for e in rift_unlock_enemies} == {1, 2})
rift_unlock_progress_before = dict(rift_unlock_player["progress"])
rift_unlock_darkness_before = rift_unlock_player["darkness"]
rift_api_turn = None
for _ in range(4):
    current = get_player(os.environ["DB_PATH"], 48)
    session = current.get("battle_session")
    if not session:
        break
    fighter = session["fighters"][0]
    fighter["hp"] = 10**9
    fighter["stats"]["str"] = 10**6
    fighter["stats"]["will"] = 10**6
    if session["round"] == 1:
        for enemy in session["enemies"]:
            enemy["hp"] = 1
    target = next((e for e in session["enemies"] if e["hp"] > 0), None)
    save_player(os.environ["DB_PATH"], 48, current)
    rift_api_turn = client.post("/api/battle/turn", json={"initData": rift_unlock_init, "actions": [{
        "char_id": fighter["char_id"], "type": "attack", "target": target["idx"]
    }]}).get_json()
    if rift_api_turn.get("battle", {}).get("over"):
        break
rift_unlock_after = client.post("/api/rifts/status", json={"initData": rift_unlock_init}).get_json()
check("API засчитывает победу в разломе, выдаёт 250 тьмы и не меняет кампанию",
      rift_api_turn and rift_api_turn.get("battle", {}).get("win") is True and
      rift_api_turn.get("rewards", {}).get("darkness") == D.RIFT_DARKNESS and
      rift_unlock_after.get("rifts", {}).get("closed") == 1 and
      get_player(os.environ["DB_PATH"], 48)["darkness"] == rift_unlock_darkness_before + D.RIFT_DARKNESS and
      get_player(os.environ["DB_PATH"], 48)["progress"] == rift_unlock_progress_before)
rift_api_rewards = (rift_api_turn or {}).get("rewards", {})
check("API разлома не выдает опыт, материалы, обычные свитки или Э Gez",
      rift_api_rewards.get("exp") == 0 and rift_api_rewards.get("egez") == 0 and
      not rift_api_rewards.get("materials") and not rift_api_rewards.get("scroll") and
      rift_api_rewards.get("scrolls", 0) == 0 and "chapter_clear" not in rift_api_rewards and
      not (rift_api_turn or {}).get("levelups"))

rv = client.post("/api/gacha/open", json={"initData": init})
check("API gaча (есть 300 Э Gez на старте)", rv.get_json()["ok"])
rv = client.get("/health")
check("health", rv.get_json()["ok"])
rv = client.get("/api/meta")
check("API meta сообщает ключ стартового бойца для счётчика коллекции",
      rv.status_code == 200 and rv.get_json().get("start_character") == D.START_CHARACTER)
legacy_profile_init = "tg_id=49&first_name=LegacyProfile"
legacy_profile = client.post("/api/profile/customize", json={"initData": legacy_profile_init, "icon": "🔥"}).get_json()
check("API мигрирует и принимает профильные emoji от старых клиентов",
      legacy_profile.get("ok") and legacy_profile.get("profile", {}).get("icon") == "[[fire]]")
invalid_profile = client.post("/api/profile/customize", json={"initData": legacy_profile_init, "icon": "not-an-icon"})
check("API отклоняет неизвестные профильные иконки", invalid_profile.status_code == 400)
check("старые сохранённые профили мигрируют на локальные SVG-маркеры",
      engine._profile_view({"icon": "🌒"}).get("icon") == "[[moon]]")
rv = client.get("/app/")
check("мини-апп отдаёт index.html", rv.status_code == 200 and b"telegram-web-app.js" in rv.data)
check("index подключает локальный набор SVG-иконок", rv.status_code == 200 and b"/app/icons.js?v=20261107j" in rv.data)
check("редизайн подключает фирменные шрифты и обновляет кэш ресурсов",
      b"family=Onest" in rv.data and b"family=Unbounded" in rv.data and b"style.css?v=20261107j" in rv.data and b"app.js?v=20261107j" in rv.data)
check("пункт меню переименован в мастерскую",
      b"goWorkshop()" in rv.data and "Мастерская".encode("utf-8") in rv.data and "Инвентарь".encode("utf-8") not in rv.data)
rv = client.get("/app/img/battle/arena.jpg")
check("фон боевой арены отдаётся из статики", rv.status_code == 200 and rv.mimetype == "image/jpeg")
rv = client.get("/app/img/battle/fighter.png")
check("спрайт бойца отдаётся из статики", rv.status_code == 200 and rv.mimetype == "image/png")
rv = client.get("/app/app.js")
check("в app.js есть requestFullscreen + lockOrientation",
      rv.status_code == 200 and b"requestFullscreen" in rv.data and b"lockOrientation" in rv.data)
check("главное меню использует новую hub-компоновку",
      rv.status_code == 200 and b'class="hub"' in rv.data and b"hub-stage" in rv.data and b"hub-play" in rv.data)
profile_icons_match = re.search(rb"var PROFILE_ICONS = (\[[^\n;]+\]);", rv.data)
profile_icons = json.loads(profile_icons_match.group(1).decode("utf-8")) if profile_icons_match else []
profile_markers = [icon[2:-2] for icon in profile_icons if icon.startswith("[[") and icon.endswith("]]")]
check("иконки профиля напрямую совместимы с API", profile_icons == D.PROFILE_ICONS)
check("иконки профиля отрисовываются локальными SVG-маркерами", len(profile_markers) == len(profile_icons) and b"profileIconMarkup" not in rv.data and b"PROFILE_ICON_MARKERS" not in rv.data)
check("Telegram safe inset учитывает ширину экрана для имени игрока",
      rv.status_code == 200 and b"sideInset" in rv.data and b"window.innerWidth * 0.15" in rv.data)
check("экран бойцов содержит описание и прокачку",
      rv.status_code == 200 and b"fighter-description" in rv.data and b"fighter-upgrade" in rv.data)
check("разломы открываются отдельной вкладкой и показывают кнопку назад",
      rv.status_code == 200 and b'else if (TAB === "rifts") renderRifts();' in rv.data and b'TAB = "rifts";' in rv.data and b"setTgBack();" in rv.data)
check("разлом запускает пошаговый бой и показывает главу/локацию каждого врага",
      rv.status_code == 200 and b"/api/rifts/start" in rv.data and b"riftStart" in rv.data and b"source_chapter" in rv.data and b"battle-unit-source" in rv.data)
check("счётчик коллекции отдельно учитывает стартового бойца",
      rv.status_code == 200 and b"fighterCollectionProgress" in rv.data and b"META.start_character" in rv.data and b"total++" in rv.data and b"collected++" in rv.data)
check("кнопка админки доступна администратору в центре меню",
      rv.status_code == 200 and b"team-actions" in rv.data and b"admin-home" in rv.data and b"IS_ADMIN ?" in rv.data)
check("свои бойцы в бою получают портрет по char_id",
      rv.status_code == 200 and b"battle-hero-face" in rv.data and b"STATE.characters" in rv.data and b"u.char_id" in rv.data)
check("движок катсцен регистрирует сценарии и проигрывает события на арене",
      rv.status_code == 200 and b"registerBattleCutscene" in rv.data and b"playBattleCutscenes" in rv.data and b"battle-cutscene-layer" in rv.data and b"data-unit-id" in rv.data and b"BATTLE_CUTSCENE_AFFINITY_PALETTE" in rv.data)
check("атаки поддерживают сценарии удара, крита, комбо, снаряда, уклонения и защиты",
      rv.status_code == 200 and b"critical-slash" in rv.data and b"combo-slash" in rv.data and b"arcane-bolt" in rv.data and b"projectile" in rv.data and b"BATTLE_CUTSCENE_EFFECTS" in rv.data)
check("админский выбор персонажа — карусель с поиском, листанием и клавиатурой",
      rv.status_code == 200 and b"openAdminCharPicker" in rv.data and b"adminCharPickerFilter" in rv.data and b"adminCharPickerMove" in rv.data and b"adminCharPickerKey" in rv.data and b"adminCharPickerWheel" in rv.data)
check("коллекция бойцов поддерживает поиск, фильтры и клавиши стрелок/Enter",
      rv.status_code == 200 and b"fighterCardKey" in rv.data and b"filterFighters" in rv.data and b"fighter-filter-rarity" in rv.data and b"fighter-filter-affinity" in rv.data and b"fighter-filter-team" in rv.data)
check("мастерская разделена на алхимию и склад, показывает ингредиенты и вещи",
      rv.status_code == 200 and b"renderWorkshopAlchemy" in rv.data and b"renderWorkshopWarehouse" in rv.data and b"setWorkshopSection" in rv.data and b"ready_at" in rv.data and b"STATE.items" in rv.data)
rv = client.get("/app/icons.js")
check("SVG-иконки отдаются отдельным статическим файлом",
      rv.status_code == 200 and b"MutationObserver" in rv.data and b"<svg class=" in rv.data and
      all((marker + ':"').encode("utf-8") in rv.data for marker in profile_markers))
rv = client.get("/app/style.css")
check("в style.css есть landscape-медиазапрос", rv.status_code == 200 and b"orientation: landscape" in rv.data)
check("в style.css есть новый интерфейс главного меню",
      rv.status_code == 200 and b".hub {" in rv.data and b".hub-play" in rv.data and b"#menu_overlay .m-list" in rv.data)
check("редизайн применяет единый геометрический стиль к игровым экранам",
      rv.status_code == 200 and b".panel { border-top:3px solid var(--rift); }" in rv.data and b".pf-icon.on" in rv.data)
check("стили разломов и источников врагов доступны", rv.status_code == 200 and b".rift-step" in rv.data and b".battle-unit-source" in rv.data)
check("стили коллекции и описания бойцов отдаются", rv.status_code == 200 and b"fighter-hub" in rv.data and b"fighter-description" in rv.data)
check("стили выборов и фильтров бойцов отдаются", rv.status_code == 200 and b".fighter-filterbar" in rv.data and b".admin-char-picker-controls" in rv.data and b"admin-char-picker-card:focus-visible" in rv.data)
check("стили мастерской отдаются", rv.status_code == 200 and b".workshop-tabs" in rv.data and b".workshop-material-grid" in rv.data and b".workshop-item-grid" in rv.data)
check("ник не наезжает на верхние кнопки и валюты",
      rv.status_code == 200 and b"#tb-name" in rv.data and b"text-overflow: ellipsis" in rv.data and b"#topbar > .tb-side:first-child" in rv.data)
check("низкий мобильный экран использует компактный список без перекрытий",
      rv.status_code == 200 and b".team-actions" in rv.data and b"grid-auto-rows: minmax(57px, auto)" in rv.data and b".bsm .bottom .btn-play" in rv.data)
check("размер лиц бойцов адаптируется к формации",
      rv.status_code == 200 and b".battle-units.n1 .battle-hero-face" in rv.data and b".battle-units.n3 .battle-hero-face" in rv.data)
check("катсцены имеют слой, рывок, удар, вспышку, урон и дрожание камеры",
      rv.status_code == 200 and b".battle-cutscene-layer" in rv.data and b"@keyframes battle-cutscene-lunge" in rv.data and b"@keyframes battle-cutscene-impact" in rv.data and b"@keyframes battle-cutscene-damage" in rv.data and b"@keyframes battle-cutscene-camera" in rv.data)

# --- админ-панель ---
admin_init = "tg_id=5992994003&first_name=Admin"
rv = client.post("/api/auth", json={"initData": admin_init})
check("админ (5992994003) получен флаг admin", rv.get_json().get("admin") is True)
rv = client.post("/api/auth", json={"initData": init})
check("обычный игрок (42) — не админ", rv.get_json().get("admin") is False)
rv = client.post("/api/admin/players", json={"initData": init})
check("не-админу /api/admin/players запрещён (403)", rv.status_code == 403)
rv = client.post("/api/admin/players", json={"initData": admin_init})
j = rv.get_json()
check("админ видит список игроков", j["ok"] and j["total"] >= 2 and 5992994003 in j["admin_ids"])
rv = client.post("/api/admin/give", json={"initData": admin_init, "tg_id": 42, "darkness": 1000, "egez": 50, "scrolls": 2, "exp": 30})
check("админ выдаёт ресурсы", rv.get_json()["ok"] and rv.get_json()["state"]["darkness"] >= 1000)
rv = client.post("/api/admin/player", json={"initData": admin_init, "tg_id": 42})
check("админ смотрит профиль игрока", rv.get_json()["ok"] and rv.get_json()["state"]["level"] >= 2)
rv = client.post("/api/admin/reset", json={"initData": admin_init, "tg_id": 42})
check("админ сбрасывает игрока", rv.get_json()["ok"])
rv = client.post("/api/admin/broadcast", json={"initData": admin_init, "text": ""})
check("пустая рассылка отклонена", rv.status_code == 400)
rv = client.post("/api/admin/broadcast", json={"initData": init, "text": "test"})
check("не-админу рассылка запрещена (403)", rv.status_code == 403)

# --- регистрация ника, промокоды, техперерыв ---
reg_init = "tg_id=77&first_name=Новичок"
rv = client.post("/api/auth", json={"initData": reg_init})
check("новый игрок не зарегистрирован", rv.get_json()["state"]["registered"] is False)
rv = client.post("/api/register", json={"initData": reg_init, "name": "Теневой"})
check("регистрация ника", rv.get_json()["ok"] and rv.get_json()["name"] == "Теневой")
rv = client.post("/api/register", json={"initData": reg_init, "name": "Другой"})
check("повторная смена ника запрещена", rv.status_code == 400)
rv = client.post("/api/register", json={"initData": init, "name": "Теневой"})
check("чужой ник занят (409)", rv.status_code == 409)
rv = client.post("/api/player/rename", json={"initData": reg_init, "name": "X"})
check("rename после регистрации запрещён", rv.status_code == 400)

rv = client.post("/api/admin/promo/create", json={"initData": admin_init, "code": "start2026", "egez": 500, "darkness": 1000, "max_uses": 5})
check("админ создаёт промокод", rv.get_json()["ok"] and rv.get_json()["code"] == "START2026")
rv = client.post("/api/promo", json={"initData": reg_init, "code": "start2026"})
check("промокод активируется", rv.get_json()["ok"] and rv.get_json()["reward"]["egez"] == 500)
rv = client.post("/api/promo", json={"initData": reg_init, "code": "START2026"})
check("повторный промокод отклонён", rv.status_code == 400)
rv = client.post("/api/promo", json={"initData": reg_init, "code": "нет такого"})
check("несуществующий промокод отклонён", rv.status_code == 400)

rv = client.post("/api/admin/maintenance", json={"initData": admin_init, "on": True})
check("админ включает техперерыв", rv.get_json()["maintenance"] is True)
rv = client.post("/api/auth", json={"initData": reg_init})
check("auth сообщает о техперерыве", rv.get_json()["maintenance"] is True)
rv = client.post("/api/battle", json={"initData": reg_init, "chapter": 1, "loc": 1})
check("бой во время техперерыва заблокирован", rv.get_json()["ok"] is False and rv.get_json().get("maintenance") is True)
# админу во время техперерыва можно биться (maintenance не мешает), НО lock'и глав — для всех
adm_b = client.post("/api/battle", json={"initData": admin_init, "chapter": 1, "loc": 1})
check("админ во время техперерыва может биться на своей локации", adm_b.get_json()["ok"] is True)
adm_b2 = client.post("/api/battle", json={"initData": admin_init, "chapter": 3, "loc": 35})
check("замки глав действуют и на админа", adm_b2.get_json()["ok"] is False and "закрыта" in adm_b2.get_json().get("error", ""))
rv = client.post("/api/admin/maintenance", json={"initData": admin_init, "on": False})
check("админ выключает техперерыв", rv.get_json()["maintenance"] is False)
rv = client.post("/api/admin/give", json={"initData": admin_init, "tg_id": 77, "character": "crimson_echo"})
check("админ выдаёт персонажа", rv.get_json()["ok"] and any(c["key"] == "crimson_echo" for c in rv.get_json()["state"]["characters"]))

# Свиток прокачки: с любого босса падает всегда, но единоразово (проверяем на уровне движка)
bp = engine.new_player(424242, "Босс-Тестер")
bp["level"] = 60; bp["max_hp"] = engine.player_max_hp(bp); bp["hp"] = bp["max_hp"]
for ck in [c["key"] for c in D.CHARACTERS][:4]:
    bp["team"].append(engine.add_character(bp, ck, 60)["id"])
b1 = engine.battle(bp, 1, 11)
check("первый бой с боссом 1:11 — победа и свиток падает", b1["win"] and b1["rewards"]["scroll"] is True)
b2 = engine.battle(bp, 1, 11)
check("повторный бой с тем же боссом — свиток НЕ падает", b2["win"] and b2["rewards"]["scroll"] is False)
b3 = engine.battle(bp, 1, 23)
check("другой босс 1:23 — свиток снова падает", b3["win"] and b3["rewards"]["scroll"] is True)

print()
# --- Пошаговая боёвка ---
sb = engine.start_battle(bp, 2, 1)
check("start_battle создаёт сессию", sb["ok"] and sb["battle"]["round"] == 1)
view = sb.get("battle", {})
all_units = (view.get("fighters") or []) + (view.get("enemies") or [])
check("сцена боя отдаёт HP и броню для каждого бойца",
      bool(all_units) and all(all(k in u for k in ("hp", "max_hp", "armor", "max_armor")) for u in all_units))
check("сцена боя начинает с пустой очередью cutscene-событий", view.get("events") == [])
turns = 0
while bp.get("battle_session") and turns < 45:
    acts = [{"char_id": f["char_id"], "type": "attack", "target": bp["battle_session"]["enemies"][0]["idx"]}
            for f in bp["battle_session"]["fighters"] if f["hp"] > 0]
    rr = engine.battle_turn(bp, acts)
    turns += 1
check("пошаговый бой завершился победой", rr["ok"] and rr["battle"]["over"] and rr["battle"]["win"])
cutscene_events = rr["battle"].get("events") or []
check("пошаговый бой отдаёт адресованные события попадания и особенность для катсцен",
      any(e.get("kind") == "hit" and e.get("animation") and e.get("affinity") and e.get("attacker", {}).get("side") in ("ally", "enemy") and e.get("target", {}).get("side") in ("ally", "enemy") and e.get("damage", 0) > 0 for e in cutscene_events))
check("попадания изнашивают броню", any(e["armor"] < e["max_armor"] for e in rr["battle"]["enemies"]))
check("за победу выданы награды", rr.get("rewards") is not None and rr["rewards"]["exp"] > 0)
check("пошаговый бой начисляет 100 тьмы за обычную локацию", rr.get("rewards", {}).get("darkness") == 100)
check("сессия очищена после боя", bp.get("battle_session") is None)

# Награды за локи/главы в пошаговом бою должны совпадать с обычным боем.
p_step6 = engine.new_player(424243, "Бонус-лок")
sess_step6 = {"chapter": 1, "loc": 6, "enemies": [{"exp": 0}], "exp_buff": 0, "dark_buff": 0}
engine._apply_battle_win(p_step6, sess_step6)
check("пошаговый бой начисляет 500 бонуса за каждую шестую локацию",
      sess_step6["rewards"]["darkness"] == 600)
p_step_ch1 = engine.new_player(424244, "Глава-1")
sess_step_ch1 = {"chapter": 1, "loc": 35, "enemies": [{"exp": 0}], "exp_buff": 0, "dark_buff": 0}
engine._apply_battle_win(p_step_ch1, sess_step_ch1)
check("пошаговый бой дает 2600 за первую главу, без 1100 сверху",
      sess_step_ch1["rewards"]["darkness"] == 4100 and sess_step_ch1["rewards"].get("chapter_clear") == 2600)
p_step_ch2 = engine.new_player(424245, "Глава-2")
sess_step_ch2 = {"chapter": 2, "loc": 35, "enemies": [{"exp": 0}], "exp_buff": 0, "dark_buff": 0}
engine._apply_battle_win(p_step_ch2, sess_step_ch2)
check("пошаговый бой дает 1100 за завершение остальных глав",
      sess_step_ch2["rewards"]["darkness"] == 2600 and sess_step_ch2["rewards"].get("chapter_clear") == 1100)

if fails:
    print("FAILED:", fails)
    sys.exit(1)
print("ALL TESTS PASSED ✅")

"""Телеграм-бот (webhook): одно сообщение-меню с кнопками, разделы переключаются на месте."""
import html
import logging

from . import config, engine, tgapi
from .store import get_player, save_player

logger = logging.getLogger("vdsrpg.bot")

COMMANDS = [
    {"command": "start", "description": "Главное меню"},
    {"command": "profile", "description": "Мой профиль"},
    {"command": "team", "description": "Мой отряд"},
    {"command": "help", "description": "Как играть"},
    {"command": "admin", "description": "Админ-панель"},
]


def keyboard(page, is_admin=False):
    play = [{"text": "Играть", "web_app": {"url": config.WEBAPP_URL}}]
    if page != "home":
        return {"inline_keyboard": [play, [{"text": "Назад в меню", "callback_data": "home"}]]}
    rows = [play,
            [{"text": "Профиль", "callback_data": "profile"}, {"text": "Отряд", "callback_data": "team"}],
            [{"text": "Как играть", "callback_data": "help"}]]
    if is_admin:
        rows.append([{"text": "Админ-панель", "callback_data": "admin"}])
    return {"inline_keyboard": rows}


def ensure_player(tg_id, name):
    p = get_player(config.DB_PATH, tg_id)
    if p is None:
        p = engine.new_player(tg_id, name)
        engine.add_character(p, "shadow_seeker")
        save_player(config.DB_PATH, tg_id, p)
    return p


def page_text(page, tg_id, name):
    if page == "help":
        return ("<b>Как играть</b>\n\nСобирайте отряд теней, проходите локации по главам, "
                "варите зелья и открывайте колоды.\nИгра идёт в горизонтальном положении экрана.")
    if page == "admin":
        if tg_id not in config.ADMIN_IDS:
            return "Этот раздел только для администраторов."
        return "<b>Админ-панель</b>\n\nОткройте игру и перейдите в раздел «Админка»."
    if page == "home":
        return "<b>VDS RPG: Между Мирами</b>\n\nМы существа Тени. Своей формы у нас нет, но мы берём чужую силу."
    st = engine.public_state(ensure_player(tg_id, name))
    who = html.escape(st["name"])
    if page == "team":
        ids = st["team"]
        lines = [f"{html.escape(c['name'])}, уровень {c['level']}" for c in st["characters"] if c["id"] in ids]
        return f"<b>Отряд {len(ids)} из {st['team_size']}</b>\n\n" + ("\n".join(lines) or "Пока пусто. Выберите бойцов в игре.")
    ch = st["chances"]
    return (f"<b>{who}</b>\n"
            f"Уровень {st['level']}, опыт {st['exp']} из {st['exp_needed']}\n\n"
            f"<pre>Здоровье    {st['hp']}/{st['max_hp']}\n"
            f"Тьма        {st['darkness']}\n"
            f"Э Gez       {st['egez']}\n"
            f"Свитки      {st['scrolls']}\n\n"
            f"Крит        {ch['crit']:.1f}%\n"
            f"Уклонение   {ch['dodge']:.1f}%\n"
            f"Комбо       {ch['combo']:.1f}%\n"
            f"Подавление  {ch['suppression']:.1f}%</pre>")


def handle_update(update: dict) -> None:
    token = config.BOT_TOKEN
    if not token:
        logger.warning("BOT_TOKEN не задан, обновление пропущено")
        return
    callback = update.get("callback_query")
    message = callback.get("message") if callback else (update.get("message") or update.get("edited_message"))
    if callback:
        try:
            tgapi.answer_callback(token, callback["id"])
        except tgapi.TgApiError:
            pass
    if not message:
        return
    chat = message["chat"]
    # кнопки web_app работают только в личном чате
    if chat.get("type", "private") != "private":
        return
    user = (callback or message).get("from", {})
    tg_id = user.get("id", chat["id"])
    name = user.get("first_name") or user.get("username") or "Тень"

    if callback:
        page = callback.get("data")
    else:
        words = (message.get("text") or "").split()
        page = words[0].lstrip("/").split("@")[0] if words else "home"
    if page not in ("home", "profile", "team", "help", "admin"):
        if page == "start":
            ensure_player(tg_id, name)
            try:
                tgapi.set_chat_menu_button(token, chat_id=chat["id"], text="Играть", webapp_url=config.WEBAPP_URL)
            except tgapi.TgApiError:
                pass
        page = "home"

    text = page_text(page, tg_id, name)
    markup = keyboard(page, tg_id in config.ADMIN_IDS)
    if callback:
        try:
            tgapi.edit_message(token, chat["id"], message["message_id"], text, markup)
        except tgapi.TgApiError as e:
            logger.info("Сообщение не изменено: %s", e)
    else:
        tgapi.send_message(token, chat["id"], text, reply_markup=markup)

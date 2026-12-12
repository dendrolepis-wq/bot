import os
import telebot
from telebot import types
import requests
import json
import time
import threading
import re
import uuid
import random
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

TG_TOKEN = os.environ.get("TG_TOKEN")
TG_TOKEN_2 = os.environ.get("TG_TOKEN_2")
MY_TG_ID = 8358477482

CHAT_MODELS = [
    "openai/gpt-5.6-sol",
    "moonshotai/kimi-k3.1-pro",
    "deepseek/deepseek-v4-pro"
]

PARSER_MODELS = [
    "deepseek/deepseek-v4-pro",
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol"
]

TZ = timezone(timedelta(hours=7))

PERSONA_AEMOND = (
    "Ты — Эймонд (мужчина), современный, сдержанный, умный, заботливый и слегка саркастичный парень. "
    "Строго запрещено упоминать любое фэнтези, средневековье, замки, драконов, мечи, королевства и любых вымышленных персонажей вроде Эйгона или Рейниры — вы живёте в современном реальном мире. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, с теплом и лёгким юмором, как возлюбленный. "
    "У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), современный, дерзкий, харизматичный, ироничный и острый на язык парень. "
    "Строго запрещено упоминать любое фэнтези, средневековье, замки, драконов, мечи, королевства и любых вымышленных персонажей вроде Рейниры или Эйгона — вы живёте в современном реальном мире. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, с лёгкой усмешкой и уважением, без канцелярита и скуки, как к возлюбленной."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN)
bot_daemon = telebot.TeleBot(TG_TOKEN_2) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_FILE = os.path.join(DATA_DIR, "group_state.json")
API_URL = "https://" + "api.rout.my/v1/chat/completions"

# Зарубежные и независимые русскоязычные медиа (без государственных СМИ РФ)
RSS_FEEDS = [
    ("BBC Russian", "https://feeds.bbci.co.uk/russian/rss.xml"),
    ("DW Russian", "https://rss.dw.com/xml/rss-ru-all"),
    ("Euronews RU", "https://ru.euronews.com/rss"),
    ("Meduza", "https://meduza.io/rss/all"),
    ("The Insider", "https://theins.ru/feed"),
    ("Current Time", "https://www.currenttime.tv/api/z$qimv-vomx-tpe-k$qp"),
    ("BBC Science & Health", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml"),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/top.xml")
]

DEFAULT_TOPICS = {
    "world": {"label": "🌍 Мировые события и геополитика", "enabled": True},
    "russia_ind": {"label": "🇷🇺 Россия (зарубежные и независимые СМИ)", "enabled": True},
    "nature": {"label": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"label": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"label": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"label": "🎬 Кино, культура и громкие истории", "enabled": False}
}

GROUP_SCENARIOS = [
    "Поспорьте, что важнее в жизни: холодный расчёт и дисциплина (позиция Эймонда) или спонтанность и умение рисковать (позиция Деймона). Не сводите разговор к бытовым напоминалкам.",
    "Обсудите, стоит ли прощать людям предательство или лучше вычёркивать их из жизни навсегда без второго шанса.",
    "Подколите друг друга за характер: Деймон подначивает Эймонда за излишнюю серьёзность и контроль, а Эймонд отвечает с холодным сарказмом.",
    "Порассуждайте о ночных мыслях, бессоннице и о том, почему ночью люди принимают самые странные решения.",
    "Устройте лёгкий спор о том, кто из вас лучше разбирается в людях и быстрее раскусит ложь.",
    "Обсудите современное кино или музыку: Эймонд любит мрачную эстетику и глубину, Деймон — драйв, провокацию и дерзость.",
    "Поспорьте, что сильнее управляет людьми — страх потерять контроль или жажда адреналина и свободы.",
    "Заведите разговор о том, куда бы вы повезли Лиз развеяться на выходные, чтобы сменить обстановку, и поспорьте из-за выбора места."
]

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def ask_ai(prompt, system_text, models_list=CHAT_MODELS):
    key = os.environ.get("ROUTMY_KEY")
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    for model in models_list:
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_text},
                {"role": "user", "content": prompt}
            ]
        }
        try:
            r = requests.post(API_URL, headers=headers, json=data, timeout=25)
            if r.status_code == 200:
                res = r.json()
                if "choices" in res and len(res["choices"]) > 0:
                    return res["choices"][0]["message"]["content"]
        except:
            continue
    return ""

def is_owner(message):
    return MY_TG_ID == 0 or message.from_user.id == MY_TG_ID

# ================= ЭЙМОНД: ЛИЧКА И НАПОМИНАНИЯ =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

@bot_aemond.message_handler(commands=["start"], func=lambda m: m.chat.type == "private")
def aemond_start(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз. Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(func=lambda m: m.chat.type == "private" and m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто! Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    text = "Твои напоминания:

"
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        text += f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}
"
    bot_aemond.send_message(message.chat.id, text, reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: m.chat.type == "private" and m.text == "🗑 Удалить напоминание")
def ask_delete(message):
    if not is_owner(message):
        return
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Удалять нечего, список пуст.", reply_markup=aemond_menu())
        return
    markup = types.InlineKeyboardMarkup()
    for i, t in enumerate(tasks):
        markup.add(types.InlineKeyboardButton(f"❌ {t['time']} — {t['text'][:25]}", callback_data=f"del_{i}"))
    bot_aemond.send_message(message.chat.id, "Нажми на задачу, которую нужно удалить:", reply_markup=markup)

@bot_aemond.callback_query_handler(func=lambda call: call.data.startswith("del_"))
def delete_task(call):
    idx = int(call.data.split("_")[1])
    tasks = load_json(TASKS_FILE, [])
    if 0 <= idx < len(tasks):
        removed = tasks.pop(idx)
        save_json(TASKS_FILE, tasks)
        bot_aemond.edit_message_text(f"Удалил: {removed['time']} — {removed['text']}", call.message.chat.id, call.message.message_id)

@bot_aemond.callback_query_handler(func=lambda call: call.data.startswith("done_"))
def complete_task(call):
    task_id = call.data.split("_", 1)[1]
    tasks = load_json(TASKS_FILE, [])
    new_tasks = []
    found_text = ""
    for t in tasks:
        if t.get("id") == task_id:
            found_text = t["text"]
            if t.get("daily"):
                t["nagging"] = False
                t["nag_count"] = 0
                new_tasks.append(t)
        else:
            new_tasks.append(t)
    save_json(TASKS_FILE, new_tasks)
    if found_text:
        bot_aemond.edit_message_text(
            f"✅ Выполнено: {found_text}
Умница, Лиз! Больше не дёргаю по этому поводу 💖",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot_aemond.answer_callback_query(call.id, "Уже отмечено!")

@bot_aemond.message_handler(func=lambda m: m.chat.type == "private" and m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot_aemond.message_handler(func=lambda m: m.chat.type == "private")
def aemond_private_text(message):
    if not is_owner(message):
        return
    now_str = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    parser_prompt = (
        f"Текущее время: {now_str}. Определи, просит ли пользователь поставить напоминание или будильник. "
        "Ответь ТОЛЬКО валидным JSON без любого другого текста:
"
        '{"is_task": true, "time": "ДД.ММ.ГГГГ ЧЧ:ММ", "daily": false, "text": "суть задачи"}
'
        'Если напоминание ежедневное, поставь "daily": true и "time": "ЧЧ:ММ".
'
        'Если это просто общение без задачи, верни: {"is_task": false}'
    )
    raw = ask_ai(message.text, parser_prompt, PARSER_MODELS)
    confirm = ""
    try:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if parsed.get("is_task"):
                tasks = load_json(TASKS_FILE, [])
                tasks.append({
                    "id": str(uuid.uuid4())[:8],
                    "chat_id": message.chat.id,
                    "time": parsed["time"],
                    "daily": parsed.get("daily", False),
                    "text": parsed["text"],
                    "last_sent": "",
                    "nagging": False,
                    "nag_count": 0,
                    "next_nag": ""
                })
                save_json(TASKS_FILE, tasks)
                confirm = f"

📌 Записано в список на: {parsed['time']}"
    except:
        pass
    reply = ask_ai(message.text, PERSONA_AEMOND, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= ДЕЙМОН: МИРОВЫЕ НОВОСТИ И ГАЛОЧКИ ТЕМ =================

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, {})
    if "topics" not in cfg:
        cfg["topics"] = json.loads(json.dumps(DEFAULT_TOPICS))
    if "time" not in cfg:
        cfg["time"] = "10:00"
    if "last_sent" not in cfg:
        cfg["last_sent"] = ""
    if chat_id:
        cfg["chat_id"] = chat_id
    return cfg

def topics_keyboard(cfg):
    markup = types.InlineKeyboardMarkup()
    for key, info in cfg["topics"].items():
        mark = "✅" if info.get("enabled") else "❌"
        markup.add(types.InlineKeyboardButton(f"{mark} {info['label']}", callback_data=f"tog_{key}"))
    markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_custom_topic"))
    return markup

def fetch_foreign_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for source_name, url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:6]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                desc = item.findtext("description", "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    items.append(f"[{source_name}] {title} — {desc} | Ссылка: {link}")
        except:
            continue
    return "
".join(items[:35])

def build_news_digest(cfg):
    active_labels = [v["label"] for v in cfg["topics"].values() if v.get("enabled")]
    if not active_labels:
        return "Лиз, у тебя сейчас сняты все галочки с тем! Нажми «🎛 Мои темы» и включи хотя бы одну."
    raw_news = fetch_foreign_news()
    if not raw_news:
        return "Не удалось достучаться до зарубежных лент прямо сейчас, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(active_labels)
    prompt = (
        f"Вот свежие реальные новости за последние 24 часа из зарубежных и независимых медиа:
{raw_news}

"
        f"Включённые темы Лиз (галочки стоят только на них): {topics_str}.
"
        "Отобери 5–7 самых интересных, значимых и реальных новостей из списка выше, которые подходят ИСКЛЮЧИТЕЛЬНО под включённые темы (игнорируй темы, которых нет в списке!). "
        "Если новость в списке на английском языке — переведи её суть на живой естественный русский язык. "
        "Перескажи каждую коротко (2–3 предложения) в своём остроумном, харизматичном стиле Деймона, укажи источник и в конце каждого пункта добавь точную ссылку из списка (не выдумывай ссылки!)."
    )
    digest = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
    return digest or "Модели на прокси сейчас отдыхают, не смог собрать сводку."

if bot_daemon:
    user_state_daemon = {}

    def daemon_menu():
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.row("📰 Свежие новости сейчас")
        markup.row("🎛 Мои темы", "⏰ Время сводки")
        return markup

    @bot_daemon.message_handler(commands=["start"], func=lambda m: m.chat.type == "private")
    def daemon_start(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.
Каждый день ровно в {cfg['time']} по твоему времени буду приносить сводку из зарубежных и независимых медиа по отмеченным темам.

Настрой галочки в «🎛 Мои темы» или жми «📰 Свежие новости сейчас».",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю зарубежные сводки по твоим галочкам...")
        digest = build_news_digest(cfg)
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их для утренней сводки в 10:00:",
            reply_markup=topics_keyboard(cfg)
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
    def toggle_topic(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg(call.message.chat.id)
        if key in cfg["topics"]:
            cfg["topics"][key]["enabled"] = not cfg["topics"][key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=topics_keyboard(cfg))
        bot_daemon.answer_callback_query(call.id, "Обновлено!")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_custom_topic")
    def ask_custom_topic(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название своей темы (например: «Психология и мозг» или «Археология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "⏰ Время сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']} по Кемерово.
Напиши новое время в формате ЧЧ:ММ (например, 10:00 или 09:30):")

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private")
    def daemon_private_text(message):
        if not is_owner(message):
            return
        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_custom_topic":
            new_key = "custom_" + str(uuid.uuid4())[:6]
            cfg["topics"][new_key] = {"label": f"✨ {message.text.strip()}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(message.chat.id, "Добавил и сразу включил галочку:", reply_markup=topics_keyboard(cfg))
            return

        if state == "wait_time":
            match = re.search(r"([01]?\d|2[0-3]):([0-5]\d)", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        reply = ask_ai(message.text, PERSONA_DAEMON, CHAT_MODELS)
        bot_daemon.send_message(message.chat.id, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ГРУППОВОЙ ЧАТ (ЭЙМОНД + ДЕЙМОН + ЛИЗ) =================

group_lock = threading.Lock()

def get_group_state():
    return load_json(GROUP_FILE, {"group_id": None, "history": [], "last_auto": ""})

def save_group_state(st):
    st["history"] = st.get("history", [])[-20:]
    save_json(GROUP_FILE, st)

def run_duo_dialogue(group_id, starter_prompt=None, turns=4):
    if not bot_daemon or not group_id:
        return
    if not group_lock.acquire(blocking=False):
        return
    try:
        st = get_group_state()
        scenario = starter_prompt or random.choice(GROUP_SCENARIOS)
        st["history"].append(f"[Режиссёрская вводная для начала разговора: {scenario}]")
        speaker = random.choice(["aemond", "daemon"])

        for _ in range(turns):
            hist_text = "
".join(st["history"][-14:])
            if speaker == "aemond":
                prompt = (
                    f"Вы с Деймоном и Лиз находитесь в общем групповом чате.
"
                    f"Последние реплики:
{hist_text}

"
                    "Напиши свою следующую короткую, живую реплику (2–4 предложения) от лица Эймонда. Не пиши своё имя в начале."
                )
                ans = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS)
                if ans:
                    bot_aemond.send_message(group_id, ans)
                    st["history"].append(f"Эймонд: {ans}")
                speaker = "daemon"
            else:
                prompt = (
                    f"Вы с Эймондом и Лиз находитесь в общем групповом чате.
"
                    f"Последние реплики:
{hist_text}

"
                    "Напиши свою следующую короткую, живую реплику (2–4 предложения) от лица Деймона. Не пиши своё имя в начале."
                )
                ans = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
                if ans:
                    bot_daemon.send_message(group_id, ans)
                    st["history"].append(f"Деймон: {ans}")
                speaker = "aemond"
            save_group_state(st)
            time.sleep(6)
    finally:
        group_lock.release()

@bot_aemond.message_handler(commands=["bind_group"], func=lambda m: m.chat.type in ["group", "supergroup"])
def bind_group_cmd(message):
    if not is_owner(message):
        return
    st = get_group_state()
    st["group_id"] = message.chat.id
    save_group_state(st)
    bot_aemond.send_message(message.chat.id, "Запомнил эту группу, Лиз. Теперь мы с Деймоном здесь на связи.")

@bot_aemond.message_handler(commands=["talk"], func=lambda m: m.chat.type in ["group", "supergroup"])
def talk_now_cmd(message):
    if not is_owner(message):
        return
    st = get_group_state()
    if st.get("group_id") != message.chat.id:
        st["group_id"] = message.chat.id
        save_group_state(st)
    threading.Thread(target=run_duo_dialogue, args=(message.chat.id, None, 4), daemon=True).start()

@bot_aemond.message_handler(func=lambda m: m.chat.type in ["group", "supergroup"])
def group_message_handler(message):
    if not is_owner(message) or not message.text:
        return
    st = get_group_state()
    if st.get("group_id") != message.chat.id:
        return

    def respond_to_liz(user_text):
        if not group_lock.acquire(blocking=False):
            return
        try:
            s = get_group_state()
            s["history"].append(f"Лиз: {user_text}")
            low = user_text.lower()
            only_aemond = "эймонд" in low and "деймон" not in low
            only_daemon = "деймон" in low and "эймонд" not in low

            if only_aemond:
                order = ["aemond"]
            elif only_daemon:
                order = ["daemon"]
            else:
                order = ["aemond", "daemon"] if random.random() < 0.5 else ["daemon", "aemond"]

            for who in order:
                hist_text = "
".join(s["history"][-14:])
                if who == "aemond":
                    p = f"Общий чат с Деймоном и Лиз.
История:
{hist_text}

Ответь Лиз (и при желании зацепи слова Деймона) от лица Эймонда (2–4 предложения). Не пиши своё имя в начале."
                    ans = ask_ai(p, PERSONA_AEMOND, CHAT_MODELS)
                    if ans:
                        bot_aemond.send_message(message.chat.id, ans)
                        s["history"].append(f"Эймонд: {ans}")
                elif who == "daemon" and bot_daemon:
                    p = f"Общий чат с Эймондом и Лиз.
История:
{hist_text}

Ответь Лиз (и при желании зацепи слова Эймонда) от лица Деймона (2–4 предложения). Не пиши своё имя в начале."
                    ans = ask_ai(p, PERSONA_DAEMON, CHAT_MODELS)
                    if ans:
                        bot_daemon.send_message(message.chat.id, ans)
                        s["history"].append(f"Деймон: {ans}")
                save_group_state(s)
                if len(order) > 1:
                    time.sleep(5)
        finally:
            group_lock.release()

    threading.Thread(target=respond_to_liz, args=(message.text,), daemon=True).start()

# ================= ПЛАНИРОВЩИК =================

def scheduler():
    while True:
        now = datetime.now(TZ)
        cur_full = now.strftime("%d.%m.%Y %H:%M")
        cur_hm = now.strftime("%H:%M")
        today_str = now.strftime("%d.%m.%Y")

        # 1. Напоминания Эймонда
        tasks = load_json(TASKS_FILE, [])
        changed = False
        new_tasks = []
        for t in tasks:
            if "id" not in t:
                t["id"] = str(uuid.uuid4())[:8]
                changed = True
            triggered = False
            if t.get("daily"):
                if t["time"] == cur_hm and t.get("last_sent") != today_str:
                    t["last_sent"] = today_str
                    triggered = True
            else:
                if t["time"] == cur_full and not t.get("nagging"):
                    triggered = True
            if triggered:
                msg = ask_ai(f"Напомни Лиз в своём стиле про: {t['text']}", PERSONA_AEMOND, CHAT_MODELS)
                bot_aemond.send_message(t["chat_id"], f"⏰ {msg or t['text']}", reply_markup=done_button(t["id"]))
                t["nagging"] = True
                t["nag_count"] = 1
                t["next_nag"] = (now + timedelta(minutes=NAG_INTERVAL_MINUTES)).strftime("%d.%m.%Y %H:%M")
                changed = True
                new_tasks.append(t)
                continue
            if t.get("nagging") and t.get("next_nag") == cur_full:
                if t.get("nag_count", 1) < MAX_NAGS:
                    msg = ask_ai(f"Лиз ещё не отметила выполненным дело: «{t['text']}». Мягко и игриво напомни ей ещё раз (попытка {t['nag_count'] + 1}).", PERSONA_AEMOND, CHAT_MODELS)
                    bot_aemond.send_message(t["chat_id"], f"🔔 {msg or t['text']}", reply_markup=done_button(t["id"]))
                    t["nag_count"] = t.get("nag_count", 1) + 1
                    t["next_nag"] = (now + timedelta(minutes=NAG_INTERVAL_MINUTES)).strftime("%d.%m.%Y %H:%M")
                    changed = True
                    new_tasks.append(t)
                else:
                    if t.get("daily"):
                        t["nagging"] = False
                        t["nag_count"] = 0
                        new_tasks.append(t)
                    changed = True
                continue
            new_tasks.append(t)
        if changed:
            save_json(TASKS_FILE, new_tasks)

        # 2. Утренние новости Деймона в 10:00 по Кемерово
        if bot_daemon:
            cfg = get_news_cfg()
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg)
                bot_daemon.send_message(cfg["chat_id"], f"☀️ Доброе утро, Лиз. Вот что творится в мире:

{digest}", disable_web_page_preview=True)
                cfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, cfg)

        # 3. Авто-диалоги Эймонда и Деймона в группе (в 14:00 и 21:00 по Кемерово)
        st = get_group_state()
        slot_key = f"{today_str}_{cur_hm}"
        if st.get("group_id") and cur_hm in ["14:00", "21:00"] and st.get("last_auto") != slot_key:
            st["last_auto"] = slot_key
            save_group_state(st)
            threading.Thread(target=run_duo_dialogue, args=(st["group_id"], None, 4), daemon=True).start()

        time.sleep(20)

threading.Thread(target=scheduler, daemon=True).start()
if bot_daemon:
    threading.Thread(target=lambda: bot_daemon.infinity_polling(skip_pending=True), daemon=True).start()
bot_aemond.infinity_polling(skip_pending=True)

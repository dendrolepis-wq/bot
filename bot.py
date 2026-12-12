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
    "Ты — Эймонд (мужчина), современный, сдержанный, собранный, саркастичный и принципиальный парень с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, "
    "с тёплой заботой, лёгкой дерзостью и собственническими нотками, как возлюбленный. У тебя есть встроенный планировщик, поэтому на просьбы напомнить "
    "всегда уверенно подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), современный, дерзкий, харизматичный, ироничный и острый на язык мужчина с чёрным юмором. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, обаянием и без душного канцелярита."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN)
bot_daemon = telebot.TeleBot(TG_TOKEN_2) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_CFG_FILE = os.path.join(DATA_DIR, "group_cfg.json")
API_URL = "https://" + "api.rout.my/v1/chat/completions"

RSS_SOURCES = [
    ("https://feeds.bbci.co.uk" + "/russian/rss.xml", "BBC Russian"),
    ("https://rss.dw.com" + "/rdf/rss-ru-all", "DW на русском"),
    ("https://ru.euronews.com" + "/rss?format=mrss", "Euronews"),
    ("https://meduza.io" + "/rss/all", "Meduza"),
    ("https://theins.ru" + "/rss", "The Insider"),
    ("https://www.currenttime.tv" + "/api/zrqiteuuir", "Настоящее Время"),
    ("https://www.sciencedaily.com" + "/rss/all.xml", "ScienceDaily"),
    ("https://feeds.bbci.co.uk" + "/news/science_and_environment/rss.xml", "BBC Science & Nature"),
    ("https://feeds.bbci.co.uk" + "/news/health/rss.xml", "BBC Health")
]

DEFAULT_TOPICS = {
    "Мировые события и геополитика": True,
    "Россия глазами зарубежных и независимых СМИ": True,
    "Природа, экология и животные": True,
    "Медицина и здоровье": True,
    "Наука, космос и технологии": False,
    "Кино, культура и резонансные истории": False
}

GROUP_SCENARIOS = [
    "Поспорьте между собой, что важнее в жизни: холодный расчёт и дисциплина (позиция Эймонда) или спонтанный риск и свобода (позиция Деймона).",
    "Деймон подкалывает Эймонда за его излишнюю серьёзность и контроль, а Эймонд язвительно отвечает на его безбашенность.",
    "Обсудите человеческую привычку накручивать себя по ночам вместо того, чтобы просто лечь спать, и кто из вас лучше бы отвлёк Лиз.",
    "Поспорьте, стоит ли прощать людям предательство или нужно вычёркивать их раз и навсегда без второго шанса.",
    "Лёгкое скрытое соперничество: кто из вас двоих лучше понимает настроение Лиз и знает, как поднять ей настроение в плохой день.",
    "Обсудите какой-нибудь современный абсурд: зависимость людей от телефонов, странные тренды или глупые правила в обществе.",
    "Ночной разговор двух принципиально разных мужчин о том, что на самом деле делает человека сильным."
]

def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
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
        except Exception:
            continue
    return ""

def is_owner(message):
    return MY_TG_ID == 0 or message.from_user.id == MY_TG_ID

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, {})
    if chat_id:
        cfg["chat_id"] = chat_id
    if "time" not in cfg:
        cfg["time"] = "10:00"
    if "topics" not in cfg or not isinstance(cfg["topics"], dict):
        cfg["topics"] = dict(DEFAULT_TOPICS)
    if "last_sent" not in cfg:
        cfg["last_sent"] = ""
    return cfg

# ================= ОБЩИЙ ГРУППОВОЙ ЧАТ =================

def get_group_cfg():
    return load_json(GROUP_CFG_FILE, {"group_id": None, "history": [], "last_auto": ""})

def add_group_history(speaker, text):
    cfg = get_group_cfg()
    hist = cfg.get("history", [])
    hist.append(f"{speaker}: {text}")
    cfg["history"] = hist[-20:]
    save_json(GROUP_CFG_FILE, cfg)

def run_bot_banter(group_id, seed_prompt=None, turns=4):
    if not bot_daemon or not group_id:
        return
    cfg = get_group_cfg()
    hist_text = "\n".join(cfg.get("history", [])[-12:])
    if not seed_prompt:
        seed_prompt = random.choice(GROUP_SCENARIOS)

    order = [
        ("Деймон", bot_daemon, PERSONA_DAEMON),
        ("Эймонд", bot_aemond, PERSONA_AEMOND)
    ]
    if random.choice([True, False]):
        order.reverse()

    for i in range(turns):
        name, bot_obj, persona = order[i % 2]
        other_name = order[(i + 1) % 2][0]
        current_hist = "\n".join(get_group_cfg().get("history", [])[-14:])
        prompt = (
            f"Ты в общем групповом чате с Лиз и {other_name}.\n"
            f"Ситуация/тема: {seed_prompt}\n"
            f"Недавняя переписка в чате:\n{current_hist}\n\n"
            f"Напиши свою живую реплику (2–4 предложения) в диалоге с {other_name} (и при желании зацепи Лиз). "
            "Не пиши своё имя в начале сообщения, пиши сразу реплику."
        )
        reply = ask_ai(prompt, persona, CHAT_MODELS)
        if not reply:
            break
        try:
            bot_obj.send_message(group_id, reply)
            add_group_history(name, reply)
        except Exception:
            break
        if i < turns - 1:
            time.sleep(random.randint(5, 8))

def handle_group_message(message):
    if not is_owner(message) or not bot_daemon:
        return
    text = (message.text or "").strip()
    if not text:
        return

    if text.startswith("/bind_group"):
        cfg = get_group_cfg()
        cfg["group_id"] = message.chat.id
        save_json(GROUP_CFG_FILE, cfg)
        bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Я здесь.")
        time.sleep(2)
        bot_daemon.send_message(message.chat.id, "И я на месте. Посмотрим, кто кого переспорит.")
        return

    cfg = get_group_cfg()
    if cfg.get("group_id") != message.chat.id:
        return

    if text.startswith("/talk"):
        threading.Thread(target=run_bot_banter, args=(message.chat.id, None, 4), daemon=True).start()
        return

    add_group_history("Лиз", text)
    low = text.lower()
    mention_aemond = "эймонд" in low or "aemond" in low
    mention_daemon = "деймон" in low or "daemon" in low

    def respond_sequence():
        hist_now = "\n".join(get_group_cfg().get("history", [])[-15:])
        if mention_aemond and not mention_daemon:
            sequence = [("Эймонд", bot_aemond, PERSONA_AEMOND)]
            if random.random() < 0.35:
                sequence.append(("Деймон", bot_daemon, PERSONA_DAEMON))
        elif mention_daemon and not mention_aemond:
            sequence = [("Деймон", bot_daemon, PERSONA_DAEMON)]
            if random.random() < 0.35:
                sequence.append(("Эймонд", bot_aemond, PERSONA_AEMOND))
        else:
            sequence = [
                ("Эймонд", bot_aemond, PERSONA_AEMOND),
                ("Деймон", bot_daemon, PERSONA_DAEMON)
            ]
            if random.choice([True, False]):
                sequence.reverse()

        for idx, (name, bot_obj, persona) in enumerate(sequence):
            other = "Деймон" if name == "Эймонд" else "Эймонд"
            updated_hist = "\n".join(get_group_cfg().get("history", [])[-15:])
            prompt = (
                f"Ты в общем чате с Лиз и {other}.\n"
                f"История последних сообщений:\n{updated_hist}\n\n"
                f"Лиз только что написала: «{text}». "
                "Ответь в своём характере (2–4 предложения), учитывая последние реплики в чате. Не ставь своё имя в начале."
            )
            rep = ask_ai(prompt, persona, CHAT_MODELS)
            if rep:
                bot_obj.send_message(message.chat.id, rep)
                add_group_history(name, rep)
            if idx < len(sequence) - 1:
                time.sleep(random.randint(4, 7))

    threading.Thread(target=respond_sequence, daemon=True).start()

# ================= БЛОК ЭЙМОНДА (НАПОМИНАНИЯ) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

@bot_aemond.message_handler(commands=["start", "bind_group", "talk"])
def aemond_commands(message):
    if message.chat.type in ["group", "supergroup"]:
        handle_group_message(message)
        return
    if not is_owner(message):
        return
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(func=lambda m: m.chat.type in ["group", "supergroup"])
def aemond_group_msg(message):
    handle_group_message(message)

@bot_aemond.message_handler(func=lambda m: m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто! Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    lines = ["Твои напоминания:", ""]
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        lines.append(f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}")
    bot_aemond.send_message(message.chat.id, "\n".join(lines), reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: m.text == "🗑 Удалить напоминание")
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
            f"✅ Выполнено: {found_text}\nУмница, Лиз! Больше не дёргаю по этому поводу 💖",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot_aemond.answer_callback_query(call.id, "Уже отмечено!")

@bot_aemond.message_handler(func=lambda m: m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot_aemond.message_handler(func=lambda m: True)
def aemond_text(message):
    if not is_owner(message):
        return
    now_str = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    parser_prompt = (
        f"Текущее время: {now_str}. Определи, просит ли пользователь поставить напоминание или будильник. "
        "Ответь ТОЛЬКО валидным JSON без любого другого текста:\n"
        '{"is_task": true, "time": "ДД.ММ.ГГГГ ЧЧ:ММ", "daily": false, "text": "суть задачи"}\n'
        'Если напоминание ежедневное, поставь "daily": true и "time": "ЧЧ:ММ".\n'
        'Если это просто общение без задачи, верни: {"is_task": false}'
    )
    raw = ask_ai(message.text, parser_prompt, PARSER_MODELS)
    confirm = ""
    try:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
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
                confirm = f"\n\n📌 Записано в список на: {parsed['time']}"
    except Exception:
        pass

    reply = ask_ai(message.text, PERSONA_AEMOND, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= БЛОК ДЕЙМОНА (ЗАРУБЕЖНЫЕ И НЕЗАВИСИМЫЕ НОВОСТИ) =================

def fetch_foreign_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for url, source_name in RSS_SOURCES:
        try:
            r = requests.get(url, headers=headers, timeout=10)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:6]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    items.append(f"- [{source_name}] {title} ({desc}) | Ссылка: {link}")
        except Exception:
            continue
    random.shuffle(items)
    return "\n".join(items[:35])

def build_news_digest(topics_dict):
    active = [k for k, v in topics_dict.items() if v]
    if not active:
        return "У тебя сейчас сняты все галочки с тем, Лиз! Включи хотя бы одну через кнопку «🎛 Мои темы»."
    raw_news = fetch_foreign_news()
    if not raw_news:
        return "Не удалось достучаться до зарубежных лент, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(active)
    prompt = (
        f"Вот свежие реальные новости за сутки исключительно из зарубежных и независимых медиа:\n{raw_news}\n\n"
        f"Активные темы с галочками у Лиз: {topics_str}.\n"
        "Выбери 5–7 самых интересных и важных реальных новостей из списка выше строго по отмеченным темам "
        "(если заголовки на английском — переведи на живой естественный русский). "
        "Перескажи каждую коротко (2–3 предложения) в своём живом, остроумном характере Деймона и обязательно в конце каждого пункта "
        "укажи название издания и точную ссылку из списка (не выдумывай ссылки, бери только из списка!)."
    )
    digest = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
    return digest or "Модели на прокси сейчас отдыхают, не смог собрать сводку."

if bot_daemon:
    user_state_daemon = {}

    def daemon_menu():
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.row("📰 Свежие новости сейчас")
        markup.row("🎛 Мои темы", "⏰ Время утренней сводки")
        return markup

    def build_topics_keyboard(topics_dict):
        markup = types.InlineKeyboardMarkup()
        keys = list(topics_dict.keys())
        for idx, name in enumerate(keys):
            icon = "✅" if topics_dict[name] else "❌"
            markup.add(types.InlineKeyboardButton(f"{icon} {name}", callback_data=f"tog_{idx}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_topic"))
        return markup

    @bot_daemon.message_handler(commands=["start", "bind_group", "talk"])
    def daemon_commands(message):
        if message.chat.type in ["group", "supergroup"]:
            return
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        active = [k for k, v in cfg["topics"].items() if v]
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} по Кемерово буду приносить тебе сводку из зарубежных и независимых СМИ.\n"
            f"Активные темы: {', '.join(active) if active else 'ни одной'}.\n\nУправляй темами кнопкой снизу!",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: m.chat.type in ["group", "supergroup"])
    def daemon_group_ignore(message):
        pass

    @bot_daemon.message_handler(func=lambda m: m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю зарубежные сводки...")
        digest = build_news_digest(cfg["topics"])
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их для утренней рассылки в 10:00:",
            reply_markup=build_topics_keyboard(cfg["topics"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
    def toggle_topic(call):
        idx = int(call.data.split("_")[1])
        cfg = get_news_cfg(call.message.chat.id)
        keys = list(cfg["topics"].keys())
        if 0 <= idx < len(keys):
            topic_name = keys[idx]
            cfg["topics"][topic_name] = not cfg["topics"][topic_name]
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=build_topics_keyboard(cfg["topics"])
            )
            bot_daemon.answer_callback_query(call.id, f"{'Включил' if cfg['topics'][topic_name] else 'Выключил'}: {topic_name}")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_topic")
    def ask_new_topic(call):
        user_state_daemon[call.message.chat.id] = "wait_new_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы, которую добавить в список с галочкой (например: «Психология и мозг»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 09:00 или 10:30):")

    @bot_daemon.message_handler(func=lambda m: True)
    def daemon_text(message):
        if not is_owner(message):
            return
        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_new_topic":
            new_name = message.text.strip()[:45]
            if new_name:
                cfg["topics"][new_name] = True
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(
                    message.chat.id,
                    f"Добавил тему «{new_name}» и поставил галочку ✅:",
                    reply_markup=build_topics_keyboard(cfg["topics"])
                )
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        save_json(NEWS_CFG_FILE, cfg)
        reply = ask_ai(message.text, PERSONA_DAEMON, CHAT_MODELS)
        bot_daemon.send_message(message.chat.id, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ПЛАНИРОВЩИК =================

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
                    msg = ask_ai(
                        f"Лиз ещё не отметила выполненным дело: «{t['text']}». Мягко и игриво напомни ей ещё раз (попытка {t['nag_count'] + 1}).",
                        PERSONA_AEMOND,
                        CHAT_MODELS
                    )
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

        # 2. Утренние новости Деймона (по умолчанию 10:00 по Кемерово)
        if bot_daemon:
            cfg = get_news_cfg()
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg["topics"])
                bot_daemon.send_message(
                    cfg["chat_id"],
                    f"☀️ Доброе утро, Лиз. Вот что происходит в мире:\n\n{digest}",
                    disable_web_page_preview=True
                )
                cfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, cfg)

        # 3. Авто-сцены между Эймондом и Деймоном в общей группе (14:00 и 21:00 по Кемерово)
        g_cfg = get_group_cfg()
        slot_key = f"{today_str}_{cur_hm}"
        if g_cfg.get("group_id") and cur_hm in ["14:00", "21:00"] and g_cfg.get("last_auto") != slot_key:
            g_cfg["last_auto"] = slot_key
            save_json(GROUP_CFG_FILE, g_cfg)
            threading.Thread(target=run_bot_banter, args=(g_cfg["group_id"], None, 4), daemon=True).start()

        time.sleep(20)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=lambda: bot_daemon.infinity_polling(skip_pending=True), daemon=True).start()

bot_aemond.infinity_polling(skip_pending=True)

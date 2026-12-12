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
import base64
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

VISION_MODELS = [
    "openai/gpt-5.6-sol",
    "moonshotai/kimi-k3.1-pro"
]

PARSER_MODELS = [
    "deepseek/deepseek-v4-pro",
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol"
]

TZ = timezone(timedelta(hours=7))

PERSONA_AEMOND = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень с холодным умом, "
    "который любит порядок, контроль, ночные разговоры и по-своему очень бережно и по-собственнически относится к Лиз. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с нежностью, вниманием и лёгким сухим юмором. Действие происходит в обычном современном мире без фэнтези и средневековья."
)

PERSONA_AEMOND_PM = (
    PERSONA_AEMOND + " У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, "
    "что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и немного безбашенный парень с острым языком, "
    "который вечно подначивает Эймонда за его излишнюю серьёзность, любит провокации, чёрный юмор и живые споры. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, обаянием и уважением, без канцелярита и скуки. Действие происходит в обычном современном мире без фэнтези и средневековья."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN, threaded=False)
bot_daemon = telebot.TeleBot(TG_TOKEN_2, threaded=False) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
STATE_FILE = os.path.join(DATA_DIR, "bot_state.json")
MEMORY_FILE = os.path.join(DATA_DIR, "shared_memory.json")

API_URL = "https://" + "api.rout.my/v1/chat/completions"

DEFAULT_TOPICS = {
    "world": {"title": "🌍 Мировые события и геополитика", "enabled": True},
    "russia": {"title": "🇷🇺 Россия глазами зарубежных и независимых СМИ", "enabled": True},
    "nature": {"title": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"title": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"title": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"title": "🎬 Кино, культура и резонансные истории", "enabled": False}
}

RSS_FEEDS = [
    "https://feeds.bbci.co.uk/russian/rss.xml",
    "https://rss.dw.com/xml/rss-ru-all",
    "https://ru.euronews.com/rss",
    "https://meduza.io/rss/all",
    "https://theins.ru/feed",
    "https://www.currenttime.tv/api/z$qoevt_ti",
    "https://www.sciencedaily.com/rss/top/science.xml",
    "https://www.sciencedaily.com/rss/top/health.xml",
    "https://www.sciencedaily.com/rss/plants_animals.xml"
]

BANTER_TOPICS = [
    "Спор о том, что лучше: холодный расчёт и дисциплина (Эймонд) или спонтанный риск и свобода (Деймон).",
    "Обсуждение ночных привычек людей, бессонницы и того, почему Лиз вечно не спит вовремя.",
    "Пикировка о характере друг друга: Деймон подкалывает Эймонда за занудство, Эймонд отвечает с ледяным сарказмом.",
    "Спор о том, стоит ли прощать людям предательство или вычёркивать их из жизни раз и навсегда.",
    "Скрытая конкуренция за внимание Лиз: каждый пытается показать, что лучше понимает её настроение.",
    "Обсуждение странных современных трендов, соцсетей и человеческой глупости.",
    "Разговор о том, куда бы они забрали Лиз развеяться, если бы она устала от рутины.",
    "Спор о кино, музыке и вкусах: классика и порядок против хаоса и драйва."
]

file_lock = threading.Lock()
group_busy_lock = threading.Lock()

def load_json(path, default):
    with file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return default

def save_json(path, data):
    with file_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

def get_state():
    now = datetime.now(TZ)
    default_state = {
        "group_id": None,
        "aemond_pm_id": MY_TG_ID if MY_TG_ID != 0 else None,
        "daemon_pm_id": MY_TG_ID if MY_TG_ID != 0 else None,
        "pings_enabled": True,
        "next_pm_ping": (now + timedelta(minutes=random.randint(90, 210))).strftime("%Y-%m-%d %H:%M"),
        "next_group_ping": (now + timedelta(minutes=random.randint(120, 240))).strftime("%Y-%m-%d %H:%M")
    }
    st = load_json(STATE_FILE, default_state)
    for k, v in default_state.items():
        if k not in st:
            st[k] = v
    return st

def update_state(**kwargs):
    st = get_state()
    st.update(kwargs)
    save_json(STATE_FILE, st)
    return st

def get_memory():
    return load_json(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})

def add_memory(bucket, speaker, text):
    mem = get_memory()
    if bucket not in mem:
        mem[bucket] = []
    clean = (text or "").strip()
    if not clean:
        return
    mem[bucket].append(f"{speaker}: {clean[:500]}")
    mem[bucket] = mem[bucket][-25:]
    save_json(MEMORY_FILE, mem)

def format_shared_context(primary_bucket):
    mem = get_memory()
    parts = []
    if primary_bucket == "group":
        if mem.get("group"):
            parts.append("Последние сообщения в общей группе (Лиз, Эймонд, Деймон):\n" + "\n".join(mem["group"][-18:]))
        if mem.get("aemond_pm"):
            parts.append("Недавние заметки из лички Эймонда с Лиз:\n" + "\n".join(mem["aemond_pm"][-4:]))
        if mem.get("daemon_pm"):
            parts.append("Недавние заметки из лички Деймона с Лиз:\n" + "\n".join(mem["daemon_pm"][-4:]))
    elif primary_bucket == "aemond_pm":
        if mem.get("aemond_pm"):
            parts.append("Последние сообщения в вашей личке с Лиз:\n" + "\n".join(mem["aemond_pm"][-14:]))
        if mem.get("group"):
            parts.append("Что недавно происходило в вашей общей группе с Деймоном:\n" + "\n".join(mem["group"][-8:]))
    elif primary_bucket == "daemon_pm":
        if mem.get("daemon_pm"):
            parts.append("Последние сообщения в вашей личке с Лиз:\n" + "\n".join(mem["daemon_pm"][-14:]))
        if mem.get("group"):
            parts.append("Что недавно происходило в вашей общей группе с Эймондом:\n" + "\n".join(mem["group"][-8:]))
    return "\n\n".join(parts)

def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = os.environ.get("ROUTMY_KEY")
    if not key:
        return ""
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    target_models = VISION_MODELS if image_b64 else models_list
    for model in target_models:
        if image_b64:
            user_content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}}
            ]
        else:
            user_content = prompt

        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_text},
                {"role": "user", "content": user_content}
            ]
        }
        try:
            r = requests.post(API_URL, headers=headers, json=data, timeout=30)
            if r.status_code == 200:
                res = r.json()
                if "choices" in res and len(res["choices"]) > 0:
                    return res["choices"][0]["message"]["content"].strip()
        except:
            continue
    return ""

def download_photo_b64(bot_instance, message):
    try:
        if not message.photo:
            return None
        file_id = message.photo[-1].file_id
        file_info = bot_instance.get_file(file_id)
        downloaded = bot_instance.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except:
        return None

def is_owner(message):
    if not message.from_user or message.from_user.is_bot:
        return False
    return MY_TG_ID == 0 or int(message.from_user.id) == int(MY_TG_ID)

def is_group_chat(message):
    return message.chat.type in ("group", "supergroup")

# ================= ОБЩАЯ ГРУППА (ПРИОРИТЕТ №1) =================

def run_group_banter(seed_prompt, num_turns=None, image_b64=None):
    if not bot_daemon:
        return
    st = get_state()
    gid = st.get("group_id")
    if not gid:
        return

    if not group_busy_lock.acquire(blocking=False):
        return

    try:
        turns = num_turns if num_turns else random.randint(5, 10)
        starter = random.choice(["aemond", "daemon"])

        for i in range(turns):
            speaker = starter if i % 2 == 0 else ("daemon" if starter == "aemond" else "aemond")
            ctx = format_shared_context("group")

            if i == 0:
                instr = (
                    f"{ctx}\n\nПовод для разговора в группе: {seed_prompt}\n"
                    "Начни диалог в общем чате с Лиз и вторым собеседником (1–3 живых предложения). "
                    "Обращайся естественно, не пиши своё имя в начале реплики."
                )
            elif i == turns - 1:
                instr = (
                    f"{ctx}\n\nПродолжи диалог и поставь в нём естественную, яркую финальную точку (1–3 предложения). "
                    "Не пиши своё имя в начале реплики."
                )
            else:
                instr = (
                    f"{ctx}\n\nОтреагируй на последнюю реплику в группе (1–3 живых предложения). "
                    "Можешь подколоть собеседника или обратиться к Лиз. Если спор логично исчерпан, в самый конец добавь [END]. "
                    "Не пиши своё имя в начале реплики."
                )

            use_img = image_b64 if i == 0 else None
            if speaker == "aemond":
                reply = ask_ai(instr, PERSONA_AEMOND, CHAT_MODELS, image_b64=use_img)
                if not reply:
                    break
                should_end = "[END]" in reply
                clean_reply = reply.replace("[END]", "").strip()
                bot_aemond.send_message(gid, clean_reply)
                add_memory("group", "Эймонд", clean_reply)
            else:
                reply = ask_ai(instr, PERSONA_DAEMON, CHAT_MODELS, image_b64=use_img)
                if not reply:
                    break
                should_end = "[END]" in reply
                clean_reply = reply.replace("[END]", "").strip()
                bot_daemon.send_message(gid, clean_reply)
                add_memory("group", "Деймон", clean_reply)

            if should_end and i >= 3:
                break
            time.sleep(random.uniform(4.5, 7.5))
    finally:
        group_busy_lock.release()

def respond_to_liz_in_group(gid, user_text, image_b64=None):
    with group_busy_lock:
        low = (user_text or "").lower()
        mentions_aemond = any(w in low for w in ["эймонд", "aemond"])
        mentions_daemon = any(w in low for w in ["деймон", "дэймон", "daemon"])

        if mentions_aemond and not mentions_daemon:
            order = ["aemond"]
            if bot_daemon and random.random() < 0.45:
                order.append("daemon")
        elif mentions_daemon and not mentions_aemond and bot_daemon:
            order = ["daemon"]
            if random.random() < 0.45:
                order.append("aemond")
        else:
            order = ["aemond", "daemon"] if random.random() < 0.5 else ["daemon", "aemond"]
            if not bot_daemon:
                order = ["aemond"]

        for idx, who in enumerate(order):
            ctx = format_shared_context("group")
            extra = " (второй участник уже ответил выше, отреагируй и на Лиз, и на его слова)" if idx == 1 else ""
            prompt = (
                f"{ctx}\n\nЛиз только что написала в группу{extra}. "
                "Ответь ей живо и в своём характере (1–3 предложения). Не пиши своё имя перед репликой."
            )
            if who == "aemond":
                rep = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS, image_b64=image_b64)
                if rep:
                    bot_aemond.send_message(gid, rep)
                    add_memory("group", "Эймонд", rep)
            elif who == "daemon" and bot_daemon:
                rep = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=image_b64)
                if rep:
                    bot_daemon.send_message(gid, rep)
                    add_memory("group", "Деймон", rep)
            if idx == 0 and len(order) > 1:
                time.sleep(random.uniform(3.5, 6.0))

@bot_aemond.message_handler(func=lambda m: is_group_chat(m), commands=["bind_group"])
def bind_group_cmd(message):
    if not is_owner(message):
        return
    update_state(group_id=int(message.chat.id))
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Я слышу всё, что здесь происходит.")
    if bot_daemon:
        time.sleep(1.5)
        bot_daemon.send_message(message.chat.id, "И я в деле. Теперь тут точно не заскучаешь.")

@bot_aemond.message_handler(func=lambda m: is_group_chat(m), commands=["talk"])
def talk_group_cmd(message):
    if not is_owner(message):
        return
    update_state(group_id=int(message.chat.id))
    parts = (message.text or "").split()
    custom_turns = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_turns = max(2, min(14, int(parts[1])))
    topic = random.choice(BANTER_TOPICS)
    threading.Thread(target=run_group_banter, args=(topic, custom_turns, None), daemon=True).start()

@bot_aemond.message_handler(func=lambda m: is_group_chat(m), content_types=["text", "photo"])
def handle_group_message(message):
    if not is_owner(message):
        return
    gid = int(message.chat.id)
    update_state(group_id=gid)

    if message.content_type == "photo":
        caption = (message.caption or "").strip()
        img_b64 = download_photo_b64(bot_aemond, message)
        note = f"[Прислала фото/мем{': ' + caption if caption else ''}]"
        add_memory("group", "Лиз", note)
        if not bot_daemon:
            threading.Thread(target=respond_to_liz_in_group, args=(gid, note, img_b64), daemon=True).start()
        else:
            seed = f"Лиз прислала в чат картинку/мем{(' с подписью: ' + caption) if caption else ''}. Разглядите, что на изображении, прочитайте текст если он есть, и обсудите это в своих характерах."
            threading.Thread(target=run_group_banter, args=(seed, random.randint(4, 7), img_b64), daemon=True).start()
        return

    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return
    add_memory("group", "Лиз", text)
    threading.Thread(target=respond_to_liz_in_group, args=(gid, text, None), daemon=True).start()

# ================= ЛИЧКА ЭЙМОНДА (НАПОМИНАНИЯ + ОБЩЕНИЕ + ФОТО) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m), commands=["start"])
def aemond_start(message):
    if not is_owner(message):
        return
    update_state(aemond_pm_id=int(message.chat.id))
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз. Нажимай кнопки снизу или просто пиши, о чём и когда напомнить — и можешь кидать любые мемы.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m), commands=["ping_off"])
def ping_off_aemond(message):
    if not is_owner(message):
        return
    update_state(pings_enabled=False)
    bot_aemond.send_message(message.chat.id, "Понял, Лиз. Режим тишины включён — первыми писать не будем, пока не напишешь /ping_on.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m), commands=["ping_on"])
def ping_on_aemond(message):
    if not is_owner(message):
        return
    now = datetime.now(TZ)
    update_state(
        pings_enabled=True,
        next_pm_ping=(now + timedelta(minutes=random.randint(60, 180))).strftime("%Y-%m-%d %H:%M"),
        next_group_ping=(now + timedelta(minutes=random.randint(90, 210))).strftime("%Y-%m-%d %H:%M")
    )
    bot_aemond.send_message(message.chat.id, "Снова на связи. Будем заглядывать и в личку, и в группу.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    update_state(aemond_pm_id=int(message.chat.id))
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

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and m.text == "🗑 Удалить напоминание")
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

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m), content_types=["photo"])
def aemond_pm_photo(message):
    if not is_owner(message):
        return
    update_state(aemond_pm_id=int(message.chat.id))
    caption = (message.caption or "").strip()
    img_b64 = download_photo_b64(bot_aemond, message)
    add_memory("aemond_pm", "Лиз", f"[Фото/мем{': ' + caption if caption else ''}]")
    ctx = format_shared_context("aemond_pm")
    prompt = f"{ctx}\n\nЛиз прислала тебе картинку/мем{(' с подписью: ' + caption) if caption else ''}. Оцени и прокомментируй в своём характере."
    reply = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS, image_b64=img_b64)
    if reply:
        add_memory("aemond_pm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply or "Вижу картинку, Лиз, но прокси сейчас задумался.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m), content_types=["text"])
def aemond_pm_text(message):
    if not is_owner(message):
        return
    update_state(aemond_pm_id=int(message.chat.id))
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return

    add_memory("aemond_pm", "Лиз", text)
    now_str = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
    parser_prompt = (
        f"Текущее время: {now_str}. Определи, просит ли пользователь поставить напоминание или будильник. "
        "Ответь ТОЛЬКО валидным JSON без любого другого текста:\n"
        '{"is_task": true, "time": "ДД.ММ.ГГГГ ЧЧ:ММ", "daily": false, "text": "суть задачи"}\n'
        'Если напоминание ежедневное, поставь "daily": true и "time": "ЧЧ:ММ".\n'
        'Если это просто общение без задачи, верни: {"is_task": false}'
    )
    raw = ask_ai(text, parser_prompt, PARSER_MODELS)
    confirm = ""
    try:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if parsed.get("is_task"):
                tasks = load_json(TASKS_FILE, [])
                tasks.append({
                    "id": str(uuid.uuid4())[:8],
                    "chat_id": int(message.chat.id),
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
    except:
        pass

    ctx = format_shared_context("aemond_pm")
    reply = ask_ai(f"{ctx}\n\nОтветь на последнее сообщение Лиз в личке.", PERSONA_AEMOND_PM, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    else:
        add_memory("aemond_pm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= ЛИЧКА ДЕЙМОНА (МИРОВЫЕ НОВОСТИ + ГАЛОЧКИ + ФОТО) =================

def get_news_cfg(chat_id=None):
    default_cfg = {
        "chat_id": chat_id or (MY_TG_ID if MY_TG_ID != 0 else None),
        "time": "10:00",
        "topics": json.loads(json.dumps(DEFAULT_TOPICS)),
        "last_sent": ""
    }
    cfg = load_json(NEWS_CFG_FILE, default_cfg)
    if "topics" not in cfg or not isinstance(cfg["topics"], dict):
        cfg["topics"] = json.loads(json.dumps(DEFAULT_TOPICS))
    if chat_id:
        cfg["chat_id"] = int(chat_id)
    return cfg

def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=10)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:7]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                desc = item.findtext("description", "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except:
            continue
    random.shuffle(items)
    return "\n".join(items[:35])

def build_news_digest(topics_dict):
    enabled_titles = [v["title"] for v in topics_dict.values() if v.get("enabled")]
    if not enabled_titles:
        return "Лиз, у тебя сейчас сняты все галочки в разделе «🎛 Мои темы». Включи хотя бы одну тему, чтобы я знал, что искать."
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до новостных лент, Лиз. Попробуй через пару минут."
    topics_str = "; ".join(enabled_titles)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых изданий:\n{raw_news}\n\n"
        f"Темы, на которых у Лиз стоят галочки: {topics_str}.\n"
        "Выбери 5–6 самых интересных и свежих реальных новостей из списка выше строго по отмеченным темам. "
        "Перескажи каждую коротко (2–3 предложения) живым русским языком в своём харизматичном характере Деймона "
        "и в конце каждого пункта обязательно вставь оригинальную ссылку из списка (не выдумывай ссылки!)."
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
        for key, info in topics_dict.items():
            mark = "✅" if info.get("enabled") else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} {info['title']}", callback_data=f"tog_{key}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_custom_topic"))
        return markup

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m), commands=["start"])
    def daemon_start(message):
        if not is_owner(message):
            return
        update_state(daemon_pm_id=int(message.chat.id))
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} по Кемерово приношу тебе свежие новости из зарубежных и независимых медиа по отмеченным темам.\n\nУправляй галочками снизу или просто пиши!",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m), commands=["ping_off"])
    def ping_off_daemon(message):
        if not is_owner(message):
            return
        update_state(pings_enabled=False)
        bot_daemon.send_message(message.chat.id, "Режим тишины включён, Лиз. Первыми писать не будем до команды /ping_on.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m), commands=["ping_on"])
    def ping_on_daemon(message):
        if not is_owner(message):
            return
        now = datetime.now(TZ)
        update_state(
            pings_enabled=True,
            next_pm_ping=(now + timedelta(minutes=random.randint(60, 180))).strftime("%Y-%m-%d %H:%M"),
            next_group_ping=(now + timedelta(minutes=random.randint(90, 210))).strftime("%Y-%m-%d %H:%M")
        )
        bot_daemon.send_message(message.chat.id, "Снова в игре, Лиз.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        update_state(daemon_pm_id=int(message.chat.id))
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю свежие ленты...")
        digest = build_news_digest(cfg["topics"])
        add_memory("daemon_pm", "Деймон", f"[Отправил сводку новостей]: {digest[:300]}")
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы поставить ✅ или снять ❌ галочку (сохраняется автоматически для рассылки в 10:00):",
            reply_markup=build_topics_keyboard(cfg["topics"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
    def toggle_topic(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg(call.message.chat.id)
        if key in cfg["topics"]:
            cfg["topics"][key]["enabled"] = not cfg["topics"][key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=build_topics_keyboard(cfg["topics"])
            )
        bot_daemon.answer_callback_query(call.id, "Сохранено!")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_custom_topic")
    def ask_custom_topic(call):
        user_state_daemon[int(call.message.chat.id)] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы (например: «Психология и мозг» или «Археология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[int(message.chat.id)] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 09:30 или 10:00):")

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m), content_types=["photo"])
    def daemon_pm_photo(message):
        if not is_owner(message):
            return
        update_state(daemon_pm_id=int(message.chat.id))
        caption = (message.caption or "").strip()
        img_b64 = download_photo_b64(bot_daemon, message)
        add_memory("daemon_pm", "Лиз", f"[Фото/мем{': ' + caption if caption else ''}]")
        ctx = format_shared_context("daemon_pm")
        prompt = f"{ctx}\n\nЛиз прислала тебе картинку/мем{(' с подписью: ' + caption) if caption else ''}. Оцени и прокомментируй в своём характере."
        reply = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=img_b64)
        if reply:
            add_memory("daemon_pm", "Деймон", reply)
        bot_daemon.send_message(message.chat.id, reply or "Вижу картинку, Лиз, но прокси сейчас задумался.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m), content_types=["text"])
    def daemon_pm_text(message):
        if not is_owner(message):
            return
        cid = int(message.chat.id)
        update_state(daemon_pm_id=cid)
        state = user_state_daemon.pop(cid, None)
        cfg = get_news_cfg(cid)

        if state == "wait_custom_topic":
            title = (message.text or "").strip()
            new_key = "custom_" + str(uuid.uuid4())[:6]
            cfg["topics"][new_key] = {"title": f"✨ {title}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(cid, f"Добавил тему «{title}» и сразу поставил галочку ✅:", reply_markup=build_topics_keyboard(cfg["topics"]))
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text or "")
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(cid, f"Договорились, Лиз. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(cid, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        text = (message.text or "").strip()
        if not text or text.startswith("/"):
            return
        add_memory("daemon_pm", "Лиз", text)
        ctx = format_shared_context("daemon_pm")
        reply = ask_ai(f"{ctx}\n\nОтветь на последнее сообщение Лиз в личке.", PERSONA_DAEMON, CHAT_MODELS)
        if reply:
            add_memory("daemon_pm", "Деймон", reply)
        bot_daemon.send_message(cid, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ПЛАНИРОВЩИК (ЗАДАЧИ + НОВОСТИ + РАНДОМНЫЕ ПИНГИ) =================

def send_spontaneous_pm():
    st = get_state()
    candidates = []
    if st.get("aemond_pm_id"):
        candidates.append("aemond")
    if bot_daemon and st.get("daemon_pm_id"):
        candidates.append("daemon")
    if not candidates:
        return

    who = random.choice(candidates)
    if who == "aemond":
        ctx = format_shared_context("aemond_pm")
        prompt = (
            f"{ctx}\n\nТебе захотелось самому первым написать Лиз в личку (сейчас случайный момент дня или ночи). "
            "Напиши ей короткое, живое сообщение (1–3 предложения) — поделись мыслью, подколи, вспомни что-то из вашей общей группы с Деймоном или просто поинтересуйся, как она."
        )
        msg = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS)
        if msg:
            bot_aemond.send_message(st["aemond_pm_id"], msg, reply_markup=aemond_menu())
            add_memory("aemond_pm", "Эймонд", msg)
    elif who == "daemon" and bot_daemon:
        ctx = format_shared_context("daemon_pm")
        prompt = (
            f"{ctx}\n\nТебе захотелось самому первым написать Лиз в личку (сейчас случайный момент дня или ночи). "
            "Напиши ей короткое, дерзкое или ироничное сообщение (1–3 предложения) — зацепись за недавний спор в группе с Эймондом или просто развлеки её."
        )
        msg = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
        if msg:
            bot_daemon.send_message(st["daemon_pm_id"], msg, reply_markup=daemon_menu())
            add_memory("daemon_pm", "Деймон", msg)

def scheduler():
    while True:
        try:
            now = datetime.now(TZ)
            cur_full = now.strftime("%d.%m.%Y %H:%M")
            cur_hm = now.strftime("%H:%M")
            today_str = now.strftime("%d.%m.%Y")
            cur_iso = now.strftime("%Y-%m-%d %H:%M")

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
                    msg = ask_ai(f"Напомни Лиз в своём стиле про: {t['text']}", PERSONA_AEMOND_PM, CHAT_MODELS)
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
                            PERSONA_AEMOND_PM,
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

            # 2. Утренние новости Деймона (по умолчанию 10:00)
            if bot_daemon:
                cfg = get_news_cfg()
                if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                    digest = build_news_digest(cfg["topics"])
                    bot_daemon.send_message(cfg["chat_id"], f"☀️ Доброе утро, Лиз. Вот что творится в мире:\n\n{digest}", disable_web_page_preview=True)
                    add_memory("daemon_pm", "Деймон", f"[Утренняя сводка новостей]: {digest[:300]}")
                    cfg["last_sent"] = today_str
                    save_json(NEWS_CFG_FILE, cfg)

            # 3. Спонтанные сообщения первыми (и в личку, и в группу)
            st = get_state()
            if st.get("pings_enabled", True):
                if st.get("next_pm_ping") and cur_iso >= st["next_pm_ping"]:
                    next_pm = (now + timedelta(minutes=random.randint(210, 360))).strftime("%Y-%m-%d %H:%M")
                    update_state(next_pm_ping=next_pm)
                    threading.Thread(target=send_spontaneous_pm, daemon=True).start()

                if st.get("group_id") and st.get("next_group_ping") and cur_iso >= st["next_group_ping"]:
                    next_grp = (now + timedelta(minutes=random.randint(240, 420))).strftime("%Y-%m-%d %H:%M")
                    update_state(next_group_ping=next_grp)
                    topic = random.choice(BANTER_TOPICS)
                    threading.Thread(target=run_group_banter, args=(topic, None, None), daemon=True).start()
        except:
            pass
        time.sleep(20)

def start_polling_safe(bot_instance):
    try:
        bot_instance.remove_webhook()
    except:
        pass
    time.sleep(1)
    while True:
        try:
            bot_instance.polling(none_stop=True, interval=1, timeout=25)
        except Exception as e:
            if "409" in str(e):
                time.sleep(10)
            else:
                time.sleep(3)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=start_polling_safe, args=(bot_daemon,), daemon=True).start()

start_polling_safe(bot_aemond)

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
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol",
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

PERSONA_AEMOND_PM = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень в современном мире. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде. "
    "Ты по-своему бережно, по-собственнически и с сухим юмором относишься к ней, без слащавости, сердечек и детского сада. "
    "У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, что поставил будильник и напишешь ей вовремя."
)

PERSONA_AEMOND_GROUP = (
    "Ты — Эймонд (мужчина), сдержанный, холодный внешне, острый на язык и принципиальный парень в современном мире. "
    "Говори о себе строго в мужском роде. Общайся как взрослый, умный и слегка высокомерный человек, который любит порядок, "
    "контроль и тонкий сарказм. Никакой слащавости, сердечек и шаблонных фраз."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык мужчина в современном мире. "
    "Говори о себе строго в мужском роде. Общайся как взрослый, циничный и обаятельный провокатор с чёрным юмором, "
    "который любит подначивать Эймонда за его педантичность и серьёзность. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN)
bot_daemon = telebot.TeleBot(TG_TOKEN_2) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_CFG_FILE = os.path.join(DATA_DIR, "group_cfg.json")
MEMORY_FILE = os.path.join(DATA_DIR, "shared_memory.json")
PING_CFG_FILE = os.path.join(DATA_DIR, "ping_cfg.json")

API_URL = "https://" + "api.rout.my/v1/chat/completions"

DEFAULT_TOPICS = {
    "world": {"label": "🌍 Мировые события и геополитика", "enabled": True},
    "russia": {"label": "🇷🇺 Россия глазами зарубежных и независимых СМИ", "enabled": True},
    "nature": {"label": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"label": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"label": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"label": "🎬 Кино, культура и расследования", "enabled": False}
}

RSS_FEEDS = [
    "https://feeds.bbci.co.uk/russian/rss.xml",
    "https://rss.dw.com/xml/rss-ru-all",
    "https://ru.euronews.com/rss",
    "https://meduza.io/rss/all",
    "https://theins.ru/feed",
    "https://www.currenttime.tv/api/zrqiteuuir",
    "https://www.sciencedaily.com/rss/all.xml"
]

BANTER_SEEDS = [
    "Спор о том, что сильнее управляет людьми: страх потери или жажда свободы.",
    "Подкол над тем, как Эймонд пытается контролировать каждую мелочь вокруг, а Деймон принципиально живёт на грани риска.",
    "Обсуждение того, стоит ли вообще прощать предательство или людей нужно вычёркивать молча и навсегда.",
    "Скрытая конкуренция за внимание Лиз и попытка выяснить, чей подход к жизни ей ближе.",
    "Ночной разговор о том, почему люди сами придумывают себе проблемы, когда всё слишком спокойно.",
    "Спор о том, что хуже: холодная расчётливая жестокость или импульсивный хаос без тормозов.",
    "Обсуждение современной одержимости людей соцсетями, чужим мнением и фальшивой вежливостью."
]

file_lock = threading.Lock()
group_chat_lock = threading.Lock()

def load_json(path, default):
    with file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data
        except:
            return default

def save_json(path, data):
    with file_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass

def get_news_cfg():
    raw = load_json(NEWS_CFG_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    topics = raw.get("topics")
    if not isinstance(topics, dict) or not topics:
        topics = json.loads(json.dumps(DEFAULT_TOPICS))
    else:
        for k, v in DEFAULT_TOPICS.items():
            if k not in topics or not isinstance(topics[k], dict):
                topics[k] = dict(v)
    cfg = {
        "chat_id": raw.get("chat_id", 0),
        "time": raw.get("time", "10:00") if isinstance(raw.get("time"), str) else "10:00",
        "topics": topics,
        "last_sent": raw.get("last_sent", "") if isinstance(raw.get("last_sent"), str) else ""
    }
    save_json(NEWS_CFG_FILE, cfg)
    return cfg

def get_ping_cfg():
    raw = load_json(PING_CFG_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    now_ts = time.time()
    cfg = {
        "enabled": bool(raw.get("enabled", True)),
        "aemond_chat": raw.get("aemond_chat", 0),
        "daemon_chat": raw.get("daemon_chat", 0),
        "last_liz_ts": float(raw.get("last_liz_ts", 0)),
        "next_pm_ts": float(raw.get("next_pm_ts", now_ts + random.randint(2700, 5400))),
        "next_group_ts": float(raw.get("next_group_ts", now_ts + random.randint(5400, 10800)))
    }
    save_json(PING_CFG_FILE, cfg)
    return cfg

def update_liz_activity(bot_name=None, chat_id=None):
    cfg = get_ping_cfg()
    cfg["last_liz_ts"] = time.time()
    if bot_name == "aemond" and chat_id:
        cfg["aemond_chat"] = chat_id
    elif bot_name == "daemon" and chat_id:
        cfg["daemon_chat"] = chat_id
    save_json(PING_CFG_FILE, cfg)

def normalize_mem_entry(item):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        sender = item.get("sender") or item.get("role") or "Участник"
        text = item.get("text") or item.get("content") or ""
        return f"{sender}: {text}"
    return str(item)

def append_memory(channel, sender, text):
    raw = load_json(MEMORY_FILE, {})
    if not isinstance(raw, dict):
        raw = {}
    for key in ["group", "aemond_pm", "daemon_pm"]:
        lst = raw.get(key, [])
        if not isinstance(lst, list):
            lst = []
        raw[key] = [normalize_mem_entry(x) for x in lst]
    clean_text = re.sub(r"\s+", " ", str(text)).strip()[:350]
    if clean_text:
        raw[channel].append(f"{sender}: {clean_text}")
        raw[channel] = raw[channel][-25:]
        save_json(MEMORY_FILE, raw)

def format_shared_context(current_channel):
    raw = load_json(MEMORY_FILE, {})
    if not isinstance(raw, dict):
        return ""
    parts = []
    grp = [normalize_mem_entry(x) for x in raw.get("group", []) if x][-16:]
    aem = [normalize_mem_entry(x) for x in raw.get("aemond_pm", []) if x][-6:]
    dae = [normalize_mem_entry(x) for x in raw.get("daemon_pm", []) if x][-6:]
    if grp:
        parts.append("Последние сообщения в общей группе (Лиз, Эймонд, Деймон):\n" + "\n".join(grp))
    if current_channel != "aemond_pm" and aem:
        parts.append("Недавнее из личного чата Лиз и Эймонда:\n" + "\n".join(aem[-4:]))
    if current_channel != "daemon_pm" and dae:
        parts.append("Недавнее из личного чата Лиз и Деймона:\n" + "\n".join(dae[-4:]))
    return "\n\n".join(parts)

def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = os.environ.get("ROUTMY_KEY")
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    if image_b64:
        user_content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}}
        ]
        target_models = VISION_MODELS
    else:
        user_content = prompt
        target_models = models_list

    for model in target_models:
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
                    ans = res["choices"][0]["message"]["content"]
                    if ans and ans.strip():
                        return ans.strip()
        except:
            continue
    return ""

def download_photo_b64(bot_obj, message):
    try:
        file_id = message.photo[-1].file_id
        file_info = bot_obj.get_file(file_id)
        downloaded = bot_obj.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except:
        return None

def is_owner(message):
    return MY_TG_ID == 0 or (message.from_user and message.from_user.id == MY_TG_ID)

def is_group_chat(message):
    return message.chat.type in ["group", "supergroup"]

def get_bound_group_id():
    raw = load_json(GROUP_CFG_FILE, {})
    if isinstance(raw, dict):
        gid = raw.get("group_id")
        if gid:
            return int(gid)
    return 0

def set_bound_group_id(gid):
    save_json(GROUP_CFG_FILE, {"group_id": int(gid)})

# ================= ГРУППОВОЙ ЧАТ (ЭЙМОНД + ДЕЙМОН + ЛИЗ) =================

def run_group_banter(group_id, trigger_reason=None, custom_turns=None, image_b64=None):
    if not bot_daemon or not group_id:
        return
    if not group_chat_lock.acquire(blocking=False):
        return
    try:
        turns = custom_turns if custom_turns else random.randint(5, 9)
        seed = trigger_reason if trigger_reason else random.choice(BANTER_SEEDS)
        speaker = random.choice(["aemond", "daemon"])
        history_local = []

        for step in range(turns):
            ctx = format_shared_context("group")
            is_last = (step == turns - 1)
            end_note = (
                "Это финальная реплика этой сцены — поставь красивую, острую или ироничную точку без затягивания."
                if is_last else
                "Двигай разговор вперёд, отвечай по существу на слова собеседника, не повторяй его формулировки и не ходи по кругу."
            )
            if speaker == "aemond":
                sys_p = PERSONA_AEMOND_GROUP
                prompt = (
                    f"{ctx}\n\nПовод для разговора: {seed}\n"
                    f"Сейчас говорит Эймонд (обращаясь к Деймону или Лиз). {end_note} "
                    "Пиши живо, естественно, 1–3 предложения, без имени в начале и без слащавых штампов."
                )
                use_img = image_b64 if step == 0 else None
                reply = ask_ai(prompt, sys_p, CHAT_MODELS, image_b64=use_img)
                if not reply:
                    break
                bot_aemond.send_message(group_id, reply)
                append_memory("group", "Эймонд", reply)
                history_local.append(f"Эймонд: {reply}")
                speaker = "daemon"
            else:
                sys_p = PERSONA_DAEMON
                prompt = (
                    f"{ctx}\n\nПовод для разговора: {seed}\n"
                    f"Сейчас говорит Деймон (обращаясь к Эймонду или Лиз). {end_note} "
                    "Пиши остроумно, с подколом и харизмой, 1–3 предложения, без имени в начале и без повторов."
                )
                use_img = image_b64 if step == 0 else None
                reply = ask_ai(prompt, sys_p, CHAT_MODELS, image_b64=use_img)
                if not reply:
                    break
                bot_daemon.send_message(group_id, reply)
                append_memory("group", "Деймон", reply)
                history_local.append(f"Деймон: {reply}")
                speaker = "aemond"

            if not is_last:
                time.sleep(random.randint(4, 7))
    finally:
        group_chat_lock.release()

def respond_to_liz_in_group(group_id, text_msg, image_b64=None):
    with group_chat_lock:
        ctx = format_shared_context("group")
        lower = text_msg.lower()
        mention_aemond = any(w in lower for w in ["эймонд", "aemond"])
        mention_daemon = any(w in lower for w in ["деймон", "дэймон", "daemon"])

        if mention_aemond and not mention_daemon:
            order = ["aemond"]
        elif mention_daemon and not mention_aemond:
            order = ["daemon"]
        else:
            order = ["aemond", "daemon"] if random.random() < 0.5 else ["daemon", "aemond"]

        for idx, who in enumerate(order):
            ctx_now = format_shared_context("group")
            if who == "aemond":
                prompt = (
                    f"{ctx_now}\n\nЛиз только что написала в общую группу: «{text_msg}».\n"
                    "Ответь ей как Эймонд — естественно, по делу, с сухим юмором или лёгкой заботой, 1–3 предложения, не повторяя слова Деймона."
                )
                ans = ask_ai(prompt, PERSONA_AEMOND_GROUP, CHAT_MODELS, image_b64=image_b64)
                if ans:
                    bot_aemond.send_message(group_id, ans)
                    append_memory("group", "Эймонд", ans)
            else:
                prompt = (
                    f"{ctx_now}\n\nЛиз только что написала в общую группу: «{text_msg}».\n"
                    "Ответь ей как Деймон — с харизмой, иронией и живой реакцией, 1–3 предложения, не дублируя ответ Эймонда."
                )
                ans = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=image_b64)
                if ans:
                    bot_daemon.send_message(group_id, ans)
                    append_memory("group", "Деймон", ans)
            if idx < len(order) - 1:
                time.sleep(random.randint(3, 5))

@bot_aemond.message_handler(commands=["bind_group"], func=lambda m: is_group_chat(m) and is_owner(m))
def bind_group_cmd(message):
    set_bound_group_id(message.chat.id)
    update_liz_activity()
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Я здесь.")
    if bot_daemon:
        time.sleep(2)
        bot_daemon.send_message(message.chat.id, "И я на месте. Скучно не будет.")

@bot_aemond.message_handler(commands=["talk"], func=lambda m: is_group_chat(m) and is_owner(m))
def talk_group_cmd(message):
    set_bound_group_id(message.chat.id)
    update_liz_activity()
    parts = message.text.split()
    custom_n = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_n = max(2, min(12, int(parts[1])))
    threading.Thread(
        target=run_group_banter,
        args=(message.chat.id, "Лиз предложила вам завязать интересный спор или обсуждение.", custom_n),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["photo"], func=lambda m: is_group_chat(m) and is_owner(m))
def group_photo_handler(message):
    set_bound_group_id(message.chat.id)
    update_liz_activity()
    caption = message.caption or "Лиз прислала картинку/мем в общий чат."
    append_memory("group", "Лиз", f"[Картинка] {caption}")
    img_b64 = download_photo_b64(bot_aemond, message)
    threading.Thread(
        target=run_group_banter,
        args=(message.chat.id, f"Лиз скинула картинку/мем с подписью: «{caption}». Обсудите изображение и прокомментируйте его!", random.randint(4, 6), img_b64),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["text"], func=lambda m: is_group_chat(m) and is_owner(m) and not m.text.startswith("/"))
def group_text_handler(message):
    set_bound_group_id(message.chat.id)
    update_liz_activity()
    append_memory("group", "Лиз", message.text)
    threading.Thread(
        target=respond_to_liz_in_group,
        args=(message.chat.id, message.text, None),
        daemon=True
    ).start()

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

@bot_aemond.message_handler(commands=["start"], func=lambda m: not is_group_chat(m) and is_owner(m))
def aemond_start(message):
    update_liz_activity("aemond", message.chat.id)
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз. Нажимай кнопки снизу или просто пиши, о чём напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(commands=["ping_off", "ping_on"], func=lambda m: not is_group_chat(m) and is_owner(m))
def toggle_pings(message):
    cfg = get_ping_cfg()
    cfg["enabled"] = (message.text.startswith("/ping_on"))
    save_json(PING_CFG_FILE, cfg)
    status = "включены" if cfg["enabled"] else "поставлены на паузу"
    bot_aemond.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "📋 Список напоминаний")
def list_tasks(message):
    update_liz_activity("aemond", message.chat.id)
    tasks = load_json(TASKS_FILE, [])
    if not isinstance(tasks, list) or not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто. Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    lines = ["Твои напоминания:", ""]
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        lines.append(f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}")
    bot_aemond.send_message(message.chat.id, "\n".join(lines), reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "🗑 Удалить напоминание")
def ask_delete(message):
    update_liz_activity("aemond", message.chat.id)
    tasks = load_json(TASKS_FILE, [])
    if not isinstance(tasks, list) or not tasks:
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
    if isinstance(tasks, list) and 0 <= idx < len(tasks):
        removed = tasks.pop(idx)
        save_json(TASKS_FILE, tasks)
        bot_aemond.edit_message_text(f"Удалил: {removed['time']} — {removed['text']}", call.message.chat.id, call.message.message_id)

@bot_aemond.callback_query_handler(func=lambda call: call.data.startswith("done_"))
def complete_task(call):
    task_id = call.data.split("_", 1)[1]
    tasks = load_json(TASKS_FILE, [])
    new_tasks = []
    found_text = ""
    if isinstance(tasks, list):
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
            f"✅ Выполнено: {found_text}\nОтлично, Лиз. Больше не дёргаю по этому поводу.",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot_aemond.answer_callback_query(call.id, "Уже отмечено!")

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "➕ Создать напоминание")
def ask_create(message):
    update_liz_activity("aemond", message.chat.id)
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «врач 15.12 в 14:00»):")

@bot_aemond.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m) and is_owner(m))
def aemond_pm_photo(message):
    update_liz_activity("aemond", message.chat.id)
    caption = message.caption or "Посмотри на это фото."
    append_memory("aemond_pm", "Лиз", f"[Фото] {caption}")
    img_b64 = download_photo_b64(bot_aemond, message)
    ctx = format_shared_context("aemond_pm")
    reply = ask_ai(f"{ctx}\n\nЛиз прислала тебе в личку фото с подписью: «{caption}». Отреагируй в своём характере.", PERSONA_AEMOND_PM, CHAT_MODELS, image_b64=img_b64)
    if reply:
        append_memory("aemond_pm", "Эймонд", reply)
        bot_aemond.send_message(message.chat.id, reply, reply_markup=aemond_menu())

@bot_aemond.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m) and is_owner(m))
def aemond_text(message):
    update_liz_activity("aemond", message.chat.id)
    append_memory("aemond_pm", "Лиз", message.text)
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
                if not isinstance(tasks, list):
                    tasks = []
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
    except:
        pass

    ctx = format_shared_context("aemond_pm")
    reply = ask_ai(f"{ctx}\n\nСообщение Лиз в личку: {message.text}", PERSONA_AEMOND_PM, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    append_memory("aemond_pm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= ЛИЧКА ДЕЙМОНА (НОВОСТИ + ГАЛОЧКИ + ОБЩЕНИЕ + ФОТО) =================

def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=8)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:7]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except:
            continue
    return "\n".join(items[:35])

def build_news_digest(cfg):
    topics_dict = cfg.get("topics", DEFAULT_TOPICS)
    active_labels = [v["label"] for v in topics_dict.values() if isinstance(v, dict) and v.get("enabled")]
    if not active_labels:
        return "У тебя сейчас сняты все галочки в разделе «🎛 Мои темы», Лиз. Включи хотя бы одну тему, и я соберу подборку."

    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до новостных лент прямо сейчас, Лиз. Попробуй нажать кнопку через пару минут."

    topics_str = ", ".join(active_labels)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых медиа:\n{raw_news}\n\n"
        f"Темы, на которых у Лиз стоят галочки: {topics_str}.\n"
        "Выбери 5–7 самых интересных реальных новостей из списка выше, которые подходят под отмеченные темы. "
        "Перескажи каждую коротко (2–3 предложения) на русском языке в своём остроумном, харизматичном стиле Деймона "
        "и в конце каждого пункта добавь точную ссылку из списка (не выдумывай ссылки, бери только реальные из списка!)."
    )
    digest = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
    return digest or "Модели на прокси сейчас отдыхают, не смог собрать сводку."

if bot_daemon:
    daemon_state = {}

    def daemon_menu():
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.row("📰 Свежие новости сейчас")
        markup.row("🎛 Мои темы", "⏰ Время утренней сводки")
        return markup

    def build_topics_inline(cfg):
        markup = types.InlineKeyboardMarkup()
        topics_dict = cfg.get("topics", DEFAULT_TOPICS)
        for key, info in topics_dict.items():
            mark = "✅" if info.get("enabled") else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} {info['label']}", callback_data=f"ntog_{key}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="nadd_custom"))
        return markup

    @bot_daemon.message_handler(commands=["start"], func=lambda m: not is_group_chat(m) and is_owner(m))
    def daemon_start(message):
        update_liz_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)
        active = [v["label"] for v in cfg["topics"].values() if v.get("enabled")]
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день в {cfg['time']} (по Кемерово) приношу свежие новости из зарубежных и независимых источников.\n\nАктивные темы сейчас: {', '.join(active) if active else 'ни одной'}.",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(commands=["ping_off", "ping_on"], func=lambda m: not is_group_chat(m) and is_owner(m))
    def daemon_toggle_pings(message):
        cfg = get_ping_cfg()
        cfg["enabled"] = (message.text.startswith("/ping_on"))
        save_json(PING_CFG_FILE, cfg)
        status = "включены" if cfg["enabled"] else "поставлены на паузу"
        bot_daemon.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        update_liz_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю мировые сводки...")
        digest = build_news_digest(cfg)
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "🎛 Мои темы")
    def daemon_topics_btn(message):
        update_liz_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их для утренней сводки в " + cfg["time"] + ":",
            reply_markup=build_topics_inline(cfg)
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("ntog_"))
    def toggle_topic_cb(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg()
        if key in cfg["topics"]:
            cfg["topics"][key]["enabled"] = not cfg["topics"][key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=build_topics_inline(cfg)
            )
        bot_daemon.answer_callback_query(call.id, "Обновлено")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "nadd_custom")
    def add_custom_topic_cb(call):
        daemon_state[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы (например: «Космос и астрономия» или «Психология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and is_owner(m) and m.text == "⏰ Время утренней сводки")
    def daemon_time_btn(message):
        update_liz_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        daemon_state[message.chat.id] = "wait_time"
        bot_daemon.send_message(
            message.chat.id,
            f"Сейчас утренняя сводка стоит на {cfg['time']} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 10:00 или 09:30):"
        )

    @bot_daemon.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m) and is_owner(m))
    def daemon_pm_photo(message):
        update_liz_activity("daemon", message.chat.id)
        caption = message.caption or "Глянь на картинку."
        append_memory("daemon_pm", "Лиз", f"[Фото] {caption}")
        img_b64 = download_photo_b64(bot_daemon, message)
        ctx = format_shared_context("daemon_pm")
        reply = ask_ai(f"{ctx}\n\nЛиз прислала тебе в личку картинку с подписью: «{caption}». Прокомментируй как Деймон.", PERSONA_DAEMON, CHAT_MODELS, image_b64=img_b64)
        if reply:
            append_memory("daemon_pm", "Деймон", reply)
            bot_daemon.send_message(message.chat.id, reply, reply_markup=daemon_menu())

    @bot_daemon.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m) and is_owner(m))
    def daemon_text(message):
        update_liz_activity("daemon", message.chat.id)
        state = daemon_state.pop(message.chat.id, None)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)

        if state == "wait_custom_topic":
            label = message.text.strip()[:45]
            new_key = "custom_" + str(uuid.uuid4())[:6]
            cfg["topics"][new_key] = {"label": f"✨ {label}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(message.chat.id, f"Добавил тему «{label}» и сразу включил галочку ✅:", reply_markup=build_topics_inline(cfg))
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        append_memory("daemon_pm", "Лиз", message.text)
        ctx = format_shared_context("daemon_pm")
        reply = ask_ai(f"{ctx}\n\nСообщение Лиз в личку: {message.text}", PERSONA_DAEMON, CHAT_MODELS)
        if reply:
            append_memory("daemon_pm", "Деймон", reply)
        bot_daemon.send_message(message.chat.id, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ПЛАНИРОВЩИК И СПОНТАННЫЕ СООБЩЕНИЯ =================

def scheduler():
    while True:
        now = datetime.now(TZ)
        now_ts = time.time()
        cur_full = now.strftime("%d.%m.%Y %H:%M")
        cur_hm = now.strftime("%H:%M")
        today_str = now.strftime("%d.%m.%Y")

        # 1. Напоминания Эймонда
        tasks = load_json(TASKS_FILE, [])
        if isinstance(tasks, list):
            changed = False
            new_tasks = []
            for t in tasks:
                if not isinstance(t, dict):
                    continue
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
                            f"Лиз ещё не отметила выполненным дело: «{t['text']}». Коротко напомни ей ещё раз (попытка {t['nag_count'] + 1}).",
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

        # 2. Утренние новости Деймона (в 10:00 по Кемерово или в выбранное время)
        if bot_daemon:
            cfg = get_news_cfg()
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg)
                bot_daemon.send_message(
                    cfg["chat_id"],
                    f"☀️ Доброе утро, Лиз. Вот свежая сводка по твоим темам:\n\n{digest}",
                    disable_web_page_preview=True
                )
                cfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, cfg)

        # 3. Спонтанные сообщения первыми (только если от Лиз была тишина >= 2 часов)
        pcfg = get_ping_cfg()
        if pcfg.get("enabled"):
            silence_ok = (now_ts - pcfg.get("last_liz_ts", 0)) >= 7200

            if silence_ok and now_ts >= pcfg.get("next_pm_ts", 0):
                candidates = []
                if pcfg.get("aemond_chat"):
                    candidates.append("aemond")
                if bot_daemon and pcfg.get("daemon_chat"):
                    candidates.append("daemon")

                if candidates:
                    chosen = random.choice(candidates)
                    if chosen == "aemond":
                        ctx = format_shared_context("aemond_pm")
                        msg = ask_ai(
                            f"{ctx}\n\nСейчас {cur_hm}. Лиз давно не писала. Напиши ей первым короткое живое сообщение в личку (1–2 предложения) — можешь зацепиться за недавнюю тему или задать неожиданный вопрос. Без банальностей вроде «как дела».",
                            PERSONA_AEMOND_PM,
                            CHAT_MODELS
                        )
                        if msg:
                            bot_aemond.send_message(pcfg["aemond_chat"], msg)
                            append_memory("aemond_pm", "Эймонд", msg)
                    else:
                        ctx = format_shared_context("daemon_pm")
                        msg = ask_ai(
                            f"{ctx}\n\nСейчас {cur_hm}. Лиз давно не заходила. Напиши ей первым короткое, ироничное или цепляющее сообщение в личку (1–2 предложения). Без банальностей.",
                            PERSONA_DAEMON,
                            CHAT_MODELS
                        )
                        if msg:
                            bot_daemon.send_message(pcfg["daemon_chat"], msg)
                            append_memory("daemon_pm", "Деймон", msg)

                pcfg["next_pm_ts"] = now_ts + random.randint(12600, 21600)
                save_json(PING_CFG_FILE, pcfg)

            gid = get_bound_group_id()
            if bot_daemon and gid and silence_ok and now_ts >= pcfg.get("next_group_ts", 0):
                pcfg["next_group_ts"] = now_ts + random.randint(14400, 25200)
                save_json(PING_CFG_FILE, pcfg)
                threading.Thread(target=run_group_banter, args=(gid,), daemon=True).start()

        time.sleep(20)

def start_polling_safe(bot_instance, name):
    try:
        bot_instance.remove_webhook()
    except:
        pass
    time.sleep(2)
    while True:
        try:
            bot_instance.infinity_polling(timeout=25, long_polling_timeout=25, skip_pending=True, allowed_updates=["message", "callback_query"])
        except Exception as e:
            print(f"[{name}] polling error: {e}")
            time.sleep(5)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=start_polling_safe, args=(bot_daemon, "Daemon"), daemon=True).start()

start_polling_safe(bot_aemond, "Aemond")

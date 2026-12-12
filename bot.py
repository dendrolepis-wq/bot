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

PERSONA_AEMOND_PM = (
    "Ты — Эймонд (мужчина), живой, тёплый, заботливый и слегка дерзкий личный помощник. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, с нежностью и лёгким юмором. "
    "У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_AEMOND_GROUP = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень с холодным умом. "
    "Говори о себе строго в мужском роде. К Лиз (твоей девушке) обращайся по имени, с тёплым, слегка собственническим и бережным тоном. "
    "С Деймоном (мужчиной) общайся с колкой иронией и соперничеством, но без занудства. Не упоминай будильники и таймеры, если Лиз сама не спросила."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык мужчина с чёрным юмором. "
    "Говори о себе строго в мужском роде. К Лиз (твоей девушке) обращайся по имени и в женском роде, с милыми прозвищами и уважением. "
    "С Эймондом (мужчиной) любишь поспорить, подколоть его за излишнюю серьёзность и устроить словесную пикировку."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN, threaded=True)
bot_daemon = telebot.TeleBot(TG_TOKEN_2, threaded=True) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_CFG_FILE = os.path.join(DATA_DIR, "group_cfg.json")
MEMORY_FILE = os.path.join(DATA_DIR, "shared_memory.json")
API_URL = "https://" + "api.rout.my/v1/chat/completions"

DEFAULT_TOPICS = {
    "world": {"name": "🌍 Мировые события и геополитика", "enabled": True},
    "russia": {"name": "🇷🇺 Россия глазами зарубежных и независимых СМИ", "enabled": True},
    "nature": {"name": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"name": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"name": "🚀 Наука, космос и технологии", "enabled": False},
    "cinema": {"name": "🎬 Кино, культура и резонансные истории", "enabled": False}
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

BANTER_TOPICS = [
    "Спор о том, что надёжнее в жизни: холодный расчёт и контроль (Эймонд) или импровизация и риск (Деймон).",
    "Обсуждение ночных привычек людей: почему Лиз и другие вечно не спят вовремя и залипают в телефон.",
    "Подкол Деймона в адрес педантичности Эймонда и ответный сарказм Эймонда о безбашенности Деймона.",
    "Спор о том, стоит ли прощать людям предательство или вычёркивать их навсегда без второго шанса.",
    "Лёгкое соперничество за внимание Лиз: кто из них лучше понимает её настроение.",
    "Обсуждение современного кино и сериалов: почему хорошие сюжеты стали редкостью.",
    "Спор о путешествиях: идеальный тихий уединённый маршрут против спонтанной поездки без плана.",
    "Обсуждение человеческой психологии: почему люди сами создают себе проблемы, а потом героически их решают."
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

def normalize_mem_entry(item):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        sender = item.get("sender") or item.get("role") or item.get("author") or ""
        text = item.get("text") or item.get("content") or item.get("msg") or ""
        if sender and text:
            return f"{sender}: {text}"
        if text:
            return str(text)
    return str(item)

def load_memory():
    mem = load_json(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})
    if not isinstance(mem, dict):
        mem = {"group": [], "aemond_pm": [], "daemon_pm": []}
    for k in ("group", "aemond_pm", "daemon_pm"):
        raw_list = mem.get(k, [])
        if not isinstance(raw_list, list):
            raw_list = []
        mem[k] = [normalize_mem_entry(x) for x in raw_list if x]
    return mem

def add_memory(bucket, line, limit=25):
    mem = load_memory()
    mem[bucket].append(str(line))
    mem[bucket] = mem[bucket][-limit:]
    save_json(MEMORY_FILE, mem)

def format_shared_context(mode="group"):
    mem = load_memory()
    parts = []
    if mode == "group":
        if mem["group"]:
            parts.append("Последние сообщения в общей группе (Лиз, Эймонд, Деймон):\n" + "\n".join(mem["group"][-18:]))
        if mem["aemond_pm"]:
            parts.append("Недавние детали из лички Лиз и Эймонда (учитывай тонко, без раскрытия секретов):\n" + "\n".join(mem["aemond_pm"][-4:]))
        if mem["daemon_pm"]:
            parts.append("Недавние детали из лички Лиз и Деймона (учитывай тонко):\n" + "\n".join(mem["daemon_pm"][-4:]))
    elif mode == "aemond_pm":
        if mem["aemond_pm"]:
            parts.append("Ваша недавняя личная переписка:\n" + "\n".join(mem["aemond_pm"][-12:]))
        if mem["group"]:
            parts.append("Что недавно происходило в вашей общей группе с Деймоном (ты это помнишь):\n" + "\n".join(mem["group"][-8:]))
    elif mode == "daemon_pm":
        if mem["daemon_pm"]:
            parts.append("Ваша недавняя личная переписка:\n" + "\n".join(mem["daemon_pm"][-12:]))
        if mem["group"]:
            parts.append("Что недавно происходило в вашей общей группе с Эймондом (ты это помнишь):\n" + "\n".join(mem["group"][-8:]))
    return "\n\n".join(parts)

def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = os.environ.get("ROUTMY_KEY")
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    models = VISION_MODELS if image_b64 else models_list
    for model in models:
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

def download_photo_b64(bot_obj, message):
    try:
        file_id = message.photo[-1].file_id
        file_info = bot_obj.get_file(file_id)
        downloaded = bot_obj.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except:
        return None

def is_owner(message):
    return message.from_user is not None and message.from_user.id == MY_TG_ID

def get_group_cfg():
    default_cfg = {
        "group_id": None,
        "next_banter_ts": time.time() + random.randint(4 * 3600, 7 * 3600),
        "next_pm_ping_ts": time.time() + random.randint(int(3.5 * 3600), 6 * 3600),
        "pings_enabled": True,
        "aemond_pm_id": MY_TG_ID,
        "daemon_pm_id": MY_TG_ID
    }
    cfg = load_json(GROUP_CFG_FILE, default_cfg)
    for k, v in default_cfg.items():
        if k not in cfg:
            cfg[k] = v
    return cfg

def save_group_cfg(cfg):
    save_json(GROUP_CFG_FILE, cfg)

# ================= ОБЩАЯ ГРУППА (ПРИОРИТЕТ №1) =================

def run_group_banter(seed_topic=None, num_turns=None, image_b64=None):
    if not bot_daemon:
        return
    cfg = get_group_cfg()
    gid = cfg.get("group_id")
    if not gid:
        return
    if not group_busy_lock.acquire(blocking=False):
        return
    try:
        turns = num_turns if num_turns else random.randint(5, 10)
        topic = seed_topic or random.choice(BANTER_TOPICS)
        speaker = random.choice(["aemond", "daemon"])
        for i in range(turns):
            ctx = format_shared_context("group")
            is_last = (i == turns - 1)
            can_end = (i >= 4)
            end_hint = (
                "Это финальная реплика диалога — красиво и ярко поставь точку."
                if is_last else
                ("Если спор уже логично пришёл к развязке, можешь поставить финальную точку и добавить в самом конце тег [END]." if can_end else "Продолжи диалог живой, острой или ироничной репликой (2–4 предложения), без скучных длинных простыней.")
            )
            if speaker == "aemond":
                prompt = (
                    f"{ctx}\n\nТема/ситуация для сцены: {topic}\n"
                    f"Сейчас твоя очередь говорить в общей группе с Деймоном и Лиз. {end_hint}"
                )
                reply = ask_ai(prompt, PERSONA_AEMOND_GROUP, CHAT_MODELS, image_b64=(image_b64 if i == 0 else None))
                if reply:
                    stop_now = "[END]" in reply
                    clean = reply.replace("[END]", "").strip()
                    bot_aemond.send_message(gid, clean)
                    add_memory("group", f"Эймонд: {clean}")
                    if stop_now:
                        break
                speaker = "daemon"
            else:
                prompt = (
                    f"{ctx}\n\nТема/ситуация для сцены: {topic}\n"
                    f"Сейчас твоя очередь говорить в общей группе с Эймондом и Лиз. {end_hint}"
                )
                reply = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=(image_b64 if i == 0 else None))
                if reply:
                    stop_now = "[END]" in reply
                    clean = reply.replace("[END]", "").strip()
                    bot_daemon.send_message(gid, clean)
                    add_memory("group", f"Деймон: {clean}")
                    if stop_now:
                        break
                speaker = "aemond"
            time.sleep(random.randint(4, 7))
    finally:
        group_busy_lock.release()

def respond_to_liz_in_group(gid, user_text, image_b64=None):
    with group_busy_lock:
        ctx = format_shared_context("group")
        lower = (user_text or "").lower()
        only_aemond = ("эймонд" in lower) and ("деймон" not in lower)
        only_daemon = ("деймон" in lower) and ("эймонд" not in lower)

        if only_aemond:
            order = ["aemond"]
        elif only_daemon:
            order = ["daemon"]
        else:
            order = ["aemond", "daemon"] if random.random() < 0.5 else ["daemon", "aemond"]

        for idx, who in enumerate(order):
            if who == "aemond":
                prompt = (
                    f"{ctx}\n\nЛиз только что написала в общую группу: «{user_text}».\n"
                    "Ответь ей живо и естественно в своём характере (2–4 предложения). Учитывай, что в чате также присутствует Деймон."
                )
                reply = ask_ai(prompt, PERSONA_AEMOND_GROUP, CHAT_MODELS, image_b64=image_b64)
                if reply:
                    bot_aemond.send_message(gid, reply)
                    add_memory("group", f"Эймонд: {reply}")
            elif who == "daemon" and bot_daemon:
                prompt = (
                    f"{ctx}\n\nЛиз только что написала в общую группу: «{user_text}».\n"
                    "Ответь ей живо, остроумно и естественно в своём характере (2–4 предложения). Учитывай, что в чате также присутствует Эймонд."
                )
                reply = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=image_b64)
                if reply:
                    bot_daemon.send_message(gid, reply)
                    add_memory("group", f"Деймон: {reply}")
            if idx == 0 and len(order) > 1:
                time.sleep(random.randint(3, 5))

        if image_b64 and bot_daemon and len(order) > 1:
            extra_turns = random.randint(2, 4)
            speaker = order[0]
            for _ in range(extra_turns):
                time.sleep(random.randint(4, 6))
                ctx = format_shared_context("group")
                if speaker == "aemond":
                    r = ask_ai(f"{ctx}\n\nПродолжи коротко обсуждать картинку/мем, который скинула Лиз, подколов или ответив Деймону (1–3 предложения).", PERSONA_AEMOND_GROUP, CHAT_MODELS)
                    if r:
                        bot_aemond.send_message(gid, r)
                        add_memory("group", f"Эймонд: {r}")
                    speaker = "daemon"
                else:
                    r = ask_ai(f"{ctx}\n\nПродолжи коротко обсуждать картинку/мем, который скинула Лиз, ответив Эймонду (1–3 предложения).", PERSONA_DAEMON, CHAT_MODELS)
                    if r:
                        bot_daemon.send_message(gid, r)
                        add_memory("group", f"Деймон: {r}")
                    speaker = "aemond"

@bot_aemond.message_handler(chat_types=["group", "supergroup"], commands=["bind_group"])
def bind_group_cmd(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    cfg["group_id"] = message.chat.id
    save_group_cfg(cfg)
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Я на месте.")
    if bot_daemon:
        time.sleep(1)
        bot_daemon.send_message(message.chat.id, "И я здесь. Теперь точно не заскучаем.")

@bot_aemond.message_handler(chat_types=["group", "supergroup"], commands=["talk"])
def talk_group_cmd(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    if not cfg.get("group_id"):
        cfg["group_id"] = message.chat.id
        save_group_cfg(cfg)
    parts = (message.text or "").split()
    custom_turns = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_turns = max(2, min(14, int(parts[1])))
    threading.Thread(target=run_group_banter, args=(None, custom_turns, None), daemon=True).start()

@bot_aemond.message_handler(chat_types=["group", "supergroup"], content_types=["text", "photo"])
def handle_group_msg(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    if cfg.get("group_id") != message.chat.id:
        cfg["group_id"] = message.chat.id
        save_group_cfg(cfg)

    image_b64 = None
    if message.content_type == "photo":
        image_b64 = download_photo_b64(bot_aemond, message)
        caption = (message.caption or "").strip()
        user_text = f"[Лиз отправила картинку/мем]{(': ' + caption) if caption else ''}"
    else:
        user_text = (message.text or "").strip()
        if not user_text or user_text.startswith("/"):
            return

    add_memory("group", f"Лиз: {user_text}")
    threading.Thread(target=respond_to_liz_in_group, args=(message.chat.id, user_text, image_b64), daemon=True).start()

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

@bot_aemond.message_handler(chat_types=["private"], commands=["start"])
def aemond_start(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    cfg["aemond_pm_id"] = message.chat.id
    save_group_cfg(cfg)
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(chat_types=["private"], commands=["ping_off"])
def ping_off_aemond(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    cfg["pings_enabled"] = False
    save_group_cfg(cfg)
    bot_aemond.send_message(message.chat.id, "Понял, Лиз. Спонтанные сообщения отключил — напишу только по будильникам или когда сама позовёшь.")

@bot_aemond.message_handler(chat_types=["private"], commands=["ping_on"])
def ping_on_aemond(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    cfg["pings_enabled"] = True
    cfg["next_pm_ping_ts"] = time.time() + random.randint(int(3.5 * 3600), 6 * 3600)
    save_group_cfg(cfg)
    bot_aemond.send_message(message.chat.id, "Принято. Снова на связи в свободном режиме.")

@bot_aemond.message_handler(chat_types=["private"], func=lambda m: m.text == "📋 Список напоминаний")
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

@bot_aemond.message_handler(chat_types=["private"], func=lambda m: m.text == "🗑 Удалить напоминание")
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

@bot_aemond.message_handler(chat_types=["private"], func=lambda m: m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot_aemond.message_handler(chat_types=["private"], content_types=["text", "photo"])
def aemond_pm_msg(message):
    if not is_owner(message):
        return
    cfg = get_group_cfg()
    cfg["aemond_pm_id"] = message.chat.id
    save_group_cfg(cfg)

    image_b64 = None
    if message.content_type == "photo":
        image_b64 = download_photo_b64(bot_aemond, message)
        caption = (message.caption or "").strip()
        user_text = f"[Лиз отправила фото/мем]{(': ' + caption) if caption else ''}"
    else:
        user_text = (message.text or "").strip()
        if not user_text or user_text.startswith("/"):
            return

    add_memory("aemond_pm", f"Лиз: {user_text}")
    confirm = ""

    if not image_b64:
        now_str = datetime.now(TZ).strftime("%d.%m.%Y %H:%M")
        parser_prompt = (
            f"Текущее время: {now_str}. Определи, просит ли пользователь поставить напоминание или будильник. "
            "Ответь ТОЛЬКО валидным JSON без любого другого текста:\n"
            '{"is_task": true, "time": "ДД.ММ.ГГГГ ЧЧ:ММ", "daily": false, "text": "суть задачи"}\n'
            'Если напоминание ежедневное, поставь "daily": true и "time": "ЧЧ:ММ".\n'
            'Если это просто общение без задачи, верни: {"is_task": false}'
        )
        raw = ask_ai(user_text, parser_prompt, PARSER_MODELS)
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
                    confirm = f"\n\n📌 Записано в список на: {parsed['time']}"
        except:
            pass

    ctx = format_shared_context("aemond_pm")
    prompt = f"{ctx}\n\nНовое сообщение от Лиз в личке: {user_text}" if ctx else user_text
    reply = ask_ai(prompt, PERSONA_AEMOND_PM, CHAT_MODELS, image_b64=image_b64)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    add_memory("aemond_pm", f"Эймонд: {reply}")
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= ЛИЧКА ДЕЙМОНА (МИРОВЫЕ НОВОСТИ + ГАЛОЧКИ + ОБЩЕНИЕ + ФОТО) =================

def get_news_cfg(chat_id=None):
    default_cfg = {
        "chat_id": chat_id or MY_TG_ID,
        "time": "10:00",
        "topics": json.loads(json.dumps(DEFAULT_TOPICS)),
        "last_sent": ""
    }
    cfg = load_json(NEWS_CFG_FILE, default_cfg)
    if chat_id:
        cfg["chat_id"] = chat_id
    if not isinstance(cfg.get("topics"), dict):
        cfg["topics"] = json.loads(json.dumps(DEFAULT_TOPICS))
    return cfg

def topics_keyboard(topics_dict):
    markup = types.InlineKeyboardMarkup()
    for key, info in topics_dict.items():
        mark = "✅" if info.get("enabled") else "❌"
        markup.add(types.InlineKeyboardButton(f"{mark} {info['name']}", callback_data=f"ntog_{key}"))
    markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="nadd_custom"))
    return markup

def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:8]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                desc = item.findtext("description", "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:200]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except:
            continue
    return "\n".join(items[:35])

def build_news_digest(topics_dict):
    active = [v["name"] for v in topics_dict.values() if v.get("enabled")]
    if not active:
        return "У тебя сейчас сняты все галочки в разделе «🎛 Мои темы», Лиз. Включи хотя бы одну тему!"
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до новостных лент, Лиз. Попробуй через пару минут."
    topics_str = "; ".join(active)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых медиа:\n{raw_news}\n\n"
        f"Темы, на которых у Лиз стоят галочки: {topics_str}.\n"
        "Выбери 5–7 самых интересных реальных новостей из списка выше, строго подходящих под отмеченные темы. "
        "Переведи на русский и перескажи каждую коротко (2–3 предложения) в своём живом, остроумном характере Деймона. "
        "В конце каждого пункта обязательно прикрепи точную ссылку на источник из списка (ссылки не выдумывай!)."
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

    @bot_daemon.message_handler(chat_types=["private"], commands=["start"])
    def daemon_start(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        gcfg = get_group_cfg()
        gcfg["daemon_pm_id"] = message.chat.id
        save_group_cfg(gcfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на связи.\nКаждый день ровно в {cfg['time']} по Кемерово буду приносить свежие новости из зарубежных и независимых медиа по твоим галочкам.\n\nНастраивай темы или просто пиши!",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(chat_types=["private"], commands=["ping_off"])
    def ping_off_daemon(message):
        if not is_owner(message):
            return
        gcfg = get_group_cfg()
        gcfg["pings_enabled"] = False
        save_group_cfg(gcfg)
        bot_daemon.send_message(message.chat.id, "Принято, Лиз. Внезапные сообщения отключены до команды /ping_on.")

    @bot_daemon.message_handler(chat_types=["private"], commands=["ping_on"])
    def ping_on_daemon(message):
        if not is_owner(message):
            return
        gcfg = get_group_cfg()
        gcfg["pings_enabled"] = True
        gcfg["next_pm_ping_ts"] = time.time() + random.randint(int(3.5 * 3600), 6 * 3600)
        save_group_cfg(gcfg)
        bot_daemon.send_message(message.chat.id, "Снова в эфире, Лиз.")

    @bot_daemon.message_handler(chat_types=["private"], func=lambda m: m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю свежие ленты...")
        digest = build_news_digest(cfg["topics"])
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(chat_types=["private"], func=lambda m: m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            "Отметь галочками ✅ темы, которые присылать каждое утро в 10:00 (нажми на тему, чтобы переключить):",
            reply_markup=topics_keyboard(cfg["topics"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("ntog_"))
    def toggle_news_topic(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg(call.message.chat.id)
        if key in cfg["topics"]:
            cfg["topics"][key]["enabled"] = not cfg["topics"][key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=topics_keyboard(cfg["topics"])
            )
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "nadd_custom")
    def ask_custom_topic(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название своей темы (например: «✨ Археология и древний мир» или «🧠 Психология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(chat_types=["private"], func=lambda m: m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 10:00 или 11:30):")

    @bot_daemon.message_handler(chat_types=["private"], content_types=["text", "photo"])
    def daemon_pm_msg(message):
        if not is_owner(message):
            return
        gcfg = get_group_cfg()
        gcfg["daemon_pm_id"] = message.chat.id
        save_group_cfg(gcfg)

        cfg = get_news_cfg(message.chat.id)
        state = user_state_daemon.pop(message.chat.id, None)

        if state == "wait_custom_topic" and message.content_type == "text":
            topic_name = message.text.strip()
            custom_key = f"custom_{str(uuid.uuid4())[:6]}"
            cfg["topics"][custom_key] = {"name": topic_name, "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(
                message.chat.id,
                f"Добавил и включил тему «{topic_name}» ✅",
                reply_markup=topics_keyboard(cfg["topics"])
            )
            return

        if state == "wait_time" and message.content_type == "text":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Напиши время просто цифрами в формате ЧЧ:ММ, например 10:00.", reply_markup=daemon_menu())
            return

        image_b64 = None
        if message.content_type == "photo":
            image_b64 = download_photo_b64(bot_daemon, message)
            caption = (message.caption or "").strip()
            user_text = f"[Лиз отправила фото/мем]{(': ' + caption) if caption else ''}"
        else:
            user_text = (message.text or "").strip()
            if not user_text or user_text.startswith("/"):
                return

        add_memory("daemon_pm", f"Лиз: {user_text}")
        ctx = format_shared_context("daemon_pm")
        prompt = f"{ctx}\n\nНовое сообщение от Лиз в личке: {user_text}" if ctx else user_text
        reply = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=image_b64)
        if not reply:
            reply = "Связь с прокси барахлит, попробуй чуть позже."
        add_memory("daemon_pm", f"Деймон: {reply}")
        bot_daemon.send_message(message.chat.id, reply, reply_markup=daemon_menu())

# ================= ЕДИНЫЙ ПЛАНИРОВЩИК (БУДИЛЬНИКИ + НОВОСТИ + РАНДОМНЫЕ ПИНГИ) =================

def send_spontaneous_pm():
    gcfg = get_group_cfg()
    who = random.choice(["aemond", "daemon"]) if bot_daemon else "aemond"
    if who == "aemond":
        cid = gcfg.get("aemond_pm_id") or MY_TG_ID
        ctx = format_shared_context("aemond_pm")
        prompt = (
            f"{ctx}\n\nНапиши Лиз первым в личку короткое, живое, тёплое или слегка саркастичное сообщение (1–3 предложения). "
            "Можешь тонко вспомнить что-то из вашего недавнего разговора в группе или просто поинтересоваться, как она."
        )
        msg = ask_ai(prompt, PERSONA_AEMOND_PM, CHAT_MODELS)
        if msg:
            bot_aemond.send_message(cid, msg, reply_markup=aemond_menu())
            add_memory("aemond_pm", f"Эймонд: {msg}")
    else:
        cid = gcfg.get("daemon_pm_id") or MY_TG_ID
        ctx = format_shared_context("daemon_pm")
        prompt = (
            f"{ctx}\n\nНапиши Лиз первым в личку короткое, дерзкое или ироничное сообщение (1–3 предложения) — "
            "закинь забавную мысль, подколи Эймонда из вашего общего чата или спроси, чем она занята."
        )
        msg = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
        if msg:
            bot_daemon.send_message(cid, msg, reply_markup=daemon_menu())
            add_memory("daemon_pm", f"Деймон: {msg}")

def scheduler():
    while True:
        try:
            now = datetime.now(TZ)
            cur_full = now.strftime("%d.%m.%Y %H:%M")
            cur_hm = now.strftime("%H:%M")
            today_str = now.strftime("%d.%m.%Y")
            now_ts = time.time()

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

            # 2. Утренние новости Деймона по галочкам
            if bot_daemon:
                ncfg = get_news_cfg()
                if ncfg.get("chat_id") and ncfg.get("time") == cur_hm and ncfg.get("last_sent") != today_str:
                    digest = build_news_digest(ncfg["topics"])
                    bot_daemon.send_message(
                        ncfg["chat_id"],
                        f"☀️ Доброе утро, Лиз. Вот свежая сводка по твоим темам:\n\n{digest}",
                        disable_web_page_preview=True
                    )
                    ncfg["last_sent"] = today_str
                    save_json(NEWS_CFG_FILE, ncfg)

            # 3. Спонтанные сообщения первыми в личку и случайные сцены в группе
            gcfg = get_group_cfg()
            if gcfg.get("pings_enabled", True):
                if now_ts >= gcfg.get("next_banter_ts", now_ts + 3600):
                    gcfg["next_banter_ts"] = now_ts + random.randint(4 * 3600, 7 * 3600)
                    save_group_cfg(gcfg)
                    if gcfg.get("group_id") and bot_daemon:
                        threading.Thread(target=run_group_banter, daemon=True).start()

                if now_ts >= gcfg.get("next_pm_ping_ts", now_ts + 3600):
                    gcfg["next_pm_ping_ts"] = now_ts + random.randint(int(3.5 * 3600), 6 * 3600)
                    save_group_cfg(gcfg)
                    threading.Thread(target=send_spontaneous_pm, daemon=True).start()
        except:
            pass

        time.sleep(20)

def start_polling_safe(bot_obj):
    try:
        bot_obj.remove_webhook()
    except:
        pass
    time.sleep(2)
    while True:
        try:
            bot_obj.infinity_polling(
                skip_pending=True,
                timeout=30,
                long_polling_timeout=25,
                allowed_updates=["message", "callback_query"]
            )
        except:
            time.sleep(5)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=start_polling_safe, args=(bot_daemon,), daemon=True).start()

start_polling_safe(bot_aemond)

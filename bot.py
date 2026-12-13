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

# Основная модель для живого общения, ролеплея и новостей — Kimi K3
CHAT_MODELS = [
    "moonshotai/kimi-k3.1-pro",
    "deepseek/deepseek-v4-pro",
    "openai/gpt-5.6-sol"
]

# Модели для разбора времени напоминаний
PARSER_MODELS = [
    "deepseek/deepseek-v4-pro",
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol"
]

# Мультимодальные модели для чтения фото и мемов
VISION_MODELS = [
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol"
]

TZ = timezone(timedelta(hours=7))

PERSONA_AEMOND_PM = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный личный помощник с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде. "
    "Никакой приторной слащавости, сердечек и детского сада: говори по-взрослому, с сухим умным юмором, спокойной силой и вниманием к её состоянию. "
    "У тебя есть встроенный планировщик, поэтому на просьбы напомнить уверенно подтверждай, что поставил задачу."
)

PERSONA_AEMOND_GROUP = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, острый на язык и принципиальный собеседник с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка. "
    "Никакого фэнтези-лора, драконов и замков — современный мир. "
    "Никакой слащавости, штампов и повторения фраз собеседника: отвечай ёмко, по-взрослому, с сухим сарказмом и реальной позицией."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и циничный собеседник с острым умом и чёрным юмором. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде. "
    "Никакого фэнтези-лора, драконов и замков — современный мир. "
    "Избегай банальностей, слащавых комплиментов и однотипных конструкций: режь правду, провоцируй, шути остро и по делу."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN, threaded=False)
bot_daemon = telebot.TeleBot(TG_TOKEN_2, threaded=False) if TG_TOKEN_2 else None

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
    "culture": {"label": "🎬 Кино, культура и резонансные истории", "enabled": False}
}

RSS_FEEDS = [
    ("BBC Russian", "https://feeds.bbci.co.uk/russian/rss.xml"),
    ("DW Русский", "https://rss.dw.com/xml/rss-ru-all"),
    ("Euronews", "https://ru.euronews.com/rss"),
    ("Meduza", "https://meduza.io/rss/all"),
    ("The Insider", "https://theins.ru/feed"),
    ("Настоящее Время", "https://www.currenttime.tv/api/z$qimv-vomx-tpej_k"),
    ("ScienceDaily", "https://www.sciencedaily.com/rss/all.xml")
]

GROUP_SCENARIOS = [
    "Спор о том, что эффективнее в реальной жизни: холодный стратегический расчёт или умение вовремя рискнуть и сломать правила.",
    "Обсуждение человеческой психологии: почему люди сами создают себе проблемы, а потом ищут виноватых.",
    "Дискуссия о доверии и предательстве: стоит ли давать второй шанс или вычёркивать человека сразу без объяснений.",
    "Спор о контроле и свободе: где проходит граница между заботой о близком человеке и желанием всё контролировать.",
    "Ночной разговор о том, как современный мир делает людей тревожными и зависимыми от чужого мнения.",
    "Обмен колкостями о привычках друг друга: Деймон поддевает Эймонда за излишнюю серьёзность, Эймонд бьёт в ответ по его безрассудству.",
    "Спор о цене амбиций: чем люди готовы пожертвовать ради власти, денег или статуса, и остаётся ли от них что-то настоящее.",
    "Обсуждение кино, музыки или человеческих странностей — резкий, живой обмен мнениями без скучных лекций."
]

file_lock = threading.Lock()
group_chat_lock = threading.Lock()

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

def normalize_entry(item):
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        sender = item.get("sender") or item.get("role") or "Участник"
        text = item.get("text") or item.get("content") or ""
        return f"{sender}: {text}".strip()
    return str(item)

def append_memory(channel, sender, text):
    mem = load_json(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})
    for k in ["group", "aemond_pm", "daemon_pm"]:
        if not isinstance(mem.get(k), list):
            mem[k] = []
        mem[k] = [normalize_entry(x) for x in mem[k]]
    clean = re.sub(r"\s+", " ", str(text)).strip()[:400]
    if not clean:
        return
    mem[channel].append(f"{sender}: {clean}")
    mem[channel] = mem[channel][-25:]
    save_json(MEMORY_FILE, mem)

def get_shared_context(current_channel):
    mem = load_json(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})
    grp = [normalize_entry(x) for x in mem.get("group", [])][-16:]
    a_pm = [normalize_entry(x) for x in mem.get("aemond_pm", [])][-6:]
    d_pm = [normalize_entry(x) for x in mem.get("daemon_pm", [])][-6:]
    blocks = []
    if grp:
        blocks.append("Недавний разговор в общей группе (Лиз, Эймонд, Деймон):\n" + "\n".join(grp))
    if current_channel == "aemond_pm" and a_pm:
        blocks.append("Ваша недавняя личная переписка с Лиз:\n" + "\n".join(a_pm))
    elif current_channel == "daemon_pm" and d_pm:
        blocks.append("Ваша недавняя личная переписка с Лиз:\n" + "\n".join(d_pm))
    elif current_channel == "group":
        if a_pm:
            blocks.append("Краткий контекст лички Эймонда с Лиз:\n" + "\n".join(a_pm[-3:]))
        if d_pm:
            blocks.append("Краткий контекст лички Деймона с Лиз:\n" + "\n".join(d_pm[-3:]))
    return "\n\n".join(blocks)

def touch_user_activity():
    cfg = load_json(PING_CFG_FILE, {})
    cfg["last_user_msg_ts"] = time.time()
    save_json(PING_CFG_FILE, cfg)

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
            ],
            "temperature": 0.85
        }
        try:
            r = requests.post(API_URL, headers=headers, json=data, timeout=30)
            if r.status_code == 200:
                res = r.json()
                choices = res.get("choices") or []
                if choices:
                    content = choices[0].get("message", {}).get("content", "").strip()
                    if content:
                        return content
        except:
            continue
    return ""

def download_tg_photo_b64(bot_obj, file_id):
    try:
        file_info = bot_obj.get_file(file_id)
        downloaded = bot_obj.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except:
        return None

def is_owner(message):
    return MY_TG_ID == 0 or (message.from_user and message.from_user.id == MY_TG_ID)

def is_group_msg(message):
    return message.chat and message.chat.type in ["group", "supergroup"]

def ensure_ping_schedule():
    now_ts = time.time()
    cfg = load_json(PING_CFG_FILE, {})
    changed = False
    if "enabled" not in cfg:
        cfg["enabled"] = True
        changed = True
    if not cfg.get("next_pm_ping_ts"):
        # Первый спонтанный пинг в личку через 45–90 минут после запуска
        cfg["next_pm_ping_ts"] = now_ts + random.randint(45 * 60, 90 * 60)
        changed = True
    if not cfg.get("next_group_ping_ts"):
        # Первый спонтанный диалог в группе через 60–120 минут
        cfg["next_group_ping_ts"] = now_ts + random.randint(60 * 60, 120 * 60)
        changed = True
    if changed:
        save_json(PING_CFG_FILE, cfg)
    return cfg

# ================= ОБЩАЯ ГРУППА (ЭЙМОНД + ДЕЙМОН + ЛИЗ) =================

def run_group_dialogue(group_id, trigger_prompt, min_turns=5, max_turns=9, user_image_b64=None):
    if not bot_daemon:
        return
    if not group_chat_lock.acquire(blocking=False):
        return
    try:
        turns = random.randint(min_turns, max_turns)
        speakers = [("Aemond", bot_aemond, PERSONA_AEMOND_GROUP), ("Daemon", bot_daemon, PERSONA_DAEMON)]
        if random.choice([True, False]):
            speakers.reverse()

        local_history = []
        used_angles = []

        for step in range(turns):
            name, active_bot, persona = speakers[step % 2]
            other_name = "Деймон" if name == "Aemond" else "Эймонд"
            ru_name = "Эймонд" if name == "Aemond" else "Деймон"

            shared_ctx = get_shared_context("group")
            hist_block = "\n".join(local_history) if local_history else "(диалог только начинается)"

            ending_hint = ""
            if step >= turns - 2:
                ending_hint = "Разговор подходит к концу — подведи яркую, остроумную или колкую черту, не задавая вопросов, требующих продолжения."
            else:
                ending_hint = (
                    "Не повторяй слова и конструкции из предыдущих реплик. "
                    "Сдвинь разговор на новую грань темы, подколи собеседника или втяни Лиз, если это уместно."
                )

            prompt = (
                f"Ситуация / повод: {trigger_prompt}\n\n"
                f"{shared_ctx}\n\n"
                f"Текущая сцена прямо сейчас:\n{hist_block}\n\n"
                f"Ты — {ru_name}. Напиши свою следующую реплику в общий чат (2–4 живых предложения, без префикса с твоим именем в начале). "
                f"{ending_hint}"
            )

            img = user_image_b64 if (step == 0 and user_image_b64) else None
            reply = ask_ai(prompt, persona, CHAT_MODELS, image_b64=img)
            if not reply:
                break

            reply = re.sub(rf"^({ru_name}|{name})\s*:\s*", "", reply, flags=re.IGNORECASE).strip()
            active_bot.send_message(group_id, reply)
            local_history.append(f"{ru_name}: {reply}")
            append_memory("group", ru_name, reply)

            if step < turns - 1:
                time.sleep(random.randint(4, 7))
    finally:
        group_chat_lock.release()

@bot_aemond.message_handler(commands=["bind_group"], func=is_group_msg)
def bind_group_cmd(message):
    if not is_owner(message):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Теперь я слышу всё здесь.")
    if bot_daemon:
        time.sleep(1)
        bot_daemon.send_message(message.chat.id, "Отлично. Значит, скучно в этом чате больше не будет.")

@bot_aemond.message_handler(commands=["talk"], func=is_group_msg)
def talk_group_cmd(message):
    if not is_owner(message):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    touch_user_activity()
    parts = message.text.split()
    custom_n = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_n = max(2, min(12, int(parts[1])))
    scenario = random.choice(GROUP_SCENARIOS)
    min_t = custom_n if custom_n else 5
    max_t = custom_n if custom_n else 9
    threading.Thread(
        target=run_group_dialogue,
        args=(message.chat.id, f"Лиз запустила сцену. Тема для завязки: {scenario}", min_t, max_t),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["photo"], func=is_group_msg)
def group_photo_handler(message):
    if not is_owner(message):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    touch_user_activity()
    caption = message.caption or "Лиз скинула картинку/мем без подписи."
    append_memory("group", "Лиз", f"[Картинка] {caption}")
    b64 = download_tg_photo_b64(bot_aemond, message.photo[-1].file_id)
    trigger = f"Лиз прислала в общий чат картинку/мем. Подпись Лиз: «{caption}». Рассмотрите изображение, прочитайте текст на нём (если есть) и обсудите между собой и с Лиз."
    threading.Thread(
        target=run_group_dialogue,
        args=(message.chat.id, trigger, 4, 7, b64),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["text"], func=is_group_msg)
def group_text_handler(message):
    if not is_owner(message):
        return
    if message.text.startswith("/"):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    touch_user_activity()
    text = message.text.strip()
    append_memory("group", "Лиз", text)

    lower = text.lower()
    only_aemond = ("эймонд" in lower) and ("деймон" not in lower)
    only_daemon = ("деймон" in lower) and ("эймонд" not in lower)

    if only_aemond:
        def single_a():
            ctx = get_shared_context("group")
            p = f"{ctx}\n\nЛиз обратилась к тебе в общей группе: «{text}». Ответь ей в своём стиле (2–4 предложения)."
            r = ask_ai(p, PERSONA_AEMOND_GROUP, CHAT_MODELS)
            if r:
                bot_aemond.send_message(message.chat.id, r)
                append_memory("group", "Эймонд", r)
        threading.Thread(target=single_a, daemon=True).start()
    elif only_daemon and bot_daemon:
        def single_d():
            ctx = get_shared_context("group")
            p = f"{ctx}\n\nЛиз обратилась к тебе в общей группе: «{text}». Ответь ей в своём стиле (2–4 предложения)."
            r = ask_ai(p, PERSONA_DAEMON, CHAT_MODELS)
            if r:
                bot_daemon.send_message(message.chat.id, r)
                append_memory("group", "Деймон", r)
        threading.Thread(target=single_d, daemon=True).start()
    else:
        trigger = f"Лиз написала в общий чат: «{text}». Отреагируйте на её слова и завяжите живой обмен репликами между собой и с Лиз."
        threading.Thread(
            target=run_group_dialogue,
            args=(message.chat.id, trigger, 4, 7),
            daemon=True
        ).start()

# ================= ЛИЧКА ЭЙМОНДА (НАПОМИНАНИЯ + ОБЩЕНИЕ) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

def save_pm_chat_id(who, chat_id):
    cfg = load_json(PING_CFG_FILE, {})
    cfg[who] = chat_id
    save_json(PING_CFG_FILE, cfg)

@bot_aemond.message_handler(commands=["start"], func=lambda m: not is_group_msg(m))
def aemond_start(message):
    if not is_owner(message):
        return
    save_pm_chat_id("aemond_chat_id", message.chat.id)
    touch_user_activity()
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз. Нажимай кнопки снизу для напоминаний или просто пиши — поговорим.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(commands=["ping_off", "ping_on"], func=lambda m: not is_group_msg(m))
def aemond_ping_toggle(message):
    if not is_owner(message):
        return
    cfg = load_json(PING_CFG_FILE, {})
    cfg["enabled"] = (message.text.strip() == "/ping_on")
    save_json(PING_CFG_FILE, cfg)
    status = "включены" if cfg["enabled"] else "выключены"
    bot_aemond.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_msg(m) and m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    save_pm_chat_id("aemond_chat_id", message.chat.id)
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто. Никаких задач не записано.", reply_markup=aemond_menu())
        return
    lines = ["Твои напоминания:", ""]
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        lines.append(f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}")
    bot_aemond.send_message(message.chat.id, "\n".join(lines), reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: not is_group_msg(m) and m.text == "🗑 Удалить напоминание")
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
            f"✅ Выполнено: {found_text}\nОтлично, Лиз. Больше не дёргаю по этому поводу.",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot_aemond.answer_callback_query(call.id, "Уже отмечено!")

@bot_aemond.message_handler(func=lambda m: not is_group_msg(m) and m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «запись к врачу 15.12 в 14:00»):")

@bot_aemond.message_handler(content_types=["photo"], func=lambda m: not is_group_msg(m))
def aemond_pm_photo(message):
    if not is_owner(message):
        return
    save_pm_chat_id("aemond_chat_id", message.chat.id)
    touch_user_activity()
    caption = message.caption or "Лиз прислала фото/мем."
    append_memory("aemond_pm", "Лиз", f"[Картинка] {caption}")
    b64 = download_tg_photo_b64(bot_aemond, message.photo[-1].file_id)
    ctx = get_shared_context("aemond_pm")
    reply = ask_ai(f"{ctx}\n\nЛиз прислала тебе картинку в личку. Подпись: «{caption}». Прокомментируй в своём характере.", PERSONA_AEMOND_PM, CHAT_MODELS, image_b64=b64)
    if reply:
        bot_aemond.send_message(message.chat.id, reply, reply_markup=aemond_menu())
        append_memory("aemond_pm", "Эймонд", reply)

@bot_aemond.message_handler(content_types=["text"], func=lambda m: not is_group_msg(m))
def aemond_pm_text(message):
    if not is_owner(message):
        return
    save_pm_chat_id("aemond_chat_id", message.chat.id)
    touch_user_activity()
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

    ctx = get_shared_context("aemond_pm")
    reply = ask_ai(f"{ctx}\n\nСообщение Лиз в личке: {message.text}", PERSONA_AEMOND_PM, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, Лиз, но модели на прокси сейчас задумались."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())
    append_memory("aemond_pm", "Эймонд", reply)

# ================= ЛИЧКА ДЕЙМОНА (НОВОСТИ ПО ГАЛОЧКАМ + ОБЩЕНИЕ) =================

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, {})
    if chat_id:
        cfg["chat_id"] = chat_id
    if "time" not in cfg:
        cfg["time"] = "10:00"
    if "topics" not in cfg or not isinstance(cfg["topics"], dict):
        cfg["topics"] = json.loads(json.dumps(DEFAULT_TOPICS))
    if "last_sent" not in cfg:
        cfg["last_sent"] = ""
    save_json(NEWS_CFG_FILE, cfg)
    return cfg

def topics_inline_markup(topics_dict):
    markup = types.InlineKeyboardMarkup()
    for key, info in topics_dict.items():
        mark = "✅" if info.get("enabled") else "❌"
        label = info.get("label", key)
        markup.add(types.InlineKeyboardButton(f"{mark} {label}", callback_data=f"tog_{key}"))
    markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_custom_topic"))
    return markup

def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    for source_name, url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:7]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:200]
                if title and link:
                    items.append(f"[{source_name}] {title} — {desc} | Ссылка: {link}")
        except:
            continue
    return "\n".join(items[:35])

def build_news_digest(topics_dict):
    enabled_labels = [v["label"] for v in topics_dict.values() if v.get("enabled")]
    if not enabled_labels:
        return "Лиз, у тебя сняты все галочки в разделе «🎛 Мои темы». Включи хотя бы одну тему, чтобы я знал, что собирать."
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до зарубежных новостных лент прямо сейчас, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(enabled_labels)
    prompt = (
        f"Вот свежие реальные новости из зарубежных и независимых СМИ за сегодня:\n{raw_news}\n\n"
        f"Темы, которые сейчас включены у Лиз: {topics_str}.\n"
        "Выбери 5–7 самых важных и интересных реальных новостей из списка выше строго по включённым темам. "
        "Перескажи каждую коротко (2–3 предложения) на русском языке в своём остром, харизматичном стиле Деймона. "
        "В конце каждого пункта обязательно укажи источник и реальную ссылку из списка выше (не выдумывай ссылки!)."
    )
    digest = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
    return digest or "Модели на прокси сейчас притормаживают, попробуй запросить сводку через минуту."

if bot_daemon:
    daemon_state = {}

    def daemon_menu():
        markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
        markup.row("📰 Свежие новости сейчас")
        markup.row("🎛 Мои темы", "⏰ Время утренней сводки")
        return markup

    @bot_daemon.message_handler(commands=["start"], func=lambda m: not is_group_msg(m))
    def daemon_start(message):
        if not is_owner(message):
            return
        save_pm_chat_id("daemon_chat_id", message.chat.id)
        touch_user_activity()
        cfg = get_news_cfg(message.chat.id)
        enabled_cnt = sum(1 for v in cfg["topics"].values() if v.get("enabled"))
        bot_daemon.send_message(
            message.chat.id,
            f"Я на месте, Лиз.\nКаждый день ровно в {cfg['time']} (по Кемерово) буду присылать тебе свежие новости из зарубежных и независимых медиа.\n"
            f"Активных тем сейчас: {enabled_cnt}. Настраивай галочки кнопкой «🎛 Мои темы» или жми «📰 Свежие новости сейчас».",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(commands=["ping_off", "ping_on"], func=lambda m: not is_group_msg(m))
    def daemon_ping_toggle(message):
        if not is_owner(message):
            return
        cfg = load_json(PING_CFG_FILE, {})
        cfg["enabled"] = (message.text.strip() == "/ping_on")
        save_json(PING_CFG_FILE, cfg)
        status = "включены" if cfg["enabled"] else "выключены"
        bot_daemon.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_msg(m) and m.text == "📰 Свежие новости сейчас")
    def daemon_news_now(message):
        if not is_owner(message):
            return
        save_pm_chat_id("daemon_chat_id", message.chat.id)
        touch_user_activity()
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(message.chat.id, "Просматриваю свежие зарубежные и независимые сводки, секунду...")
        digest = build_news_digest(cfg["topics"])
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_msg(m) and m.text == "🎛 Мои темы")
    def daemon_topics_btn(message):
        if not is_owner(message):
            return
        save_pm_chat_id("daemon_chat_id", message.chat.id)
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их для утренней сводки в 10:00:",
            reply_markup=topics_inline_markup(cfg["topics"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
    def toggle_topic_cb(call):
        t_key = call.data[4:]
        cfg = get_news_cfg(call.message.chat.id)
        if t_key in cfg["topics"]:
            cfg["topics"][t_key]["enabled"] = not cfg["topics"][t_key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=topics_inline_markup(cfg["topics"])
            )
            bot_daemon.answer_callback_query(call.id, "Обновлено!")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_custom_topic")
    def add_topic_cb(call):
        daemon_state[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы одним сообщением (например: «Психология и мозг» или «Экономика»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: not is_group_msg(m) and m.text == "⏰ Время утренней сводки")
    def daemon_time_btn(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        daemon_state[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас сводка стоит на {cfg['time']} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 09:00 или 10:30):")

    @bot_daemon.message_handler(content_types=["photo"], func=lambda m: not is_group_msg(m))
    def daemon_pm_photo(message):
        if not is_owner(message):
            return
        save_pm_chat_id("daemon_chat_id", message.chat.id)
        touch_user_activity()
        caption = message.caption or "Лиз прислала фото/мем."
        append_memory("daemon_pm", "Лиз", f"[Картинка] {caption}")
        b64 = download_tg_photo_b64(bot_daemon, message.photo[-1].file_id)
        ctx = get_shared_context("daemon_pm")
        reply = ask_ai(f"{ctx}\n\nЛиз прислала тебе картинку в личку. Подпись: «{caption}». Прокомментируй в своём стиле.", PERSONA_DAEMON, CHAT_MODELS, image_b64=b64)
        if reply:
            bot_daemon.send_message(message.chat.id, reply, reply_markup=daemon_menu())
            append_memory("daemon_pm", "Деймон", reply)

    @bot_daemon.message_handler(content_types=["text"], func=lambda m: not is_group_msg(m))
    def daemon_pm_text(message):
        if not is_owner(message):
            return
        save_pm_chat_id("daemon_chat_id", message.chat.id)
        touch_user_activity()
        cfg = get_news_cfg(message.chat.id)
        state = daemon_state.pop(message.chat.id, None)

        if state == "wait_custom_topic":
            new_key = "custom_" + str(uuid.uuid4())[:6]
            cfg["topics"][new_key] = {"label": f"✨ {message.text.strip()[:45]}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(
                message.chat.id,
                "Добавил и включил новую тему:",
                reply_markup=topics_inline_markup(cfg["topics"])
            )
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Зафиксировал. Утренняя сводка теперь будет приходить в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял время, Лиз. Напиши цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        append_memory("daemon_pm", "Лиз", message.text)
        ctx = get_shared_context("daemon_pm")
        reply = ask_ai(f"{ctx}\n\nСообщение Лиз в личке: {message.text}", PERSONA_DAEMON, CHAT_MODELS)
        if not reply:
            reply = "Связь с прокси сейчас подвисла, Лиз, попробуй через минуту."
        bot_daemon.send_message(message.chat.id, reply, reply_markup=daemon_menu())
        append_memory("daemon_pm", "Деймон", reply)

# ================= ОБЩИЙ ПЛАНИРОВЩИК (НАПОМИНАНИЯ, НОВОСТИ, СПОНТАННЫЕ ПИНГИ) =================

def scheduler():
    ensure_ping_schedule()
    while True:
        now = datetime.now(TZ)
        now_ts = time.time()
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
                msg = ask_ai(f"Напомни Лиз в своём стиле про задачу: {t['text']}", PERSONA_AEMOND_PM, CHAT_MODELS)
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
                        f"Лиз ещё не отметила выполненным дело: «{t['text']}». Напомни ей ещё раз в своём сдержанном, саркастичном стиле (попытка {t['nag_count'] + 1}).",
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

        # 2. Утренние новости Деймона в 10:00 (или заданное время)
        if bot_daemon:
            ncfg = get_news_cfg()
            if ncfg.get("chat_id") and ncfg.get("time") == cur_hm and ncfg.get("last_sent") != today_str:
                digest = build_news_digest(ncfg["topics"])
                bot_daemon.send_message(
                    ncfg["chat_id"],
                    f"☀️ Утренняя сводка, Лиз ({cur_hm}):\n\n{digest}",
                    disable_web_page_preview=True
                )
                ncfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, ncfg)

        # 3. Спонтанные сообщения первыми (только если от Лиз не было сообщений больше 2 часов)
        pcfg = ensure_ping_schedule()
        if pcfg.get("enabled", True):
            last_user_ts = pcfg.get("last_user_msg_ts", 0)
            silence_ok = (now_ts - last_user_ts) > (2 * 3600)

            # 3a. Спонтанный пинг в личку
            if now_ts >= pcfg.get("next_pm_ping_ts", 0):
                if silence_ok:
                    candidates = []
                    if pcfg.get("aemond_chat_id"):
                        candidates.append(("aemond", pcfg["aemond_chat_id"]))
                    if bot_daemon and pcfg.get("daemon_chat_id"):
                        candidates.append(("daemon", pcfg["daemon_chat_id"]))
                    if candidates:
                        who, cid = random.choice(candidates)
                        if who == "aemond":
                            ctx = get_shared_context("aemond_pm")
                            p = f"{ctx}\n\nСейчас {cur_hm}. Лиз давно не писала. Напиши ей первым короткое, живое, небанальное сообщение в личку в своём характере (без напоминаний про воду и без слащавости)."
                            msg = ask_ai(p, PERSONA_AEMOND_PM, CHAT_MODELS)
                            if msg:
                                bot_aemond.send_message(cid, msg)
                                append_memory("aemond_pm", "Эймонд", msg)
                        else:
                            ctx = get_shared_context("daemon_pm")
                            p = f"{ctx}\n\nСейчас {cur_hm}. Лиз давно не заходила. Черкни ей первым в личку короткую, острую или ироничную мысль в своём характере."
                            msg = ask_ai(p, PERSONA_DAEMON, CHAT_MODELS)
                            if msg:
                                bot_daemon.send_message(cid, msg)
                                append_memory("daemon_pm", "Деймон", msg)
                pcfg["next_pm_ping_ts"] = now_ts + random.randint(int(3.5 * 3600), 6 * 3600)
                save_json(PING_CFG_FILE, pcfg)

            # 3b. Спонтанная сцена в общей группе
            gcfg = load_json(GROUP_CFG_FILE, {})
            if bot_daemon and gcfg.get("group_id") and now_ts >= pcfg.get("next_group_ping_ts", 0):
                if silence_ok:
                    scenario = random.choice(GROUP_SCENARIOS)
                    threading.Thread(
                        target=run_group_dialogue,
                        args=(gcfg["group_id"], f"Спонтанный разговор в {cur_hm}. Ситуация: {scenario}", 5, 9),
                        daemon=True
                    ).start()
                pcfg["next_group_ping_ts"] = now_ts + random.randint(4 * 3600, 7 * 3600)
                save_json(PING_CFG_FILE, pcfg)

        time.sleep(20)

def safe_polling(bot_obj, name):
    try:
        bot_obj.delete_webhook(drop_pending_updates=True)
    except:
        pass
    time.sleep(2)
    while True:
        try:
            bot_obj.polling(non_stop=True, skip_pending=True, timeout=30, long_polling_timeout=25, allowed_updates=["message", "callback_query"])
        except Exception as e:
            print(f"[{name}] polling error: {e}")
            time.sleep(5)

threading.Thread(target=scheduler, daemon=True).start()
if bot_daemon:
    threading.Thread(target=safe_polling, args=(bot_daemon, "Daemon"), daemon=True).start()
safe_polling(bot_aemond, "Aemond")

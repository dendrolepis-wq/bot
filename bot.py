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
    "с тёплой сдержанностью, лёгкой дерзостью и вниманием. У тебя есть встроенный планировщик, поэтому в личке на просьбы "
    "напомнить всегда уверенно подтверждай, что поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и немного безбашенный парень с острым языком, "
    "который вечно подначивает Эймонда за его излишнюю серьёзность, любит провокации, чёрный юмор и живые споры. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, шармом и живой харизмой, без канцелярита и скуки."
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

FOREIGN_AND_INDIE_FEEDS = {
    "world": [
        "https://feeds.bbci.co.uk/russian/rss.xml",
        "https://rss.dw.com/xml/rss-ru-all",
        "https://ru.euronews.com/rss",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://www.theguardian.com/world/rss"
    ],
    "russia_indie": [
        "https://meduza.io/rss/all",
        "https://theins.ru/feed",
        "https://www.currenttime.tv/api/z_pqve-qop",
        "https://rss.dw.com/xml/rss-ru-rus",
        "https://feeds.bbci.co.uk/russian/rss.xml"
    ],
    "nature": [
        "https://www.sciencedaily.com/rss/earth_climate.xml",
        "https://www.sciencedaily.com/rss/plants_animals.xml",
        "https://www.theguardian.com/environment/rss"
    ],
    "medicine": [
        "https://www.sciencedaily.com/rss/health_medicine.xml",
        "https://www.theguardian.com/science/medical-research/rss",
        "https://feeds.bbci.co.uk/news/health/rss.xml"
    ],
    "science": [
        "https://www.sciencedaily.com/rss/top/science.xml",
        "https://www.sciencedaily.com/rss/top/technology.xml",
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"
    ],
    "culture": [
        "https://www.theguardian.com/film/rss",
        "https://www.theguardian.com/culture/rss",
        "https://meduza.io/rss/shapito"
    ]
}

DEFAULT_TOPICS = {
    "world": {"label": "🌍 Мировые события и геополитика", "enabled": True},
    "russia_indie": {"label": "🇷🇺 Россия (зарубежные и иноагент-СМИ)", "enabled": True},
    "nature": {"label": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"label": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"label": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"label": "🎬 Кино, культура и резонанс", "enabled": False}
}

BANTER_SEEDS = [
    "Начните живой спор о том, что важнее в жизни: холодный расчёт и самоконтроль или спонтанность и риск.",
    "Попикируйтесь на тему того, кто из вас лучше разбирается в людях и кому Лиз больше доверяет.",
    "Обсудите ночные привычки, бессонницу и то, почему люди любят накручивать себя перед сном.",
    "Затейте ироничный спор о человеческой глупости, соцсетях и современной поп-культуре.",
    "Поспорьте, стоит ли прощать чужие ошибки или лучше вычёркивать людей из жизни без второго шанса.",
    "Обсудите кино, музыку или атмосферу ночного города — каждый со своей стороны, подкалывая друг друга.",
    "Попытайтесь перетянуть внимание Лиз каждый на свою сторону, мягко подкалывая соперника.",
    "Заведите разговор о том, куда бы вы вытащили Лиз развеяться, если бы могли устроить идеальный вечер."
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

def get_memory():
    return load_json(MEMORY_FILE, {"group": [], "aemond_dm": [], "daemon_dm": []})

def add_memory(bucket, speaker, text):
    if not text:
        return
    mem = get_memory()
    if bucket not in mem:
        mem[bucket] = []
    clean_text = text.strip()[:600]
    mem[bucket].append({
        "time": datetime.now(TZ).strftime("%H:%M"),
        "speaker": speaker,
        "text": clean_text
    })
    limit = 25 if bucket == "group" else 12
    mem[bucket] = mem[bucket][-limit:]
    save_json(MEMORY_FILE, mem)

def format_memory_context(mode="group"):
    mem = get_memory()
    lines = []
    if mode == "group":
        if mem.get("group"):
            lines.append("Последние реплики в вашей общей группе:")
            for m in mem["group"][-18:]:
                lines.append(f"[{m['time']}] {m['speaker']}: {m['text']}")
        dm_hints = []
        if mem.get("aemond_dm"):
            for m in mem["aemond_dm"][-2:]:
                dm_hints.append(f"(Личка Эймонда) {m['speaker']}: {m['text']}")
        if mem.get("daemon_dm"):
            for m in mem["daemon_dm"][-2:]:
                dm_hints.append(f"(Личка Деймона) {m['speaker']}: {m['text']}")
        if dm_hints:
            lines.append("\nНедавний контекст из личных чатов с Лиз (учитывай тонко, без прямого пересказа):")
            lines.extend(dm_hints)
    elif mode == "aemond_dm":
        if mem.get("group"):
            lines.append("Недавние события из вашей общей группы с Лиз и Деймоном (ты это помнишь):")
            for m in mem["group"][-8:]:
                lines.append(f"[{m['time']}] {m['speaker']}: {m['text']}")
        if mem.get("aemond_dm"):
            lines.append("\nНедавняя переписка в вашей личке с Лиз:")
            for m in mem["aemond_dm"][-8:]:
                lines.append(f"[{m['time']}] {m['speaker']}: {m['text']}")
    elif mode == "daemon_dm":
        if mem.get("group"):
            lines.append("Недавние события из вашей общей группы с Лиз и Эймондом (ты это помнишь):")
            for m in mem["group"][-8:]:
                lines.append(f"[{m['time']}] {m['speaker']}: {m['text']}")
        if mem.get("daemon_dm"):
            lines.append("\nНедавняя переписка в вашей личке с Лиз:")
            for m in mem["daemon_dm"][-8:]:
                lines.append(f"[{m['time']}] {m['speaker']}: {m['text']}")
    return "\n".join(lines)

def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = os.environ.get("ROUTMY_KEY")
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
                    return res["choices"][0]["message"]["content"]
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
    return MY_TG_ID == 0 or (message.from_user and message.from_user.id == MY_TG_ID)

def is_group_chat(message):
    return message.chat.type in ["group", "supergroup"]

def get_group_id():
    cfg = load_json(GROUP_CFG_FILE, {})
    return cfg.get("group_id")

def set_group_id(chat_id):
    save_json(GROUP_CFG_FILE, {"group_id": chat_id})

def get_ping_cfg():
    now_ts = time.time()
    default = {
        "enabled": True,
        "aemond_chat_id": MY_TG_ID if MY_TG_ID != 0 else None,
        "daemon_chat_id": MY_TG_ID if MY_TG_ID != 0 else None,
        "next_dm_ping": now_ts + random.randint(12600, 21600),
        "next_group_ping": now_ts + random.randint(14400, 25200)
    }
    cfg = load_json(PING_CFG_FILE, default)
    if "next_dm_ping" not in cfg:
        cfg["next_dm_ping"] = default["next_dm_ping"]
    if "next_group_ping" not in cfg:
        cfg["next_group_ping"] = default["next_group_ping"]
    if "enabled" not in cfg:
        cfg["enabled"] = True
    return cfg

def update_ping_cfg(**kwargs):
    cfg = get_ping_cfg()
    cfg.update(kwargs)
    save_json(PING_CFG_FILE, cfg)

# ================= ДИАЛОГИ В ОБЩЕЙ ГРУППЕ =================

def run_group_banter(group_id, trigger_text="", exact_turns=None, image_b64=None):
    if not bot_daemon or not group_id:
        return
    if not group_chat_lock.acquire(blocking=False):
        return
    try:
        if exact_turns is not None:
            turns = max(2, min(12, exact_turns))
        elif image_b64:
            turns = random.randint(4, 7)
        else:
            turns = random.randint(5, 10)

        first_is_daemon = random.choice([True, False])
        seed = random.choice(BANTER_SEEDS)

        for step in range(turns):
            is_daemon_turn = (step % 2 == 0) if first_is_daemon else (step % 2 == 1)
            speaker_name = "Деймон" if is_daemon_turn else "Эймонд"
            other_name = "Эймонд" if is_daemon_turn else "Деймон"
            persona = PERSONA_DAEMON if is_daemon_turn else PERSONA_AEMOND
            bot_sender = bot_daemon if is_daemon_turn else bot_aemond

            mem_ctx = format_memory_context("group")
            is_last = (step == turns - 1)

            if step == 0:
                if image_b64:
                    cap_part = f" с подписью: «{trigger_text}»" if trigger_text else ""
                    task_instr = (
                        f"Лиз прислала в вашу общую группу картинку/мем{cap_part}. "
                        f"Внимательно рассмотри изображение, прочитай текст на нём, если он есть, и первым прокомментируй его в своём характере, "
                        f"зацепив {other_name} или обратившись к Лиз. Пиши живо, 2–4 предложения."
                    )
                elif trigger_text:
                    task_instr = (
                        f"Лиз написала в вашу общую группу: «{trigger_text}». "
                        f"Ответь первым в своём характере, подхватив её слова и задав тон разговору с {other_name}. 2–4 предложения."
                    )
                else:
                    task_instr = (
                        f"Ты первым начинаешь разговор в вашей общей группе с {other_name} и Лиз. "
                        f"Повод для начала: {seed} "
                        f"Обратись к {other_name} или к Лиз, задай живую искру. 2–4 предложения."
                    )
            else:
                end_hint = (
                    " Это финальная реплика этой сцены — поставь красивую, остроумную или эффектную точку в споре."
                    if is_last else
                    f" Продолжи живой диалог с {other_name}, отреагируй на его последнюю реплику (и на слова Лиз, если она написала в чат)."
                )
                task_instr = (
                    f"Продолжается ваш разговор в общей группе.{end_hint} "
                    "Не повторяйся, не пиши своё имя в начале сообщения, отвечай от первого лица. 2–4 предложения."
                )

            full_prompt = f"{mem_ctx}\n\nТвоя задача сейчас ({speaker_name}): {task_instr}"
            use_img = image_b64 if step == 0 else None
            reply = ask_ai(full_prompt, persona, CHAT_MODELS, image_b64=use_img)
            if not reply:
                break

            clean_reply = re.sub(rf"^({speaker_name}\s*:\s*)", "", reply.strip(), flags=re.IGNORECASE)
            try:
                bot_sender.send_chat_action(group_id, "typing")
                time.sleep(random.uniform(2.0, 4.0))
                bot_sender.send_message(group_id, clean_reply)
                add_memory("group", speaker_name, clean_reply)
            except:
                break

            if not is_last:
                time.sleep(random.uniform(4.0, 7.0))
    finally:
        group_chat_lock.release()

# ================= ГРУППОВЫЕ ОБРАБОТЧИКИ (ВЫСШИЙ ПРИОРИТЕТ) =================

@bot_aemond.message_handler(commands=["bind_group"], func=is_group_chat)
def bind_group_cmd(message):
    if not is_owner(message):
        return
    set_group_id(message.chat.id)
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Я здесь.")
    if bot_daemon:
        time.sleep(1)
        bot_daemon.send_message(message.chat.id, "И я на месте. Теперь здесь будет веселее.")

@bot_aemond.message_handler(commands=["talk"], func=is_group_chat)
def talk_group_cmd(message):
    if not is_owner(message):
        return
    gid = get_group_id() or message.chat.id
    set_group_id(gid)
    parts = message.text.split()
    exact = None
    if len(parts) > 1 and parts[1].isdigit():
        exact = int(parts[1])
    threading.Thread(target=run_group_banter, args=(gid, "", exact, None), daemon=True).start()

@bot_aemond.message_handler(content_types=["photo"], func=is_group_chat)
def group_photo_handler(message):
    if not is_owner(message):
        return
    gid = get_group_id()
    if not gid:
        gid = message.chat.id
        set_group_id(gid)
    if message.chat.id != gid:
        return
    caption = message.caption or ""
    add_memory("group", "Лиз", f"[Прислала фото/мем] {caption}".strip())
    img_b64 = download_photo_b64(bot_aemond, message)
    threading.Thread(target=run_group_banter, args=(gid, caption, None, img_b64), daemon=True).start()

@bot_aemond.message_handler(content_types=["text"], func=is_group_chat)
def group_text_handler(message):
    if not is_owner(message):
        return
    if message.text.startswith("/"):
        return
    gid = get_group_id()
    if not gid:
        gid = message.chat.id
        set_group_id(gid)
    if message.chat.id != gid:
        return

    text = message.text.strip()
    add_memory("group", "Лиз", text)

    low = text.lower()
    only_aemond = ("эймонд" in low) and ("деймон" not in low)
    only_daemon = ("деймон" in low) and ("эймонд" not in low) and (bot_daemon is not None)

    if only_aemond:
        def reply_a():
            with group_chat_lock:
                ctx = format_memory_context("group")
                prompt = f"{ctx}\n\nЛиз обратилась именно к тебе в общей группе: «{text}». Ответь ей в своём характере (2–4 предложения)."
                ans = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS)
                if ans:
                    bot_aemond.send_chat_action(gid, "typing")
                    time.sleep(2)
                    bot_aemond.send_message(gid, ans)
                    add_memory("group", "Эймонд", ans)
        threading.Thread(target=reply_a, daemon=True).start()
    elif only_daemon:
        def reply_d():
            with group_chat_lock:
                ctx = format_memory_context("group")
                prompt = f"{ctx}\n\nЛиз обратилась именно к тебе в общей группе: «{text}». Ответь ей в своём характере (2–4 предложения)."
                ans = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
                if ans:
                    bot_daemon.send_chat_action(gid, "typing")
                    time.sleep(2)
                    bot_daemon.send_message(gid, ans)
                    add_memory("group", "Деймон", ans)
        threading.Thread(target=reply_d, daemon=True).start()
    else:
        turns = random.randint(3, 6)
        threading.Thread(target=run_group_banter, args=(gid, text, turns, None), daemon=True).start()

# ================= ЛИЧКА ЭЙМОНДА (НАПОМИНАНИЯ + ФОТО + ОБЩЕНИЕ) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

@bot_aemond.message_handler(commands=["start"], func=lambda m: not is_group_chat(m))
def aemond_start(message):
    if not is_owner(message):
        return
    update_ping_cfg(aemond_chat_id=message.chat.id)
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу, скидывай картинки или просто пиши, о чём и когда напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(commands=["ping_off"], func=lambda m: not is_group_chat(m))
def ping_off_aemond(message):
    if not is_owner(message):
        return
    update_ping_cfg(enabled=False)
    bot_aemond.send_message(message.chat.id, "Режим тишины включён, Лиз. Ни я, ни Деймон не будем писать первыми без повода, пока не включишь /ping_on.", reply_markup=aemond_menu())

@bot_aemond.message_handler(commands=["ping_on"], func=lambda m: not is_group_chat(m))
def ping_on_aemond(message):
    if not is_owner(message):
        return
    now_ts = time.time()
    update_ping_cfg(
        enabled=True,
        next_dm_ping=now_ts + random.randint(10800, 18000),
        next_group_ping=now_ts + random.randint(12600, 21600)
    )
    bot_aemond.send_message(message.chat.id, "Спонтанные сообщения снова включены. Не удивляйся, если объявимся внезапно.", reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    update_ping_cfg(aemond_chat_id=message.chat.id)
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто! Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    text = "Твои напоминания:\n\n"
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        text += f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}\n"
    bot_aemond.send_message(message.chat.id, text, reply_markup=aemond_menu())

@bot_aemond.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "🗑 Удалить напоминание")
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

@bot_aemond.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot_aemond.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m))
def aemond_dm_photo(message):
    if not is_owner(message):
        return
    update_ping_cfg(aemond_chat_id=message.chat.id)
    caption = message.caption or "Посмотри на эту картинку и прокомментируй её в своём характере."
    add_memory("aemond_dm", "Лиз", f"[Фото] {caption}")
    img_b64 = download_photo_b64(bot_aemond, message)
    ctx = format_memory_context("aemond_dm")
    prompt = f"{ctx}\n\nЛиз прислала тебе в личку фото/мем. Подпись: «{caption}». Рассмотри картинку и ответь ей."
    reply = ask_ai(prompt, PERSONA_AEMOND, VISION_MODELS, image_b64=img_b64)
    if reply:
        add_memory("aemond_dm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply or "Не смог разглядеть картинку, прокси прилёг.", reply_markup=aemond_menu())

@bot_aemond.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m))
def aemond_text(message):
    if not is_owner(message):
        return
    update_ping_cfg(aemond_chat_id=message.chat.id)
    add_memory("aemond_dm", "Лиз", message.text)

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

    ctx = format_memory_context("aemond_dm")
    full_prompt = f"{ctx}\n\nНовое сообщение от Лиз в личке: {message.text}"
    reply = ask_ai(full_prompt, PERSONA_AEMOND, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    add_memory("aemond_dm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= БЛОК ДЕЙМОНА (ЗАРУБЕЖНЫЕ/ИНОАГЕНТ-СМИ + ГАЛОЧКИ + ФОТО) =================

def get_news_cfg(chat_id=None):
    default = {
        "chat_id": chat_id,
        "time": "10:00",
        "topics": DEFAULT_TOPICS,
        "custom_topics": [],
        "last_sent": ""
    }
    cfg = load_json(NEWS_CFG_FILE, default)
    if "topics" not in cfg or not isinstance(cfg["topics"], dict):
        cfg["topics"] = DEFAULT_TOPICS
    if "custom_topics" not in cfg:
        cfg["custom_topics"] = []
    if chat_id and cfg.get("chat_id") != chat_id:
        cfg["chat_id"] = chat_id
        save_json(NEWS_CFG_FILE, cfg)
    return cfg

def fetch_filtered_news(cfg):
    collected = []
    headers = {"User-Agent": "Mozilla/5.0"}
    topics_dict = cfg.get("topics", DEFAULT_TOPICS)
    active_keys = [k for k, v in topics_dict.items() if v.get("enabled")]
    if not active_keys:
        active_keys = ["world"]

    urls_to_fetch = []
    for k in active_keys:
        urls_to_fetch.extend(FOREIGN_AND_INDIE_FEEDS.get(k, []))
    urls_to_fetch = list(dict.fromkeys(urls_to_fetch))

    for url in urls_to_fetch:
        try:
            r = requests.get(url, headers=headers, timeout=10)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:6]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                desc = item.findtext("description", "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    collected.append(f"- {title} ({desc}) | Источник: {link}")
        except:
            continue
    return "\n".join(collected[:30])

def build_news_digest(cfg):
    raw_news = fetch_filtered_news(cfg)
    if not raw_news:
        return "Не удалось достучаться до зарубежных лент, Лиз. Попробуй через пару минут."

    active_labels = [v["label"] for v in cfg.get("topics", {}).values() if v.get("enabled")]
    for ct in cfg.get("custom_topics", []):
        if ct.get("enabled"):
            active_labels.append(ct["label"])

    topics_str = ", ".join(active_labels) if active_labels else "Главные мировые события"
    prompt = (
        f"Вот свежие реальные новости из зарубежных и независимых СМИ за последние сутки:\n{raw_news}\n\n"
        f"Включённые темы Лиз: {topics_str}.\n"
        "Выбери 5–7 самых интересных и важных реальных новостей из списка выше, которые подходят под включённые темы Лиз. "
        "Если новость на английском — переведи на живой русский. Перескажи каждую коротко (2–3 предложения) в своём остроумном, "
        "харизматичном стиле Деймона и в конце каждого пункта обязательно прикрепи точную ссылку на источник из списка (не выдумывай ссылки!)."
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

    def topics_inline_keyboard(cfg):
        markup = types.InlineKeyboardMarkup(row_width=1)
        for key, info in cfg.get("topics", DEFAULT_TOPICS).items():
            mark = "✅" if info.get("enabled") else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} {info['label']}", callback_data=f"tog_std_{key}"))
        for idx, ct in enumerate(cfg.get("custom_topics", [])):
            mark = "✅" if ct.get("enabled") else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} ✨ {ct['label']}", callback_data=f"tog_cst_{idx}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_custom_topic"))
        return markup

    @bot_daemon.message_handler(commands=["start"], func=lambda m: not is_group_chat(m))
    def daemon_start(message):
        if not is_owner(message):
            return
        update_ping_cfg(daemon_chat_id=message.chat.id)
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} приношу тебе реальные новости из зарубежных и независимых СМИ по твоим галочкам.\n\nЖми «🎛 Мои темы», чтобы выбрать рубрики, или «📰 Свежие новости сейчас».",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(commands=["ping_off"], func=lambda m: not is_group_chat(m))
    def ping_off_daemon(message):
        if not is_owner(message):
            return
        update_ping_cfg(enabled=False)
        bot_daemon.send_message(message.chat.id, "Замётано, Лиз. Режим тишины включён — без повода писать не будем. Вернуть: /ping_on.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(commands=["ping_on"], func=lambda m: not is_group_chat(m))
    def ping_on_daemon(message):
        if not is_owner(message):
            return
        now_ts = time.time()
        update_ping_cfg(
            enabled=True,
            next_dm_ping=now_ts + random.randint(10800, 18000),
            next_group_ping=now_ts + random.randint(12600, 21600)
        )
        bot_daemon.send_message(message.chat.id, "Снова на воле. Жди внезапных сообщений.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        update_ping_cfg(daemon_chat_id=message.chat.id)
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю зарубежные и независимые сводки...")
        digest = build_news_digest(cfg)
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "🎛 Мои темы")
    def daemon_topics_btn(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их для утренней сводки в 10:00:",
            reply_markup=topics_inline_keyboard(cfg)
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
    def toggle_topic_cb(call):
        cfg = get_news_cfg(call.message.chat.id)
        parts = call.data.split("_", 2)
        kind, key = parts[1], parts[2]
        if kind == "std" and key in cfg["topics"]:
            cfg["topics"][key]["enabled"] = not cfg["topics"][key].get("enabled", False)
        elif kind == "cst":
            idx = int(key)
            if 0 <= idx < len(cfg["custom_topics"]):
                cfg["custom_topics"][idx]["enabled"] = not cfg["custom_topics"][idx].get("enabled", False)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=topics_inline_keyboard(cfg))
        bot_daemon.answer_callback_query(call.id, "Сохранено!")

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_custom_topic")
    def add_custom_topic_cb(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название своей темы (например: «археология», «психология» или «космос»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: (not is_group_chat(m)) and m.text == "⏰ Время утренней сводки")
    def daemon_time_btn(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']} (по Кемерово).\nНапиши новое время в формате ЧЧ:ММ (например, 10:00):")

    @bot_daemon.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m))
    def daemon_dm_photo(message):
        if not is_owner(message):
            return
        update_ping_cfg(daemon_chat_id=message.chat.id)
        caption = message.caption or "Посмотри на эту картинку и прокомментируй в своём стиле."
        add_memory("daemon_dm", "Лиз", f"[Фото] {caption}")
        img_b64 = download_photo_b64(bot_daemon, message)
        ctx = format_memory_context("daemon_dm")
        prompt = f"{ctx}\n\nЛиз прислала тебе в личку фото/мем. Подпись: «{caption}». Рассмотри картинку и ответь ей."
        reply = ask_ai(prompt, PERSONA_DAEMON, VISION_MODELS, image_b64=img_b64)
        if reply:
            add_memory("daemon_dm", "Деймон", reply)
        bot_daemon.send_message(message.chat.id, reply or "Не смог разглядеть картинку, прокси прилёг.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m))
    def daemon_text(message):
        if not is_owner(message):
            return
        update_ping_cfg(daemon_chat_id=message.chat.id)
        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_custom_topic":
            label = message.text.strip()
            cfg.setdefault("custom_topics", []).append({"label": label, "enabled": True})
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(message.chat.id, f"Добавил тему «{label}» и включил её ✅:", reply_markup=topics_inline_keyboard(cfg))
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Приношу сводку ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Напиши время цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        add_memory("daemon_dm", "Лиз", message.text)
        ctx = format_memory_context("daemon_dm")
        full_prompt = f"{ctx}\n\nНовое сообщение от Лиз в личке: {message.text}"
        reply = ask_ai(full_prompt, PERSONA_DAEMON, CHAT_MODELS)
        if reply:
            add_memory("daemon_dm", "Деймон", reply)
        bot_daemon.send_message(message.chat.id, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ПЛАНИРОВЩИК =================

def send_spontaneous_dm():
    pcfg = get_ping_cfg()
    if not pcfg.get("enabled", True):
        return
    choose_daemon = (bot_daemon is not None) and random.choice([True, False])
    if choose_daemon and pcfg.get("daemon_chat_id"):
        chat_id = pcfg["daemon_chat_id"]
        ctx = format_memory_context("daemon_dm")
        prompt = (
            f"{ctx}\n\nСейчас случайный момент суток. Напиши Лиз в личку первым короткое (2–3 предложения) живое сообщение в своём характере: "
            "можешь подколоть её, поделиться внезапной мыслью, вспомнить что-то из вашей общей группы или спросить, чем она занята."
        )
        msg = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
        if msg:
            try:
                bot_daemon.send_message(chat_id, msg, reply_markup=daemon_menu())
                add_memory("daemon_dm", "Деймон", msg)
            except:
                pass
    elif pcfg.get("aemond_chat_id"):
        chat_id = pcfg["aemond_chat_id"]
        ctx = format_memory_context("aemond_dm")
        prompt = (
            f"{ctx}\n\nСейчас случайный момент суток. Напиши Лиз в личку первым короткое (2–3 предложения) живое сообщение в своём характере: "
            "можешь проявить сдержанную заботу, прокомментировать недавний разговор из группы или просто проверить, как она."
        )
        msg = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS)
        if msg:
            try:
                bot_aemond.send_message(chat_id, msg, reply_markup=aemond_menu())
                add_memory("aemond_dm", "Эймонд", msg)
            except:
                pass

def scheduler():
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
                msg = ask_ai(f"Напомни Лиз в своём стиле про: {t['text']}", PERSONA_AEMOND, CHAT_MODELS)
                try:
                    bot_aemond.send_message(t["chat_id"], f"⏰ {msg or t['text']}", reply_markup=done_button(t["id"]))
                except:
                    pass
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
                    try:
                        bot_aemond.send_message(t["chat_id"], f"🔔 {msg or t['text']}", reply_markup=done_button(t["id"]))
                    except:
                        pass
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
            cfg = load_json(NEWS_CFG_FILE, {})
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg)
                try:
                    bot_daemon.send_message(cfg["chat_id"], f"☀️ Доброе утро, Лиз. Вот свежая сводка по твоим темам:\n\n{digest}", disable_web_page_preview=True)
                    cfg["last_sent"] = today_str
                    save_json(NEWS_CFG_FILE, cfg)
                except:
                    pass

        # 3. Внезапные сообщения первыми (в личку и в общую группу)
        pcfg = get_ping_cfg()
        if pcfg.get("enabled", True):
            if now_ts >= pcfg.get("next_dm_ping", now_ts + 99999):
                update_ping_cfg(next_dm_ping=now_ts + random.randint(12600, 21600))
                threading.Thread(target=send_spontaneous_dm, daemon=True).start()

            gid = get_group_id()
            if gid and bot_daemon and now_ts >= pcfg.get("next_group_ping", now_ts + 99999):
                update_ping_cfg(next_group_ping=now_ts + random.randint(14400, 25200))
                threading.Thread(target=run_group_banter, args=(gid, "", None, None), daemon=True).start()

        time.sleep(20)

def start_polling_safe(bot_instance, name):
    try:
        bot_instance.remove_webhook()
    except:
        pass
    time.sleep(1)
    while True:
        try:
            bot_instance.infinity_polling(timeout=30, long_polling_timeout=25, skip_pending=True)
        except Exception as e:
            print(f"[{name}] Polling error: {e}")
            time.sleep(5)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=start_polling_safe, args=(bot_daemon, "Daemon"), daemon=True).start()
    time.sleep(2)

start_polling_safe(bot_aemond, "Aemond")

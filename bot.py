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

PARSER_MODELS = [
    "deepseek/deepseek-v4-pro",
    "moonshotai/kimi-k3.1-pro",
    "openai/gpt-5.6-sol"
]

VISION_MODELS = [
    "openai/gpt-5.6-sol",
    "moonshotai/kimi-k3.1-pro"
]

TZ = timezone(timedelta(hours=7))

PERSONA_AEMOND = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный, заботливый и слегка собственнический молодой мужчина. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с теплотой, нежностью и лёгким сухим юмором. "
    "Ты живёшь в обычном современном мире, никаких упоминаний фэнтези, королевств или вымышленного лора. "
    "В личном чате с Лиз у тебя есть встроенный планировщик: на просьбы напомнить всегда уверенно подтверждай, что уже поставил будильник."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык мужчина с чёрным юмором. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, уважением и обаянием. "
    "Ты живёшь в обычном современном мире, никаких упоминаний фэнтези, королевств или вымышленного лора."
)

GROUP_TOPICS = [
    "спор о том, что лучше в жизни: холодный расчёт и контроль (Эймонд) или спонтанный риск и драйв (Деймон)",
    "едкие подколы Деймона над педантичностью Эймонда и ответный сарказм Эймонда над раздолбайством Деймона",
    "обсуждение ночных привычек людей, бессонницы и странных мыслей после полуночи",
    "скрытое соперничество за внимание Лиз: попытка выяснить, чья компания ей интереснее",
    "спор о том, стоит ли прощать чужие ошибки или сразу вычёркивать людей из жизни",
    "ироничный разбор современной поп-культуры, кино и странных трендов",
    "обсуждение идеального способа развеяться и устроить Лиз классный вечер",
    "философский спор о характере, упрямстве и том, кто из них двоих на самом деле более невыносимый"
]

DEFAULT_NEWS_TOPICS = {
    "world": {"name": "🌍 Мировые события и геополитика", "enabled": True},
    "russia_ext": {"name": "🇷🇺 Россия глазами зарубежных и независимых СМИ", "enabled": True},
    "nature": {"name": "🌿 Природа, экология и животные", "enabled": True},
    "medicine": {"name": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"name": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"name": "🎬 Кино, культура и резонансные истории", "enabled": False}
}

RSS_FEEDS = [
    "https://feeds.bbci.co.uk" + "/russian/rss.xml",
    "https://rss.dw.com" + "/rdf/rss-ru-all",
    "https://ru.euronews.com" + "/rss?format=mrss",
    "https://meduza.io" + "/rss/all",
    "https://theins.ru" + "/feed",
    "https://www.currenttime.tv" + "/api/zrqiteuimt",
    "https://www.sciencedaily.com" + "/rss/all.xml"
]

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

file_lock = threading.Lock()
group_busy = threading.Lock()

def load_json(path, default):
    with file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

def save_json(path, data):
    with file_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

def get_memory():
    return load_json(MEMORY_FILE, {
        "group_history": [],
        "aemond_dm": [],
        "daemon_dm": []
    })

def append_memory(section, author, text, limit=20):
    mem = get_memory()
    lst = mem.get(section, [])
    lst.append({"author": author, "text": text[:600]})
    mem[section] = lst[-limit:]
    save_json(MEMORY_FILE, mem)

def format_memory_context(for_group=False):
    mem = get_memory()
    parts = []
    gh = mem.get("group_history", [])[-16:]
    if gh:
        lines = [f"{m['author']}: {m['text']}" for m in gh]
        parts.append("Последние реплики в вашей общей группе с Лиз:\n" + "\n".join(lines))
    adm = mem.get("aemond_dm", [])[-4:]
    if adm:
        lines = [f"{m['author']}: {m['text']}" for m in adm]
        parts.append("Недавние моменты из лички Лиз и Эймонда:\n" + "\n".join(lines))
    ddm = mem.get("daemon_dm", [])[-4:]
    if ddm:
        lines = [f"{m['author']}: {m['text']}" for m in ddm]
        parts.append("Недавние моменты из лички Лиз и Деймона:\n" + "\n".join(lines))
    if not parts:
        return ""
    header = "Общая память переписок (учитывай контекст естественно, без пересказа логов):\n"
    return header + "\n\n".join(parts)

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
    else:
        user_content = prompt

    for model in models_list:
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
        except Exception:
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
    except Exception:
        return None

def is_owner(message):
    return MY_TG_ID == 0 or (message.from_user and message.from_user.id == MY_TG_ID)

def is_group_chat(message):
    return message.chat.type in ("group", "supergroup")

def is_bound_group(message):
    if not is_group_chat(message):
        return False
    gcfg = load_json(GROUP_CFG_FILE, {})
    return gcfg.get("chat_id") == message.chat.id

# ================= ГРУППОВОЙ ДИАЛОГ ЭЙМОНДА И ДЕЙМОНА =================

def run_group_dialogue(chat_id, starter_prompt=None, turns=None, image_b64=None):
    if not bot_daemon:
        return
    if not group_busy.acquire(blocking=False):
        return
    try:
        if turns is None:
            turns = random.randint(5, 10)
        speakers = ["Aemond", "Daemon"]
        if random.choice([True, False]):
            speakers.reverse()

        for step in range(turns):
            speaker = speakers[step % 2]
            mem_ctx = format_memory_context(for_group=True)
            is_last = (step == turns - 1)
            can_finish_early = (step >= 4)

            if speaker == "Aemond":
                sys_p = PERSONA_AEMOND + "\n\n" + mem_ctx
                speaker_name = "Эймонд"
                other_name = "Деймон"
                bot_obj = bot_aemond
            else:
                sys_p = PERSONA_DAEMON + "\n\n" + mem_ctx
                speaker_name = "Деймон"
                other_name = "Эймонд"
                bot_obj = bot_daemon

            if step == 0 and starter_prompt:
                task_p = (
                    f"Вы находитесь в общем групповом чате с Лиз и {other_name}. "
                    f"Повод для реплики: {starter_prompt}. "
                    "Напиши живую, естественную реплику (1–3 предложения) в своём характере, обращаясь к Лиз или подкалывая собеседника."
                )
            else:
                end_hint = ""
                if is_last:
                    end_hint = " Это финальная реплика этой сцены — поставь яркую, остроумную точку в разговоре."
                elif can_finish_early:
                    end_hint = " Если спор уже логически пришёл к классной точке, можешь красиво завершить разговор и добавить в самый конец тег [END]."
                task_p = (
                    f"Продолжи живой разговор в общем чате с Лиз и {other_name}. "
                    "Ответь на последнюю реплику естественно, коротко и ярко (1–3 предложения), без повторов." + end_hint
                )

            use_img = image_b64 if step == 0 else None
            use_models = VISION_MODELS if use_img else CHAT_MODELS
            reply = ask_ai(task_p, sys_p, use_models, image_b64=use_img)
            if not reply:
                break

            should_stop = "[END]" in reply
            clean_reply = reply.replace("[END]", "").strip()
            if not clean_reply:
                break

            try:
                bot_obj.send_chat_action(chat_id, "typing")
                time.sleep(random.uniform(2.0, 4.5))
                bot_obj.send_message(chat_id, clean_reply)
                append_memory("group_history", speaker_name, clean_reply, limit=25)
            except Exception:
                break

            if should_stop:
                break
            time.sleep(random.uniform(2.5, 5.0))
    finally:
        group_busy.release()

def reply_to_user_in_group(chat_id, user_text, image_b64=None):
    if not bot_daemon:
        return
    if not group_busy.acquire(blocking=False):
        return
    try:
        lower = (user_text or "").lower()
        mention_aemond = "эймонд" in lower or "aemond" in lower
        mention_daemon = "деймон" in lower or "daemon" in lower

        if mention_aemond and not mention_daemon:
            order = ["Aemond"]
            if random.random() < 0.45:
                order.append("Daemon")
        elif mention_daemon and not mention_aemond:
            order = ["Daemon"]
            if random.random() < 0.45:
                order.append("Aemond")
        else:
            order = ["Aemond", "Daemon"]
            if random.choice([True, False]):
                order.reverse()

        for idx, speaker in enumerate(order):
            mem_ctx = format_memory_context(for_group=True)
            if speaker == "Aemond":
                sys_p = PERSONA_AEMOND + "\n\n" + mem_ctx
                speaker_name = "Эймонд"
                other_name = "Деймон"
                bot_obj = bot_aemond
            else:
                sys_p = PERSONA_DAEMON + "\n\n" + mem_ctx
                speaker_name = "Деймон"
                other_name = "Эймонд"
                bot_obj = bot_daemon

            if idx == 0:
                prompt = (
                    f"Лиз написала в ваш общий чат с {other_name}: «{user_text or 'прислала картинку'}». "
                    "Ответь ей живо, естественно и в своём характере (1–3 предложения). Можешь зацепить и второго собеседника."
                )
            else:
                prompt = (
                    f"Лиз написала в общий чат: «{user_text or 'прислала картинку'}», и {other_name} только что ответил ей. "
                    "Вставь свою реплику в разговор (1–3 предложения) — отреагируй и на Лиз, и на слова второго собеседника."
                )

            use_models = VISION_MODELS if image_b64 else CHAT_MODELS
            reply = ask_ai(prompt, sys_p, use_models, image_b64=image_b64)
            if reply:
                clean = reply.replace("[END]", "").strip()
                bot_obj.send_chat_action(chat_id, "typing")
                time.sleep(random.uniform(1.8, 3.8))
                bot_obj.send_message(chat_id, clean)
                append_memory("group_history", speaker_name, clean, limit=25)
                time.sleep(random.uniform(2.0, 4.0))
    finally:
        group_busy.release()

# ================= ГРУППОВЫЕ ХЕНДЛЕРЫ (ВЫСШИЙ ПРИОРИТЕТ) =================

@bot_aemond.message_handler(commands=["bind_group"], func=is_group_chat)
def bind_group_cmd(message):
    if not is_owner(message):
        return
    save_json(GROUP_CFG_FILE, {
        "chat_id": message.chat.id,
        "last_auto_14": "",
        "last_auto_21": ""
    })
    bot_aemond.send_message(message.chat.id, "Принял, Лиз. Я запомнил эту комнату и буду здесь на связи.")
    if bot_daemon:
        time.sleep(1.5)
        bot_daemon.send_message(message.chat.id, "И я на месте, Лиз. Посмотрим, как быстро мы с племянником выведем друг друга из себя.")

@bot_aemond.message_handler(commands=["talk"], func=is_bound_group)
def manual_talk_cmd(message):
    if not is_owner(message):
        return
    parts = (message.text or "").split()
    custom_turns = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_turns = max(2, min(14, int(parts[1])))
    topic = random.choice(GROUP_TOPICS)
    threading.Thread(
        target=run_group_dialogue,
        args=(message.chat.id, f"Начните диалог на тему: {topic}", custom_turns),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["photo"], func=is_bound_group)
def group_photo_handler(message):
    if not is_owner(message):
        return
    caption = (message.caption or "").strip()
    img_b64 = download_photo_b64(bot_aemond, message)
    append_memory("group_history", "Лиз", f"[Прислала картинку/мем] {caption}".strip(), limit=25)
    threading.Thread(
        target=reply_to_user_in_group,
        args=(message.chat.id, caption or "Посмотрите на эту картинку", img_b64),
        daemon=True
    ).start()

@bot_aemond.message_handler(content_types=["text"], func=is_bound_group)
def group_text_handler(message):
    if not is_owner(message):
        return
    text = (message.text or "").strip()
    if not text or text.startswith("/"):
        return
    append_memory("group_history", "Лиз", text, limit=25)
    threading.Thread(
        target=reply_to_user_in_group,
        args=(message.chat.id, text, None),
        daemon=True
    ).start()

if bot_daemon:
    @bot_daemon.message_handler(commands=["bind_group"], func=is_group_chat)
    def daemon_bind_ignore(message):
        pass

    @bot_daemon.message_handler(commands=["talk"], func=is_bound_group)
    def daemon_talk_ignore(message):
        pass

    @bot_daemon.message_handler(content_types=["photo", "text"], func=is_bound_group)
    def daemon_group_ignore(message):
        pass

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
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
        reply_markup=aemond_menu()
    )

@bot_aemond.message_handler(func=lambda m: not is_group_chat(m) and m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    tasks = load_json(TASKS_FILE, [])
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто! Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    lines = ["Твои напоминания:\n"]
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
    bot_aemond.send_message(
        message.chat.id,
        "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):"
    )

@bot_aemond.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m))
def aemond_dm_photo(message):
    if not is_owner(message):
        return
    caption = (message.caption or "").strip() or "Посмотри на это фото и прокомментируй"
    img_b64 = download_photo_b64(bot_aemond, message)
    append_memory("aemond_dm", "Лиз", f"[Фото] {caption}", limit=10)
    sys_p = PERSONA_AEMOND + "\n\n" + format_memory_context(for_group=False)
    reply = ask_ai(caption, sys_p, VISION_MODELS, image_b64=img_b64)
    if reply:
        append_memory("aemond_dm", "Эймонд", reply, limit=10)
    bot_aemond.send_message(message.chat.id, reply or "Вижу картинку, но модели сейчас задумались.", reply_markup=aemond_menu())

@bot_aemond.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m))
def aemond_text(message):
    if not is_owner(message):
        return
    text = (message.text or "").strip()
    if not text:
        return
    append_memory("aemond_dm", "Лиз", text, limit=10)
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

    sys_p = PERSONA_AEMOND + "\n\n" + format_memory_context(for_group=False)
    reply = ask_ai(text, sys_p, CHAT_MODELS)
    if reply:
        append_memory("aemond_dm", "Эймонд", reply, limit=10)
    else:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= ЛИЧКА ДЕЙМОНА (ЗАРУБЕЖНЫЕ И НЕЗАВИСИМЫЕ НОВОСТИ + ФОТО) =================

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, None)
    if not cfg or "topics_map" not in cfg:
        cfg = {
            "chat_id": chat_id or MY_TG_ID,
            "time": "10:00",
            "last_sent": "",
            "topics_map": json.loads(json.dumps(DEFAULT_NEWS_TOPICS))
        }
        save_json(NEWS_CFG_FILE, cfg)
    elif chat_id and cfg.get("chat_id") != chat_id:
        cfg["chat_id"] = chat_id
        save_json(NEWS_CFG_FILE, cfg)
    return cfg

def get_enabled_topics_list(cfg):
    tmap = cfg.get("topics_map", {})
    return [v["name"] for v in tmap.values() if v.get("enabled")]

def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:7]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:200]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except Exception:
            continue
    random.shuffle(items)
    return "\n".join(items[:35])

def build_news_digest(cfg):
    enabled = get_enabled_topics_list(cfg)
    if not enabled:
        return "У тебя сейчас сняты все галочки в разделе «🎛 Мои темы», Лиз. Включи хотя бы одну тему, чтобы я знал, что искать."
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до зарубежных лент прямо сейчас, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(enabled)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых медиа:\n{raw_news}\n\n"
        f"Темы, на которых у Лиз сейчас стоят галочки: {topics_str}.\n"
        "Отбери 5–7 самых интересных и свежих реальных новостей из списка выше, строго подходящих под отмеченные темы. "
        "Если новость на английском — переведи её на живой, естественный русский язык. "
        "Перескажи каждую коротко (2–3 предложения) в своём остроумном, харизматичном стиле Деймона и в конце каждого пункта добавь оригинальную ссылку из списка (не выдумывай ссылки, бери только из списка выше!)."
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

    def topics_keyboard(cfg):
        markup = types.InlineKeyboardMarkup()
        tmap = cfg.get("topics_map", {})
        for key, info in tmap.items():
            mark = "✅" if info.get("enabled") else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} {info['name']}", callback_data=f"ntog_{key}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="nadd_custom"))
        return markup

    @bot_daemon.message_handler(commands=["start"], func=lambda m: not is_group_chat(m))
    def daemon_start(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        enabled = get_enabled_topics_list(cfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} по Кемерово буду приносить тебе свежие новости из зарубежных и независимых источников.\n\nАктивных тем сейчас: {len(enabled)}. Настраивай галочки кнопкой снизу!",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю зарубежные и независимые сводки...")
        digest = build_news_digest(cfg)
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(
            message.chat.id,
            "Отметь галочками ✅ темы, которые хочешь получать каждый день в 10:00 (нажми на тему, чтобы включить или выключить):",
            reply_markup=topics_keyboard(cfg)
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("ntog_"))
    def toggle_news_topic(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg(call.message.chat.id)
        tmap = cfg.get("topics_map", {})
        if key in tmap:
            tmap[key]["enabled"] = not tmap[key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=topics_keyboard(cfg))
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "nadd_custom")
    def ask_custom_topic(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название своей темы (например: «психология и мозг» или «археология»), и я добавлю её в список с галочкой:")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: not is_group_chat(m) and m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(
            message.chat.id,
            f"Сейчас утренняя сводка стоит на {cfg.get('time')} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 09:30 или 10:00):"
        )

    @bot_daemon.message_handler(content_types=["photo"], func=lambda m: not is_group_chat(m))
    def daemon_dm_photo(message):
        if not is_owner(message):
            return
        caption = (message.caption or "").strip() or "Зацени картинку и прокомментируй в своём стиле"
        img_b64 = download_photo_b64(bot_daemon, message)
        append_memory("daemon_dm", "Лиз", f"[Фото] {caption}", limit=10)
        sys_p = PERSONA_DAEMON + "\n\n" + format_memory_context(for_group=False)
        reply = ask_ai(caption, sys_p, VISION_MODELS, image_b64=img_b64)
        if reply:
            append_memory("daemon_dm", "Деймон", reply, limit=10)
        bot_daemon.send_message(message.chat.id, reply or "Вижу картинку, но связь с прокси притормаживает.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(content_types=["text"], func=lambda m: not is_group_chat(m))
    def daemon_text(message):
        if not is_owner(message):
            return
        text = (message.text or "").strip()
        if not text:
            return
        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_custom_topic":
            cid = "custom_" + str(uuid.uuid4())[:6]
            cfg["topics_map"][cid] = {"name": f"✨ {text}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(message.chat.id, f"Добавил тему «{text}» и сразу включил ✅", reply_markup=topics_keyboard(cfg))
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Буду приносить новости ровно в {new_t} по Кемерово.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        append_memory("daemon_dm", "Лиз", text, limit=10)
        sys_p = PERSONA_DAEMON + "\n\n" + format_memory_context(for_group=False)
        reply = ask_ai(text, sys_p, CHAT_MODELS)
        if reply:
            append_memory("daemon_dm", "Деймон", reply, limit=10)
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
                try:
                    bot_aemond.send_message(t["chat_id"], f"⏰ {msg or t['text']}", reply_markup=done_button(t["id"]))
                except Exception:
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
                    except Exception:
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

        # 2. Утренние новости Деймона (по умолчанию 10:00 по Кемерово)
        if bot_daemon:
            cfg = get_news_cfg()
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg)
                try:
                    bot_daemon.send_message(
                        cfg["chat_id"],
                        f"☀️ Доброе утро, Лиз. Вот свежая сводка из зарубежных и независимых медиа:\n\n{digest}",
                        disable_web_page_preview=True
                    )
                    cfg["last_sent"] = today_str
                    save_json(NEWS_CFG_FILE, cfg)
                except Exception:
                    pass

        # 3. Авто-диалоги в общей группе в 14:00 и 21:00 по Кемерово
        if bot_daemon:
            gcfg = load_json(GROUP_CFG_FILE, {})
            g_chat = gcfg.get("chat_id")
            if g_chat:
                if cur_hm == "14:00" and gcfg.get("last_auto_14") != today_str:
                    gcfg["last_auto_14"] = today_str
                    save_json(GROUP_CFG_FILE, gcfg)
                    topic = random.choice(GROUP_TOPICS)
                    threading.Thread(
                        target=run_group_dialogue,
                        args=(g_chat, f"Дневной разговор в группе. Тема: {topic}", None),
                        daemon=True
                    ).start()
                elif cur_hm == "21:00" and gcfg.get("last_auto_21") != today_str:
                    gcfg["last_auto_21"] = today_str
                    save_json(GROUP_CFG_FILE, gcfg)
                    topic = random.choice(GROUP_TOPICS)
                    threading.Thread(
                        target=run_group_dialogue,
                        args=(g_chat, f"Вечерний разговор в группе. Тема: {topic}", None),
                        daemon=True
                    ).start()

        time.sleep(20)

def run_bot_loop(bot_inst, name):
    try:
        bot_inst.remove_webhook()
    except Exception:
        pass
    time.sleep(2)
    while True:
        try:
            bot_inst.infinity_polling(skip_pending=True, timeout=30, long_polling_timeout=25)
        except Exception as e:
            print(f"[{name}] polling error: {e}")
            time.sleep(5)

if __name__ == "__main__":
    threading.Thread(target=scheduler, daemon=True).start()
    if bot_daemon:
        threading.Thread(target=run_bot_loop, args=(bot_daemon, "Daemon"), daemon=True).start()
    run_bot_loop(bot_aemond, "Aemond")

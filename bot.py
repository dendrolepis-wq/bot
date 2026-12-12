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

TG_TOKEN = (os.environ.get("TG_TOKEN") or "").strip()
TG_TOKEN_2 = (os.environ.get("TG_TOKEN_2") or "").strip()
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
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный, заботливый и слегка дерзкий парень с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, "
    "с нежностью, вниманием и лёгким юмором, как к своей девушке. У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно "
    "подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык обозреватель и собеседник. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, уважением и фирменной харизмой, без канцелярита и скуки, можешь использовать милые прозвища."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN, threaded=False)
bot_daemon = telebot.TeleBot(TG_TOKEN_2, threaded=False) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_CFG_FILE = os.path.join(DATA_DIR, "group_cfg.json")
API_URL = "https://" + "api.rout.my/v1/chat/completions"

DEFAULT_TOPICS = {
    "Мировые события и геополитика": True,
    "Россия глазами зарубежных и независимых СМИ": True,
    "Природа, экология и животные": True,
    "Медицина и здоровье": True,
    "Наука, космос и технологии": False,
    "Кино, культура и резонансные истории": False
}

RSS_FEEDS = [
    "https://feeds.bbci.co.uk" + "/russian/rss.xml",
    "https://rss.dw.com" + "/rdf/rss-ru-all",
    "https://ru.euronews.com" + "/rss?format=mrss",
    "https://meduza.io" + "/rss/all",
    "https://theins.ru" + "/feed",
    "https://www.currenttime.tv" + "/api/z-pqpiev-qpp",
    "https://www.sciencedaily.com" + "/rss/all.xml"
]

GROUP_STARTERS = [
    "спорят, что важнее в жизни: железный самоконтроль и расчёт или умение вовремя пойти на риск и хаос",
    "подкалывают друг друга из-за своих привычек: педантичность Эймонда против безбашенности Деймона",
    "обсуждают ночные мысли, бессонницу и то, почему самые честные разговоры случаются после полуночи",
    "устроили шутливое соревнование за то, чьи советы Лиз на самом деле слушает чаще",
    "обсуждают, стоит ли прощать людям предательство или лучше сразу вычёркивать их без лишних слов",
    "делятся едкими наблюдениями о современной жизни, кино, музыке и странных привычках людей вокруг",
    "спорят, куда бы им стоило вытащить Лиз развеяться, чтобы она наконец отдохнула от дел и суеты",
    "обсуждают тонкую грань между настоящей заботой и желанием всё контролировать"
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

def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = (os.environ.get("ROUTMY_KEY") or "").strip()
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
                    return res["choices"][0]["message"]["content"]
        except:
            continue
    return ""

def download_tg_photo_b64(bot_obj, message):
    try:
        if not message.photo:
            return None
        file_id = message.photo[-1].file_id
        file_info = bot_obj.get_file(file_id)
        downloaded = bot_obj.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except:
        return None

def is_owner(message):
    return MY_TG_ID == 0 or message.from_user.id == MY_TG_ID

# ================= ОБЩАЯ ГРУППА (ЭЙМОНД + ДЕЙМОН + ЛИЗ) =================

group_lock = threading.Lock()

def append_group_history(speaker, text):
    cfg = load_json(GROUP_CFG_FILE, {"chat_id": None, "history": [], "last_auto": ""})
    hist = cfg.get("history", [])
    hist.append(f"{speaker}: {text}")
    cfg["history"] = hist[-20:]
    save_json(GROUP_CFG_FILE, cfg)

def run_group_banter(chat_id, trigger_text=None, image_b64=None, exact_turns=None, starter_name=None):
    if not bot_daemon:
        return
    if not group_lock.acquire(blocking=False):
        return
    try:
        cfg = load_json(GROUP_CFG_FILE, {"chat_id": chat_id, "history": [], "last_auto": ""})
        history_block = "\n".join(cfg.get("history", [])[-16:])

        if image_b64:
            turns = exact_turns or random.randint(4, 7)
        elif exact_turns:
            turns = exact_turns
        else:
            turns = random.randint(5, 10)

        topic_hint = random.choice(GROUP_STARTERS)

        if starter_name:
            current_speaker = starter_name
        elif trigger_text and ("деймон" in trigger_text.lower() or "daemon" in trigger_text.lower()):
            current_speaker = "Daemon"
        elif trigger_text and ("эймонд" in trigger_text.lower() or "aemond" in trigger_text.lower()):
            current_speaker = "Aemond"
        else:
            current_speaker = random.choice(["Aemond", "Daemon"])

        local_msgs = []

        for step in range(turns):
            is_last = (step == turns - 1)
            can_wrap = (step >= 4)

            if current_speaker == "Aemond":
                bot_obj = bot_aemond
                persona = PERSONA_AEMOND
                other_name = "Деймон"
            else:
                bot_obj = bot_daemon
                persona = PERSONA_DAEMON
                other_name = "Эймонд"

            scene_context = history_block + ("\n" + "\n".join(local_msgs) if local_msgs else "")

            if step == 0 and image_b64:
                prompt = (
                    f"Вы втроём (ты, {other_name} и Лиз) в общем чате. Лиз прислала картинку/мем"
                    f"{' с подписью: ' + trigger_text if trigger_text else ''}.\n"
                    f"Недавний контекст чата:\n{scene_context}\n\n"
                    f"Рассмотри картинку, прочитай текст на ней (если это мем) и прокомментируй живо, ярко и по-человечески (2–4 предложения), "
                    f"задев {other_name} или обратившись к Лиз. Без звездочек-действий, как живое сообщение в мессенджере."
                )
                reply = ask_ai(prompt, persona, CHAT_MODELS, image_b64=image_b64)
            elif step == 0 and trigger_text:
                prompt = (
                    f"Вы втроём (ты, {other_name} и Лиз) в общем чате.\n"
                    f"Недавний контекст:\n{scene_context}\n\n"
                    f"Лиз только что написала: «{trigger_text}».\n"
                    f"Ответь ей живо в своём характере (2–4 предложения), при желании подколов {other_name}. Пиши естественно, как в Telegram."
                )
                reply = ask_ai(prompt, persona, CHAT_MODELS)
            elif step == 0:
                prompt = (
                    f"Вы втроём (ты, {other_name} и Лиз) в общем чате. Ты начинаешь разговор сам.\n"
                    f"Недавний контекст:\n{scene_context}\n\n"
                    f"Задай живую тему или зацепи {other_name} (идея для старта: {topic_hint}). "
                    f"Напиши 2–3 живых предложения в своём стиле, чтобы разжечь диалог."
                )
                reply = ask_ai(prompt, persona, CHAT_MODELS)
            else:
                ending_rule = ""
                if is_last:
                    ending_rule = " Это финальная реплика этого диалога — красиво поставь точку или оставь последнее слово за собой."
                elif can_wrap:
                    ending_rule = " Если спор логически исчерпан и вы поставили красивую точку, добавь в самый конец тег [END]."

                prompt = (
                    f"Вы втроём (ты, {other_name} и Лиз) в общем чате. Продолжается ваш диалог.\n"
                    f"Ход разговора:\n{scene_context}\n\n"
                    f"Ответь {other_name} (и при желании обратись к Лиз) в своём характере (2–4 предложения). "
                    f"Не повторяй уже сказанные мысли, развивай диалог живо и остро.{ending_rule}"
                )
                reply = ask_ai(prompt, persona, CHAT_MODELS)

            if not reply:
                break

            should_stop = False
            if "[END]" in reply:
                reply = reply.replace("[END]", "").strip()
                should_stop = True

            try:
                bot_obj.send_chat_action(chat_id, "typing")
                time.sleep(random.uniform(2.5, 4.5))
                bot_obj.send_message(chat_id, reply)
            except:
                break

            local_msgs.append(f"{current_speaker}: {reply}")
            append_group_history(current_speaker, reply)

            if should_stop:
                break

            current_speaker = "Daemon" if current_speaker == "Aemond" else "Aemond"
            time.sleep(random.uniform(2.0, 4.0))
    finally:
        group_lock.release()

# ================= БЛОК ЭЙМОНДА (ЛИЧКА + ГРУППА) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

@bot_aemond.message_handler(commands=["bind_group"])
def bind_group_aemond(message):
    if not is_owner(message):
        return
    if message.chat.type == "private":
        bot_aemond.send_message(message.chat.id, "Эту команду нужно отправить внутри вашей общей группы, Лиз.")
        return
    cfg = load_json(GROUP_CFG_FILE, {"chat_id": None, "history": [], "last_auto": ""})
    cfg["chat_id"] = message.chat.id
    save_json(GROUP_CFG_FILE, cfg)
    bot_aemond.send_message(message.chat.id, "Я на месте, Лиз. Комната привязана — теперь мы с Деймоном оба здесь.")

@bot_aemond.message_handler(commands=["talk"])
def talk_group_aemond(message):
    if not is_owner(message):
        return
    cfg = load_json(GROUP_CFG_FILE, {})
    target_chat = message.chat.id if message.chat.type != "private" else cfg.get("chat_id")
    if not target_chat:
        bot_aemond.send_message(message.chat.id, "Сначала добавь нас в группу и напиши там /bind_group.")
        return
    parts = (message.text or "").split()
    exact = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
    if exact:
        exact = max(2, min(14, exact))
    threading.Thread(target=run_group_banter, args=(target_chat, None, None, exact), daemon=True).start()

@bot_aemond.message_handler(commands=["start"])
def aemond_start(message):
    if not is_owner(message) or message.chat.type != "private":
        return
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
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
    text = "Твои напоминания:\n\n"
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        text += f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}\n"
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
            f"✅ Выполнено: {found_text}\nУмница, Лиз! Больше не дёргаю по этому поводу 💖",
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

@bot_aemond.message_handler(content_types=["text", "photo"])
def aemond_all_messages(message):
    if not is_owner(message):
        return

    if message.chat.type != "private":
        cfg = load_json(GROUP_CFG_FILE, {})
        if cfg.get("chat_id") != message.chat.id:
            return
        caption_or_text = (message.caption or message.text or "").strip()
        img_b64 = download_tg_photo_b64(bot_aemond, message) if message.photo else None
        log_entry = f"[Картинка] {caption_or_text}".strip() if img_b64 else caption_or_text
        if log_entry:
            append_group_history("Лиз", log_entry)
        threading.Thread(target=run_group_banter, args=(message.chat.id, caption_or_text, img_b64), daemon=True).start()
        return

    if message.photo:
        img_b64 = download_tg_photo_b64(bot_aemond, message)
        cap = message.caption or "Посмотри на эту картинку и прокомментируй в своём стиле."
        reply = ask_ai(cap, PERSONA_AEMOND, CHAT_MODELS, image_b64=img_b64)
        bot_aemond.send_message(message.chat.id, reply or "Не смог разглядеть картинку, попробуй ещё раз.", reply_markup=aemond_menu())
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

    reply = ask_ai(message.text, PERSONA_AEMOND, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())

# ================= БЛОК ДЕЙМОНА (ЛИЧКА + НОВОСТИ + ГРУППА) =================

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, {})
    if "topics_map" not in cfg:
        cfg["topics_map"] = dict(DEFAULT_TOPICS)
    if "time" not in cfg:
        cfg["time"] = "10:00"
    if "last_sent" not in cfg:
        cfg["last_sent"] = ""
    if chat_id:
        cfg["chat_id"] = chat_id
    save_json(NEWS_CFG_FILE, cfg)
    return cfg

def topics_keyboard(topics_map):
    markup = types.InlineKeyboardMarkup()
    keys = list(topics_map.keys())
    for idx, name in enumerate(keys):
        mark = "✅" if topics_map[name] else "❌"
        markup.add(types.InlineKeyboardButton(f"{mark} {name}", callback_data=f"ntog_{idx}"))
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

def build_news_digest(topics_map):
    active = [k for k, v in topics_map.items() if v]
    if not active:
        return "У тебя сейчас выключены все темы новостей, Лиз. Включи хотя бы одну в разделе «🎛 Мои темы»."
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до зарубежных и независимых лент, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(active)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых СМИ:\n{raw_news}\n\n"
        f"Активные темы Лиз (отбери новости ТОЛЬКО по этим темам): {topics_str}.\n"
        "Выбери 5–7 самых важных и интересных реальных новостей из списка выше. Если новость на английском — переведи на живой русский. "
        "Перескажи каждую коротко (2–3 предложения) в своём харизматичном, слегка ироничном стиле Деймона и в конце каждого пункта добавь точную ссылку из списка (не выдумывай ссылки!)."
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

    @bot_daemon.message_handler(commands=["bind_group"])
    def bind_group_daemon(message):
        if not is_owner(message) or message.chat.type == "private":
            return
        cfg = load_json(GROUP_CFG_FILE, {"chat_id": None, "history": [], "last_auto": ""})
        cfg["chat_id"] = message.chat.id
        save_json(GROUP_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Запомнил этот чат, Лиз. Посмотрим, надолго ли хватит терпения у Эймонда.")

    @bot_daemon.message_handler(commands=["talk"])
    def talk_group_daemon(message):
        if not is_owner(message):
            return
        cfg = load_json(GROUP_CFG_FILE, {})
        target_chat = message.chat.id if message.chat.type != "private" else cfg.get("chat_id")
        if not target_chat:
            bot_daemon.send_message(message.chat.id, "Сначала добавь нас в группу и напиши там /bind_group.")
            return
        parts = (message.text or "").split()
        exact = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        if exact:
            exact = max(2, min(14, exact))
        threading.Thread(target=run_group_banter, args=(target_chat, None, None, exact), daemon=True).start()

    @bot_daemon.message_handler(commands=["start"])
    def daemon_start(message):
        if not is_owner(message) or message.chat.type != "private":
            return
        cfg = get_news_cfg(message.chat.id)
        active = [k for k, v in cfg["topics_map"].items() if v]
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} буду приносить тебе свежие новости из зарубежных и независимых медиа.\n\nВключённые темы: {', '.join(active) if active else 'ни одной'}.",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю свежие сводки...")
        digest = build_news_digest(cfg["topics_map"])
        bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "🎛 Мои темы")
    def daemon_topics(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        bot_daemon.send_message(
            message.chat.id,
            "Нажимай на темы, чтобы включать (✅) или выключать (❌) их. В 10:00 я пришлю новости только по отмеченным:",
            reply_markup=topics_keyboard(cfg["topics_map"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("ntog_"))
    def toggle_topic(call):
        idx = int(call.data.split("_")[1])
        cfg = get_news_cfg(call.message.chat.id)
        keys = list(cfg["topics_map"].keys())
        if 0 <= idx < len(keys):
            k = keys[idx]
            cfg["topics_map"][k] = not cfg["topics_map"][k]
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.edit_message_reply_markup(
                call.message.chat.id,
                call.message.message_id,
                reply_markup=topics_keyboard(cfg["topics_map"])
            )
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "nadd_custom")
    def add_custom_topic_prompt(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы (например: «Психология и мозг» или «Искусство»), и я добавлю её в список с галочкой:")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(message.chat.id, f"Сейчас утренняя сводка стоит на {cfg['time']}.\nНапиши новое время в формате ЧЧ:ММ (например, 09:00 или 10:30):")

    @bot_daemon.message_handler(content_types=["text", "photo"])
    def daemon_all_messages(message):
        if not is_owner(message):
            return

        if message.chat.type != "private":
            return

        if message.photo:
            img_b64 = download_tg_photo_b64(bot_daemon, message)
            cap = message.caption or "Посмотри на эту картинку и прокомментируй в своём стиле."
            reply = ask_ai(cap, PERSONA_DAEMON, CHAT_MODELS, image_b64=img_b64)
            bot_daemon.send_message(message.chat.id, reply or "Не смог разглядеть картинку, попробуй ещё раз.", reply_markup=daemon_menu())
            return

        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_custom_topic":
            new_topic = message.text.strip()[:45]
            if new_topic:
                cfg["topics_map"][new_topic] = True
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(
                    message.chat.id,
                    f"Добавил тему «{new_topic}» и сразу включил её:",
                    reply_markup=topics_keyboard(cfg["topics_map"])
                )
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", message.text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились, Лиз. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        reply = ask_ai(message.text, PERSONA_DAEMON, CHAT_MODELS)
        bot_daemon.send_message(message.chat.id, reply or "Связь с прокси барахлит, попробуй чуть позже.", reply_markup=daemon_menu())

# ================= ОБЩИЙ ПЛАНИРОВЩИК =================

def scheduler():
    while True:
        now = datetime.now(TZ)
        cur_full = now.strftime("%d.%m.%Y %H:%M")
        cur_hm = now.strftime("%H:%M")
        today_str = now.strftime("%d.%m.%Y")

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

        if bot_daemon:
            cfg = load_json(NEWS_CFG_FILE, {})
            if cfg.get("chat_id") and cfg.get("time", "10:00") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg.get("topics_map", DEFAULT_TOPICS))
                try:
                    bot_daemon.send_message(cfg["chat_id"], f"☀️ Доброе утро, Лиз. Вот что творится в мире:\n\n{digest}", disable_web_page_preview=True)
                except:
                    pass
                cfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, cfg)

        gcfg = load_json(GROUP_CFG_FILE, {})
        auto_key = f"{today_str}_{cur_hm}"
        if gcfg.get("chat_id") and cur_hm in ("14:00", "21:00") and gcfg.get("last_auto") != auto_key:
            gcfg["last_auto"] = auto_key
            save_json(GROUP_CFG_FILE, gcfg)
            threading.Thread(target=run_group_banter, args=(gcfg["chat_id"],), daemon=True).start()

        time.sleep(20)

def safe_polling(bot_obj, name):
    try:
        bot_obj.remove_webhook()
    except:
        pass
    time.sleep(2)
    while True:
        try:
            bot_obj.polling(none_stop=True, interval=1, timeout=25)
        except Exception as e:
            print(f"[{name}] polling error: {e}")
            time.sleep(5)

threading.Thread(target=scheduler, daemon=True).start()

if bot_daemon:
    threading.Thread(target=safe_polling, args=(bot_daemon, "Daemon"), daemon=True).start()

safe_polling(bot_aemond, "Aemond")

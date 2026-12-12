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
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, "
    "с тёплой, слегка собственнической заботой и лёгким юмором, как к своей девушке. У тебя есть встроенный планировщик, поэтому на просьбы напомнить "
    "всегда уверенно подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык мужчина с чёрным юмором. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде, "
    "с лёгкой усмешкой, обаянием и провокационным шармом, без канцелярита и занудства."
)

GROUP_TOPICS = [
    "холодный расчёт против спонтанного хаоса — чей подход к жизни умнее",
    "стоит ли прощать людей или вычёркивать раз и навсегда",
    "педантичность и контроль против вечного риска и провокаций",
    "что делает человека по-настоящему сильным: выдержка или умение идти ва-банк",
    "скрытое соперничество за внимание Лиз и попытка перетянуть её на свою сторону",
    "ночные привычки, музыка, кино и странные людские поступки",
    "кто из них двоих на самом деле лучше понимает настроение Лиз"
]

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN)
bot_daemon = telebot.TeleBot(TG_TOKEN_2) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg.json")
GROUP_FILE = os.path.join(DATA_DIR, "group_state.json")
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
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://rss.dw.com/rdf/rss-en-all",
    "https://www.euronews.com/rss",
    "https://meduza.io/rss/all",
    "https://theins.ru/feed",
    "https://www.currenttime.tv/api/zrqiteuuir",
    "https://www.sciencedaily.com/rss/all.xml"
]

banter_lock = threading.Lock()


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
            r = requests.post(API_URL, headers=headers, json=data, timeout=30)
            if r.status_code == 200:
                res = r.json()
                if "choices" in res and len(res["choices"]) > 0:
                    return res["choices"][0]["message"]["content"]
        except Exception:
            continue
    return ""


def ask_ai_vision(prompt, image_b64, system_text):
    key = os.environ.get("ROUTMY_KEY")
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }
    for model in VISION_MODELS:
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_text},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}
                        }
                    ]
                }
            ]
        }
        try:
            r = requests.post(API_URL, headers=headers, json=data, timeout=40)
            if r.status_code == 200:
                res = r.json()
                if "choices" in res and len(res["choices"]) > 0:
                    return res["choices"][0]["message"]["content"]
        except Exception:
            continue
    return ""


def download_photo_b64(bot_instance, message):
    try:
        file_id = message.photo[-1].file_id
        file_info = bot_instance.get_file(file_id)
        downloaded = bot_instance.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except Exception:
        return None


def is_owner(message):
    return MY_TG_ID == 0 or (message.from_user and message.from_user.id == MY_TG_ID)


# ================= ОБЩАЯ ГРУППА (ЭЙМОНД + ДЕЙМОН) =================

def get_group_state():
    return load_json(GROUP_FILE, {"chat_id": None, "history": [], "last_auto": ""})


def append_group_history(speaker, text):
    st = get_group_state()
    hist = st.get("history", [])
    hist.append(f"{speaker}: {text}")
    st["history"] = hist[-22:]
    save_json(GROUP_FILE, st)


def run_group_banter(chat_id, starter_topic=None, forced_turns=None, image_b64=None):
    if not bot_daemon:
        bot_aemond.send_message(chat_id, "Второй бот (Деймон) не подключён в переменных окружения.")
        return
    if not banter_lock.acquire(blocking=False):
        return
    try:
        turns = forced_turns if forced_turns else random.randint(5, 10)
        topic = starter_topic or random.choice(GROUP_TOPICS)
        first_is_daemon = random.choice([True, False])

        for i in range(turns):
            st = get_group_state()
            hist_text = "\n".join(st.get("history", [])[-16:])
            is_last = (i == turns - 1)
            can_end_early = (i >= 4 and not is_last)

            is_daemon_turn = first_is_daemon if (i % 2 == 0) else (not first_is_daemon)
            speaker_name = "Деймон" if is_daemon_turn else "Эймонд"
            other_name = "Эймонд" if is_daemon_turn else "Деймон"
            persona = PERSONA_DAEMON if is_daemon_turn else PERSONA_AEMOND
            sender_bot = bot_daemon if is_daemon_turn else bot_aemond

            ending_rule = ""
            if is_last:
                ending_rule = " Это финальная реплика этого диалога — поставь эффектную, живую точку в споре."
            elif can_end_early:
                ending_rule = " Если чувствуешь, что спор логически пришёл к классной точке, можешь в самом конце ответа дописать тег [END] (его уберут перед отправкой)."

            if i == 0 and image_b64:
                prompt = (
                    f"Вы втроём с Лиз и {other_name}ом в общем чате. Лиз только что скинула картинку/мем"
                    f"{' с подписью: ' + topic if topic else ''}.\n"
                    f"Недавний контекст чата:\n{hist_text}\n\n"
                    f"Отреагируй на эту картинку первым в своём характере (2–4 живых предложения), подколи {other_name}а или обратись к Лиз. "
                    "Пиши только саму реплику без своего имени в начале."
                )
                reply = ask_ai_vision(prompt, image_b64, persona)
            elif i == 1 and image_b64:
                prompt = (
                    f"Вы втроём с Лиз и {other_name}ом в общем чате обсуждаете картинку/мем, которую прислала Лиз.\n"
                    f"Последние реплики:\n{hist_text}\n\n"
                    f"Посмотри на картинку и ответь на реплику {other_name}а в своём характере (2–4 живых предложения). "
                    "Пиши только саму реплику без своего имени в начале."
                )
                reply = ask_ai_vision(prompt, image_b64, persona)
            else:
                prompt = (
                    f"Вы с {other_name}ом и Лиз в одном групповом чате. Тема текущей сцены: {topic}.\n"
                    f"Последние реплики чата:\n{hist_text}\n\n"
                    f"Напиши следующую живую реплику от лица {speaker_name}а (2–4 предложения), реагируя на слова {other_name}а или Лиз. "
                    f"Пиши только саму реплику без имени в начале.{ending_rule}"
                )
                reply = ask_ai(prompt, persona, CHAT_MODELS)

            if not reply:
                break

            should_stop = False
            if "[END]" in reply:
                reply = reply.replace("[END]", "").strip()
                should_stop = True

            if reply:
                sender_bot.send_message(chat_id, reply)
                append_group_history(speaker_name, reply)

            if should_stop or is_last:
                break

            time.sleep(random.uniform(4.5, 7.5))
    finally:
        banter_lock.release()


def handle_group_message(message, from_bot_name):
    if message.chat.type not in ("group", "supergroup"):
        return False
    if not is_owner(message):
        return True

    # Чтобы оба бота не срабатывали дважды на одно и то же сообщение в группе,
    # обработку всех сообщений в группе берёт на себя Эймонд
    if from_bot_name != "Aemond":
        return True

    text = (message.text or message.caption or "").strip()

    if text.startswith("/bind_group"):
        st = get_group_state()
        st["chat_id"] = message.chat.id
        save_json(GROUP_FILE, st)
        bot_aemond.send_message(message.chat.id, "Запомнил эту комнату, Лиз. Теперь мы оба здесь на связи.")
        if bot_daemon:
            time.sleep(1.5)
            bot_daemon.send_message(message.chat.id, "Отлично. Будет скучно — зови, устроим шоу.")
        return True

    st = get_group_state()
    if st.get("chat_id") != message.chat.id:
        return True

    if text.startswith("/talk"):
        parts = text.split()
        custom_turns = None
        if len(parts) > 1 and parts[1].isdigit():
            custom_turns = max(2, min(14, int(parts[1])))
        threading.Thread(
            target=run_group_banter,
            args=(message.chat.id, None, custom_turns, None),
            daemon=True
        ).start()
        return True

    if message.photo:
        img_b64 = download_photo_b64(bot_aemond, message)
        caption = (message.caption or "").strip()
        append_group_history("Лиз", f"[Прислала картинку/мем]{': ' + caption if caption else ''}")
        if img_b64:
            turns = random.randint(4, 7)
            threading.Thread(
                target=run_group_banter,
                args=(message.chat.id, caption, turns, img_b64),
                daemon=True
            ).start()
        return True

    if not text:
        return True

    append_group_history("Лиз", text)
    lower = text.lower()

    if "эймонд" in lower and "деймон" not in lower:
        hist_text = "\n".join(get_group_state().get("history", [])[-14:])
        prompt = (
            f"Вы с Деймоном и Лиз в общем чате. Лиз обратилась к тебе.\n"
            f"Последние реплики:\n{hist_text}\n\n"
            "Ответь ей живо и в своём характере (2–4 предложения). Пиши только реплику."
        )
        reply = ask_ai(prompt, PERSONA_AEMOND, CHAT_MODELS)
        if reply:
            bot_aemond.send_message(message.chat.id, reply)
            append_group_history("Эймонд", reply)
        return True

    if "деймон" in lower and "эймонд" not in lower and bot_daemon:
        hist_text = "\n".join(get_group_state().get("history", [])[-14:])
        prompt = (
            f"Вы с Эймондом и Лиз в общем чате. Лиз обратилась к тебе.\n"
            f"Последние реплики:\n{hist_text}\n\n"
            "Ответь ей живо и в своём характере (2–4 предложения). Пиши только реплику."
        )
        reply = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
        if reply:
            bot_daemon.send_message(message.chat.id, reply)
            append_group_history("Деймон", reply)
        return True

    # Если Лиз написала обоим или просто в общий чат — запускаем динамичный мини-диалог (3–6 реплик)
    turns = random.randint(3, 6)
    threading.Thread(
        target=run_group_banter,
        args=(message.chat.id, f"Лиз написала: {text}", turns, None),
        daemon=True
    ).start()
    return True


# ================= БЛОК ЭЙМОНДА (ЛИЧКА — НАПОМИНАНИЯ) =================

def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup


def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup


@bot_aemond.message_handler(commands=["start"])
def aemond_start(message):
    if message.chat.type != "private" or not is_owner(message):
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
    lines = ["Твои напоминания:", ""]
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        lines.append(f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}")
    bot_aemond.send_message(message.chat.id, "\n".join(lines), reply_markup=aemond_menu())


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
    bot_aemond.send_message(
        message.chat.id,
        "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):"
    )


@bot_aemond.message_handler(content_types=["text", "photo"])
def aemond_all_messages(message):
    if message.chat.type in ("group", "supergroup"):
        handle_group_message(message, "Aemond")
        return

    if not is_owner(message):
        return

    if message.photo:
        img_b64 = download_photo_b64(bot_aemond, message)
        caption = (message.caption or "Что думаешь об этой картинке?").strip()
        if img_b64:
            reply = ask_ai_vision(caption, img_b64, PERSONA_AEMOND)
            bot_aemond.send_message(message.chat.id, reply or "Не смог разглядеть картинку, Лиз.", reply_markup=aemond_menu())
        return

    text = (message.text or "").strip()
    if not text:
        return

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

    reply = ask_ai(text, PERSONA_AEMOND, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())


# ================= БЛОК ДЕЙМОНА (ЛИЧКА — НОВОСТИ) =================

def get_news_cfg(chat_id=None):
    cfg = load_json(NEWS_CFG_FILE, {})
    if "time" not in cfg:
        cfg["time"] = "10:00"
    if "topics_map" not in cfg:
        cfg["topics_map"] = dict(DEFAULT_TOPICS)
    if "last_sent" not in cfg:
        cfg["last_sent"] = ""
    if chat_id:
        cfg["chat_id"] = chat_id
    return cfg


def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:7]:
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                desc = item.findtext("description", "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:200]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except Exception:
            continue
    return "\n".join(items[:35])


def build_news_digest(topics_map):
    active = [k for k, v in topics_map.items() if v]
    if not active:
        return "Лиз, у тебя сейчас сняты все галочки в разделе «🎛 Мои темы». Включи хотя бы одну тему!"
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до новостных лент, Лиз. Попробуй через пару минут."
    topics_str = ", ".join(active)
    prompt = (
        f"Вот свежие реальные новости за последние сутки из зарубежных и независимых СМИ:\n{raw_news}\n\n"
        f"Выбранные Лиз темы (отмечены галочкой): {topics_str}.\n"
        "Отбери 5–7 самых интересных и важных реальных новостей из списка выше строго по отмеченным темам. "
        "Переведи на живой русский язык и перескажи каждую коротко (2–3 предложения) в своём остроумном, харизматичном характере Деймона. "
        "В конце каждого пункта обязательно приложи точную ссылку на источник из списка (не выдумывай ссылки!)."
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

    def topics_keyboard(topics_map):
        markup = types.InlineKeyboardMarkup()
        keys = list(topics_map.keys())
        for idx, name in enumerate(keys):
            mark = "✅" if topics_map[name] else "❌"
            markup.add(types.InlineKeyboardButton(f"{mark} {name}", callback_data=f"tog_{idx}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="add_topic"))
        return markup

    @bot_daemon.message_handler(commands=["start"])
    def daemon_start(message):
        if message.chat.type != "private" or not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день ровно в {cfg['time']} буду приносить тебе свежие новости из зарубежных и независимых источников по твоим галочкам.\n\nНастраивай темы или жми кнопку снизу:",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "📰 Свежие новости сейчас")
    def daemon_now(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю свежие ленты...")
        digest = build_news_digest(cfg["topics_map"])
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
            reply_markup=topics_keyboard(cfg["topics_map"])
        )

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("tog_"))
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

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "add_topic")
    def ask_new_topic(call):
        user_state_daemon[call.message.chat.id] = "wait_new_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы одним сообщением (например: «Психология» или «Археология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: m.chat.type == "private" and m.text == "⏰ Время утренней сводки")
    def daemon_time(message):
        if not is_owner(message):
            return
        cfg = get_news_cfg(message.chat.id)
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(
            message.chat.id,
            f"Сейчас утренняя сводка стоит на {cfg['time']} (по Кемерово).\nНапиши новое время в формате ЧЧ:ММ (например, 09:30 или 10:00):"
        )

    @bot_daemon.message_handler(content_types=["text", "photo"])
    def daemon_all_messages(message):
        if message.chat.type in ("group", "supergroup"):
            return
        if not is_owner(message):
            return

        if message.photo:
            img_b64 = download_photo_b64(bot_daemon, message)
            caption = (message.caption or "Что скажешь насчёт этого?").strip()
            if img_b64:
                reply = ask_ai_vision(caption, img_b64, PERSONA_DAEMON)
                bot_daemon.send_message(message.chat.id, reply or "Картинка не прогрузилась, Лиз.", reply_markup=daemon_menu())
            return

        text = (message.text or "").strip()
        if not text:
            return

        state = user_state_daemon.pop(message.chat.id, None)
        cfg = get_news_cfg(message.chat.id)

        if state == "wait_new_topic":
            cfg["topics_map"][text] = True
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(
                message.chat.id,
                f"Добавил тему «{text}» и поставил на неё галочку ✅.",
                reply_markup=topics_keyboard(cfg["topics_map"])
            )
            return

        if state == "wait_time":
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились. Буду приносить новости ровно в {new_t}.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        reply = ask_ai(text, PERSONA_DAEMON, CHAT_MODELS)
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

        # 2. Утренние новости Деймона в 10:00
        if bot_daemon:
            cfg = get_news_cfg()
            if cfg.get("chat_id") and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                digest = build_news_digest(cfg["topics_map"])
                bot_daemon.send_message(
                    cfg["chat_id"],
                    f"☀️ Доброе утро, Лиз. Вот что творится в мире:\n\n{digest}",
                    disable_web_page_preview=True
                )
                cfg["last_sent"] = today_str
                save_json(NEWS_CFG_FILE, cfg)

        # 3. Автоматические диалоги Эймонда и Деймона в группе (14:00 и 21:00)
        st = get_group_state()
        slot_key = f"{today_str}_{cur_hm}"
        if st.get("chat_id") and cur_hm in ("14:00", "21:00") and st.get("last_auto") != slot_key:
            st["last_auto"] = slot_key
            save_json(GROUP_FILE, st)
            threading.Thread(target=run_group_banter, args=(st["chat_id"],), daemon=True).start()

        time.sleep(20)


threading.Thread(target=scheduler, daemon=True).start()
if bot_daemon:
    threading.Thread(target=lambda: bot_daemon.infinity_polling(skip_pending=True), daemon=True).start()
bot_aemond.infinity_polling(skip_pending=True)

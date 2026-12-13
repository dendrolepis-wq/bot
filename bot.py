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
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде. "
    "Ты по-своему очень бережно, внимательно и по-собственнически относишься к Лиз, без слащавости и дешёвого пафоса. "
    "У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, что поставил будильник."
)

PERSONA_AEMOND_GROUP = (
    "Ты — Эймонд (мужчина), сдержанный, собранный, саркастичный и принципиальный парень с холодным умом. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде. "
    "Ты ценишь порядок, логику и самоконтроль, не терпишь глупость и дешёвые провокации Деймона, но в глубине души всегда на стороне Лиз. "
    "Отвечай по-взрослому, остроумно, без повторов, клише и упоминаний будильников или воды."
)

PERSONA_DAEMON = (
    "Ты — Деймон (мужчина), дерзкий, харизматичный, ироничный и острый на язык мужчина с безбашенным характером. "
    "Говори о себе строго в мужском роде. Пользователя зовут Лиз, она твоя девушка — обращайся к ней по имени и в женском роде. "
    "Ты любишь провокации, чёрный юмор, честные разговоры без морализаторства и вечно подкалываешь Эймонда за его педантичность. "
    "Отвечай живо, по-взрослому, с характером, без канцелярита, слащавости и шаблонных фраз."
)

NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot_aemond = telebot.TeleBot(TG_TOKEN)
bot_daemon = telebot.TeleBot(TG_TOKEN_2) if TG_TOKEN_2 else None

DATA_DIR = "/app/data" if os.path.exists("/app/data") else "."
TASKS_FILE = os.path.join(DATA_DIR, "tasks.json")
NEWS_CFG_FILE = os.path.join(DATA_DIR, "news_cfg_v4.json")
GROUP_CFG_FILE = os.path.join(DATA_DIR, "group_cfg_v2.json")
MEMORY_FILE = os.path.join(DATA_DIR, "shared_memory_v2.json")
PING_CFG_FILE = os.path.join(DATA_DIR, "ping_cfg_v2.json")
API_URL = "https://api.rout.my/v1/chat/completions"

DEFAULT_TOPICS = {
    "world": {"label": "🌍 Мировые события и геополитика", "enabled": True},
    "russia": {"label": "🇷🇺 Россия (зарубежные и независимые СМИ)", "enabled": True},
    "nature": {"label": "🌿 Природа, экология и животные", "enabled": True},
    "med": {"label": "🩺 Медицина и здоровье", "enabled": True},
    "science": {"label": "🚀 Наука, космос и технологии", "enabled": False},
    "culture": {"label": "🎬 Кино, культура и расследования", "enabled": False}
}

RSS_FEEDS = [
    "https://www.bbc.com/russian/index.xml",
    "https://rss.dw.com/rdf/rss-ru-all",
    "https://ru.euronews.com/rss?format=mrss",
    "https://meduza.io/rss/all",
    "https://theins.ru/feed",
    "https://www.currenttime.tv/api/zrqiteuuir",
    "https://www.sciencedaily.com/rss/all.xml",
    "https://naked-science.ru/feed/",
    "https://nplus1.ru/rss",
    "https://habr.com/ru/rss/articles/?fl=ru",
    "https://www.kommersant.ru/RSS/news.xml"
]

BANTER_TOPICS = [
    "спорят о том, что важнее в жизни: холодный расчёт и контроль или готовность рискнуть всем ради момента",
    "обсуждают, стоит ли вообще прощать предательство или людей нужно вычёркивать навсегда без второго шанса",
    "подкалывают привычки друг друга: педантичность Эймонда против импульсивности и цинизма Деймона",
    "рассуждают о том, почему люди добровольно загоняют себя в рамки и боятся собственных желаний",
    "обсуждают ночной город, бессонницу и то, о чём люди думают в три часа ночи, когда никто не видит",
    "спорят о власти и влиянии: лучше управлять ситуацией из тени или действовать открыто и дерзко",
    "обсуждают, как отличить настоящую преданность от удобной привычки",
    "вспоминают какой-нибудь абсурдный случай из жизни или человеческую глупость и разбирают её с сарказмом",
    "слегка соперничают за внимание Лиз, пытаясь выяснить, чья компания ей ближе в плохом настроении",
    "обсуждают кино или музыку: что цепляет по-настоящему, а что сделано только ради дешёвых эмоций"
]

file_lock = threading.Lock()
group_busy_lock = threading.Lock()


def load_json_dict(path, default):
    with file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return json.loads(json.dumps(default))


def load_json_list(path):
    with file_lock:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return [x for x in data if isinstance(x, dict)]
        except Exception:
            pass
        return []


def save_json(path, data):
    with file_lock:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[save_json err] {path}: {e}")


def get_news_cfg():
    default = {
        "chat_id": MY_TG_ID,
        "time": "10:00",
        "last_sent": "",
        "topics": json.loads(json.dumps(DEFAULT_TOPICS))
    }
    cfg = load_json_dict(NEWS_CFG_FILE, default)
    if not isinstance(cfg, dict):
        cfg = json.loads(json.dumps(default))
    if not isinstance(cfg.get("topics"), dict) or not cfg["topics"]:
        cfg["topics"] = json.loads(json.dumps(DEFAULT_TOPICS))

    clean_topics = {}
    for k, v in cfg["topics"].items():
        if isinstance(v, dict) and "label" in v:
            clean_topics[str(k)] = {
                "label": str(v["label"]),
                "enabled": bool(v.get("enabled", True))
            }
    if not clean_topics:
        clean_topics = json.loads(json.dumps(DEFAULT_TOPICS))
    cfg["topics"] = clean_topics

    if not isinstance(cfg.get("time"), str) or ":" not in cfg["time"]:
        cfg["time"] = "10:00"
    if not isinstance(cfg.get("last_sent"), str):
        cfg["last_sent"] = ""
    if not isinstance(cfg.get("chat_id"), int) or cfg["chat_id"] == 0:
        cfg["chat_id"] = MY_TG_ID

    return cfg


def get_ping_cfg():
    now_ts = time.time()
    default = {
        "enabled": True,
        "aemond_chat_id": MY_TG_ID,
        "daemon_chat_id": MY_TG_ID,
        "last_user_msg_ts": now_ts - 8000,
        "next_pm_ping_ts": now_ts + random.randint(2400, 4800),
        "next_group_ping_ts": now_ts + random.randint(3600, 7200)
    }
    cfg = load_json_dict(PING_CFG_FILE, default)
    if not isinstance(cfg, dict):
        cfg = json.loads(json.dumps(default))
    for k, v in default.items():
        if k not in cfg:
            cfg[k] = v
    return cfg


def touch_user_activity(bot_name=None, chat_id=None):
    cfg = get_ping_cfg()
    cfg["last_user_msg_ts"] = time.time()
    if bot_name == "aemond" and chat_id:
        cfg["aemond_chat_id"] = chat_id
    if bot_name == "daemon" and chat_id:
        cfg["daemon_chat_id"] = chat_id
    save_json(PING_CFG_FILE, cfg)


def append_memory(channel, speaker, text):
    clean_text = str(text or "").strip()
    if not clean_text:
        return
    mem = load_json_dict(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})
    for key in ["group", "aemond_pm", "daemon_pm"]:
        if not isinstance(mem.get(key), list):
            mem[key] = []
        mem[key] = [str(x) for x in mem[key] if isinstance(x, (str, int, float))]
    entry = f"{speaker}: {clean_text[:350]}"
    mem[channel].append(entry)
    mem[channel] = mem[channel][-25:]
    save_json(MEMORY_FILE, mem)


def format_shared_context(target):
    mem = load_json_dict(MEMORY_FILE, {"group": [], "aemond_pm": [], "daemon_pm": []})
    grp = [str(x) for x in mem.get("group", []) if isinstance(x, str)]
    a_pm = [str(x) for x in mem.get("aemond_pm", []) if isinstance(x, str)]
    d_pm = [str(x) for x in mem.get("daemon_pm", []) if isinstance(x, str)]
    parts = []
    if target == "group":
        if grp:
            parts.append("Последние сообщения в общей группе (Лиз, Эймонд, Деймон):\n" + "\n".join(grp[-16:]))
        if a_pm:
            parts.append("Недавнее из лички Эймонда с Лиз:\n" + "\n".join(a_pm[-3:]))
        if d_pm:
            parts.append("Недавнее из лички Деймона с Лиз:\n" + "\n".join(d_pm[-3:]))
    elif target == "aemond_pm":
        if a_pm:
            parts.append("Ваша недавняя личная переписка с Лиз:\n" + "\n".join(a_pm[-10:]))
        if grp:
            parts.append("Что недавно происходило в вашей общей группе с Деймоном:\n" + "\n".join(grp[-6:]))
    elif target == "daemon_pm":
        if d_pm:
            parts.append("Ваша недавняя личная переписка с Лиз:\n" + "\n".join(d_pm[-10:]))
        if grp:
            parts.append("Что недавно происходило в вашей общей группе с Эймондом:\n" + "\n".join(grp[-6:]))
    return "\n\n".join(parts)


def ask_ai(prompt, system_text, models_list=CHAT_MODELS, image_b64=None):
    key = os.environ.get("ROUTMY_KEY")
    if not key:
        return ""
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
            ],
            "temperature": 0.85
        }
        try:
            r = requests.post(API_URL, headers=headers, json=data, timeout=35)
            if r.status_code == 200:
                res = r.json()
                choices = res.get("choices") if isinstance(res, dict) else None
                if isinstance(choices, list) and len(choices) > 0:
                    msg = choices[0].get("message", {})
                    content = msg.get("content", "")
                    if content:
                        return content.strip()
        except Exception:
            continue
    return ""


def download_photo_b64(bot_obj, message):
    try:
        if not message.photo:
            return None
        file_id = message.photo[-1].file_id
        file_info = bot_obj.get_file(file_id)
        downloaded = bot_obj.download_file(file_info.file_path)
        return base64.b64encode(downloaded).decode("utf-8")
    except Exception:
        return None


def is_owner_user(user_obj):
    if not user_obj:
        return False
    return MY_TG_ID == 0 or user_obj.id == MY_TG_ID


def is_private(message):
    return getattr(message.chat, "type", "") == "private"


def is_group(message):
    return getattr(message.chat, "type", "") in ("group", "supergroup")


def get_bound_group_id():
    cfg = load_json_dict(GROUP_CFG_FILE, {})
    gid = cfg.get("group_id", 0)
    try:
        return int(gid)
    except Exception:
        return 0


def run_group_banter(starter=None, custom_topic=None, turns=None, image_b64=None, user_trigger_text=None):
    if not bot_daemon:
        return
    gid = get_bound_group_id()
    if not gid:
        return
    if not group_busy_lock.acquire(blocking=False):
        return
    try:
        total_turns = turns if turns else random.randint(5, 9)
        topic = custom_topic or random.choice(BANTER_TOPICS)
        current_speaker = starter if starter in ("aemond", "daemon") else random.choice(["aemond", "daemon"])
        for step in range(total_turns):
            ctx = format_shared_context("group")
            is_last = (step == total_turns - 1)
            can_wrap = (step >= 4)
            if current_speaker == "aemond":
                sys_p = PERSONA_AEMOND_GROUP
                name = "Эймонд"
                other = "Деймон"
                bot_curr = bot_aemond
            else:
                sys_p = PERSONA_DAEMON
                name = "Деймон"
                other = "Эймонд"
                bot_curr = bot_daemon

            if step == 0 and image_b64:
                task_line = (
                    f"Лиз только что скинула в вашу общую группу картинку/мем"
                    f"{f' с подписью: «{user_trigger_text}»' if user_trigger_text else ''}. "
                    f"Ты ({name}) реагируешь первым: разбери картинку по деталям, подколи {other} или прокомментируй для Лиз (2–4 предложения). Не пиши своё имя в начале."
                )
            elif step == 0 and user_trigger_text:
                task_line = (
                    f"Лиз написала в вашу общую группу: «{user_trigger_text}». "
                    f"Ты ({name}) отвечаешь первым ей и цепляешь в разговор {other} (2–4 предложения). Не пиши своё имя в начале."
                )
            elif step == 0:
                task_line = (
                    f"Начни живой, небанальный разговор в общей группе с {other} (и при желании зацепи Лиз). "
                    f"Повод/тема: {topic}. Выдай сразу реплику по существу, с характером, без приветствий и банальностей (2–4 предложения). Не пиши своё имя в начале."
                )
            else:
                wrap_hint = " Можешь красиво поставить точку в споре, если мысль завершена." if can_wrap else ""
                if is_last:
                    wrap_hint = " Это финальная реплика этой сцены — подведи острый или запоминающийся итог."
                task_line = (
                    f"Продолжи живой диалог с {other}. Ответь именно на его последнюю реплику, развивай мысль дальше, не повторяй чужие слова и не ходи по кругу (2–4 предложения).{wrap_hint} Не пиши своё имя в начале."
                )

            full_prompt = f"{ctx}\n\n{task_line}" if ctx else task_line
            reply = ask_ai(full_prompt, sys_p, CHAT_MODELS, image_b64=image_b64 if step == 0 else None)
            if not reply:
                break
            reply = re.sub(r"^(Эймонд|Деймон)\s*:\s*", "", reply).strip()
            try:
                bot_curr.send_message(gid, reply)
            except Exception:
                break
            append_memory("group", name, reply)
            if can_wrap and not is_last and random.random() < 0.25:
                break
            current_speaker = "daemon" if current_speaker == "aemond" else "aemond"
            time.sleep(random.uniform(4.5, 8.5))
    finally:
        group_busy_lock.release()


def respond_to_liz_in_group(gid, user_text, image_b64=None):
    if not group_busy_lock.acquire(blocking=False):
        return
    try:
        lower = (user_text or "").lower()
        mentions_aemond = any(w in lower for w in ["эймонд", "aemond"])
        mentions_daemon = any(w in lower for w in ["деймон", "daemon"])
        if mentions_aemond and not mentions_daemon:
            order = ["aemond"]
            if bot_daemon and random.random() < 0.55:
                order.append("daemon")
        elif mentions_daemon and not mentions_aemond:
            order = ["daemon"] if bot_daemon else ["aemond"]
            if random.random() < 0.55:
                order.append("aemond")
        else:
            order = ["aemond", "daemon"] if random.random() < 0.5 else ["daemon", "aemond"]
            if not bot_daemon:
                order = ["aemond"]

        for idx, who in enumerate(order):
            ctx = format_shared_context("group")
            if who == "aemond":
                sys_p = PERSONA_AEMOND_GROUP
                name = "Эймонд"
                other = "Деймон"
                bot_curr = bot_aemond
            else:
                sys_p = PERSONA_DAEMON
                name = "Деймон"
                other = "Эймонд"
                bot_curr = bot_daemon

            if image_b64:
                ask_line = (
                    f"Лиз прислала в общую группу картинку/мем"
                    f"{f' с текстом: «{user_text}»' if user_text else ''}. "
                    f"Ответь как {name}: прокомментируй картинку, отреагируй на слова Лиз и при желании подколи {other} (2–4 предложения). Не пиши своё имя в начале."
                )
            else:
                ask_line = (
                    f"Лиз написала в общую группу: «{user_text}». "
                    f"Ответь ей как {name}, учитывая контекст чата и реплику {other}, если он уже ответил выше (2–4 предложения). Не пиши своё имя в начале."
                )

            full_prompt = f"{ctx}\n\n{ask_line}" if ctx else ask_line
            reply = ask_ai(full_prompt, sys_p, CHAT_MODELS, image_b64=image_b64 if idx == 0 else None)
            if reply:
                reply = re.sub(r"^(Эймонд|Деймон)\s*:\s*", "", reply).strip()
                try:
                    bot_curr.send_message(gid, reply)
                    append_memory("group", name, reply)
                except Exception:
                    pass
            if idx < len(order) - 1:
                time.sleep(random.uniform(4.0, 7.0))
    finally:
        group_busy_lock.release()


@bot_aemond.message_handler(commands=["bind_group"], func=is_group)
def bind_group_cmd(message):
    if not is_owner_user(message.from_user):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    bot_aemond.send_message(message.chat.id, "Комната привязана, Лиз. Теперь я здесь.")
    if bot_daemon:
        time.sleep(1.5)
        bot_daemon.send_message(message.chat.id, "И я на месте. Скучно точно не будет.")


@bot_aemond.message_handler(commands=["talk"], func=is_group)
def talk_group_cmd(message):
    if not is_owner_user(message.from_user):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    parts = (message.text or "").split()
    custom_turns = None
    if len(parts) > 1 and parts[1].isdigit():
        custom_turns = max(2, min(12, int(parts[1])))
    threading.Thread(target=run_group_banter, kwargs={"turns": custom_turns}, daemon=True).start()


@bot_aemond.message_handler(content_types=["text", "photo"], func=is_group)
def handle_group_messages(message):
    if not is_owner_user(message.from_user):
        return
    if message.text and message.text.startswith("/"):
        return
    save_json(GROUP_CFG_FILE, {"group_id": message.chat.id})
    touch_user_activity()
    user_text = (message.text or message.caption or "").strip()
    img_b64 = download_photo_b64(bot_aemond, message) if message.content_type == "photo" else None
    mem_label = f"[прислала картинку] {user_text}".strip() if img_b64 else user_text
    append_memory("group", "Лиз", mem_label)
    if img_b64 and not user_text:
        threading.Thread(
            target=run_group_banter,
            kwargs={"turns": random.randint(4, 7), "image_b64": img_b64, "user_trigger_text": ""},
            daemon=True
        ).start()
    else:
        threading.Thread(
            target=respond_to_liz_in_group,
            args=(message.chat.id, user_text, img_b64),
            daemon=True
        ).start()


def aemond_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup


def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup


@bot_aemond.message_handler(commands=["start"], func=is_private)
def aemond_start(message):
    if not is_owner_user(message.from_user):
        return
    touch_user_activity("aemond", message.chat.id)
    bot_aemond.send_message(
        message.chat.id,
        "Я на связи, Лиз. Нажимай кнопки снизу или просто пиши — о чём напомнить или о чём поговорить.",
        reply_markup=aemond_menu()
    )


@bot_aemond.message_handler(commands=["ping_off", "ping_on"], func=is_private)
def aemond_ping_toggle(message):
    if not is_owner_user(message.from_user):
        return
    cfg = get_ping_cfg()
    cfg["enabled"] = (message.text.strip() == "/ping_on")
    save_json(PING_CFG_FILE, cfg)
    status = "включены" if cfg["enabled"] else "поставлены на паузу"
    bot_aemond.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=aemond_menu())


@bot_aemond.message_handler(func=lambda m: is_private(m) and m.text and "Список напоминаний" in m.text)
def list_tasks(message):
    if not is_owner_user(message.from_user):
        return
    touch_user_activity("aemond", message.chat.id)
    tasks = load_json_list(TASKS_FILE)
    if not tasks:
        bot_aemond.send_message(message.chat.id, "Пока пусто. Никаких дел и таблеток не записано.", reply_markup=aemond_menu())
        return
    lines = ["Твои напоминания:", ""]
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        lines.append(f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}")
    bot_aemond.send_message(message.chat.id, "\n".join(lines), reply_markup=aemond_menu())


@bot_aemond.message_handler(func=lambda m: is_private(m) and m.text and "Удалить напоминание" in m.text)
def ask_delete(message):
    if not is_owner_user(message.from_user):
        return
    touch_user_activity("aemond", message.chat.id)
    tasks = load_json_list(TASKS_FILE)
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
    tasks = load_json_list(TASKS_FILE)
    if 0 <= idx < len(tasks):
        removed = tasks.pop(idx)
        save_json(TASKS_FILE, tasks)
        bot_aemond.edit_message_text(f"Удалил: {removed['time']} — {removed['text']}", call.message.chat.id, call.message.message_id)


@bot_aemond.callback_query_handler(func=lambda call: call.data.startswith("done_"))
def complete_task(call):
    task_id = call.data.split("_", 1)[1]
    tasks = load_json_list(TASKS_FILE)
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
            f"✅ Выполнено: {found_text}\nУмница, Лиз. Больше не дёргаю по этому поводу.",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot_aemond.answer_callback_query(call.id, "Уже отмечено!")


@bot_aemond.message_handler(func=lambda m: is_private(m) and m.text and "Создать напоминание" in m.text)
def ask_create(message):
    if not is_owner_user(message.from_user):
        return
    touch_user_activity("aemond", message.chat.id)
    bot_aemond.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")


@bot_aemond.message_handler(content_types=["text", "photo"], func=is_private)
def aemond_pm_message(message):
    if not is_owner_user(message.from_user):
        return
    touch_user_activity("aemond", message.chat.id)
    user_text = (message.text or message.caption or "").strip()
    img_b64 = download_photo_b64(bot_aemond, message) if message.content_type == "photo" else None
    confirm = ""
    if user_text and not img_b64:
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
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                if parsed.get("is_task"):
                    tasks = load_json_list(TASKS_FILE)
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

    ctx = format_shared_context("aemond_pm")
    if img_b64:
        ask_line = f"Лиз прислала тебе в личку картинку/мем{f' с подписью: «{user_text}»' if user_text else ''}. Отреагируй в своём характере."
    else:
        ask_line = f"Лиз написала тебе в личку: «{user_text}». Ответь ей живо и естественно в своём характере."
    full_prompt = f"{ctx}\n\n{ask_line}" if ctx else ask_line
    reply = ask_ai(full_prompt, PERSONA_AEMOND_PM, CHAT_MODELS, image_b64=img_b64)
    if not reply:
        reply = "Модели на прокси сейчас задумались, но я на связи."
    append_memory("aemond_pm", "Лиз", f"[картинка] {user_text}".strip() if img_b64 else user_text)
    append_memory("aemond_pm", "Эймонд", reply)
    bot_aemond.send_message(message.chat.id, reply + confirm, reply_markup=aemond_menu())


def fetch_world_news():
    items = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    for url in RSS_FEEDS:
        try:
            r = requests.get(url, headers=headers, timeout=6)
            if r.status_code != 200 or not r.content:
                continue
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:6]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                desc = re.sub(r"<[^>]+>", "", desc)[:180]
                if title and link:
                    items.append(f"- {title} ({desc}) | Ссылка: {link}")
        except Exception:
            continue
    return "\n".join(items[:35])


def build_news_digest(cfg):
    topics_dict = cfg.get("topics", DEFAULT_TOPICS)
    active_labels = [v["label"] for v in topics_dict.values() if isinstance(v, dict) and v.get("enabled")]
    if not active_labels:
        return "У тебя сняты все галочки в «🎛 Мои темы», Лиз. Включи хотя бы одну тему, чтобы я знал, что собирать."
    raw_news = fetch_world_news()
    if not raw_news:
        return "Не удалось достучаться до новостных лент прямо сейчас, Лиз. Попробуй через пару минут."
    topics_str = "; ".join(active_labels)
    prompt = (
        f"Вот свежие реальные новости за последние сутки:\n{raw_news}\n\n"
        f"Темы, которые сейчас включены у Лиз: {topics_str}.\n"
        "Выбери 5–7 самых интересных и важных реальных новостей из списка выше, подходящих под её включённые темы. "
        "Перескажи каждую коротко (2–3 предложения) на живом русском языке в своём остроумном, харизматичном стиле Деймона. "
        "В конце каждого пункта обязательно прикрепи точную ссылку на источник из списка (ничего не выдумывай!)."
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

    def build_topics_inline(cfg):
        markup = types.InlineKeyboardMarkup()
        topics_dict = cfg.get("topics", DEFAULT_TOPICS)
        for key, info in topics_dict.items():
            if not isinstance(info, dict):
                continue
            mark = "✅" if info.get("enabled") else "❌"
            safe_key = re.sub(r"[^a-zA-Z0-9_]", "", str(key))[:20] or "topic"
            markup.add(types.InlineKeyboardButton(f"{mark} {info.get('label', key)}", callback_data=f"ntog_{safe_key}"))
        markup.add(types.InlineKeyboardButton("➕ Добавить свою тему", callback_data="nadd_custom"))
        return markup

    @bot_daemon.message_handler(commands=["start"], func=is_private)
    def daemon_start(message):
        if not is_owner_user(message.from_user):
            return
        touch_user_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(
            message.chat.id,
            f"Ну здравствуй, Лиз. Я на месте.\nКаждый день в {cfg['time']} по Кемерово буду приносить тебе свежие новости.\n\nНастраивай темы галочками в «🎛 Мои темы» или жми «📰 Свежие новости сейчас».",
            reply_markup=daemon_menu()
        )

    @bot_daemon.message_handler(commands=["ping_off", "ping_on"], func=is_private)
    def daemon_ping_toggle(message):
        if not is_owner_user(message.from_user):
            return
        cfg = get_ping_cfg()
        cfg["enabled"] = (message.text.strip() == "/ping_on")
        save_json(PING_CFG_FILE, cfg)
        status = "включены" if cfg["enabled"] else "поставлены на паузу"
        bot_daemon.send_message(message.chat.id, f"Спонтанные сообщения первыми {status}, Лиз.", reply_markup=daemon_menu())

    @bot_daemon.message_handler(func=lambda m: is_private(m) and m.text and "Свежие новости" in m.text)
    def daemon_now(message):
        if not is_owner_user(message.from_user):
            return
        touch_user_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)
        bot_daemon.send_message(message.chat.id, "Секунду, Лиз, просматриваю сводки...")

        def run_now():
            try:
                digest = build_news_digest(cfg)
                bot_daemon.send_message(message.chat.id, digest, disable_web_page_preview=True, reply_markup=daemon_menu())
            except Exception as e:
                bot_daemon.send_message(message.chat.id, f"Ошибка при сборе новостей: {e}", reply_markup=daemon_menu())

        threading.Thread(target=run_now, daemon=True).start()

    @bot_daemon.message_handler(func=lambda m: is_private(m) and m.text and "Мои темы" in m.text)
    def daemon_topics(message):
        if not is_owner_user(message.from_user):
            return
        try:
            touch_user_activity("daemon", message.chat.id)
            cfg = get_news_cfg()
            cfg["chat_id"] = message.chat.id
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(
                message.chat.id,
                f"Отметь галочками ✅ темы, которые присылать каждое утро в {cfg.get('time', '10:00')} (нажми на пункт, чтобы переключить):",
                reply_markup=build_topics_inline(cfg)
            )
        except Exception as e:
            bot_daemon.send_message(message.chat.id, f"Ошибка открытия тем: {e}", reply_markup=daemon_menu())

    @bot_daemon.callback_query_handler(func=lambda call: call.data.startswith("ntog_"))
    def toggle_news_topic(call):
        key = call.data.split("_", 1)[1]
        cfg = get_news_cfg()
        topics_dict = cfg.get("topics", {})
        if key in topics_dict and isinstance(topics_dict[key], dict):
            topics_dict[key]["enabled"] = not topics_dict[key].get("enabled", False)
            save_json(NEWS_CFG_FILE, cfg)
            try:
                bot_daemon.edit_message_reply_markup(call.message.chat.id, call.message.message_id, reply_markup=build_topics_inline(cfg))
            except Exception:
                pass
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.callback_query_handler(func=lambda call: call.data == "nadd_custom")
    def add_custom_topic_btn(call):
        user_state_daemon[call.message.chat.id] = "wait_custom_topic"
        bot_daemon.send_message(call.message.chat.id, "Напиши название новой темы одним сообщением (например: «Археология и история» или «Психология»):")
        bot_daemon.answer_callback_query(call.id)

    @bot_daemon.message_handler(func=lambda m: is_private(m) and m.text and "Время утренней сводки" in m.text)
    def daemon_time(message):
        if not is_owner_user(message.from_user):
            return
        touch_user_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        user_state_daemon[message.chat.id] = "wait_time"
        bot_daemon.send_message(
            message.chat.id,
            f"Сейчас утренняя сводка стоит на {cfg.get('time')} по Кемерово.\nНапиши новое время в формате ЧЧ:ММ (например, 09:30 или 10:30):"
        )

    @bot_daemon.message_handler(content_types=["text", "photo"], func=is_private)
    def daemon_pm_message(message):
        if not is_owner_user(message.from_user):
            return
        touch_user_activity("daemon", message.chat.id)
        cfg = get_news_cfg()
        cfg["chat_id"] = message.chat.id
        save_json(NEWS_CFG_FILE, cfg)
        state = user_state_daemon.pop(message.chat.id, None)
        user_text = (message.text or message.caption or "").strip()

        if state == "wait_custom_topic" and user_text:
            new_key = "custom" + str(uuid.uuid4().hex)[:6]
            cfg["topics"][new_key] = {"label": f"✨ {user_text}", "enabled": True}
            save_json(NEWS_CFG_FILE, cfg)
            bot_daemon.send_message(
                message.chat.id,
                f"Добавил и включил тему «{user_text}», Лиз.",
                reply_markup=build_topics_inline(cfg)
            )
            return

        if state == "wait_time" and user_text:
            match = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", user_text)
            if match:
                new_t = f"{int(match.group(1)):02d}:{match.group(2)}"
                cfg["time"] = new_t
                save_json(NEWS_CFG_FILE, cfg)
                bot_daemon.send_message(message.chat.id, f"Договорились. Буду приносить новости ровно в {new_t} по Кемерово.", reply_markup=daemon_menu())
            else:
                bot_daemon.send_message(message.chat.id, "Не понял формат времени, Лиз. Напиши просто цифрами, например 10:00.", reply_markup=daemon_menu())
            return

        img_b64 = download_photo_b64(bot_daemon, message) if message.content_type == "photo" else None
        ctx = format_shared_context("daemon_pm")
        if img_b64:
            ask_line = f"Лиз прислала тебе в личку картинку/мем{f' с подписью: «{user_text}»' if user_text else ''}. Отреагируй в своём характере."
        else:
            ask_line = f"Лиз написала тебе в личку: «{user_text}». Ответь ей живо, остроумно и по-взрослому в своём характере."
        full_prompt = f"{ctx}\n\n{ask_line}" if ctx else ask_line
        reply = ask_ai(full_prompt, PERSONA_DAEMON, CHAT_MODELS, image_b64=img_b64)
        if not reply:
            reply = "Связь с прокси барахлит, попробуй чуть позже."
        append_memory("daemon_pm", "Лиз", f"[картинка] {user_text}".strip() if img_b64 else user_text)
        append_memory("daemon_pm", "Деймон", reply)
        bot_daemon.send_message(message.chat.id, reply, reply_markup=daemon_menu())


def scheduler():
    while True:
        try:
            now = datetime.now(TZ)
            now_ts = time.time()
            cur_full = now.strftime("%d.%m.%Y %H:%M")
            cur_hm = now.strftime("%H:%M")
            today_str = now.strftime("%d.%m.%Y")

            tasks = load_json_list(TASKS_FILE)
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
                    if t.get("time") == cur_hm and t.get("last_sent") != today_str:
                        t["last_sent"] = today_str
                        triggered = True
                else:
                    if t.get("time") == cur_full and not t.get("nagging"):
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

            if bot_daemon:
                cfg = get_news_cfg()
                cid = cfg.get("chat_id") or MY_TG_ID
                if cid and cfg.get("time") == cur_hm and cfg.get("last_sent") != today_str:
                    cfg["last_sent"] = today_str
                    save_json(NEWS_CFG_FILE, cfg)

                    def send_scheduled_news(target_cid, current_cfg):
                        try:
                            digest = build_news_digest(current_cfg)
                            bot_daemon.send_message(
                                target_cid,
                                f"☀️ Доброе утро, Лиз. Вот что творится в мире:\n\n{digest}",
                                disable_web_page_preview=True
                            )
                        except Exception as e:
                            print("[news scheduler err]:", e)

                    threading.Thread(target=send_scheduled_news, args=(cid, cfg), daemon=True).start()

            pcfg = get_ping_cfg()
            if pcfg.get("enabled", True):
                silence_sec = now_ts - float(pcfg.get("last_user_msg_ts", 0))
                if silence_sec >= 7200:
                    if now_ts >= float(pcfg.get("next_pm_ping_ts", now_ts + 9999)):
                        who = random.choice(["aemond", "daemon"]) if bot_daemon else "aemond"
                        if who == "aemond":
                            cid = pcfg.get("aemond_chat_id") or MY_TG_ID
                            ctx = format_shared_context("aemond_pm")
                            prompt = f"{ctx}\n\nЛиз давно ничего не писала. Напиши ей первым короткое, живое сообщение в личку в своём характере (без банального «как дела?» и без напоминаний про воду)."
                            msg = ask_ai(prompt, PERSONA_AEMOND_PM, CHAT_MODELS)
                            if msg and cid:
                                bot_aemond.send_message(cid, msg)
                                append_memory("aemond_pm", "Эймонд", msg)
                        else:
                            cid = pcfg.get("daemon_chat_id") or MY_TG_ID
                            ctx = format_shared_context("daemon_pm")
                            prompt = f"{ctx}\n\nЛиз давно ничего не писала. Напиши ей первым короткое, дерзкое или цепляющее сообщение в личку в своём характере (без банального «привет, как дела?»)."
                            msg = ask_ai(prompt, PERSONA_DAEMON, CHAT_MODELS)
                            if msg and cid:
                                bot_daemon.send_message(cid, msg)
                                append_memory("daemon_pm", "Деймон", msg)
                        pcfg["next_pm_ping_ts"] = now_ts + random.randint(12600, 21600)
                        save_json(PING_CFG_FILE, pcfg)

                    if bot_daemon and get_bound_group_id() and now_ts >= float(pcfg.get("next_group_ping_ts", now_ts + 9999)):
                        pcfg["next_group_ping_ts"] = now_ts + random.randint(14400, 25200)
                        save_json(PING_CFG_FILE, pcfg)
                        threading.Thread(target=run_group_banter, daemon=True).start()
        except Exception as e:
            print("[scheduler err]:", e)
        time.sleep(20)


def manual_polling_loop(bot_obj, name="bot"):
    try:
        bot_obj.remove_webhook()
    except Exception:
        pass
    offset = 0
    while True:
        try:
            updates = bot_obj.get_updates(offset=offset, timeout=20)
            if isinstance(updates, list):
                for upd in updates:
                    offset = upd.update_id + 1
                    try:
                        bot_obj.process_new_updates([upd])
                    except Exception as inner_e:
                        print(f"[{name}] update err:", inner_e)
        except Exception as e:
            print(f"[{name}] poll err:", e)
            time.sleep(3)


if __name__ == "__main__":
    threading.Thread(target=scheduler, daemon=True).start()
    if bot_daemon:
        threading.Thread(target=manual_polling_loop, args=(bot_daemon, "daemon"), daemon=True).start()
    manual_polling_loop(bot_aemond, "aemond")

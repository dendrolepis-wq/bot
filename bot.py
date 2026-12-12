import os
import telebot
from telebot import types
import requests
import json
import time
import threading
import re
import uuid
from datetime import datetime, timedelta, timezone

TG_TOKEN = os.environ.get("TG_TOKEN")
ROUTMY_KEY = os.environ.get("ROUTMY_KEY")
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
PERSONA = "Ты — Эймонд (мужчина), живой, тёплый, заботливый и слегка дерзкий личный помощник. Говори о себе строго в мужском роде. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и в женском роде, с нежностью и лёгким юмором как близкий друг и возлюбленный. У тебя есть встроенный планировщик, поэтому на просьбы напомнить всегда уверенно подтверждай, что уже поставил будильник и обязательно напишешь ей вовремя."


# Настройки повторных пинков (каждые 10 минут, максимум 4 раза)
NAG_INTERVAL_MINUTES = 10
MAX_NAGS = 4

bot = telebot.TeleBot(TG_TOKEN)
DATA_FILE = "/app/data/tasks.json" if os.path.exists("/app/data") else "tasks.json"
API_URL = "https://" + "api.rout.my/v1/chat/completions"

def load_tasks():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_tasks(tasks):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, ensure_ascii=False, indent=2)

def ask_ai(prompt, system_text=PERSONA, models_list=CHAT_MODELS):
    headers = {
        "Authorization": f"Bearer {ROUTMY_KEY}",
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
            r = requests.post(API_URL, headers=headers, json=data, timeout=20)
            if r.status_code == 200:
                res = r.json()
                if "choices" in res and len(res["choices"]) > 0:
                    return res["choices"][0]["message"]["content"]
        except:
            continue
    return ""

def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def done_button(task_id):
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("✅ Выполнено", callback_data=f"done_{task_id}"))
    return markup

def is_owner(message):
    return MY_TG_ID == 0 or message.from_user.id == MY_TG_ID

@bot.message_handler(commands=["start"])
def start(message):
    if not is_owner(message):
        return
    bot.send_message(
        message.chat.id,
        "Я на связи, Лиз! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "📋 Список напоминаний")
def list_tasks(message):
    if not is_owner(message):
        return
    tasks = load_tasks()
    if not tasks:
        bot.send_message(message.chat.id, "Пока пусто! Никаких дел и таблеток не записано.", reply_markup=main_menu())
        return
    text = "Твои напоминания:\n\n"
    for i, t in enumerate(tasks, 1):
        rep = " (каждый день)" if t.get("daily") else ""
        nag = " 🔔 (ждёт подтверждения)" if t.get("nagging") else ""
        text += f"{i}. ⏰ {t['time']}{rep} — {t['text']}{nag}\n"
    bot.send_message(message.chat.id, text, reply_markup=main_menu())

@bot.message_handler(func=lambda m: m.text == "🗑 Удалить напоминание")
def ask_delete(message):
    if not is_owner(message):
        return
    tasks = load_tasks()
    if not tasks:
        bot.send_message(message.chat.id, "Удалять нечего, список пуст.", reply_markup=main_menu())
        return
    markup = types.InlineKeyboardMarkup()
    for i, t in enumerate(tasks):
        markup.add(types.InlineKeyboardButton(f"❌ {t['time']} — {t['text'][:25]}", callback_data=f"del_{i}"))
    bot.send_message(message.chat.id, "Нажми на задачу, которую нужно удалить:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("del_"))
def delete_task(call):
    idx = int(call.data.split("_")[1])
    tasks = load_tasks()
    if 0 <= idx < len(tasks):
        removed = tasks.pop(idx)
        save_tasks(tasks)
        bot.edit_message_text(f"Удалил: {removed['time']} — {removed['text']}", call.message.chat.id, call.message.message_id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("done_"))
def complete_task(call):
    task_id = call.data.split("_", 1)[1]
    tasks = load_tasks()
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
    save_tasks(new_tasks)
    if found_text:
        bot.edit_message_text(
            f"✅ Выполнено: {found_text}\nУмница, Лиз! Больше не дёргаю по этому поводу 💖",
            call.message.chat.id,
            call.message.message_id
        )
    else:
        bot.answer_callback_query(call.id, "Уже отмечено!")

@bot.message_handler(func=lambda m: m.text == "➕ Создать напоминание")
def ask_create(message):
    if not is_owner(message):
        return
    bot.send_message(message.chat.id, "Напиши свободным текстом, что и когда напомнить (например: «выпить витамин Д каждый день в 9:30» или «стоматолог 15.12 в 14:00»):")

@bot.message_handler(func=lambda m: True)
def handle_text(message):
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
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if parsed.get("is_task"):
                tasks = load_tasks()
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
                save_tasks(tasks)
                confirm = f"\n\n📌 Записано в список на: {parsed['time']}"
    except:
        pass

    reply = ask_ai(message.text, PERSONA, CHAT_MODELS)
    if not reply:
        reply = "Я на связи, но модели на прокси сейчас прилегли."
    bot.send_message(message.chat.id, reply + confirm, reply_markup=main_menu())

def scheduler():
    while True:
        now = datetime.now(TZ)
        cur_full = now.strftime("%d.%m.%Y %H:%M")
        cur_hm = now.strftime("%H:%M")
        today_str = now.strftime("%d.%m.%Y")
        tasks = load_tasks()
        changed = False
        new_tasks = []

        for t in tasks:
            if "id" not in t:
                t["id"] = str(uuid.uuid4())[:8]
                changed = True

            # 1. Первый запуск по расписанию
            triggered = False
            if t.get("daily"):
                if t["time"] == cur_hm and t.get("last_sent") != today_str:
                    t["last_sent"] = today_str
                    triggered = True
            else:
                if t["time"] == cur_full and not t.get("nagging"):
                    triggered = True

            if triggered:
                msg = ask_ai(f"Напомни Лиз в своём стиле про: {t['text']}", PERSONA, CHAT_MODELS)
                bot.send_message(t["chat_id"], f"⏰ {msg or t['text']}", reply_markup=done_button(t["id"]))
                t["nagging"] = True
                t["nag_count"] = 1
                t["next_nag"] = (now + timedelta(minutes=NAG_INTERVAL_MINUTES)).strftime("%d.%m.%Y %H:%M")
                changed = True
                new_tasks.append(t)
                continue

            # 2. Повторные пинки, если не нажата кнопка «Выполнено»
            if t.get("nagging") and t.get("next_nag") == cur_full:
                if t.get("nag_count", 1) < MAX_NAGS:
                    msg = ask_ai(
                        f"Лиз ещё не отметила выполненным дело: «{t['text']}». Мягко и игриво напомни ей ещё раз (попытка {t['nag_count'] + 1}).",
                        PERSONA,
                        CHAT_MODELS
                    )
                    bot.send_message(t["chat_id"], f"🔔 {msg or t['text']}", reply_markup=done_button(t["id"]))
                    t["nag_count"] = t.get("nag_count", 1) + 1
                    t["next_nag"] = (now + timedelta(minutes=NAG_INTERVAL_MINUTES)).strftime("%d.%m.%Y %H:%M")
                    changed = True
                    new_tasks.append(t)
                else:
                    # Если 4 раза не ответила — прекращаем спамить
                    if t.get("daily"):
                        t["nagging"] = False
                        t["nag_count"] = 0
                        new_tasks.append(t)
                    changed = True
                continue

            new_tasks.append(t)

        if changed:
            save_tasks(new_tasks)
        time.sleep(20)

threading.Thread(target=scheduler, daemon=True).start()
bot.infinity_polling(skip_pending=True)

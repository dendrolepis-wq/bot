import os
import telebot
from telebot import types
import requests
import json
import time
import threading
import re
from datetime import datetime, timedelta, timezone

TG_TOKEN = os.environ.get("TG_TOKEN")
ROUTMY_KEY = os.environ.get("ROUTMY_KEY")
MY_TG_ID = 8358477482

MODELS = [
    "openai/gpt-5.6-sol",
    "moonshotai/kimi-k3.1-pro",
    "deepseek/deepseek-v4-pro"
]

TZ = timezone(timedelta(hours=7))
PERSONA = PERSONA = PERSONA = "Ты живой, тёплый и слегка дерзкий личный помощник. Пользователя зовут Лиз, она девушка — обращайся к ней по имени и исключительно в женском роде, с заботой, нежностью и лёгким юмором, как близкий друг и возлюбленный."

bot = telebot.TeleBot(TG_TOKEN)
DATA_FILE = "tasks.json"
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

def ask_ai(prompt, system_text=PERSONA):
    headers = {
        "Authorization": f"Bearer {ROUTMY_KEY}",
        "Content-Type": "application/json"
    }
    for model in MODELS:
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
    return "Все модели на прокси сейчас прилегли, но я всё равно рядом! Попробуй написать через пару минут."

def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("➕ Создать напоминание")
    markup.row("📋 Список напоминаний", "🗑 Удалить напоминание")
    return markup

def is_owner(message):
    return MY_TG_ID == 0 or message.from_user.id == MY_TG_ID

@bot.message_handler(commands=["start"])
def start(message):
    if not is_owner(message):
        return
    bot.send_message(
        message.chat.id,
        "Я на связи! Нажимай кнопки снизу или просто пиши, о чём и когда напомнить.",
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
        text += f"{i}. ⏰ {t['time']}{rep} — {t['text']}\n"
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
    sys_prompt = (
        f"Твой характер: {PERSONA}\n"
        f"Текущее точное время: {now_str}.\n"
        "Проанализируй сообщение пользователя. Если он просит о чём-то напомнить (через N минут, в конкретное время, каждый день и т.д.), "
        "вычисли точное время срабатывания. Верни ТОЛЬКО JSON-объект (без лишнего текста до или после) строго по шаблону:\n"
        '{"is_task": true, "time": "ДД.ММ.ГГГГ ЧЧ:ММ", "daily": false, "text": "суть задачи", "reply": "твой живой ответ с подтверждением"}\n'
        'Если напоминание ежедневное, укажи "daily": true и формат "time": "ЧЧ:ММ".\n'
        'Если это просто болтовня без просьбы напомнить, верни:\n'
        '{"is_task": false, "reply": "твой живой ответ в характере"}'
    )
    raw = ask_ai(message.text, sys_prompt)
    try:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not match:
            raise ValueError("No JSON")
        parsed = json.loads(match.group(0))
        if parsed.get("is_task"):
            tasks = load_tasks()
            tasks.append({
                "chat_id": message.chat.id,
                "time": parsed["time"],
                "daily": parsed.get("daily", False),
                "text": parsed["text"],
                "last_sent": ""
            })
            save_tasks(tasks)
            confirm = f"\n\n📌 Записано на: {parsed['time']}"
        else:
            confirm = ""
        bot.send_message(message.chat.id, parsed.get("reply", "Готово!") + confirm, reply_markup=main_menu())
    except:
        reply = ask_ai(message.text)
        bot.send_message(message.chat.id, reply, reply_markup=main_menu())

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
            if t.get("daily"):
                if t["time"] == cur_hm and t.get("last_sent") != today_str:
                    msg = ask_ai(f"Напомни пользователю в своём стиле про ежедневное дело: {t['text']}")
                    bot.send_message(t["chat_id"], f"⏰ {msg}")
                    t["last_sent"] = today_str
                    changed = True
                new_tasks.append(t)
            else:
                if t["time"] == cur_full:
                    msg = ask_ai(f"Напомни пользователю в своём стиле про: {t['text']}")
                    bot.send_message(t["chat_id"], f"⏰ {msg}")
                    changed = True
                else:
                    new_tasks.append(t)
        if changed:
            save_tasks(new_tasks)
        time.sleep(20)

threading.Thread(target=scheduler, daemon=True).start()
bot.infinity_polling(skip_pending=True)

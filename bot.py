import telebot
import os
import time
import requests
from flask import Flask
from threading import Thread
from datetime import datetime

# ========== НАСТРОЙКИ ==========
TOKEN = os.environ.get('TELEGRAM_TOKEN')
ADMIN_CHAT_ID = os.environ.get('ADMIN_CHAT_ID')
PING_URL = os.environ.get('PING_URL', '')  # URL для самопинга (опционально)
# ===============================

# Проверка обязательных настроек
if not TOKEN:
    print("❌ ОШИБКА: TELEGRAM_TOKEN не установлен!")
    exit(1)
if not ADMIN_CHAT_ID:
    print("❌ ОШИБКА: ADMIN_CHAT_ID не установлен!")
    exit(1)

print("=" * 50)
print("🤖 Telegram Support Bot")
print(f"Запущен: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"ID чата: {ADMIN_CHAT_ID}")
print("=" * 50)

# ========== FLASK ВЕБ-СЕРВЕР ==========
app = Flask(__name__)

@app.route('/')
def home():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>🤖 Telegram Support Bot</title>
        <meta http-equiv="refresh" content="300">
        <style>
            body {
                font-family: Arial, sans-serif;
                text-align: center;
                padding: 50px;
                background: #f0f2f5;
            }
            .container {
                background: white;
                border-radius: 10px;
                padding: 30px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                max-width: 500px;
                margin: 0 auto;
            }
            .status {
                color: #00a000;
                font-size: 24px;
                margin: 20px 0;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🤖 Telegram Support Bot</h1>
            <div class="status">🟢 Бот активен</div>
            <p>Время сервера: """ + datetime.now().strftime('%H:%M:%S') + """</p>
            <p>Сообщений сегодня: """ + str(len(message_map)) + """</p>
        </div>
    </body>
    </html>
    """

@app.route('/ping')
def ping():
    return "pong"

@app.route('/health')
def health():
    return {
        "status": "ok",
        "service": "telegram-support-bot",
        "timestamp": datetime.now().isoformat(),
        "messages_in_queue": len(message_map)
    }, 200

# ========== ПИНГЕР ==========
def self_pinger():
    """Автопинг чтобы Render не засыпал"""
    time.sleep(30)  # Ждем 30 секунд после запуска
    
    while True:
        try:
            # Пинг собственного сервера
            if PING_URL:
                response = requests.get(PING_URL, timeout=10)
                print(f"✅ Самопинг отправлен: {response.status_code}")
            else:
                # Если URL не указан, просто логируем
                current_time = datetime.now().strftime('%H:%M:%S')
                print(f"⏰ Бот активен: {current_time}")
                
        except Exception as e:
            print(f"⚠️ Ошибка пинга: {e}")
        
        # Пинг каждые 5 минут (300 секунд)
        time.sleep(300)

# ========== ТЕЛЕГРАМ БОТ ==========
bot = telebot.TeleBot(TOKEN)
message_map = {}  # Храним связь сообщений

# ========== КОМАНДЫ БОТА ==========

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    """Приветственное сообщение"""
    welcome_text = """
👋 *Добро пожаловать!*

📝 *Как это работает:*
1. Напишите ваш вопрос
2. Мы получим его в чат поддержки
3. Специалист ответит вам здесь

⚠️ *Важно:* Отвечайте только в этом чате.
    """
    bot.send_message(message.chat.id, welcome_text, parse_mode='Markdown')
    print(f"👋 Новый пользователь: {message.from_user.id}")

@bot.message_handler(func=lambda m: m.chat.type == 'private' and not m.text.startswith('/'))
def handle_user_message(message):
    """Обработка сообщений от пользователей"""
    user_id = message.from_user.id
    
    try:
        # ПРОСТО ПЕРЕСЫЛАЕМ СООБЩЕНИЕ БЕЗ ДАННЫХ ПОЛЬЗОВАТЕЛЯ
        forwarded_msg = bot.forward_message(
            ADMIN_CHAT_ID,
            message.chat.id,
            message.message_id
        )
        
        # Сохраняем связь для ответа
        message_map[forwarded_msg.message_id] = user_id
        
        # Подтверждаем пользователю
        bot.reply_to(
            message,
            "✅ *Сообщение отправлено!*\n\n"
            "Специалист ответит вам в этом чате.",
            parse_mode='Markdown'
        )
        
        print(f"📨 Сообщение переслано в чат (от {user_id})")
        
    except Exception as e:
        print(f"❌ Ошибка пересылки: {e}")
        bot.reply_to(
            message,
            "❌ *Не удалось отправить сообщение.*\n"
            "Попробуйте еще раз через минуту.",
            parse_mode='Markdown'
        )

@bot.message_handler(func=lambda m: str(m.chat.id) == ADMIN_CHAT_ID and m.reply_to_message)
def handle_admin_reply(message):
    """Обработка ответов из группового чата"""
    try:
        reply_id = message.reply_to_message.message_id
        
        if reply_id in message_map:
            user_id = message_map[reply_id]
            
            # Отправляем ответ пользователю
            response_text = f"📩 *Ответ от поддержки:*\n\n{message.text}"
            bot.send_message(user_id, response_text, parse_mode='Markdown')
            
            # Подтверждаем в чате
            bot.reply_to(message, "✅ Ответ отправлен пользователю")
            
            print(f"📤 Ответ отправлен пользователю {user_id}")
            
            # Можно удалить из памяти (опционально)
            # del message_map[reply_id]
            
        else:
            bot.reply_to(message, "❌ Пользователь не найден")
            
    except Exception as e:
        print(f"❌ Ошибка отправки ответа: {e}")
        bot.reply_to(message, "❌ Ошибка отправки ответа")

@bot.message_handler(commands=['status'])
def show_status(message):
    """Показать статус бота"""
    if str(message.chat.id) == ADMIN_CHAT_ID:
        status_text = f"""
📊 *Статус бота*
├ Сервис: Render Web Service
├ Сообщений в очереди: {len(message_map)}
├ Время сервера: {datetime.now().strftime('%H:%M:%S')}
└ Статус: 🟢 *Работает*
        """
        bot.send_message(message.chat.id, status_text, parse_mode='Markdown')

@bot.message_handler(commands=['clear'])
def clear_memory(message):
    """Очистить память"""
    if str(message.chat.id) == ADMIN_CHAT_ID:
        count = len(message_map)
        message_map.clear()
        bot.reply_to(
            message,
            f"🧹 *Память очищена*\nУдалено: {count} сообщений",
            parse_mode='Markdown'
        )

# ========== ЗАПУСК ВСЕГО ==========

def start_bot():
    """Запуск Telegram бота"""
    print("🔄 Запуск Telegram polling...")
    
    while True:
        try:
            bot.polling(none_stop=True, interval=1, timeout=60)
        except Exception as e:
            print(f"❌ Ошибка polling: {e}")
            print("⏳ Перезапуск через 10 секунд...")
            time.sleep(10)

if __name__ == '__main__':
    # Render сам установит PORT в переменных окружения
    port = int(os.environ.get('PORT', 8080))  # 8080 - стандартный порт Render
    print(f"🚀 Запуск на порту: {port}")
    
    # Запускаем Flask
    Thread(target=lambda: app.run(
        host='0.0.0.0',
        port=port,
        debug=False
    ), daemon=True).start()
    
    # Запускаем бота
    bot.polling(none_stop=True)
    # Ждем немного перед запуском бота
    time.sleep(2)
    
    # Запускаем Telegram бота
    start_bot()

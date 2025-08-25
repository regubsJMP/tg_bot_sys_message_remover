import os
import logging
from aiogram import Bot, Dispatcher, types
from aiogram.types import Message
from aiohttp import web

# --- Логирование ---
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# --- Переменные окружения ---
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID_ENV = os.getenv("GROUP_OWNER_ID", "")
SECRET_TOKEN = os.getenv("WEBHOOK_SECRET_TOKEN", "")  # должен совпадать с setWebhook
ALLOWED_CHAT_TYPES = {"group", "supergroup"}          # работаем только в группах

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not set")
if not OWNER_ID_ENV.isdigit():
    raise RuntimeError("GROUP_OWNER_ID must be a numeric Telegram user id")
OWNER_ID = int(OWNER_ID_ENV)

# --- Бот/диспетчер ---
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# --- Утилита для красивого имени пользователя ---
def user_repr(user: types.User) -> str:
    uname = f", @{user.username}" if user.username else ""
    return f"{user.full_name} (id={user.id}{uname})"


# --- Формат пересылаемого владельцу текста ---
def format_system_message(msg: Message) -> str:
    chat_title = msg.chat.title or str(msg.chat.id)
    chat_id = msg.chat.id

    if msg.new_chat_members:
        members = ", ".join([user_repr(m) for m in msg.new_chat_members])
        return f"👤 Новый участник в группе «{chat_title}» (id={chat_id}): {members}"

    if msg.left_chat_member:
        return f"🚪 Участник покинул группу «{chat_title}» (id={chat_id}): {user_repr(msg.left_chat_member)}"

    if msg.new_chat_title:
        return f"✏️ В группе «{chat_title}» (id={chat_id}) изменено название: {msg.new_chat_title}"

    if msg.new_chat_photo:
        return f"🖼 В группе «{chat_title}» (id={chat_id}) установлена новая фотография"

    if msg.delete_chat_photo:
        return f"❌ В группе «{chat_title}» (id={chat_id}) удалена фотография чата"

    if msg.pinned_message:
        return f"📌 В группе «{chat_title}» (id={chat_id}) закреплено сообщение"

    return f"ℹ️ Системное сообщение в «{chat_title}» (id={chat_id}) — тип нераспознан."


# --- Главный обработчик: удаляем ТОЛЬКО системные сообщения ---
@dp.message()
async def handle_message(message: Message):
    try:
        # Обрабатываем только группы/супергруппы
        if message.chat.type not in ALLOWED_CHAT_TYPES:
            return

        is_system = any([
            message.new_chat_members,
            message.left_chat_member,
            message.pinned_message,
            message.new_chat_title,
            message.new_chat_photo,
            message.delete_chat_photo,
        ])

        if not is_system:
            # По Privacy Mode обычные сообщения и так не придут, но на всякий случай выходим
            return

        # Удаляем системное сообщение
        try:
            await bot.delete_message(message.chat.id, message.message_id)
        except Exception as del_err:
            # Не падаем, а просто логируем. Например, бот не админ или нет права на удаление.
            logger.warning(f"Failed to delete system message: {del_err}")

        # Отправляем владельцу понятный отчёт
        try:
            text = format_system_message(message)
            await bot.send_message(OWNER_ID, text)
        except Exception as send_err:
            logger.warning(f"Failed to notify owner: {send_err}")

    except Exception as e:
        logger.error(f"Handler error: {e}")


# --- HTTP Handlers (aiohttp) ---
async def root_handler(request: web.Request):
    return web.Response(text="OK")

async def health_handler(request: web.Request):
    return web.Response(text="healthy")

async def webhook_handler(request: web.Request):
    # Проверка секретного токена (опционально, но желательно)
    if SECRET_TOKEN:
        header_token = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if header_token != SECRET_TOKEN:
            return web.Response(status=401, text="unauthorized")

    try:
        data = await request.json()
        await dp.feed_update(bot, types.Update(**data))
    except Exception as e:
        logger.exception(f"Webhook error: {e}")
        return web.Response(status=500, text="error")
    return web.Response(text="ok")


def create_app():
    app = web.Application()
    app.router.add_get("/", root_handler)             # корень — полезно для проверки
    app.router.add_get("/healthz", health_handler)    # health-check для Cloud Run
    app.router.add_post("/webhook", webhook_handler)  # endpoint для Telegram
    return app


def main():
    app = create_app()
    port = int(os.getenv("PORT", "8080"))
    web.run_app(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()

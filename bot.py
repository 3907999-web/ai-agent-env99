#!/usr/bin/env python3
"""
Telegram бот для модерации сообщений перед публикацией в канал.
Использует aiogram 3.x и переменные окружения для конфигурации.
"""

import asyncio
import logging
from os import getenv
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, types, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    CallbackQuery,
    Message,
)
from aiogram.exceptions import TelegramForbiddenError

from scheduler import create_scheduler

# Загружаем переменные окружения из .env файла
load_dotenv()

# Получаем токены и ID из переменных окружения
TELEGRAM_BOT_TOKEN = getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = int(getenv("ADMIN_ID", 0))
CHANNEL_ID = getenv("CHANNEL_ID")

# Настраиваем логирование
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Создаем роутер для обработки сообщений
router = Router()


# Класс состояний для машины состояний (FSM)
class ModerationState(StatesGroup):
    """Состояния для процесса модерации."""
    waiting_for_message = State()


def create_moderation_keyboard() -> InlineKeyboardMarkup:
    """
    Создает inline-клавиатуру с кнопками для модерации.
    
    Returns:
        InlineKeyboardMarkup: Клавиатура с кнопками "Опубликовать" и "Отменить".
    """
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Опубликовать", callback_data="moderate_publish"
            ),
            InlineKeyboardButton(
                text="❌ Отменить", callback_data="moderate_cancel"
            ),
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """
    Обработчик команды /start.
    Запускает процесс отправки сообщения на модерацию.
    """
    await state.clear()
    await message.answer(
        "👋 Привет! Отправьте мне сообщение, которое вы хотите опубликовать в канале.\n"
        "Оно будет отправлено администратору на модерацию."
    )
    # Устанавливаем состояние ожидания сообщения
    await state.set_state(ModerationState.waiting_for_message)


@router.message(StateFilter(ModerationState.waiting_for_message))
async def handle_user_message(message: Message, state: FSMContext, bot: Bot):
    """
    Обработчик сообщений от пользователя.
    Пересылает сообщение администратору для модерации.
    """
    if not ADMIN_ID:
        logger.error("ADMIN_ID не настроен в переменных окружения!")
        await message.answer(
            "⚠️ Ошибка: Администратор не настроен. Обратитесь к разработчику."
        )
        await state.clear()
        return

    try:
        # Сохраняем ID сообщения пользователя для последующего удаления
        await state.update_data(original_message_id=message.message_id)

        # Копируем сообщение администратору с клавиатурой модерации
        copied_message = await message.copy_to(
            chat_id=ADMIN_ID,
            reply_markup=create_moderation_keyboard(),
        )

        # Сохраняем ID сообщения у администратора
        await state.update_data(admin_message_id=copied_message.message_id)

        logger.info(
            f"Сообщение от @{message.from_user.username} отправлено на модерацию"
        )

        await message.answer(
            "✅ Ваше сообщение отправлено на модерацию.\n"
            "Ожидайте решения администратора."
        )

        # Очищаем состояние после отправки на модерацию
        await state.clear()

    except TelegramForbiddenError:
        logger.error(f"Бот заблокирован администратором (ID: {ADMIN_ID})")
        await message.answer(
            "⚠️ Ошибка: Бот заблокирован администратором. Свяжитесь с админом."
        )
        await state.clear()
    except Exception as e:
        logger.exception(f"Ошибка при отправке на модерацию: {e}")
        await message.answer(
            "⚠️ Произошла ошибка при отправке сообщения. Попробуйте позже."
        )
        await state.clear()


@router.callback_query(lambda c: c.data == "moderate_publish")
async def callback_publish(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """
    Обработчик нажатия кнопки "Опубликовать".
    Публикует сообщение в канале.
    """
    if not CHANNEL_ID:
        logger.error("CHANNEL_ID не настроен в переменных окружения!")
        await callback.answer(
            "⚠️ Ошибка: Канал не настроен. Обратитесь к разработчику.",
            show_alert=True,
        )
        return

    try:
        # Получаем данные о сообщении из состояния
        data = await state.get_data()
        admin_message_id = data.get("admin_message_id")

        # Копируем сообщение в канал (без клавиатуры модерации)
        await bot.copy_message(
            chat_id=CHANNEL_ID,
            from_chat_id=callback.message.chat.id,
            message_id=admin_message_id,
            reply_markup=None,  # Убираем кнопки модерации
        )

        logger.info(f"Сообщение опубликовано в канале {CHANNEL_ID}")

        # Удаляем сообщение у администратора
        await callback.message.delete()

        await callback.answer("✅ Сообщение опубликовано в канале!", show_alert=False)

    except Exception as e:
        logger.exception(f"Ошибка при публикации сообщения: {e}")
        await callback.answer(
            "⚠️ Ошибка при публикации. Проверьте, добавлен ли бот в канал.",
            show_alert=True,
        )


@router.callback_query(lambda c: c.data == "moderate_cancel")
async def callback_cancel(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """
    Обработчик нажатия кнопки "Отменить".
    Удаляет сообщение на модерации.
    """
    try:
        # Удаляем сообщение у администратора
        await callback.message.delete()

        logger.info("Модерация отменена, сообщение удалено")

        await callback.answer("❌ Сообщение удалено", show_alert=False)

    except Exception as e:
        logger.exception(f"Ошибка при отмене модерации: {e}")
        await callback.answer("⚠️ Ошибка при удалении сообщения", show_alert=True)


async def main():
    """
    Основная функция запуска бота.
    """
    # Проверяем наличие необходимых переменных окружения
    if not TELEGRAM_BOT_TOKEN:
        logger.critical("TELEGRAM_BOT_TOKEN не найден в переменных окружения!")
        raise ValueError("Необходимо установить TELEGRAM_BOT_TOKEN")

    if not ADMIN_ID:
        logger.warning("ADMIN_ID не установлен. Модерация не будет работать.")

    if not CHANNEL_ID:
        logger.warning("CHANNEL_ID не установлен. Публикация не будет работать.")

    # Инициализируем бота и диспетчер
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    dp = Dispatcher()

    # Включаем роутер с нашими обработчиками
    dp.include_router(router)

    # Создаем и запускаем планировщик задач
    scheduler = create_scheduler(bot, ADMIN_ID)
    scheduler.start()
    logger.info("Планировщик задач запущен")

    logger.info("Бот запущен...")

    try:
        # Запускаем polling (долгий опрос сервера Telegram)
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    finally:
        # Останавливаем планировщик
        scheduler.shutdown()
        logger.info("Планировщик остановлен")
        
        # Закрываем сессию бота при завершении работы
        await bot.session_close()
        logger.info("Сессия бота закрыта")


if __name__ == "__main__":
    asyncio.run(main())

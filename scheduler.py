#!/usr/bin/env python3
"""
Модуль планировщика для автоматического сбора новостей.
Использует APScheduler для запуска задач по расписанию.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from aiogram import Bot

logger = logging.getLogger(__name__)

# Московский часовой пояс
MOSCOW_TZ = ZoneInfo("Europe/Moscow")


async def fetch_and_send_news(bot: Bot, admin_id: int):
    """
    Функция для сбора новостей и отправки их администратору на модерацию.
    
    Args:
        bot: Экземпляр бота aiogram
        admin_id: ID администратора для отправки новостей
    """
    logger.info("Запуск задачи по сбору новостей...")
    
    try:
        # Здесь должна быть ваша функция fetch_padel_news()
        # Для примера создадим заглушку, которую нужно заменить на реальную функцию
        news_items = await fetch_padel_news()
        
        if not news_items:
            logger.info("Новостей не найдено")
            return
        
        logger.info(f"Найдено {len(news_items)} новостей для публикации")
        
        for news in news_items:
            try:
                # Формируем сообщение с новостью
                message_text = f"📰 <b>{news.get('title', 'Без заголовка')}</b>\n\n"
                message_text += f"{news.get('content', 'Нет содержания')}\n\n"
                
                if news.get('link'):
                    message_text += f"🔗 <a href='{news['link']}'>Читать далее</a>"
                
                # Отправляем новость администратору на модерацию
                # Используем тот же формат, что и при ручной отправке
                from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
                
                keyboard = InlineKeyboardMarkup(inline_keyboard=[
                    [
                        InlineKeyboardButton(text="✅ Опубликовать", callback_data="moderate_publish"),
                        InlineKeyboardButton(text="❌ Отменить", callback_data="moderate_cancel")
                    ]
                ])
                
                await bot.send_message(
                    chat_id=admin_id,
                    text=message_text,
                    parse_mode="HTML",
                    reply_markup=keyboard
                )
                
                logger.info(f"Новость '{news.get('title', 'Без названия')}' отправлена на модерацию")
                
            except Exception as e:
                logger.exception(f"Ошибка при отправке новости на модерацию: {e}")
                continue
        
        logger.info("Задача по сбору новостей завершена")
        
    except Exception as e:
        logger.exception(f"Критическая ошибка в задаче сбора новостей: {e}")


async def fetch_padel_news():
    """
    Функция для получения новостей о паделе.
    
    Замените эту функцию на реальный код получения новостей из вашего источника.
    
    Returns:
        list: Список словарей с новостями, где каждый словарь содержит:
            - title: Заголовок новости
            - content: Текст новости
            - link: Ссылка на полную версию (опционально)
    """
    # TODO: Реализуйте получение новостей из вашего источника
    # Пример возврата данных:
    return [
        {
            "title": "Пример новости 1",
            "content": "Это пример текста новости о паделе. Замените на реальные данные.",
            "link": "https://example.com/news/1"
        },
        {
            "title": "Пример новости 2", 
            "content": "Вторая примерная новость. Реализуйте свой парсер или API запрос.",
            "link": "https://example.com/news/2"
        }
    ]


def create_scheduler(bot: Bot, admin_id: int) -> AsyncIOScheduler:
    """
    Создает и настраивает планировщик задач.
    
    Args:
        bot: Экземпляр бота aiogram
        admin_id: ID администратора
    
    Returns:
        AsyncIOScheduler: Настроенный планировщик
    """
    scheduler = AsyncIOScheduler(timezone=MOSCOW_TZ)
    
    # Добавляем задачу на выполнение в 09:00, 15:00, 21:00 по московскому времени
    scheduler.add_job(
        fetch_and_send_news,
        trigger=CronTrigger(hour=9, minute=0, timezone=MOSCOW_TZ),
        args=[bot, admin_id],
        id="morning_news",
        name="Утренний сбор новостей",
        replace_existing=True
    )
    
    scheduler.add_job(
        fetch_and_send_news,
        trigger=CronTrigger(hour=15, minute=0, timezone=MOSCOW_TZ),
        args=[bot, admin_id],
        id="afternoon_news",
        name="Дневной сбор новостей",
        replace_existing=True
    )
    
    scheduler.add_job(
        fetch_and_send_news,
        trigger=CronTrigger(hour=21, minute=0, timezone=MOSCOW_TZ),
        args=[bot, admin_id],
        id="evening_news",
        name="Вечерний сбор новостей",
        replace_existing=True
    )
    
    logger.info("Планировщик настроен на запуск в 09:00, 15:00, 21:00 МСК")
    
    return scheduler

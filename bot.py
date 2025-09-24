import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from config import BOT_TOKEN
from handlers.admin_handlers import admin_router
from handlers.user_handlers import user_router
from database.database import init_database
from utils.celery import TaskerCelery
from utils.telethon import TelethonClient

async def main():
    # Инициализация базы данных
    init_database()
    logging.info("База данных инициализирована")
    
    # Инициализация Telethon клиента
    telethon_client = TelethonClient()
    await telethon_client.initialize()
    
    if not telethon_client.is_authorized:
        logging.error("Не удалось авторизовать Telethon клиент. Завершение работы.")
        return
    
    logging.info("Telethon клиент успешно авторизован")
    
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    
    # Добавляем Telethon клиент как атрибут бота
    bot.telethon_client = telethon_client
    
    # Создаем экземпляр Celery приложения и добавляем его как атрибут бота
    bot.celery_manager = TaskerCelery(bot)
    logging.info("Celery приложение инициализировано с экземпляром бота")
    
    dp = Dispatcher()
    
    # Добавляем роутеры (сначала admin_router)
    dp.include_router(admin_router)
    dp.include_router(user_router)
    
    try:
        await dp.start_polling(bot)
    finally:
        # Отключаем Telethon клиент при завершении работы
        await telethon_client.disconnect()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

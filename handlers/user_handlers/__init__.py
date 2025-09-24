from aiogram import Router
from aiogram.types import Message
from aiogram.filters import Command
from database.database import SessionLocal
from database.models import User
from .user_keyboards import user_main_menu
from .profile_controller import profile_router
from .task_controller import task_router
from .report_controller import report_router
from .support_controller import support_router
from .see_channels_controller import see_channels_router

user_router = Router()

# Подключаем роутеры контроллеров
user_router.include_router(profile_router)
user_router.include_router(task_router)
user_router.include_router(report_router)
user_router.include_router(support_router)
user_router.include_router(see_channels_router)

@user_router.message(Command('start'))
async def user_start(message: Message):
    db = SessionLocal()
    try:
        user = User.get_or_register(db, message.from_user.id, message.from_user.username)
        welcome_text = (
            f"🎉 <b>Добро пожаловать, {user.username or 'Пользователь'}!</b>\n\n"
            f"🤖 Добро пожаловать в нашего бота по <b>обмену рекламными постами</b>! "
            f"У нас можно <b>заработать</b>! 💰\n\n"
            f"📋 Все достаточно просто:\n"
            f"• Чтобы изучить все условия, задай свой вопрос в разделе <b>\"❓ Справка\"</b>\n"
            f"• Для просмотра профиля, баланса и заказа вывода заработанных звёзд используй <b>\"👤 Мой профиль\"</b>\n"
            f"• <b>\"📋 Задачи\"</b> - это раздел где можно брать задания и сдавать отчеты о выполненной работе, "
            f"и само собой получать <b>вознаграждение</b>! ⭐\n\n"
            f"🚀 <b>Начни зарабатывать прямо сейчас!</b>"
        )
        await message.answer(welcome_text, reply_markup=user_main_menu())
    finally:
        db.close()

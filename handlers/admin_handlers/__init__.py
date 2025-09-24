from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from config import ADMIN_IDS
from .admin_keyboards import admin_main_menu
from .post_controller import post_router
from .channel_controller import channel_router
from .category_controller import category_router
from .additional_settings_controller import additional_settings_router
from .withdrawal_controller import withdrawal_router
from .stat_controller import stat_router

admin_router = Router()

# Подключаем роутеры контроллеров
admin_router.include_router(post_router)
admin_router.include_router(channel_router)
admin_router.include_router(category_router)
admin_router.include_router(additional_settings_router)
admin_router.include_router(withdrawal_router)
admin_router.include_router(stat_router)

@admin_router.message(Command('start'), F.from_user.id.in_(ADMIN_IDS))
async def admin_start(message: Message):
    username = message.from_user.username or "Администратор"
    await message.answer(f"Добро пожаловать в админ-панель, <b>{username}</b>!", reply_markup=admin_main_menu())

@admin_router.callback_query(F.data == "admin_main_menu", F.from_user.id.in_(ADMIN_IDS))
async def admin_main_menu_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    username = callback.from_user.username or "Администратор"
    await callback.message.answer(f"Вы вернулись в админ-панель, <b>{username}</b>!", reply_markup=admin_main_menu())

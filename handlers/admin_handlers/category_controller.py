from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN_IDS
from .admin_keyboards import admin_category_settings, admin_main_menu, admin_channel_settings
from database.database import SessionLocal
from database.models import Category, OurChannel

# FSM состояния для управления категориями
class AdminAddCategory(StatesGroup):
    waiting_for_name = State()

class AdminDeleteCategory(StatesGroup):
    waiting_for_id = State()

category_router = Router()

# Обработчики управления категориями
@category_router.callback_query(F.data == "admin_categories", F.from_user.id.in_(ADMIN_IDS))
async def admin_categories_callback(callback: CallbackQuery):
    await callback.message.edit_text("🏷 Управление категориями", reply_markup=admin_category_settings())

@category_router.callback_query(F.data == "admin_add_category", F.from_user.id.in_(ADMIN_IDS))
async def admin_add_category_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminAddCategory.waiting_for_name)
    await callback.message.edit_text("Введите название новой категории\n\nнажмите 👉/start👈 для возврата в главное меню")

@category_router.message(StateFilter(AdminAddCategory.waiting_for_name), F.from_user.id.in_(ADMIN_IDS))
async def admin_category_name_handler(message: Message, state: FSMContext):
    category_name = message.text.strip()
    
    # Валидация ввода
    if not category_name:
        await message.answer("Введите корректное название категории\n\nнажмите 👉/start👈 для возврата в главное меню")
        return
    
    db = SessionLocal()
    try:
        # Проверяем, есть ли уже такая категория в базе
        existing_category = Category.get_by_name(db, category_name)
        if existing_category:
            await message.answer(f"Категория '{category_name}' уже существует, попробуйте другое название\n\nнажмите 👉/start👈 для возврата в главное меню")
            return
        
        # Создаем новую категорию
        category = Category.create_category(db, category_name)
        if category:
            await state.clear()
            await message.answer(f"Отлично! Новая категория '{category_name}' создана, теперь вы можете использовать её при добавлении каналов", reply_markup=admin_main_menu())
        else:
            await message.answer("Ошибка при создании категории\n\nнажмите 👉/start👈 для возврата в главное меню")
    finally:
        db.close()

@category_router.callback_query(F.data == "admin_list_categories", F.from_user.id.in_(ADMIN_IDS))
async def admin_list_categories_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        categories = Category.get_all_categories(db)
        if not categories:
            await callback.message.answer("📋 Список категорий пуст", reply_markup=admin_category_settings())
            return
        
        categories_text = "📋 Список категорий:\n\n"
        for category in categories:
            # Подсчитываем количество каналов в этой категории
            channels_count = len([c for c in category.our_channels])
            categories_text += f"{category.category_id} | {category.name} | Каналов: {channels_count}\n"
        
        await callback.message.answer(categories_text, reply_markup=admin_category_settings())
    finally:
        db.close()

@category_router.callback_query(F.data == "admin_delete_category", F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_category_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        categories = Category.get_all_categories(db)
        if not categories:
            await callback.message.answer("📋 Список категорий пуст", reply_markup=admin_category_settings())
            return
        
        categories_text = "📋 Список категорий:\n\n"
        for category in categories:
            channels_count = len([c for c in category.our_channels])
            categories_text += f"{category.category_id} | {category.name} | Каналов: {channels_count}\n"
        
        await callback.message.answer(f"{categories_text}\n\nВведите ID категории для удаления")
        await state.set_state(AdminDeleteCategory.waiting_for_id)
    finally:
        db.close()

@category_router.message(StateFilter(AdminDeleteCategory.waiting_for_id), F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_category_id_handler(message: Message, state: FSMContext):
    try:
        category_id = int(message.text)
    except ValueError:
        await message.answer("Введите корректное целое число")
        return
    
    db = SessionLocal()
    try:
        category = Category.get_by_id(db, category_id)
        if not category:
            await message.answer("Категория не найдена, введите корректный ID категории")
            return
        
        # Получаем все каналы, которые используют эту категорию
        channels_in_category = [c for c in category.our_channels]
        
        # Сохраняем ID категории для подтверждения
        await state.update_data(category_id=category_id)
        
        # Формируем сообщение с информацией о каналах, которые будут затронуты
        if channels_in_category:
            channels_text = "\n\n⚠️ ВНИМАНИЕ! Следующие каналы также будут удалены вместе с категорией:\n"
            for channel in channels_in_category:
                channels_text += f"• {channel.channel_telegram_id} | {channel.channel_username} | {channel.title or 'Без названия'}\n"
        else:
            channels_text = "\n\n✅ В этой категории нет каналов, удаление безопасно."
        
        confirm_text = f"Категория для удаления:\n{category.category_id} | {category.name}{channels_text}\n\nПодтвердите удаление этой категории"
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить удаление", callback_data="admin_confirm_delete_category")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
        ])
        await message.answer(confirm_text, reply_markup=keyboard)
    finally:
        db.close()

@category_router.callback_query(F.data == "admin_confirm_delete_category", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_delete_category_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    
    db = SessionLocal()
    try:
        category_id = data['category_id']
        category = Category.get_by_id(db, category_id)
        
        if not category:
            await callback.message.answer("Категория не найдена")
            return
        
        # Получаем все каналы в этой категории для удаления
        channels_to_delete = [c for c in category.our_channels]
        
        # Удаляем все каналы в категории
        for channel in channels_to_delete:
            OurChannel.delete_channel(db, channel.channel_telegram_id)
        
        # Удаляем саму категорию
        db.delete(category)
        db.commit()
        
        await state.clear()
        deleted_channels_count = len(channels_to_delete)
        if deleted_channels_count > 0:
            await callback.message.answer(f"Категория и {deleted_channels_count} связанных каналов успешно удалены из БД, вы вернулись в главное меню", reply_markup=admin_main_menu())
        else:
            await callback.message.answer("Категория успешно удалена из БД, вы вернулись в главное меню", reply_markup=admin_main_menu())
    except Exception as e:
        await callback.message.answer(f"Ошибка при удалении категории: {str(e)}")
    finally:
        db.close()

@category_router.callback_query(F.data == "admin_cancel_action", F.from_user.id.in_(ADMIN_IDS))
async def admin_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Действие отменено, вы вернулись в главное меню", reply_markup=admin_main_menu())

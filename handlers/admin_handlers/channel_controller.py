from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN_IDS
from .admin_keyboards import admin_channel_settings, back_to_main_menu, admin_main_menu
from database.database import SessionLocal
from database.models import OurChannel, Category

# FSM состояния для управления каналами
class AdminAddChannel(StatesGroup):
    waiting_for_channel = State()
    waiting_for_category = State()

class AdminDeleteChannel(StatesGroup):
    waiting_for_id = State()

channel_router = Router()

def get_category_selection_keyboard():
    """Создает клавиатуру для выбора категории"""
    db = SessionLocal()
    try:
        categories = Category.get_all_categories(db)
        if not categories:
            return InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Нет категорий", callback_data="no_categories")]
            ])
        
        keyboard = []
        for category in categories:
            keyboard.append([InlineKeyboardButton(
                text=category.name, 
                callback_data=f"select_category_{category.category_id}"
            )])
        
        keyboard.append([InlineKeyboardButton(text="❌ Отмена", callback_data="admin_cancel_action")])
        return InlineKeyboardMarkup(inline_keyboard=keyboard)
    finally:
        db.close()

# Обработчики управления каналами
@channel_router.callback_query(F.data == "admin_channels", F.from_user.id.in_(ADMIN_IDS))
async def admin_channels_callback(callback: CallbackQuery):
    await callback.message.edit_text("📺 Управление каналами", reply_markup=admin_channel_settings())

@channel_router.callback_query(F.data == "admin_add_channel", F.from_user.id.in_(ADMIN_IDS))
async def admin_add_channel_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminAddChannel.waiting_for_channel)
    await callback.message.edit_text("Введите id или username канала через @, который хотите добавить, Важно: текущий бот должен быть администратором этого канала\n\nнажмите 👉/start👈 для возврата в главное меню")

@channel_router.message(StateFilter(AdminAddChannel.waiting_for_channel), F.from_user.id.in_(ADMIN_IDS))
async def admin_channel_form_handler(message: Message, state: FSMContext, bot: Bot):
    channel_input = message.text.strip()
    
    # Валидация ввода
    if not channel_input:
        await message.answer("Введите корректный ID или username канала\n\nнажмите 👉/start👈 для возврата в главное меню")
        return
    
    # Определяем тип ввода (ID или username)
    try:
        channel_id = int(channel_input)
        chat_identifier = channel_id
    except ValueError:
        # Если не число, добавляем @ если его нет
        if not channel_input.startswith('@'):
            channel_input = '@' + channel_input
        chat_identifier = channel_input
    
    try:
        # Пытаемся получить канал через getChat
        chat = await bot.get_chat(chat_identifier)
        
        # Проверяем, есть ли уже такой канал в базе
        db = SessionLocal()
        try:
            existing_channel = OurChannel.get_channel(db, chat_identifier)
            if existing_channel:
                await message.answer(f"Канал {chat.title} уже есть в базе данных, попробуйте другой канал\n\nнажмите 👉/start👈 для возврата в главное меню")
                return
            
            # Сохраняем данные канала в state для подтверждения
            await state.update_data(
                channel_telegram_id=chat.id,
                channel_username=chat.username,
                channel_title=chat.title
            )
            
            # Показываем найденный канал для подтверждения
            confirm_text = f"Найден канал: {chat.title}\nПодтвердите добавление этого канала в базу"
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ Подтвердить", callback_data="admin_confirm_channel")],
                [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
            ])
            await message.answer(confirm_text, reply_markup=keyboard)
        finally:
            db.close()
            
    except Exception as e:
        await message.answer(f"Канал не найден, или у бота нет прав в этом канале: {str(e)}\n\nнажмите 👉/start👈 для возврата в главное меню")

@channel_router.callback_query(F.data == "admin_confirm_channel", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_channel_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    
    # Переводим в состояние выбора категории
    await state.set_state(AdminAddChannel.waiting_for_category)
    
    # Показываем выбор категории
    category_text = f"Канал: {data['channel_title']}\n\nВыберите категорию для этого канала:"
    await callback.message.edit_text(category_text, reply_markup=get_category_selection_keyboard())

@channel_router.callback_query(F.data.startswith("select_category_"), F.from_user.id.in_(ADMIN_IDS))
async def admin_select_category_callback(callback: CallbackQuery, state: FSMContext):
    # Извлекаем ID категории из callback_data
    category_id = int(callback.data.split("_")[-1])
    
    data = await state.get_data()
    
    db = SessionLocal()
    try:
        # Получаем информацию о категории
        category = Category.get_by_id(db, category_id)
        if not category:
            await callback.message.answer("❌ Категория не найдена", reply_markup=admin_main_menu())
            await state.clear()
            return
        
        # Создаем канал с выбранной категорией
        OurChannel.create_channel(
            db, 
            data['channel_telegram_id'], 
            data['channel_username'], 
            data['channel_title'],
            category_id
        )
        
        await state.clear()
        await callback.message.answer(
            f"✅ Канал {data['channel_title']} успешно добавлен в базу данных\n"
            f"📂 Категория: {category.name}", 
            reply_markup=admin_main_menu()
        )
    finally:
        db.close()

@channel_router.callback_query(F.data == "no_categories", F.from_user.id.in_(ADMIN_IDS))
async def admin_no_categories_callback(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("❌ Сначала создайте категории в настройках", reply_markup=admin_main_menu())
    await state.clear()

@channel_router.callback_query(F.data == "admin_cancel_action", F.from_user.id.in_(ADMIN_IDS))
async def admin_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Действие отменено, вы вернулись в главное меню", reply_markup=admin_main_menu())

@channel_router.callback_query(F.data == "admin_list_channels", F.from_user.id.in_(ADMIN_IDS))
async def admin_list_channels_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        channels = OurChannel.get_all_channels(db)
        if not channels:
            await callback.message.answer("📋 Список каналов пуст", reply_markup=admin_channel_settings())
            return
        
        channels_text = "📋 Список каналов:\n\n" + "\n".join([
            f"{c.channel_telegram_id} | {c.channel_username} | {c.title or 'Без названия'} | {c.category.name if c.category else 'Без категории'} | {c.created_at.strftime('%d.%m.%Y %H:%M')}" 
            for c in channels
        ])
        await callback.message.answer(channels_text, reply_markup=admin_channel_settings())
    finally:
        db.close()

@channel_router.callback_query(F.data == "admin_delete_channel", F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_channel_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        channels = OurChannel.get_all_channels(db)
        if not channels:
            await callback.message.answer("📋 Список каналов пуст", reply_markup=admin_channel_settings())
            return
        
        channels_text = "📋 Список каналов:\n\n" + "\n".join([
            f"{c.channel_telegram_id} | {c.channel_username} | {c.title or 'Без названия'} | {c.category.name if c.category else 'Без категории'} | {c.created_at.strftime('%d.%m.%Y %H:%M')}" 
            for c in channels
        ])
        await callback.message.answer(f"{channels_text}\n\nВведите ID канала для удаления")
        await state.set_state(AdminDeleteChannel.waiting_for_id)
    finally:
        db.close()

@channel_router.message(StateFilter(AdminDeleteChannel.waiting_for_id), F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_channel_id_handler(message: Message, state: FSMContext):
    try:
        channel_id = int(message.text)
    except ValueError:
        await message.answer("Введите корректное целое число")
        return
    
    db = SessionLocal()
    try:
        channel = OurChannel.get_channel(db, channel_id)
        if not channel:
            await message.answer("Канал не найден, введите корректный ID канала")
            return
        
        # Сохраняем ID канала для подтверждения
        await state.update_data(channel_telegram_id=channel_id)
        
        # Показываем информацию о канале для подтверждения
        confirm_text = f"Канал для удаления:\n{channel.channel_telegram_id} | {channel.channel_username} | {channel.title or 'Без названия'} | {channel.category.name if channel.category else 'Без категории'} | {channel.created_at.strftime('%d.%m.%Y %H:%M')}\n\nПодтвердите удаление этого канала"
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить удаление", callback_data="admin_confirm_delete_channel")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
        ])
        await message.answer(confirm_text, reply_markup=keyboard)
    finally:
        db.close()

@channel_router.callback_query(F.data == "admin_confirm_delete_channel", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_delete_channel_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    
    db = SessionLocal()
    try:
        success = OurChannel.delete_channel(db, data['channel_telegram_id'])
        if success:
            await state.clear()
            await callback.message.answer("Канал успешно удален из БД, вы вернулись в главное меню", reply_markup=admin_main_menu())
        else:
            await callback.message.answer("Ошибка при удалении канала")
    finally:
        db.close()


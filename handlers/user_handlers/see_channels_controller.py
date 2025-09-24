from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.database import SessionLocal
from database.models import Category, OurChannel
from .user_keyboards import user_main_menu

# FSM состояния для просмотра каналов
class UserViewChannels(StatesGroup):
    viewing_categories = State()
    viewing_channels = State()

see_channels_router = Router()

def get_categories_keyboard(page=0, items_per_page=5):
    """Создает клавиатуру с категориями и пагинацией"""
    db = SessionLocal()
    try:
        categories = Category.get_all_categories(db)
        if not categories:
            return InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="❌ Нет категорий", callback_data="no_categories")],
                [InlineKeyboardButton(text="🔙 Главное меню", callback_data="user_main_menu")]
            ])
        
        # Пагинация
        total_categories = len(categories)
        start_idx = page * items_per_page
        end_idx = start_idx + items_per_page
        page_categories = categories[start_idx:end_idx]
        
        keyboard = []
        
        # Добавляем кнопки категорий
        for category in page_categories:
            keyboard.append([InlineKeyboardButton(
                text=f"📂 {category.name}", 
                callback_data=f"view_category_{category.category_id}"
            )])
        
        # Добавляем кнопки пагинации
        pagination_buttons = []
        if page > 0:
            pagination_buttons.append(InlineKeyboardButton(
                text="⬅️", 
                callback_data=f"categories_page_{page-1}"
            ))
        
        if end_idx < total_categories:
            pagination_buttons.append(InlineKeyboardButton(
                text="➡️", 
                callback_data=f"categories_page_{page+1}"
            ))
        
        if pagination_buttons:
            keyboard.append(pagination_buttons)
        
        # Кнопка возврата
        keyboard.append([InlineKeyboardButton(text="🔙 Главное меню", callback_data="user_main_menu")])
        
        return InlineKeyboardMarkup(inline_keyboard=keyboard)
    finally:
        db.close()

@see_channels_router.callback_query(F.data == "user_see_channels")
async def user_see_channels_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик кнопки 'Посмотреть наши каналы'"""
    try:
        message_text = (
            "Тут вы можете посмотреть список каналов, в которые вы можете предложить взаимный пост "
            "для администрации целевых каналов из заданий"
        )
        
        await state.set_state(UserViewChannels.viewing_categories)
        await callback.message.edit_text(message_text, reply_markup=get_categories_keyboard())
        await callback.answer()
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке каналов: {e}")
        await callback.answer()

@see_channels_router.callback_query(F.data.startswith("categories_page_"))
async def categories_pagination_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик пагинации категорий"""
    try:
        page = int(callback.data.split("_")[-1])
        await callback.message.edit_text(
            "Выберите категорию каналов:",
            reply_markup=get_categories_keyboard(page)
        )
        await callback.answer()
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке страницы: {e}")
        await callback.answer()

@see_channels_router.callback_query(F.data.startswith("view_category_"))
async def view_category_channels_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик просмотра каналов категории"""
    try:
        category_id = int(callback.data.split("_")[-1])
        db = SessionLocal()
        try:
            # Получаем категорию
            category = Category.get_by_id(db, category_id)
            if not category:
                await callback.message.answer("❌ Категория не найдена")
                return
            
            # Получаем каналы этой категории
            channels = OurChannel.get_channels_by_category(db, category_id)
            
            if not channels:
                message_text = f"Вот наши каналы из категории {category.name}:\n\n❌ В этой категории пока нет каналов"
            else:
                message_text = f"Вот наши каналы из категории {category.name}:\n\n"
                for channel in channels:
                    # Формируем ссылку на канал
                    if channel.channel_username.startswith('@'):
                        link = f"https://t.me/{channel.channel_username[1:]}"
                    else:
                        link = f"https://t.me/{channel.channel_username}"
                    
                    message_text += f"📺 <b>{channel.title or 'Без названия'}</b>\n"
                    message_text += f"🔗 {channel.channel_username}\n"
                    message_text += f"🌐 <a href='{link}'>Перейти в канал</a>\n\n"
            
            # Создаем клавиатуру для возврата
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 К категориям", callback_data="user_see_channels")],
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="user_main_menu")]
            ])
            
            await callback.message.edit_text(message_text, reply_markup=keyboard, parse_mode='HTML')
            await state.set_state(UserViewChannels.viewing_channels)
            
        finally:
            db.close()
        
        await callback.answer()
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке каналов: {e}")
        await callback.answer()

@see_channels_router.callback_query(F.data == "no_categories")
async def no_categories_callback(callback: CallbackQuery):
    """Обработчик для случая, когда нет категорий"""
    await callback.message.edit_text(
        "❌ В системе пока нет категорий каналов",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Главное меню", callback_data="user_main_menu")]
        ])
    )
    await callback.answer()

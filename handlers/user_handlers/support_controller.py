from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
import json
import os
import config

support_router = Router()

def help_main_menu():
    """Главное меню справки"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Начало работы", callback_data="help_start")],
        [InlineKeyboardButton(text="👤 Мой профиль", callback_data="help_profile")],
        [InlineKeyboardButton(text="📋 Работа с задачами", callback_data="help_tasks")],
        [InlineKeyboardButton(text="📝 Сдача отчётов", callback_data="help_reports")],
        [InlineKeyboardButton(text="📊 Статусы заданий", callback_data="help_statuses")],
        [InlineKeyboardButton(text="⚠️ Правила и ограничения", callback_data="help_rules")],
        [InlineKeyboardButton(text="💡 Полезные советы", callback_data="help_tips")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="user_main_menu")]
    ])
    return keyboard

@support_router.callback_query(F.data == "user_help")
async def user_help_callback(callback: CallbackQuery):
    """Обработчик кнопки справки"""
    welcome_text = (
        "📚 <b>Справка по боту</b>\n\n"
        "Выберите интересующий вас раздел:"
    )
    
    await callback.message.edit_text(welcome_text, reply_markup=help_main_menu())

@support_router.callback_query(F.data == "help_start")
async def help_start_callback(callback: CallbackQuery):
    """Раздел 'Начало работы'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("start", "Раздел не найден")
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_profile")
async def help_profile_callback(callback: CallbackQuery):
    """Раздел 'Мой профиль'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("profile", "Раздел не найден")
        
        # Заменяем плейсхолдеры на актуальные значения
        minimal_withdrawal = config_data.get("minimal_withdrawal_sum", 15)
        text = text.format(minimal_withdrawal_sum=minimal_withdrawal)
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_tasks")
async def help_tasks_callback(callback: CallbackQuery):
    """Раздел 'Работа с задачами'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("tasks", "Раздел не найден")
        
        # Заменяем плейсхолдеры на актуальные значения
        max_tasks = config_data.get("max_tasks_per_user", 10)
        task_lifetime = config_data.get("task_lifetime", 24)
        text = text.format(max_tasks_per_user=max_tasks, task_lifetime=task_lifetime)
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_reports")
async def help_reports_callback(callback: CallbackQuery):
    """Раздел 'Сдача отчётов'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("reports", "Раздел не найден")
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_statuses")
async def help_statuses_callback(callback: CallbackQuery):
    """Раздел 'Статусы заданий'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("statuses", "Раздел не найден")
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_rules")
async def help_rules_callback(callback: CallbackQuery):
    """Раздел 'Правила и ограничения'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("rules", "Раздел не найден")
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.callback_query(F.data == "help_tips")
async def help_tips_callback(callback: CallbackQuery):
    """Раздел 'Полезные советы'"""
    try:
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config_data = json.load(f)
        help_messages = config_data.get("user_help_message", {})
        text = help_messages.get("tips", "Раздел не найден")
    except:
        text = "Ошибка загрузки справки"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад к справке", callback_data="user_help")]
    ])
    
    await callback.message.edit_text(text, reply_markup=keyboard)

@support_router.message(Command('help'))
async def help_command(message: Message):
    """Обработчик команды /help"""
    welcome_text = (
        "📚 <b>Справка по боту</b>\n\n"
        "Выберите интересующий вас раздел:"
    )
    
    await message.answer(welcome_text, reply_markup=help_main_menu())

@support_router.message(Command('support'))
async def support_command(message: Message):
    """Обработчик команды /support"""
    support_message = (
        f"🆘 <b>Служба поддержки</b>\n\n"
        f"Если у вас возникли вопросы или проблемы, обратитесь к нашей службе поддержки:\n\n"
        f"👤 Контакт: {config.SUPPORT_CONTACT}\n\n"
        f"📝 Опишите вашу проблему максимально подробно, и мы обязательно поможем!"
    )
    
    await message.answer(support_message)

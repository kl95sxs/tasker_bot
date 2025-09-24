from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN_IDS
from .admin_keyboards import admin_additional_settings
from utils.googleapi import GoogleAPIClient
import json
import os

# FSM состояния для дополнительных настроек
class AdminAdditionalSettings(StatesGroup):
    waiting_for_input = State()

class AdminAttachNewSheet(StatesGroup):
    waiting_for_file_name = State()

class AdminSetNewPrompt(StatesGroup):
    waiting_for_prompt = State()

class AdminEditConstant(StatesGroup):
    waiting_for_new_value = State()

class AdminEditHelpMessage(StatesGroup):
    waiting_for_help_message = State()
    waiting_for_section_selection = State()
    waiting_for_section_edit = State()

def help_sections_keyboard():
    """Создает клавиатуру с разделами справки"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Начало работы", callback_data="help_edit_start")],
        [InlineKeyboardButton(text="👤 Мой профиль", callback_data="help_edit_profile")],
        [InlineKeyboardButton(text="📋 Работа с задачами", callback_data="help_edit_tasks")],
        [InlineKeyboardButton(text="📝 Сдача отчётов", callback_data="help_edit_reports")],
        [InlineKeyboardButton(text="📊 Статусы заданий", callback_data="help_edit_statuses")],
        [InlineKeyboardButton(text="⚠️ Правила и ограничения", callback_data="help_edit_rules")],
        [InlineKeyboardButton(text="💡 Полезные советы", callback_data="help_edit_tips")],
        [InlineKeyboardButton(text="🔙 Назад к настройкам", callback_data="admin_additional_settings")]
    ])
    return keyboard

additional_settings_router = Router()

# Обработчики дополнительных настроек
@additional_settings_router.callback_query(F.data == "admin_additional_settings", F.from_user.id.in_(ADMIN_IDS))
async def admin_additional_settings_callback(callback: CallbackQuery):
    await callback.message.edit_text("⚙️ Дополнительные настройки", reply_markup=admin_additional_settings())

@additional_settings_router.callback_query(F.data == "admin_google_sheet", F.from_user.id.in_(ADMIN_IDS))
async def admin_google_sheet_callback(callback: CallbackQuery):
    # Читаем JSON файл
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    google_sheet_file_id = config.get("google_sheet_file_id", "")
    
    if google_sheet_file_id:
        # Получаем название таблицы через Google API
        google_client = GoogleAPIClient()
        file_info = google_client.get_file_info(google_sheet_file_id)
        
        if file_info:
            message_text = f"📊 Управление Гугл-таблицей\n\n📄 Текущая таблица: {file_info['name']}\n🆔 ID файла: {google_sheet_file_id}"
        else:
            message_text = f"📊 Управление Гугл-таблицей\n\n⚠️ Таблица с ID {google_sheet_file_id} не найдена или недоступна"
    else:
        message_text = "📊 Управление Гугл-таблицей\n\nID файла не установлен"
    
    # Создаем клавиатуру с кнопками управления таблицей
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📎 Прикрепить другую таблицу", callback_data="admin_attach_google_sheet")],
        [InlineKeyboardButton(text="⬇️ Синхронизировать базу с таблицей", callback_data="admin_sync_db_from_sheet")],
        [InlineKeyboardButton(text="⬆️ Синхронизировать таблицу с базой", callback_data="admin_sync_sheet_from_db")],
        [InlineKeyboardButton(text="🔙 Вернуться в настройки", callback_data="admin_additional_settings")]
    ])
    
    await callback.message.edit_text(message_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_sync_db_from_sheet", F.from_user.id.in_(ADMIN_IDS))
async def admin_sync_db_from_sheet_callback(callback: CallbackQuery):
    message_text = (
        "Внимание при выполнении данного действия все каналы которые есть сейчас в базе, но отсутствуют в текущей версии будут удалены, "
        "а данные в базе будут полностью переписаны - это не затронет функционал текущих заданий, "
        "пользователи все равно смогут их закончить или они отменятся сами если истечет срок"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="admin_confirm_sync_db_from_sheet")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    
    await callback.message.edit_text(message_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_confirm_sync_db_from_sheet", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_sync_db_from_sheet_callback(callback: CallbackQuery):
    from database.database import SessionLocal
    from database.models import GoogleTableClone
    from utils.googleapi import GoogleAPIClient
    
    # Читаем ID файла из конфига
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    google_sheet_file_id = config.get("google_sheet_file_id", "")
    
    if not google_sheet_file_id:
        await callback.message.answer("❌ ID файла Google Sheets не установлен")
        return
    
    # Получаем данные из Google Sheets
    google_client = GoogleAPIClient()
    sheet_data = google_client.get_sheet_data(google_sheet_file_id)
    
    if not sheet_data:
        await callback.message.answer("❌ Не удалось получить данные из Google Sheets")
        return
    
    # Синхронизируем базу данных
    db = SessionLocal()
    try:
        result = GoogleTableClone.sync_from_google_sheet(db, sheet_data)
        
        if result["success"]:
            # Формируем детальное сообщение
            message_text = (
                f"✅ Синхронизация завершена успешно!\n\n"
                f"📊 Статистика:\n"
                f"• Добавлено новых каналов: {result['added']}\n"
                f"• Удалено каналов: {result['deleted']}\n"
                f"• Защищено от удаления: {result['protected']}\n"
                f"• Всего обработано из таблицы: {len(sheet_data)}"
            )
            
            # Добавляем предупреждение о защищенных каналах
            if result['protected'] > 0:
                message_text += (
                    f"\n\n⚠️ <b>Внимание!</b>\n"
                    f"Защищено {result['protected']} каналов, которые сейчас в работе (now_taken=1).\n"
                    f"Они не были удалены для сохранения активных заданий.\n\n"
                    f"💡 <b>Рекомендация:</b> Повторите синхронизацию через сутки, "
                    f"когда эти каналы будут доработаны или просрочены."
                )
            
            await callback.message.answer(message_text, reply_markup=admin_additional_settings(), parse_mode='HTML')
        else:
            await callback.message.answer(f"❌ Ошибка при синхронизации базы данных: {result['error']}", reply_markup=admin_additional_settings())
    finally:
        db.close()

@additional_settings_router.callback_query(F.data == "admin_sync_sheet_from_db", F.from_user.id.in_(ADMIN_IDS))
async def admin_sync_sheet_from_db_callback(callback: CallbackQuery):
    message_text = (
        "Данное действие относительно безопасно и нужно для того чтобы импортировать в гугл таблицу данные о статистике, "
        "ни одна ссылка не будет удаляться или изменяться, просто подставятся статистические значения в столбцы F,G и H, "
        "если на какие-то каналы значения не подставились, значит этих каналов нет в БД, "
        "и нужно выполнить синхронизацию обратную этой"
    )
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Начать", callback_data="admin_confirm_sync_sheet_from_db")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    
    await callback.message.edit_text(message_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_confirm_sync_sheet_from_db", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_sync_sheet_from_db_callback(callback: CallbackQuery):
    from database.database import SessionLocal
    from database.models import GoogleTableClone
    from utils.googleapi import GoogleAPIClient
    
    # Читаем ID файла из конфига
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    google_sheet_file_id = config.get("google_sheet_file_id", "")
    
    if not google_sheet_file_id:
        await callback.message.answer("❌ ID файла Google Sheets не установлен")
        return
    
    # Получаем данные статистики из БД
    db = SessionLocal()
    try:
        db_data = GoogleTableClone.get_statistics_data(db)
        
        if not db_data:
            await callback.message.answer("❌ Нет данных в базе для синхронизации")
            return
        
        # Обновляем статистику в Google Sheets
        google_client = GoogleAPIClient()
        updated_count = google_client.update_sheet_statistics(google_sheet_file_id, db_data)
        
        if updated_count is not None:
            await callback.message.answer(f"✅ Статистика обновлена! Обновлено {updated_count} записей в Google Sheets", reply_markup=admin_additional_settings())
        else:
            await callback.message.answer("❌ Ошибка при обновлении статистики в Google Sheets", reply_markup=admin_additional_settings())
    finally:
        db.close()

@additional_settings_router.callback_query(F.data == "admin_prompt", F.from_user.id.in_(ADMIN_IDS))
async def admin_prompt_callback(callback: CallbackQuery):
    # Читаем JSON файл
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    base_prompt = config.get("base_prompt", "")
    
    if base_prompt:
        # Ограничиваем длину промпта для отображения
        display_prompt = base_prompt[:200] + "..." if len(base_prompt) > 200 else base_prompt
        message_text = f"🤖 Управление промптом\n\n📝 Текущий промпт:\n{display_prompt}"
    else:
        message_text = "🤖 Управление промптом\n\nПромпт не установлен"
    
    # Создаем клавиатуру с кнопкой "Изменить промпт"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Изменить промпт", callback_data="admin_change_prompt")],
        [InlineKeyboardButton(text="🔙 В предыдущее меню", callback_data="admin_additional_settings")]
    ])
    
    await callback.message.edit_text(message_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_change_prompt", F.from_user.id.in_(ADMIN_IDS))
async def admin_change_prompt_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminSetNewPrompt.waiting_for_prompt)
    await callback.message.answer("Введите новый промпт:")

@additional_settings_router.message(StateFilter(AdminSetNewPrompt.waiting_for_prompt), F.from_user.id.in_(ADMIN_IDS))
async def admin_prompt_text_handler(message: Message, state: FSMContext):
    new_prompt = message.text.strip()
    
    if not new_prompt:
        await message.answer("Промпт не может быть пустым. Введите новый промпт:")
        return
    
    # Сохраняем новый промпт в state для подтверждения
    await state.update_data(new_prompt=new_prompt)
    
    # Ограничиваем длину промпта для отображения
    display_prompt = new_prompt[:200] + "..." if len(new_prompt) > 200 else new_prompt
    
    # Показываем новый промпт для подтверждения
    confirm_text = f"Подтвердите изменения промпта:\n\n{display_prompt}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить изменения", callback_data="admin_confirm_prompt")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    await message.answer(confirm_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_attach_google_sheet", F.from_user.id.in_(ADMIN_IDS))
async def admin_attach_google_sheet_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminAttachNewSheet.waiting_for_file_name)
    
    # Получаем список Google Sheets через API
    google_client = GoogleAPIClient()
    files = google_client.get_google_sheets_list()
    
    if not files:
        await callback.message.answer("Ошибка получения списка файлов Google Sheets или файлы не найдены")
        return
    
    # Формируем список файлов
    files_text = "Вот список доступных вашему сервисному аккаунту гугл таблиц:\n\n"
    for file in files:
        files_text += f"📄 {file['name']}\nID: {file['id']}\n\n"
    
    files_text += "Скопируйте и введите новый корректный file_id для изменения настроек"
    
    await callback.message.answer(files_text)

@additional_settings_router.message(StateFilter(AdminAttachNewSheet.waiting_for_file_name), F.from_user.id.in_(ADMIN_IDS))
async def admin_file_id_handler(message: Message, state: FSMContext):
    file_id = message.text.strip()
    
    # Проверяем file_id через Google API
    google_client = GoogleAPIClient()
    file_info = google_client.get_file_info(file_id)
    
    if not file_info:
        await message.answer("По вашему ID не найдено таблицы - проверьте корректность ввода, для выхода в главное меню 👉/start👈")
        return
    
    # Сохраняем данные файла в state для подтверждения
    await state.update_data(
        file_id=file_info['id'],
        file_name=file_info['name']
    )
    
    # Показываем информацию о файле для подтверждения
    confirm_text = f"Подтвердите изменение таблицы на \"{file_info['name']}\" - {file_info['id']}"
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="admin_confirm_google_sheet")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    await message.answer(confirm_text, reply_markup=keyboard)

@additional_settings_router.callback_query(F.data == "admin_confirm_google_sheet", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_google_sheet_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    
    # Читаем текущий JSON файл
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    # Обновляем значение google_sheet_file_id
    config["google_sheet_file_id"] = data['file_id']
    
    # Записываем обновленный JSON файл
    with open("additional_config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    
    await state.clear()
    await callback.message.answer(f"Таблица \"{data['file_name']}\" успешно прикреплена к настройкам", reply_markup=admin_additional_settings())

@additional_settings_router.callback_query(F.data == "admin_confirm_prompt", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_prompt_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    
    # Читаем текущий JSON файл
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    
    # Обновляем значение base_prompt
    config["base_prompt"] = data['new_prompt']
    
    # Записываем обновленный JSON файл
    with open("additional_config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    
    await state.clear()
    await callback.message.answer("Промпт успешно обновлен", reply_markup=admin_additional_settings())

@additional_settings_router.callback_query(F.data == "admin_constants", F.from_user.id.in_(ADMIN_IDS))
async def admin_constants_callback(callback: CallbackQuery):
    """Обработчик кнопки управления константами"""
    try:
        # Загружаем конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Фильтруем только числовые значения
        numeric_constants = {}
        for key, value in config.items():
            if isinstance(value, int):
                numeric_constants[key] = value
        
        if not numeric_constants:
            await callback.message.answer("В конфигурации нет числовых констант для изменения")
            return
        
        # Формируем сообщение
        message_text = "🔢 <b>Управление константами</b>\n\nВыберите константу которую хотите поменять, рядом с кнопкой указано текущее значение константы."
        
        # Создаем динамическую клавиатуру
        keyboard_buttons = []
        for key, value in numeric_constants.items():
            keyboard_buttons.append([
                InlineKeyboardButton(
                    text=f"{key} : {value}", 
                    callback_data=f"edit_{key}"
                )
            ])
        
        # Добавляем кнопку возврата
        keyboard_buttons.append([
            InlineKeyboardButton(text="🔙 Вернуться в меню", callback_data="admin_additional_settings")
        ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        await callback.message.answer(message_text, reply_markup=keyboard)
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке констант: {e}")
        await callback.answer()

@additional_settings_router.callback_query(F.data.startswith("edit_"), F.from_user.id.in_(ADMIN_IDS))
async def edit_constant_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик начала редактирования константы"""
    try:
        # Извлекаем ключ из callback_data
        key = callback.data.replace("edit_", "")
        
        # Сохраняем ключ в состоянии
        await state.update_data(constant_key=key)
        
        # Переходим в состояние ожидания нового значения
        await state.set_state(AdminEditConstant.waiting_for_new_value)
        
        # Отправляем сообщение с инструкцией
        message_text = f"🔢 <b>Редактирование константы</b>\n\nВведите новое целое число для константы <b>{key}</b>"
        
        await callback.message.answer(message_text)
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"Ошибка при начале редактирования: {e}")
        await callback.answer()

@additional_settings_router.message(StateFilter(AdminEditConstant.waiting_for_new_value), F.from_user.id.in_(ADMIN_IDS))
async def process_constant_value(message: Message, state: FSMContext):
    """Обработчик ввода нового значения константы"""
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        key = data.get('constant_key')
        
        if not key:
            await message.answer("Ошибка: данные сессии утеряны")
            await state.clear()
            return
        
        # Валидируем введенное значение
        try:
            new_value = int(message.text.strip())
        except ValueError:
            await message.answer(
                f"❌ <b>Ошибка валидации</b>\n\n"
                f"Введенное значение не является целым числом.\n"
                f"Пожалуйста, введите целое число или используйте команду /start для выхода в главное меню."
            )
            return
        
        # Загружаем конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Обновляем значение
        old_value = config.get(key, "неизвестно")
        config[key] = new_value
        
        # Сохраняем обновленную конфигурацию
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # Уведомляем администратора об успешном изменении
        success_message = (
            f"✅ <b>Константа успешно изменена!</b>\n\n"
            f"🔑 <b>{key}</b> - теперь = <b>{new_value}</b>\n"
            f"📊 Предыдущее значение: {old_value}"
        )
        
        await message.answer(success_message, reply_markup=admin_additional_settings())
        
        # Очищаем состояние
        await state.clear()
        
    except Exception as e:
        await message.answer(f"Ошибка при изменении константы: {e}")
        await state.clear()

@additional_settings_router.callback_query(F.data == "admin_help_message", F.from_user.id.in_(ADMIN_IDS))
async def admin_help_message_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик кнопки управления справочным сообщением"""
    try:
        # Загружаем текущую конфигурацию справки
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        help_messages = config.get('user_help_message', {})
        
        # Проверяем, является ли user_help_message словарем (новая структура)
        if isinstance(help_messages, dict):
            # Новая структура - показываем разделы
            message_text = (
                "📝 <b>Управление справочными сообщениями</b>\n\n"
                "Выберите раздел справки для редактирования:"
            )
            
            await callback.message.edit_text(message_text, reply_markup=help_sections_keyboard())
        else:
            # Старая структура - показываем текущее сообщение и запрашиваем новое
            current_help_message = help_messages if help_messages else 'Плейсхолдер'
            
            message_text = (
                f"📝 <b>Управление справочным сообщением</b>\n\n"
                f"📋 <b>Текущее сообщение справки:</b>\n"
                f"{current_help_message}\n\n"
                f"✏️ <b>Введите новое справочное сообщение:</b>\n"
                f"(Можно использовать HTML теги для форматирования)"
            )
            
            # Переходим в состояние ожидания нового сообщения
            await state.set_state(AdminEditHelpMessage.waiting_for_help_message)
            
            await callback.message.answer(message_text)
        
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке справочного сообщения: {e}")
        await callback.answer()

# Обработчики для редактирования разделов справки
@additional_settings_router.callback_query(F.data.startswith("help_edit_"), F.from_user.id.in_(ADMIN_IDS))
async def edit_help_section_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора раздела справки для редактирования"""
    try:
        # Извлекаем название раздела из callback_data
        section = callback.data.replace("help_edit_", "")
        
        # Загружаем текущую конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        help_messages = config.get('user_help_message', {})
        current_text = help_messages.get(section, "Раздел не найден")
        
        # Сохраняем название раздела в состоянии
        await state.update_data(section=section)
        
        # Показываем текущий текст раздела и запрашиваем новый
        section_names = {
            "start": "🚀 Начало работы",
            "profile": "👤 Мой профиль", 
            "tasks": "📋 Работа с задачами",
            "reports": "📝 Сдача отчётов",
            "statuses": "📊 Статусы заданий",
            "rules": "⚠️ Правила и ограничения",
            "tips": "💡 Полезные советы"
        }
        
        section_name = section_names.get(section, section)
        
        message_text = (
            f"📝 <b>Редактирование раздела: {section_name}</b>\n\n"
            f"📋 <b>Текущий текст:</b>\n"
            f"{current_text}\n\n"
            f"✏️ <b>Введите новый текст для этого раздела:</b>\n"
            f"(Можно использовать HTML теги для форматирования)"
        )
        
        # Переходим в состояние ожидания редактирования раздела
        await state.set_state(AdminEditHelpMessage.waiting_for_section_edit)
        
        await callback.message.edit_text(message_text)
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"Ошибка при загрузке раздела справки: {e}")
        await callback.answer()

@additional_settings_router.message(StateFilter(AdminEditHelpMessage.waiting_for_section_edit), F.from_user.id.in_(ADMIN_IDS))
async def process_section_edit(message: Message, state: FSMContext):
    """Обработчик ввода нового текста для раздела справки"""
    try:
        # Получаем новый текст
        new_text = message.text.strip()
        
        if not new_text:
            await message.answer("❌ Текст не может быть пустым. Попробуйте еще раз.")
            return
        
        # Получаем данные из состояния
        data = await state.get_data()
        section = data.get('section')
        
        if not section:
            await message.answer("❌ Ошибка: данные сессии утеряны.")
            await state.clear()
            return
        
        # Загружаем конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Инициализируем user_help_message как словарь, если это не так
        if not isinstance(config.get('user_help_message'), dict):
            config['user_help_message'] = {}
        
        # Сохраняем старое значение для отображения
        old_text = config['user_help_message'].get(section, "Раздел не найден")
        
        # Обновляем значение
        config['user_help_message'][section] = new_text
        
        # Сохраняем обновленную конфигурацию
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # Уведомляем администратора об успешном изменении
        section_names = {
            "start": "🚀 Начало работы",
            "profile": "👤 Мой профиль", 
            "tasks": "📋 Работа с задачами",
            "reports": "📝 Сдача отчётов",
            "statuses": "📊 Статусы заданий",
            "rules": "⚠️ Правила и ограничения",
            "tips": "💡 Полезные советы"
        }
        
        section_name = section_names.get(section, section)
        
        success_message = (
            f"✅ <b>Раздел '{section_name}' успешно обновлен!</b>\n\n"
            f"📝 <b>Новый текст:</b>\n"
            f"{new_text}\n\n"
            f"📊 <b>Предыдущий текст:</b>\n"
            f"{old_text}"
        )
        
        await message.answer(success_message, reply_markup=help_sections_keyboard())
        
        # Очищаем состояние
        await state.clear()
        
    except Exception as e:
        await message.answer(f"Ошибка при изменении раздела справки: {e}")
        await state.clear()

@additional_settings_router.message(StateFilter(AdminEditHelpMessage.waiting_for_help_message), F.from_user.id.in_(ADMIN_IDS))
async def process_help_message(message: Message, state: FSMContext):
    """Обработчик ввода нового справочного сообщения"""
    try:
        # Получаем новое сообщение
        new_help_message = message.text.strip()
        
        if not new_help_message:
            await message.answer("❌ Сообщение не может быть пустым. Попробуйте еще раз.")
            return
        
        # Загружаем конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Сохраняем старое значение для отображения
        old_help_message = config.get('user_help_message', 'Плейсхолдер')
        
        # Обновляем значение
        config['user_help_message'] = new_help_message
        
        # Сохраняем обновленную конфигурацию
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        
        # Уведомляем администратора об успешном изменении
        success_message = (
            f"✅ <b>Справочное сообщение успешно обновлено!</b>\n\n"
            f"📝 <b>Новое сообщение:</b>\n"
            f"{new_help_message}\n\n"
            f"📊 <b>Предыдущее сообщение:</b>\n"
            f"{old_help_message}"
        )
        
        await message.answer(success_message, reply_markup=admin_additional_settings())
        
        # Очищаем состояние
        await state.clear()
        
    except Exception as e:
        await message.answer(f"Ошибка при изменении справочного сообщения: {e}")
        await state.clear()

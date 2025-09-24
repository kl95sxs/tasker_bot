from aiogram import Router, F
from aiogram.types import CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import json
import re
from datetime import datetime
from database.database import SessionLocal
from database.models import Task, GoogleTableClone, OurPost, Subtask, User, Category, OurChannel
from .user_keyboards import *

# Функции для создания клавиатур с пагинацией
def create_paginated_keyboard(items, page=0, items_per_page=10, callback_prefix="", show_page_info=True):
    """Создает клавиатуру с пагинацией"""
    total_pages = (len(items) + items_per_page - 1) // items_per_page
    start_idx = page * items_per_page
    end_idx = min(start_idx + items_per_page, len(items))
    
    keyboard_buttons = []
    
    # Добавляем кнопки элементов
    for i in range(start_idx, end_idx):
        item = items[i]
        
        # Определяем текст кнопки
        if hasattr(item, 'name'):  # Для категорий
            button_text = item.name[:40] + "..." if len(item.name or "") > 40 else (item.name or "Без названия")
            item_id = item.category_id
        elif hasattr(item, 'title'):  # Для каналов
            button_text = item.title[:40] + "..." if len(item.title or "") > 40 else (item.title or "Без названия")
            item_id = item.channel_telegram_id
        else:
            button_text = str(item)[:40] + "..." if len(str(item)) > 40 else str(item)
            item_id = i
        
        keyboard_buttons.append([InlineKeyboardButton(
            text=button_text,
            callback_data=f"{callback_prefix}_{item_id}"
        )])
    
    # Добавляем навигацию по страницам
    if total_pages > 1:
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"page_{page-1}"))
        
        if show_page_info:
            nav_buttons.append(InlineKeyboardButton(text=f"{page+1}/{total_pages}", callback_data="noop"))
        
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"page_{page+1}"))
        
        if nav_buttons:
            keyboard_buttons.append(nav_buttons)
    
    return InlineKeyboardMarkup(inline_keyboard=keyboard_buttons), total_pages

# FSM состояния для создания отчета
class UserMakeReport(StatesGroup):
    waiting_for_subtask_id = State()
    waiting_for_report_type = State()
    waiting_for_confirmation_failed_report = State()
    waiting_for_link = State()
    waiting_for_posting_decision = State()
    waiting_for_success_confirmation_step = State()
    waiting_for_post = State()
    waiting_for_category_selection = State()
    waiting_for_channel_selection = State()

report_router = Router()

@report_router.callback_query(F.data == "user_submit_report")
async def user_submit_report_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        user_id = callback.from_user.id
        
        # Получаем все подзадачи пользователя
        all_subtasks = Subtask.get_user_subtasks(db, user_id)
        
        # Фильтруем только задачи в работе (status=1)
        subtasks = [subtask for subtask in all_subtasks if subtask.status == 1]
        
        if not subtasks:
            await callback.message.edit_text("У вас нет активных заданий для сдачи отчета", reply_markup=user_tasks_menu())
            return
        
        # Получаем связанную задачу для расчета времени из первой подзадачи
        task = None
        if subtasks:
            task = subtasks[0].get_related_task(db)
        
        # Формируем список подзадач
        message_text = "Ваши задания для сдачи отчета:\n\n"
        
        # Добавляем информацию об оставшемся времени
        if task:
            remaining_time = task.get_remaining_time()
            if remaining_time and remaining_time != "00:00":
                message_text += f"⏰ Осталось времени, чтобы опубликовать отчеты: {remaining_time}\n\n"
        
        for subtask in subtasks:
            message_text += f"ID={subtask.subtask_id} | целевой канал = @{subtask.channel_username} | {subtask.created_at.strftime('%d.%m.%Y %H:%M')}\n"
        
        message_text += "\nВведите ID задачи, по которой вы хотели бы сдать отчет:"
        
        await callback.message.edit_text(message_text)
        await state.set_state(UserMakeReport.waiting_for_subtask_id)
        
    finally:
        db.close()

@report_router.message(StateFilter(UserMakeReport.waiting_for_subtask_id))
async def process_subtask_id(message: Message, state: FSMContext):
    db = SessionLocal()
    try:
        user_id = message.from_user.id
        
        # Валидируем введенный текст на целое число
        try:
            subtask_id = int(message.text)
        except ValueError:
            await message.answer("❌ Пожалуйста, введите корректный ID задачи (целое число)")
            return
        
        # Проверяем, что подзадача существует и принадлежит пользователю
        subtask = Subtask.validate_user_subtask(db, subtask_id, user_id)
        
        if not subtask:
            await message.answer("❌ Задача с таким ID не найдена или уже обработана")
            return
        
        # Сохраняем subtask_id в state.data
        await state.update_data(subtask_id=subtask_id)
        
        # Формируем сообщение с информацией о выбранной задаче
        message_text = (
            f"Вы выбрали задачу: ID - {subtask_id} | целевой канал = @{subtask.channel_username}.\n\n"
            "Выберите кнопкой результат вашей работы:\n"
            "• Если администрация целевого канала согласилась на публикацию нашего поста, то следующим шагом будет запрошена ссылка на этот пост.\n"
            "• Если вы договорились о взаимном обмене постами, то после публикации ссылки на наш пост в целевом канале у вас будет возможность отправить в наш канал взаимную публикацию прямо через этого бота."
        )
        
        await message.answer(message_text, reply_markup=report_type_selection_menu(), disable_web_page_preview=True)
        await state.set_state(UserMakeReport.waiting_for_report_type)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "report_failure", StateFilter(UserMakeReport.waiting_for_report_type))
async def report_failure_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        
        if not subtask_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу для отображения информации
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Формируем сообщение подтверждения
        message_text = (
            f"Подтвердите действие: Вы собираетесь отметить задачу с целевым каналом @{subtask.channel_username} "
            f"как неполненную по причине <b>Отказа</b> администрации целевого канала."
        )
        
        await callback.message.edit_text(message_text, reply_markup=report_confirmation_menu())
        await state.set_state(UserMakeReport.waiting_for_confirmation_failed_report)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "user_cancel_action")
async def user_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Действие отменено", reply_markup=user_main_menu())

@report_router.callback_query(F.data == "confirm_failure", StateFilter(UserMakeReport.waiting_for_confirmation_failed_report))
async def confirm_failure_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        
        if not subtask_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Помечаем подзадачу как неудачную
        subtask.mark_as_failed(db)
        
        # Отправляем подтверждение
        message_text = (
            "Благодарим вас за отчет, отчеты об отказах также очень полезны для нас. "
            "Это лучше чем если задача будет завершена как просроченная"
        )
        
        await callback.message.edit_text(message_text, reply_markup=user_tasks_menu())
        await state.clear()
        
    finally:
        db.close()

@report_router.callback_query(F.data == "report_success", StateFilter(UserMakeReport.waiting_for_report_type))
async def report_success_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        
        if not subtask_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу для отображения информации
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Формируем сообщение с инструкциями
        message_text = (
            f"Введите точную ссылку на наш пост, опубликованный в канале @{subtask.channel_username}. "
            "Внимание ссылка должна быть в формате:\n"
            "https://t.me/целевой-канал/цифровое-id-сообщения\n"
            "Пример: https://t.me/channelName/1254\n\n"
            "Для того чтобы получить ссылку - долгое нажатие на сообщении (или клик ПКМ для desktop версии) - скопировать ссылку 🔗"
        )
        
        await callback.message.edit_text(message_text)
        await state.set_state(UserMakeReport.waiting_for_link)
        
    finally:
        db.close()

@report_router.message(StateFilter(UserMakeReport.waiting_for_link))
async def process_link(message: Message, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        
        if not subtask_id:
            await message.answer("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await message.answer("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Валидируем ссылку
        link = message.text.strip()
        
        # Проверяем формат ссылки
        telegram_link_pattern = r'^https://t\.me/([^/]+)/(\d+)$'
        match = re.match(telegram_link_pattern, link)
        
        if not match:
            await message.answer("❌ Неверный формат ссылки. Используйте формат: https://t.me/channelName/123", disable_web_page_preview=True)
            return
        
        # Извлекаем channel_username из ссылки
        channel_username_from_link = match.group(1)
        
        # Проверяем совпадение с целевым каналом
        if channel_username_from_link != subtask.channel_username:
            await message.answer(f"❌ Ссылка должна быть из канала @{subtask.channel_username}")
            return
        
        # Сохраняем ссылку в state.data
        await state.update_data(executor_post_link=link)
        
        # Формируем сообщение подтверждения
        message_text = (
            f"Для отчета по заданию ID - {subtask_id} | @{subtask.channel_username} принята ссылка <i>{link}</i>\n\n"
            "Выберите кнопкой:"
        )
        
        await message.answer(message_text, reply_markup=posting_decision_menu(), disable_web_page_preview=True)
        await state.set_state(UserMakeReport.waiting_for_posting_decision)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "finish_report", StateFilter(UserMakeReport.waiting_for_posting_decision))
async def finish_report_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        executor_post_link = data.get('executor_post_link')
        
        if not subtask_id or not executor_post_link:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Формируем сообщение подтверждения
        message_text = (
            f"Подтвердите действие: Отметить задачу ID - {subtask_id} | @{subtask.channel_username} - как Успешно выполненную\n\n"
            f"Вы прикрепили ссылку: {executor_post_link}"
        )
        
        await callback.message.edit_text(message_text, reply_markup=success_confirmation_menu(), disable_web_page_preview=True)
        await state.set_state(UserMakeReport.waiting_for_success_confirmation_step)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "back_to_posting_decision", StateFilter(UserMakeReport.waiting_for_success_confirmation_step))
async def back_to_posting_decision_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        executor_post_link = data.get('executor_post_link')
        
        if not subtask_id or not executor_post_link:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Формируем сообщение для возврата
        message_text = (
            f"Для отчета по заданию ID - {subtask_id} | @{subtask.channel_username} принята ссылка <i>{executor_post_link}</i>\n\n"
            "Выберите кнопкой:"
        )
        
        await callback.message.edit_text(message_text, reply_markup=posting_decision_menu(), disable_web_page_preview=True)
        await state.set_state(UserMakeReport.waiting_for_posting_decision)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "confirm_success", StateFilter(UserMakeReport.waiting_for_success_confirmation_step))
async def confirm_success_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        executor_post_link = data.get('executor_post_link')
        
        if not subtask_id or not executor_post_link:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Обновляем статус подзадачи
        subtask.executor_post_url = executor_post_link  # Ссылка исполнителя заданий
        subtask.mark_as_success(db)  # Помечаем как успешную и обновляем счетчики
        
        # Закрываем соединение с базой данных ПЕРЕД запуском Celery задачи
        db.close()
        
        # Планируем проверку отчета
        celery_manager = callback.bot.celery_manager
        celery_manager.schedule_subtask_check(subtask_id, None, executor_post_link)
        
        # Отправляем подтверждение
        message_text = (
            "Благодарим вас за отчёт, задача находится на проверке, это занимает до 12 часов, "
            "наш пост должен быть доступен по опубликованной вами ссылке в течение проверки, "
            "как только проверка будет завершена вы получите уведомление о статусе задания и вознаграждении."
        )
        
        await callback.message.edit_text(message_text, reply_markup=user_tasks_menu())
        await state.clear()
        
    except Exception as e:
        # В случае ошибки все равно закрываем соединение
        db.close()
        raise e

@report_router.callback_query(F.data == "publish_mutual_post", StateFilter(UserMakeReport.waiting_for_posting_decision))
async def publish_mutual_post_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(UserMakeReport.waiting_for_post)
    await state.update_data(post_text=None, post_photo_id=None)
    await callback.message.edit_text(
        "Вы можете отправить сначала изображение или текст для взаимного поста, или сразу изображение с описанием. "
        "В любом порядке как вам удобно. "
        "(Помните что если текст вместе с фото то максимальная длина 1000 символов, а для простого текста 4000 символов)"
    )

@report_router.message(StateFilter(UserMakeReport.waiting_for_post))
async def user_post_form_handler(message: Message, state: FSMContext):
    data = await state.get_data()
    post_text = data.get('post_text')
    post_photo_id = data.get('post_photo_id')
    
    if message.text:
        new_text = message.text
        
        # Валидация длины текста
        if post_photo_id and len(new_text) > 1024:
            await message.answer(f"Ваше сообщение слишком длинное. Напоминаю что для сообщений с фото - максимальная длина 1024 символа, а для простого текстового сообщения 4096 символов. Длина текущего текста {len(new_text)}\nПопробуйте уменьшить текст и пришлите его в новом сообщении")
            return
        elif not post_photo_id and len(new_text) > 4096:
            await message.answer(f"Ваше сообщение слишком длинное. Напоминаю что для сообщений с фото - максимальная длина 1024 символа, а для простого текстового сообщения 4096 символов. Длина текущего текста {len(new_text)}\nПопробуйте уменьшить текст и пришлите его в новом сообщении")
            return
        
        if post_photo_id:
            # Уже есть фото, обновляем текст как caption
            await state.update_data(post_text=new_text)
            await message.answer_photo(photo=post_photo_id, caption=new_text)
            await message.answer("Вот ваш пост, вы можете отправить новый текст или фото на замену, если что-то пошло не так", reply_markup=mutual_post_confirm_menu())
        else:
            # Только текст
            await state.update_data(post_text=new_text)
            await message.answer("Проверьте ваш пост, вы можете добавить к нему изображение, или прислать новый текст на замену этому")
            await message.answer(new_text, reply_markup=mutual_post_confirm_menu())
    
    elif message.photo:
        photo_id = message.photo[-1].file_id
        caption = message.caption or ""
        
        if caption:  # Фото с caption
            await state.update_data(post_photo_id=photo_id, post_text=caption)
            await message.answer_photo(photo=photo_id, caption=caption)
            await message.answer("Вот ваш пост, вы можете отправить фото/текст на замену", reply_markup=mutual_post_confirm_menu())
        else:  # Фото без caption
            if post_text:
                # Уже есть текст, обновляем фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer_photo(photo=photo_id, caption=post_text)
                await message.answer("Вот ваш пост, вы можете прислать новый текст/фото на замену", reply_markup=mutual_post_confirm_menu())
            else:
                # Только фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer_photo(photo=photo_id)
                await message.answer("Вот ваш пост, вы можете прислать текст чтобы прикрепить его к посту, или новое фото на замену", reply_markup=mutual_post_confirm_menu())

@report_router.callback_query(F.data == "select_category_for_mutual_post", StateFilter(UserMakeReport.waiting_for_post))
async def select_category_for_mutual_post_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора категории для взаимного поста"""
    db = SessionLocal()
    try:
        # Получаем все категории
        from database.models import Category
        categories = Category.get_all_categories(db)
        
        if not categories:
            await callback.message.edit_text("❌ Нет доступных категорий каналов", reply_markup=mutual_post_confirm_menu())
            return
        
        # Создаем клавиатуру с категориями
        keyboard, total_pages = create_paginated_keyboard(categories, page=0, callback_prefix="category")
        
        # Добавляем кнопку отмены
        keyboard_buttons = keyboard.inline_keyboard.copy()
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Сохраняем начальную страницу в состоянии
        await state.update_data(category_page=0)
        
        await callback.message.edit_text(
            "Выберите категорию каналов для публикации поста:",
            reply_markup=keyboard
        )
        await state.set_state(UserMakeReport.waiting_for_category_selection)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "select_channel_for_mutual_post", StateFilter(UserMakeReport.waiting_for_post))
async def select_channel_for_mutual_post_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем все каналы
        from database.models import OurChannel
        channels = OurChannel.get_all_channels(db)
        
        if not channels:
            await callback.message.edit_text("❌ Нет доступных каналов для публикации", reply_markup=mutual_post_confirm_menu())
            return
        
        # Создаем динамическую клавиатуру
        keyboard_buttons = []
        for channel in channels:
            # Ограничиваем название до 40 символов
            button_text = channel.title[:40] + "..." if len(channel.title or "") > 40 else (channel.title or "Без названия")
            keyboard_buttons.append([InlineKeyboardButton(
                text=button_text, 
                callback_data=f"channel_{channel.channel_telegram_id}"
            )])
        
        # Добавляем кнопку отмены
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Сначала отправляем текстовое сообщение с кнопками
        await callback.message.answer(
            "Выберите канал куда опубликовать этот пост, помните что для выхода вы всегда можете использовать команду /start",
            reply_markup=keyboard
        )
        await state.set_state(UserMakeReport.waiting_for_channel_selection)
        
    finally:
        db.close()

@report_router.callback_query(F.data.startswith("channel_"), StateFilter(UserMakeReport.waiting_for_channel_selection))
async def channel_selection_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Извлекаем ID канала из callback_data
        channel_id = int(callback.data.split("_")[1])
        
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        post_text = data.get('post_text', '')
        
        if not subtask_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем информацию о выбранном канале
        from database.models import OurChannel
        selected_channel = OurChannel.get_channel(db, channel_id)
        if not selected_channel:
            await callback.message.edit_text("❌ Ошибка: канал не найден", reply_markup=mutual_post_confirm_menu())
            return
        
        # Сохраняем выбранный канал в состоянии
        await state.update_data(selected_channel_id=channel_id)
        
        # Формируем текст поста для отображения (первые 50 символов)
        post_preview = post_text[:50] + "..." if len(post_text) > 50 else post_text
        if not post_preview:
            post_preview = "[Пост с изображением]"
        
        # Формируем сообщение подтверждения
        message_text = (
            f"Подтвердите действие: Отметить задачу ID {subtask_id} | @{subtask.channel_username} как выполненную, "
            f"с публикацией поста\n\n"
            f"📝 {post_preview}\n\n"
            f"в канале {selected_channel.title}\n\n"
            f"В нашем канале пост будет опубликован после подтверждения."
        )
        
        await callback.message.answer(message_text, reply_markup=mutual_post_final_confirm_menu(), disable_web_page_preview=True)
        await state.set_state(UserMakeReport.waiting_for_success_confirmation_step)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "confirm_mutual_post", StateFilter(UserMakeReport.waiting_for_success_confirmation_step))
async def confirm_mutual_post_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        subtask_id = data.get('subtask_id')
        executor_post_link = data.get('executor_post_link')
        post_text = data.get('post_text', '')
        post_photo_id = data.get('post_photo_id')
        selected_channel_id = data.get('selected_channel_id')
        
        if not subtask_id or not executor_post_link or not selected_channel_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем подзадачу
        subtask = Subtask.get_by_id(db, subtask_id)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка: подзадача не найдена", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Получаем информацию о выбранном канале
        from database.models import OurChannel
        selected_channel = OurChannel.get_channel(db, selected_channel_id)
        if not selected_channel:
            await callback.message.edit_text("❌ Ошибка: канал не найден", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Публикуем взаимный пост в выбранном канале
        try:
            if post_photo_id:
                # Публикуем фото с текстом
                sent_message = await callback.bot.send_photo(
                    chat_id=selected_channel.channel_telegram_id,
                    photo=post_photo_id,
                    caption=post_text
                )
            else:
                # Публикуем только текст
                sent_message = await callback.bot.send_message(
                    chat_id=selected_channel.channel_telegram_id,
                    text=post_text
                )
            
            # Получаем ссылку на опубликованный пост
            our_post_link = f"https://t.me/{selected_channel.channel_username}/{sent_message.message_id}"
            
        except Exception as e:
            await callback.message.answer(f"❌ Ошибка при публикации поста: {str(e)}", reply_markup=user_tasks_menu())
            await state.clear()
            return
        
        # Сохраняем название канала до закрытия соединения
        channel_title = selected_channel.title
        
        # Обновляем статус подзадачи
        subtask.executor_post_url = executor_post_link  # Ссылка исполнителя заданий
        subtask.our_post_url = our_post_link  # Ссылка нашего поста
        subtask.mark_as_success(db)  # Помечаем как успешную и обновляем счетчики
        
        # Закрываем соединение с базой данных ПЕРЕД запуском Celery задачи
        db.close()
        
        # Планируем проверку отчета
        celery_manager = callback.bot.celery_manager
        celery_manager.schedule_subtask_check(subtask_id, our_post_link, executor_post_link)
        
        # Отправляем подтверждение
        message_text = (
            "Благодарим вас за отчёт! Задача отмечена как выполненная и находится на проверке.\n\n"
            f"✅ Ваш пост опубликован в канале {channel_title}\n"
            f"🔗 Ссылка на пост: {our_post_link}\n\n"
            "Проверка занимает до 12 часов. Как только проверка будет завершена, вы получите уведомление о статусе задания и вознаграждении."
        )
        
        await callback.message.answer(message_text, reply_markup=user_tasks_menu(), disable_web_page_preview=True)
        await state.clear()
        
    except Exception as e:
        # В случае ошибки все равно закрываем соединение
        db.close()
        raise e

@report_router.callback_query(F.data.startswith("page_"), StateFilter(UserMakeReport.waiting_for_category_selection))
async def category_page_navigation_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        page = int(callback.data.split("_")[1])
        data = await state.get_data()
        
        # Получаем все категории
        categories = Category.get_all_categories(db)
        
        # Создаем клавиатуру с новой страницей
        keyboard, total_pages = create_paginated_keyboard(categories, page=page, callback_prefix="category")
        
        # Добавляем кнопку отмены
        keyboard_buttons = keyboard.inline_keyboard.copy()
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Обновляем страницу в состоянии
        await state.update_data(category_page=page)
        
        await callback.message.edit_text(
            "Выберите категорию каналов для публикации поста:",
            reply_markup=keyboard
        )
        
    finally:
        db.close()

@report_router.callback_query(F.data.startswith("category_"), StateFilter(UserMakeReport.waiting_for_category_selection))
async def category_selection_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора конкретной категории"""
    db = SessionLocal()
    try:
        # Извлекаем ID категории из callback_data
        category_id = int(callback.data.split("_")[1])
        
        # Получаем категорию
        category = Category.get_by_id(db, category_id)
        if not category:
            await callback.message.edit_text("❌ Категория не найдена")
            return
        
        # Получаем каналы из категории
        channels = [c for c in category.our_channels]
        
        if not channels:
            # Создаем клавиатуру для возврата к выбору категорий
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Вернуться к выбору категорий", callback_data="back_to_categories")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")]
            ])
            await callback.message.edit_text(
                f"❌ В категории '{category.name}' нет каналов", 
                reply_markup=keyboard
            )
            return
        
        # Создаем клавиатуру с каналами
        keyboard, total_pages = create_paginated_keyboard(channels, page=0, callback_prefix="channel")
        
        # Добавляем кнопки навигации
        keyboard_buttons = keyboard.inline_keyboard.copy()
        keyboard_buttons.append([InlineKeyboardButton(text="🔙 Вернуться к выбору категорий", callback_data="back_to_categories")])
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Сохраняем выбранную категорию и начальную страницу в состоянии
        await state.update_data(selected_category_id=category_id, channel_page=0)
        
        await callback.message.edit_text(
            f"Выберите канал из категории '{category.name}' для публикации поста:",
            reply_markup=keyboard
        )
        await state.set_state(UserMakeReport.waiting_for_channel_selection)
        
    finally:
        db.close()

@report_router.callback_query(F.data.startswith("page_"), StateFilter(UserMakeReport.waiting_for_channel_selection))
async def channel_page_navigation_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        page = int(callback.data.split("_")[1])
        data = await state.get_data()
        category_id = data.get('selected_category_id')
        
        if not category_id:
            await callback.message.edit_text("❌ Ошибка: данные сессии утеряны")
            return
        
        category = Category.get_by_id(db, category_id)
        if not category:
            await callback.message.edit_text("❌ Категория не найдена")
            return
        
        # Получаем каналы из категории
        channels = [c for c in category.our_channels]
        
        if not channels:
            # Создаем клавиатуру для возврата к выбору категорий
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 Вернуться к выбору категорий", callback_data="back_to_categories")],
                [InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")]
            ])
            await callback.message.edit_text(
                f"❌ В категории '{category.name}' нет каналов", 
                reply_markup=keyboard
            )
            return
        
        # Создаем клавиатуру с новой страницей
        keyboard, total_pages = create_paginated_keyboard(channels, page=page, callback_prefix="channel")
        
        # Добавляем кнопки навигации
        keyboard_buttons = keyboard.inline_keyboard.copy()
        keyboard_buttons.append([InlineKeyboardButton(text="🔙 Вернуться к выбору категорий", callback_data="back_to_categories")])
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Обновляем страницу в состоянии
        await state.update_data(channel_page=page)
        
        await callback.message.edit_text(
            f"Выберите канал из категории '{category.name}' для публикации поста:",
            reply_markup=keyboard
        )
        
    finally:
        db.close()

@report_router.callback_query(F.data == "back_to_categories", StateFilter(UserMakeReport.waiting_for_channel_selection))
async def back_to_categories_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем все категории
        categories = Category.get_all_categories(db)
        
        # Создаем клавиатуру с категориями
        keyboard, total_pages = create_paginated_keyboard(categories, page=0, callback_prefix="category")
        
        # Добавляем кнопку отмены
        keyboard_buttons = keyboard.inline_keyboard.copy()
        keyboard_buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")])
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Сбрасываем данные о выбранной категории
        await state.update_data(category_page=0, selected_category_id=None, channel_page=0)
        
        await callback.message.edit_text(
            "Выберите категорию каналов для публикации поста:",
            reply_markup=keyboard
        )
        await state.set_state(UserMakeReport.waiting_for_category_selection)
        
    finally:
        db.close()

@report_router.callback_query(F.data == "noop")
async def noop_callback(callback: CallbackQuery):
    """Обработчик для кнопок, которые ничего не делают (например, номер страницы)"""
    await callback.answer()

@report_router.callback_query(F.data == "user_cancel_action")
async def user_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Действие отменено", reply_markup=user_main_menu())
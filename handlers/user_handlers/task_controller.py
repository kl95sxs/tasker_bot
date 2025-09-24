from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
import json
import re
from datetime import datetime
from database.database import SessionLocal
from database.models import Task, GoogleTableClone, OurPost, Subtask, User
from .user_keyboards import *

task_router = Router()

@task_router.callback_query(F.data == "user_tasks")
async def user_tasks_callback(callback: CallbackQuery):
    # Читаем max_tasks_per_user из конфига
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    max_tasks = config.get("max_tasks_per_user", 10)
    
    message_text = (
        "В этом меню вы можете брать задания и управлять уже взятыми заданиями, "
        "сдача отчета о выполненной работе происходит внутри кнопки \"Мои задания\", "
        "для более детальной справки воспользуйтесь кнопкой \"Справка\" в главном меню. "
        f"В настоящий момент вы не можете взять более {max_tasks} задач в работу."
    )
    
    await callback.message.edit_text(message_text, reply_markup=user_tasks_menu())

@task_router.callback_query(F.data == "user_take_task")
async def user_take_task_callback(callback: CallbackQuery):
    # Читаем конфиг
    with open("additional_config.json", "r", encoding="utf-8") as f:
        config = json.load(f)
    max_tasks = config.get("max_tasks_per_user", 10)
    task_lifetime = config.get("task_lifetime", 24)
    
    db = SessionLocal()
    try:
        user_id = callback.from_user.id
        
        # Проверяем существование активной задачи
        active_task = Task.get_active_task(db, user_id)
        
        # Проверяем лимит подзадач
        if active_task and active_task.subtasks_total >= max_tasks:
            await callback.message.edit_text("❌ Вы уже взяли максимальное количество задач", reply_markup=user_tasks_menu())
            return
        
        # Получаем случайный доступный канал и сразу помечаем как взятый
        channel = GoogleTableClone.get_random_available_channel(db)
        if not channel:
            await callback.message.edit_text("❌ Нет доступных каналов для работы", reply_markup=user_tasks_menu())
            return
        
        # Извлекаем username из ссылки
        channel_username = re.search(r'https://t\.me/(.+)', channel.link)
        channel_username = channel_username.group(1) if channel_username else channel.link
        
        # Создаем новую задачу только если нет активной
        task = active_task
        if not task:
            # Получаем случайный пост
            post = OurPost.get_random_post(db)
            if not post:
                await callback.message.edit_text("❌ Нет доступных постов", reply_markup=user_tasks_menu())
                return
            
            # Создаем новую задачу
            # Получаем celery_manager из бота
            celery_manager = callback.bot.celery_manager
            
            task = Task.create_new_task(db, user_id, post.post_id, task_lifetime, celery_manager, user_id)
            if not task:
                await callback.message.edit_text("❌ Ошибка создания задачи", reply_markup=user_tasks_menu())
                return
        
        # Создаем подзадачу
        subtask = Subtask.create_subtask(db, task.task_id, channel_username)
        if not subtask:
            await callback.message.edit_text("❌ Ошибка создания подзадачи", reply_markup=user_tasks_menu())
            return
        
        # Формируем сообщение в зависимости от того, новая ли это задача
        if not active_task:
            # Сообщение для новой задачи
            message_text = (
                "Вот ваше новое задание: вам нужно договорится с владельцем канала о публикации нашего поста у него в канале. "
                "Вы можете предложить взаимный обмен постами и тогда мы опубликуем их пост в одном или нескольких наших каналах. "
                "Пожалуйста сохраните пост себе отдельно чтобы не потерять, пост должен быть опубликован полностью идентично с сохранением форматирования, "
                "иначе задание не пройдет проверку. Если вы не можете долго связаться с хозяином необходимого канала, то вы можете взять ещё одну подзадачу, "
                f"мы выдадим вам новый канал, НО пост остается прежним, на текущий момент вы можете взять до {max_tasks} каналов в работу одновременно. "
                f"Срок на исполнение задания {task_lifetime} часов, не забудьте вовремя сдать отчет, чтобы получить своё вознаграждение.\n\n"
                f"Целевой канал для публикации поста: <b>{channel.title}</b> ({channel.link}), сам пост будет отправлен ниже"
            )
        else:
            # Сообщение для существующей задачи
            message_text = (
                f"Вот ваше новое задание: опубликовать тот же самый пост, который вы получили ранее в этот канал <b>{channel.title}</b> ({channel.link}). "
                "Если вы потеряли пост, вы можете получить его повторно через кнопку \"Мои задания\""
            )
        
        await callback.message.answer(message_text, disable_web_page_preview=True)
        
        # Отправляем пост только если создавали новую задачу
        if not active_task:
            post = OurPost.get_random_post(db)
            if post:
                if post.photo_id:
                    await callback.message.answer_photo(post.photo_id, caption=post.text)
                else:
                    await callback.message.answer(post.text)
                    
    finally:
        db.close()
        await callback.message.answer("Вы вернулись в меню заданий:", reply_markup=user_tasks_menu())

@task_router.callback_query(F.data == "user_main_menu")
async def user_main_menu_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        user = User.get_by_telegram_id(db, callback.from_user.id)
        username = user.username or "Пользователь" if user else "Пользователь"
        welcome_text = (
            f"🎉 <b>Добро пожаловать, {username}!</b>\n\n"
            f"🤖 Добро пожаловать в нашего бота по <b>обмену рекламными постами</b>! "
            f"У нас можно <b>заработать</b>! 💰\n\n"
            f"📋 Все достаточно просто:\n"
            f"• Чтобы изучить все условия, задай свой вопрос в разделе <b>\"❓ Справка\"</b>\n"
            f"• Для просмотра профиля, баланса и заказа вывода заработанных звёзд используй <b>\"👤 Мой профиль\"</b>\n"
            f"• <b>\"📋 Задачи\"</b> - это раздел где можно брать задания и сдавать отчеты о выполненной работе, "
            f"и само собой получать <b>вознаграждение</b>! ⭐\n\n"
            f"🚀 <b>Начни зарабатывать прямо сейчас!</b>"
        )
        await callback.message.edit_text(welcome_text, reply_markup=user_main_menu())
    finally:
        db.close()

@task_router.callback_query(F.data == "user_my_tasks")
async def user_my_tasks_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        user_id = callback.from_user.id
        
        # Получаем все подзадачи пользователя
        subtasks = Subtask.get_user_subtasks(db, user_id)
        
        if not subtasks:
            await callback.message.edit_text("У вас нет активных заданий", reply_markup=user_tasks_menu())
            return
        
        # Получаем связанную задачу для расчета времени из первой подзадачи
        task = None
        if subtasks:
            task = subtasks[0].get_related_task(db)
        
        # Формируем список подзадач
        message_text = "Ваши задания:\n\n"
        
        # Добавляем информацию об оставшемся времени
        if task:
            remaining_time = task.get_remaining_time()
            if remaining_time and remaining_time != "00:00":
                message_text += f"⏰ Осталось времени, чтобы опубликовать отчеты: {remaining_time}\n\n"
        for subtask in subtasks:
            # Определяем статус
            status_map = {
                1: "В работе",
                2: "На проверке", 
                3: "Отказ",
                4: "Просрочен",
                5: "Выполнен"
            }
            status = status_map.get(subtask.status, "Неизвестно")
            
            message_text += f"ID={subtask.subtask_id} | целевой канал = @{subtask.channel_username} | {status} | {subtask.created_at.strftime('%d.%m.%Y %H:%M')}\n"
        
        await callback.message.edit_text(message_text, reply_markup=user_tasks_menu())
        
    finally:
        db.close()

@task_router.callback_query(F.data == "user_get_post_again")
async def user_get_post_again_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        user_id = callback.from_user.id
        
        # Получаем активную задачу пользователя
        task = Task.get_active_task(db, user_id)
        if not task:
            await callback.message.edit_text("У вас нет активных заданий", reply_markup=user_tasks_menu())
            return
        
        # Получаем пост для задачи
        post = task.get_post(db)
        if not post:
            await callback.message.edit_text("❌ Пост не найден", reply_markup=user_tasks_menu())
            return
        
        # Отправляем пост
        if post.photo_id:
            await callback.message.answer_photo(post.photo_id, caption=post.text)
        else:
            await callback.message.answer(post.text)
        
        # Отправляем подтверждающее сообщение с кнопками
        await callback.message.answer("Вот ваш пост", reply_markup=user_tasks_menu())
        
    finally:
        db.close()

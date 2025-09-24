from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Message
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN_IDS
from .admin_keyboards import admin_stats_menu, admin_main_menu
from database.database import SessionLocal
from database.models import User, Task, Subtask, WithdrawRequest
from datetime import datetime, timedelta
from sqlalchemy import func
import asyncio
import random

# FSM состояния для рассылки
class AdminBroadcast(StatesGroup):
    waiting_for_post = State()

def broadcast_confirm():
    """Клавиатура подтверждения рассылки"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Начать рассылку", callback_data="admin_confirm_broadcast")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    return keyboard

stat_router = Router()

@stat_router.callback_query(F.data == "admin_stats", F.from_user.id.in_(ADMIN_IDS))
async def admin_stats_callback(callback: CallbackQuery):
    """Обработчик кнопки статистики"""
    message_text = (
        "📊 <b>Раздел статистики</b>\n\n"
        "Это раздел статистики, тут также можно сделать рассылку по пользователям данного бота"
    )
    
    await callback.message.edit_text(message_text, reply_markup=admin_stats_menu(), parse_mode='HTML')
    await callback.answer()

@stat_router.callback_query(F.data == "admin_stats_users", F.from_user.id.in_(ADMIN_IDS))
async def admin_stats_users_callback(callback: CallbackQuery):
    """Обработчик статистики пользователей"""
    db = SessionLocal()
    try:
        # Общее количество пользователей
        total_users = db.query(User).count()
        
        # Пользователи за последнюю неделю
        week_ago = datetime.now() - timedelta(days=7)
        users_last_week = db.query(User).filter(User.created_at >= week_ago).count()
        
        # Пользователи за последний месяц
        month_ago = datetime.now() - timedelta(days=30)
        users_last_month = db.query(User).filter(User.created_at >= month_ago).count()
        
        # Пользователи, которые брали задания на этой неделе
        users_with_tasks_this_week = db.query(User).join(Task).filter(
            Task.created_at >= week_ago
        ).distinct().count()
        
        # Топ 10 самых активных пользователей (по количеству успешных подзадач)
        top_users_query = db.query(
            User.telegram_id,
            User.username,
            func.sum(Subtask.status == 5).label('successful_subtasks')
        ).select_from(User).join(Task, User.telegram_id == Task.user_id).join(
            Subtask, Task.task_id == Subtask.task_id
        ).filter(
            Subtask.status == 5  # Статус "Выполнено"
        ).group_by(User.telegram_id, User.username).order_by(
            func.sum(Subtask.status == 5).desc()
        ).limit(10).all()
        
        top_users_text = ""
        for i, (user_id, username, count) in enumerate(top_users_query, 1):
            display_name = f"@{username}" if username else f"ID:{user_id}"
            top_users_text += f"{i}. {display_name} - {count} подзадач\n"
        
        if not top_users_text:
            top_users_text = "Пока нет активных пользователей"
        
        # Общий баланс всех пользователей
        total_balance = db.query(func.sum(User.star_balance)).scalar() or 0
        
        # Формируем сообщение
        message_text = (
            f"👥 <b>Статистика пользователей</b>\n\n"
            f"📊 Зарегистрировано пользователей всего: <b>{total_users}</b>\n"
            f"📈 За последнюю неделю: <b>{users_last_week}</b>\n"
            f"📅 За последний месяц: <b>{users_last_month}</b>\n"
            f"⚡ Пользователей которые брали задания на этой неделе: <b>{users_with_tasks_this_week}</b>\n\n"
            f"🏆 <b>Топ 10 самых активных пользователей:</b>\n{top_users_text}\n"
            f"💰 Всего баланса у всех пользователей: <b>{total_balance} ⭐</b>"
        )
        
        await callback.message.edit_text(message_text, reply_markup=admin_stats_menu(), parse_mode='HTML')
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при получении статистики: {e}")
    finally:
        db.close()

@stat_router.callback_query(F.data == "admin_stats_withdrawals", F.from_user.id.in_(ADMIN_IDS))
async def admin_stats_withdrawals_callback(callback: CallbackQuery):
    """Обработчик статистики заявок на вывод"""
    db = SessionLocal()
    try:
        # Общее количество заявок на выводы
        total_withdrawals = db.query(WithdrawRequest).count()
        
        # Обработано успешно (статус 1)
        successful_withdrawals = db.query(WithdrawRequest).filter(WithdrawRequest.status == 1).count()
        
        # Отказано (статус 2)
        rejected_withdrawals = db.query(WithdrawRequest).filter(WithdrawRequest.status == 2).count()
        
        # Сумма успешных выводов всего
        total_successful_amount = db.query(func.sum(WithdrawRequest.amount)).filter(
            WithdrawRequest.status == 1
        ).scalar() or 0
        
        # Временные границы
        week_ago = datetime.now() - timedelta(days=7)
        month_ago = datetime.now() - timedelta(days=30)
        last_month_start = datetime.now() - timedelta(days=60)
        last_month_end = datetime.now() - timedelta(days=30)
        
        # Выведено успешно за последнюю неделю
        successful_this_week = db.query(func.sum(WithdrawRequest.amount)).filter(
            WithdrawRequest.status == 1,
            WithdrawRequest.processed_at >= week_ago
        ).scalar() or 0
        
        # Выведено успешно за этот месяц
        successful_this_month = db.query(func.sum(WithdrawRequest.amount)).filter(
            WithdrawRequest.status == 1,
            WithdrawRequest.processed_at >= month_ago
        ).scalar() or 0
        
        # Выведено успешно за прошлый месяц
        successful_last_month = db.query(func.sum(WithdrawRequest.amount)).filter(
            WithdrawRequest.status == 1,
            WithdrawRequest.processed_at >= last_month_start,
            WithdrawRequest.processed_at < last_month_end
        ).scalar() or 0
        
        # Топ 5 пользователей с наибольшей суммой выводов за всю историю
        top_users_query = db.query(
            User.telegram_id,
            User.username,
            func.sum(WithdrawRequest.amount).label('total_withdrawn')
        ).join(WithdrawRequest).filter(
            WithdrawRequest.status == 1  # Только успешные выводы
        ).group_by(User.telegram_id, User.username).order_by(
            func.sum(WithdrawRequest.amount).desc()
        ).limit(5).all()
        
        top_users_text = ""
        for i, (user_id, username, amount) in enumerate(top_users_query, 1):
            display_name = f"@{username}" if username else f"ID:{user_id}"
            top_users_text += f"{i}. {display_name} - {amount} ⭐\n"
        
        if not top_users_text:
            top_users_text = "Пока нет пользователей с выводами"
        
        # Формируем сообщение
        message_text = (
            f"💰 <b>Статистика заявок на вывод</b>\n\n"
            f"📊 Всего заявок на выводы в базе: <b>{total_withdrawals}</b>\n"
            f"✅ Обработано успешно: <b>{successful_withdrawals}</b>\n"
            f"❌ Отказано: <b>{rejected_withdrawals}</b>\n\n"
            f"💵 <b>Суммы выводов:</b>\n"
            f"💰 Сумма успешных выводов всего: <b>{total_successful_amount} ⭐</b>\n"
            f"📈 Выведено успешно за последнюю неделю: <b>{successful_this_week} ⭐</b>\n"
            f"📅 Выведено успешно за этот месяц: <b>{successful_this_month} ⭐</b>\n"
            f"📆 Выведено успешно за прошлый месяц: <b>{successful_last_month} ⭐</b>\n\n"
            f"🏆 <b>Топ 5 пользователей с наибольшей суммой выводов:</b>\n{top_users_text}"
        )
        
        await callback.message.edit_text(message_text, reply_markup=admin_stats_menu(), parse_mode='HTML')
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при получении статистики: {e}")
    finally:
        db.close()

@stat_router.callback_query(F.data == "admin_stats_tasks", F.from_user.id.in_(ADMIN_IDS))
async def admin_stats_tasks_callback(callback: CallbackQuery):
    """Обработчик статистики заданий (подзадач)"""
    db = SessionLocal()
    try:
        # Временные границы
        week_ago = datetime.now() - timedelta(days=7)
        month_ago = datetime.now() - timedelta(days=30)
        last_month_start = datetime.now() - timedelta(days=60)
        last_month_end = datetime.now() - timedelta(days=30)
        
        # Сейчас задач в работе (статус 1)
        tasks_in_work = db.query(Subtask).filter(Subtask.status == 1).count()
        
        # Всего взято задач за последние 7 дней
        total_tasks_week = db.query(Subtask).filter(Subtask.created_at >= week_ago).count()
        
        # Всего взято задач в этом месяце
        total_tasks_month = db.query(Subtask).filter(Subtask.created_at >= month_ago).count()
        
        # Статистика за этот месяц
        successful_month = db.query(Subtask).filter(
            Subtask.created_at >= month_ago,
            Subtask.status == 5  # Выполнено
        ).count()
        
        overdue_month = db.query(Subtask).filter(
            Subtask.created_at >= month_ago,
            Subtask.status == 4  # Просрочен
        ).count()
        
        rejected_month = db.query(Subtask).filter(
            Subtask.created_at >= month_ago,
            Subtask.status == 3  # Отказ
        ).count()
        
        failed_verification_month = db.query(Subtask).filter(
            Subtask.created_at >= month_ago,
            Subtask.status == 6  # Проверка провалена
        ).count()
        
        # Вычисляем проценты для этого месяца
        if total_tasks_month > 0:
            successful_month_pct = round((successful_month / total_tasks_month) * 100, 1)
            overdue_month_pct = round((overdue_month / total_tasks_month) * 100, 1)
            rejected_month_pct = round((rejected_month / total_tasks_month) * 100, 1)
            failed_verification_month_pct = round((failed_verification_month / total_tasks_month) * 100, 1)
        else:
            successful_month_pct = overdue_month_pct = rejected_month_pct = failed_verification_month_pct = 0
        
        # Всего взято задач в прошлом месяце
        total_tasks_last_month = db.query(Subtask).filter(
            Subtask.created_at >= last_month_start,
            Subtask.created_at < last_month_end
        ).count()
        
        # Статистика за прошлый месяц
        successful_last_month = db.query(Subtask).filter(
            Subtask.created_at >= last_month_start,
            Subtask.created_at < last_month_end,
            Subtask.status == 5  # Выполнено
        ).count()
        
        overdue_last_month = db.query(Subtask).filter(
            Subtask.created_at >= last_month_start,
            Subtask.created_at < last_month_end,
            Subtask.status == 4  # Просрочен
        ).count()
        
        rejected_last_month = db.query(Subtask).filter(
            Subtask.created_at >= last_month_start,
            Subtask.created_at < last_month_end,
            Subtask.status == 3  # Отказ
        ).count()
        
        failed_verification_last_month = db.query(Subtask).filter(
            Subtask.created_at >= last_month_start,
            Subtask.created_at < last_month_end,
            Subtask.status == 6  # Проверка провалена
        ).count()
        
        # Вычисляем проценты для прошлого месяца
        if total_tasks_last_month > 0:
            successful_last_month_pct = round((successful_last_month / total_tasks_last_month) * 100, 1)
            overdue_last_month_pct = round((overdue_last_month / total_tasks_last_month) * 100, 1)
            rejected_last_month_pct = round((rejected_last_month / total_tasks_last_month) * 100, 1)
            failed_verification_last_month_pct = round((failed_verification_last_month / total_tasks_last_month) * 100, 1)
        else:
            successful_last_month_pct = overdue_last_month_pct = rejected_last_month_pct = failed_verification_last_month_pct = 0
        
        # Формируем сообщение
        message_text = (
            f"📋 <b>Статистика заданий (подзадач)</b>\n\n"
            f"⚡ <b>Текущее состояние:</b>\n"
            f"🔄 Сейчас задач в работе: <b>{tasks_in_work}</b>\n"
            f"📈 Всего взято задач за последние 7 дней: <b>{total_tasks_week}</b>\n\n"
            
            f"📅 <b>Этот месяц ({month_ago.strftime('%d.%m.%Y')} - сейчас):</b>\n"
            f"📊 Всего взято задач в этом месяце: <b>{total_tasks_month}</b>\n"
            f"✅ Успешных: <b>{successful_month}</b> ({successful_month_pct}%)\n"
            f"⏰ Просроченных: <b>{overdue_month}</b> ({overdue_month_pct}%)\n"
            f"❌ Отказов: <b>{rejected_month}</b> ({rejected_month_pct}%)\n"
            f"🔍 Проваленных проверок: <b>{failed_verification_month}</b> ({failed_verification_month_pct}%)\n\n"
            
            f"📆 <b>Прошлый месяц ({last_month_start.strftime('%d.%m.%Y')} - {last_month_end.strftime('%d.%m.%Y')}):</b>\n"
            f"📊 Всего взято задач в прошлом месяце: <b>{total_tasks_last_month}</b>\n"
            f"✅ Успешных: <b>{successful_last_month}</b> ({successful_last_month_pct}%)\n"
            f"⏰ Просроченных: <b>{overdue_last_month}</b> ({overdue_last_month_pct}%)\n"
            f"❌ Отказов: <b>{rejected_last_month}</b> ({rejected_last_month_pct}%)\n"
            f"🔍 Проваленных проверок: <b>{failed_verification_last_month}</b> ({failed_verification_last_month_pct}%)"
        )
        
        await callback.message.edit_text(message_text, reply_markup=admin_stats_menu(), parse_mode='HTML')
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при получении статистики: {e}")
    finally:
        db.close()

@stat_router.callback_query(F.data == "admin_broadcast", F.from_user.id.in_(ADMIN_IDS))
async def admin_broadcast_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик кнопки рассылки"""
    await state.set_state(AdminBroadcast.waiting_for_post)
    await state.update_data(post_text=None, post_photo_id=None)
    await callback.message.edit_text("Пожалуйста отправте нам пост для рассылки.")
    await callback.answer()

@stat_router.message(StateFilter(AdminBroadcast.waiting_for_post), F.from_user.id.in_(ADMIN_IDS))
async def admin_broadcast_form_handler(message: Message, state: FSMContext):
    """Обработчик формирования поста для рассылки"""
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
            await message.answer("Проверьте пост, вы можете отправить новый текст или фото на замену, если что-то пошло не так")
            await message.answer_photo(photo=post_photo_id, caption=new_text, reply_markup=broadcast_confirm())
        else:
            # Только текст
            await state.update_data(post_text=new_text)
            await message.answer("Проверьте ваш пост, вы можете добавить к нему изображение, или прислать новый текст на замену этому")
            await message.answer(new_text, reply_markup=broadcast_confirm())
    
    elif message.photo:
        photo_id = message.photo[-1].file_id
        caption = message.caption or ""
        
        if caption:  # Фото с caption
            await state.update_data(post_photo_id=photo_id, post_text=caption)
            await message.answer("Вот ваш пост: вы можете отправить фото/текст на замену")
            await message.answer_photo(photo=photo_id, caption=caption, reply_markup=broadcast_confirm())
        else:  # Фото без caption
            if post_text:
                # Уже есть текст, обновляем фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer("Вот ваш пост, вы можете прислать новый текст/фото на замену")
                await message.answer_photo(photo=photo_id, caption=post_text, reply_markup=broadcast_confirm())
            else:
                # Только фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer("Вот ваш пост вы можете прислать текст чтобы прикрепить его к посту, или новое фото на замену")
                await message.answer_photo(photo=photo_id, reply_markup=broadcast_confirm())

@stat_router.callback_query(F.data == "admin_confirm_broadcast", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_broadcast_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик подтверждения рассылки"""
    data = await state.get_data()
    post_text = data.get('post_text', '')
    post_photo_id = data.get('post_photo_id')
    
    # Получаем всех пользователей из БД
    db = SessionLocal()
    try:
        users = db.query(User).all()
        total_users = len(users)
        
        if total_users == 0:
            await callback.message.answer("❌ В базе данных нет пользователей для рассылки", reply_markup=admin_stats_menu())
            return
        
        # Отправляем начальное сообщение
        await callback.message.answer(f"📢 Начинаю рассылку для {total_users} пользователей...")
        
        # Статистика
        successful_sends = 0
        failed_sends = 0
        current_count = 0
        
        # Отправляем сообщения с интервалом
        for user in users:
            try:
                if post_photo_id:
                    # Отправляем фото с подписью
                    await callback.bot.send_photo(
                        chat_id=user.telegram_id,
                        photo=post_photo_id,
                        caption=post_text
                    )
                else:
                    # Отправляем текст
                    await callback.bot.send_message(
                        chat_id=user.telegram_id,
                        text=post_text
                    )
                successful_sends += 1
            except Exception as e:
                failed_sends += 1
                # Логируем ошибку (можно добавить в логи)
                print(f"Ошибка отправки пользователю {user.telegram_id}: {e}")
            
            current_count += 1
            
            # Обновляем прогресс каждые 100 пользователей
            if current_count % 100 == 0:
                remaining_users = total_users - current_count
                estimated_time = int(remaining_users * 1.25)  # 1.25 секунды на пользователя
                minutes = estimated_time // 60
                seconds = estimated_time % 60
                
                progress_text = (
                    f"📢 Выполняю рассылку...\n"
                    f"✅ Готово: {current_count}/{total_users} пользователей\n"
                    f"⏱ Примерное время осталось: {minutes}м {seconds}с"
                )
                
                try:
                    await callback.message.answer(progress_text)
                except:
                    pass  # Игнорируем ошибки обновления прогресса
            
            # Случайная задержка от 0.5 до 2 секунд
            delay = random.uniform(0.5, 2.0)
            await asyncio.sleep(delay)
        
        # Финальный отчет
        await state.clear()
        report_text = (
            f"📊 <b>Рассылка завершена!</b>\n\n"
            f"📈 <b>Статистика:</b>\n"
            f"👥 Всего пользователей: <b>{total_users}</b>\n"
            f"✅ Успешно отправлено: <b>{successful_sends}</b>\n"
            f"❌ Ошибок отправки: <b>{failed_sends}</b>\n"
            f"📊 Процент успеха: <b>{(successful_sends/total_users*100):.1f}%</b>"
        )
        
        await callback.message.answer(report_text, reply_markup=admin_stats_menu(), parse_mode='HTML')
        
    except Exception as e:
        await callback.message.answer(f"❌ Ошибка при выполнении рассылки: {e}")
    finally:
        db.close()

@stat_router.callback_query(F.data == "admin_cancel_action", F.from_user.id.in_(ADMIN_IDS))
async def admin_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик отмены действия"""
    await state.clear()
    username = callback.from_user.username or "Администратор"
    await callback.message.answer(f"Вы сбросили действие. Добро пожаловать обратно в главное меню, <b>{username}</b>!", reply_markup=admin_main_menu())

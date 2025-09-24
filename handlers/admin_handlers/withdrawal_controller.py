from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database.database import SessionLocal
from database.models import WithdrawRequest, User
from config import ADMIN_IDS
import json
import os

withdrawal_router = Router()

@withdrawal_router.callback_query(F.data == "admin_withdrawals", F.from_user.id.in_(ADMIN_IDS))
async def admin_withdrawals_callback(callback: CallbackQuery):
    """Обработчик кнопки просмотра заявок на вывод"""
    db = SessionLocal()
    try:
        # Загружаем конфигурацию
        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'additional_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        max_requests = config.get('maximum_requests_per_call', 1)
        
        # Получаем заявки со статусом 0
        pending_requests = WithdrawRequest.get_pending_requests(db, max_requests)
        
        if not pending_requests:
            await callback.message.answer("📋 Нет заявок на вывод, ожидающих обработки")
            return
        
        # Формируем сообщение с заявками
        message_text = "📋 Заявки на вывод, ожидающие обработки:\n\n"
        
        for request in pending_requests:
            user = User.get_by_telegram_id(db, request.user_id)
            username = f"@{user.username}" if user and user.username else "без username"
            
            message_text += (
                f"🆔 ID: {request.request_id}\n"
                f"💰 Сумма: {request.amount} звёзд\n"
                f"👤 Пользователь: {username}\n"
                f"🆔 Telegram ID: {request.user_id}\n"
                f"📅 Создана: {request.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
            )
        
        # Создаем клавиатуру с кнопками для каждой заявки
        keyboard_buttons = []
        for request in pending_requests:
            keyboard_buttons.append([
                InlineKeyboardButton(
                    text=f"✅ Одобрить #{request.request_id}", 
                    callback_data=f"approve_withdrawal_{request.request_id}"
                ),
                InlineKeyboardButton(
                    text=f"❌ Отклонить #{request.request_id}", 
                    callback_data=f"reject_withdrawal_{request.request_id}"
                )
            ])
        
        keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        await callback.message.answer(message_text, reply_markup=keyboard)
        await callback.answer()
        
    except Exception as e:
        await callback.message.answer(f"Ошибка при получении заявок: {e}")
        await callback.answer()
    finally:
        db.close()

@withdrawal_router.callback_query(F.data.startswith("approve_withdrawal_"), F.from_user.id.in_(ADMIN_IDS))
async def approve_withdrawal_callback(callback: CallbackQuery):
    """Обработчик одобрения заявки на вывод"""
    db = SessionLocal()
    try:
        # Извлекаем ID заявки из callback_data
        request_id = int(callback.data.split("_")[-1])
        
        # Получаем заявку
        withdraw_request = WithdrawRequest.get_by_id(db, request_id)
        if not withdraw_request:
            await callback.answer("Заявка не найдена")
            return
        
        # Проверяем, что заявка еще не обработана (страховка от одновременных действий)
        if withdraw_request.status != 0:
            await callback.message.edit_text("❌ Данный запрос уже обработан другим администратором")
            await callback.answer("Заявка уже обработана")
            return
        
        # Одобряем заявку
        withdraw_request.approve(db)
        
        # Обновляем сообщение в чате модераторов
        await callback.message.edit_text("✅ Заявка на вывод обработана, пользователь уже получил уведомление")
        
        # Отправляем уведомление пользователю
        user_message = (
            f"✅ Ваша заявка на вывод #{request_id} обработана!\n\n"
            f"Если вы не получили выплату, обратитесь пожалуйста в службу поддержки /support"
        )
        
        await callback.bot.send_message(
            chat_id=withdraw_request.user_id,
            text=user_message
        )
        
        await callback.answer("Заявка одобрена")
        
    except Exception as e:
        await callback.answer(f"Ошибка: {e}")
    finally:
        db.close()

@withdrawal_router.callback_query(F.data.startswith("reject_withdrawal_"), F.from_user.id.in_(ADMIN_IDS))
async def reject_withdrawal_callback(callback: CallbackQuery):
    """Обработчик отклонения заявки на вывод"""
    db = SessionLocal()
    try:
        # Извлекаем ID заявки из callback_data
        request_id = int(callback.data.split("_")[-1])
        
        # Получаем заявку
        withdraw_request = WithdrawRequest.get_by_id(db, request_id)
        if not withdraw_request:
            await callback.answer("Заявка не найдена")
            return
        
        # Проверяем, что заявка еще не обработана (страховка от одновременных действий)
        if withdraw_request.status != 0:
            await callback.message.edit_text("❌ Данный запрос уже обработан другим администратором")
            await callback.answer("Заявка уже обработана")
            return
        
        # Отклоняем заявку (это также вернет средства пользователю)
        withdraw_request.reject(db)
        
        # Обновляем сообщение в чате модераторов
        await callback.message.edit_text(
            "❌ Заявка отклонена, пользователь получил уведомление, звёзды зачислены ему обратно на баланс"
        )
        
        # Отправляем уведомление пользователю
        user_message = (
            f"❌ Ваша заявка на вывод #{request_id} была отклонена.\n\n"
            f"Чтобы уточнить причину напишите нам в /support\n"
            f"Баланс звёзд вернули вам в профиль"
        )
        
        await callback.bot.send_message(
            chat_id=withdraw_request.user_id,
            text=user_message
        )
        
        await callback.answer("Заявка отклонена")
        
    except Exception as e:
        await callback.answer(f"Ошибка: {e}")
    finally:
        db.close()

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.database import SessionLocal
from database.models import User, WithdrawRequest
from .user_keyboards import user_profile_menu, withdrawal_confirmation_menu
import json
import config

# FSM состояния для заявок на вывод
class UserWithdrawalRequest(StatesGroup):
    waiting_for_summ = State()
    waiting_for_contact = State()
    waiting_for_confirmation = State()

profile_router = Router()

@profile_router.callback_query(F.data == "user_profile")
async def user_profile_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        # Получаем пользователя
        user = User.get_by_telegram_id(db, callback.from_user.id)
        if not user:
            await callback.message.answer("Пользователь не найден")
            return
        
        # Получаем количество активных subtask через метод модели
        active_subtasks_count = user.get_active_subtasks_count(db)
        
        # Формируем сообщение профиля
        profile_text = f"👤 Ваш профиль:\n"
        if user.username:
            profile_text += f"Username: @{user.username}\n"
        profile_text += f"💰 Текущий баланс Stars: {user.star_balance}\n"
        profile_text += f"📋 Активные задания: {active_subtasks_count}"
        
        await callback.message.edit_text(profile_text, reply_markup=user_profile_menu())
    finally:
        db.close()

@profile_router.callback_query(F.data == "user_withdraw_request")
async def user_withdraw_request_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем пользователя
        user = User.get_by_telegram_id(db, callback.from_user.id)
        if not user:
            await callback.message.answer("Пользователь не найден")
            return
        
        # Читаем минимальную сумму для вывода из конфига
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config = json.load(f)
        minimal_withdrawal = config.get("minimal_withdrawal_sum", 15)
        
        # Проверяем баланс
        if user.star_balance < minimal_withdrawal:
            missing_stars = minimal_withdrawal - user.star_balance
            message_text = (
                f"Вы можете заявить на вывод баланс от {minimal_withdrawal} звёзд, "
                f"возвращайтесь когда накопите достаточный баланс. "
                f"Нехватает звёзд = {missing_stars}"
            )
            await callback.message.answer(message_text, reply_markup=user_profile_menu())
        else:
            # Переходим в FSM для ввода суммы
            message_text = f"Пожалуйста введите количество звезд для вывода, минимальное количество {minimal_withdrawal}"
            await callback.message.answer(message_text)
            await state.set_state(UserWithdrawalRequest.waiting_for_summ)
            
    finally:
        db.close()

@profile_router.message(StateFilter(UserWithdrawalRequest.waiting_for_summ))
async def process_withdrawal_amount(message: Message, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем пользователя (проверка уже была на первом этапе)
        user = User.get_by_telegram_id(db, message.from_user.id)
        
        # Читаем конфигурацию
        with open("additional_config.json", "r", encoding="utf-8") as f:
            config = json.load(f)
        minimal_withdrawal = config.get("minimal_withdrawal_sum", 15)
        
        # Валидация 1: проверяем что введено целое число
        try:
            withdrawal_amount = int(message.text.strip())
        except ValueError:
            await message.answer(
                "Пожалуйста, введите корректное целое число. "
                "Для возврата в главное меню просто введите /start"
            )
            return
        
        # Валидация 2: проверяем минимальную сумму
        if withdrawal_amount < minimal_withdrawal:
            await message.answer(
                f"Минимальная сумма для вывода: {minimal_withdrawal} звёзд. "
                "Для возврата в главное меню просто введите /start"
            )
            return
        
        # Валидация 3: проверяем баланс пользователя
        if withdrawal_amount > user.star_balance:
            await message.answer(
                f"У вас недостаточно звёзд на балансе. Ваш баланс: {user.star_balance}. "
                "Для возврата в главное меню просто введите /start"
            )
            return
        
        # Проверяем текущий username пользователя
        current_username = message.from_user.username
        
        if not current_username:
            # Сохраняем сумму в state и запрашиваем контактные данные
            await state.update_data(withdrawal_amount=withdrawal_amount)
            contact_message = (
                "Пока в нашем проекте выводы обрабатываются вручную, поэтому нам важно иметь возможность связаться с вами, "
                "к сожалению у вас не заполнен username поэтому пожалуйста укажите контактные данные в свободной форме текстом, "
                "можете настроить username в настройках телеграм и прислать его, или отправить номер телефона для связи, "
                "для выхода в главное меню /start"
            )
            await message.answer(contact_message)
            await state.set_state(UserWithdrawalRequest.waiting_for_contact)
        else:
            # Username есть, переходим к подтверждению
            await state.update_data(withdrawal_amount=withdrawal_amount, contact_info=f"@{current_username}")
            
            # Показываем подтверждение
            remaining_balance = user.star_balance - withdrawal_amount
            confirmation_text = (
                f"Вы собираетесь создать заявку на вывод звёзд:\n\n"
                f"Ваш текущий баланс: {user.star_balance}\n"
                f"Заявлено к выводу: {withdrawal_amount}\n"
                f"Баланс после подтверждения заявки: {remaining_balance}\n"
                f"Контактные данные: @{current_username}"
            )
            
            keyboard = withdrawal_confirmation_menu()
            
            await message.answer(confirmation_text, reply_markup=keyboard)
            await state.set_state(UserWithdrawalRequest.waiting_for_confirmation)
            
    finally:
        db.close()

@profile_router.message(StateFilter(UserWithdrawalRequest.waiting_for_contact))
async def process_contact_info(message: Message, state: FSMContext):
    db = SessionLocal()
    try:
        # Получаем пользователя (проверка уже была на первом этапе)
        user = User.get_by_telegram_id(db, message.from_user.id)
        
        # Получаем данные из state
        data = await state.get_data()
        withdrawal_amount = data.get('withdrawal_amount')
        
        if not withdrawal_amount:
            await message.answer("Ошибка: данные сессии утеряны")
            await state.clear()
            return
        
        # Сохраняем контактные данные
        contact_info = message.text.strip()
        await state.update_data(contact_info=contact_info)
        
        # Показываем подтверждение
        remaining_balance = user.star_balance - withdrawal_amount
        confirmation_text = (
            f"Вы собираетесь создать заявку на вывод звёзд:\n\n"
            f"Ваш текущий баланс: {user.star_balance}\n"
            f"Заявлено к выводу: {withdrawal_amount}\n"
            f"Баланс после подтверждения заявки: {remaining_balance}\n"
            f"Контактные данные: {contact_info}"
        )
        
        keyboard = withdrawal_confirmation_menu()
        
        await message.answer(confirmation_text, reply_markup=keyboard)
        await state.set_state(UserWithdrawalRequest.waiting_for_confirmation)
        
    finally:
        db.close()

@profile_router.callback_query(F.data == "user_cancel_action")
async def user_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("Действие отменено", reply_markup=user_profile_menu())

@profile_router.callback_query(F.data == "confirm_withdrawal")
async def confirm_withdrawal_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик подтверждения заявки на вывод"""
    db = SessionLocal()
    try:
        # Получаем данные из состояния
        data = await state.get_data()
        withdrawal_amount = data.get('withdrawal_amount')
        contact_info = data.get('contact_info')
        
        if not withdrawal_amount or not contact_info:
            await callback.message.answer("Ошибка: данные сессии утеряны")
            await state.clear()
            return
        
        # Получаем пользователя
        user = User.get_by_telegram_id(db, callback.from_user.id)
        if not user:
            await callback.message.answer("Ошибка: пользователь не найден")
            await state.clear()
            return
        
        # Проверяем баланс еще раз
        if user.star_balance < withdrawal_amount:
            await callback.message.answer("Ошибка: недостаточно средств на балансе")
            await state.clear()
            return
        
        # Создаем заявку на вывод
        withdraw_request = WithdrawRequest.create_withdrawal_request(db, user.telegram_id, withdrawal_amount)
        
        # Получаем ID созданной заявки
        request_id = withdraw_request.request_id
        
        # Уменьшаем баланс пользователя
        user.star_balance -= withdrawal_amount
        db.commit()
        
        # Отправляем уведомление пользователю
        await callback.message.answer(
            f"✅ Заявка на вывод создана!\n\n"
            f"ID заявки: {request_id}\n"
            f"Сумма: {withdrawal_amount} звёзд\n"
            f"Ваш текущий баланс: {user.star_balance} звёзд\n\n"
            f"Заявка будет обработана в течение 24 часов.",
            reply_markup=user_profile_menu()
        )
        
        # Отправляем уведомление в чат модераторов
        moderator_message = (
            f"🔔 Поступила заявка на вывод:\n\n"
            f"ID заявки: {request_id}\n"
            f"Пользователь: @{callback.from_user.username or 'без username'}\n"
            f"Telegram ID: {callback.from_user.id}\n"
            f"Сумма: {withdrawal_amount} звёзд\n"
            f"Контактные данные: {contact_info}\n"
            f"Время создания: {withdraw_request.created_at.strftime('%d.%m.%Y %H:%M')}"
        )
        
        # Создаем клавиатуру для модераторов
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        moderator_keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Отметить как проведенную", callback_data=f"approve_withdrawal_{request_id}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_withdrawal_{request_id}")]
        ])
        
        # Отправляем в чат модераторов
        await callback.bot.send_message(
            chat_id=config.MODERATORS_CHAT_ID,
            text=moderator_message,
            reply_markup=moderator_keyboard
        )
        
        # Очищаем состояние
        await state.clear()
        
    except Exception as e:
        db.rollback()
        await callback.message.answer(f"Ошибка при создании заявки: {e}")
        await state.clear()
    finally:
        db.close()

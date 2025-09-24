from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def user_main_menu():
    """Главное меню пользователя"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Мой профиль", callback_data="user_profile")],
        [InlineKeyboardButton(text="📋 Задачи", callback_data="user_tasks")],
        [InlineKeyboardButton(text="📺 Посмотреть наши каналы", callback_data="user_see_channels")],
        [InlineKeyboardButton(text="❓ Справка", callback_data="user_help")]
    ])
    return keyboard

def user_profile_menu():
    """Меню профиля пользователя"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="user_main_menu")],
        [InlineKeyboardButton(text="💰 Оставить заявку на вывод", callback_data="user_withdraw_request")]
    ])
    return keyboard

def user_tasks_menu():
    """Меню управления задачами пользователя"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📥 Взять задание", callback_data="user_take_task")],
        [InlineKeyboardButton(text="📋 Мои задания", callback_data="user_my_tasks")],
        [InlineKeyboardButton(text="📝 Опубликовать отчет", callback_data="user_submit_report")],
        [InlineKeyboardButton(text="👁 Посмотреть пост для задачи", callback_data="user_get_post_again")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="user_main_menu")]
    ])
    return keyboard


def report_type_selection_menu():
    """Меню выбора типа отчета"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Отчет об успехе", callback_data="report_success")],
        [InlineKeyboardButton(text="❌ Отчет об отказе", callback_data="report_failure")]
    ])
    return keyboard

def report_confirmation_menu():
    """Меню подтверждения отчета об отказе"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить Отказ", callback_data="confirm_failure")],
        [InlineKeyboardButton(text="❌ Отменить действие", callback_data="user_cancel_action")]
    ])
    return keyboard

def posting_decision_menu():
    """Меню выбора действия после ввода ссылки"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Опубликовать взаимный пост", callback_data="publish_mutual_post")],
        [InlineKeyboardButton(text="✅ Завершить отчет", callback_data="finish_report")]
    ])
    return keyboard

def success_confirmation_menu():
    """Меню подтверждения успешного отчета"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_success")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="user_cancel_action")],
        [InlineKeyboardButton(text="🔙 Вернуться на шаг назад", callback_data="back_to_posting_decision")]
    ])
    return keyboard

def mutual_post_confirm_menu():
    """Меню подтверждения взаимного поста"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Выбрать канал для публикации", callback_data="select_category_for_mutual_post")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="user_cancel_action")]
    ])
    return keyboard

def mutual_post_final_confirm_menu():
    """Меню финального подтверждения взаимного поста"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_mutual_post")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="user_cancel_action")]
    ])
    return keyboard

def withdrawal_confirmation_menu():
    """Меню подтверждения заявки на вывод"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_withdrawal")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="user_cancel_action")]
    ])
    return keyboard
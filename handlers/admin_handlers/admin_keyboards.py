from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def admin_main_menu():
    """Главное меню админ-панели"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Управление постами", callback_data="admin_posts")],
        [InlineKeyboardButton(text="📺 Управление каналами", callback_data="admin_channels")],
        [InlineKeyboardButton(text="⚙️ Доп. настройки", callback_data="admin_additional_settings")],
        [InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="💰 Заявки на выплаты", callback_data="admin_withdrawals")]
    ])
    return keyboard

def admin_post_settings():
    """Меню управления постами"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить пост", callback_data="admin_add_post")],
        [InlineKeyboardButton(text="📋 Список постов", callback_data="admin_list_posts")],
        [InlineKeyboardButton(text="🗑 Удалить пост", callback_data="admin_delete_post")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="admin_main_menu")]
    ])
    return keyboard

def post_confirm():
    """Клавиатура подтверждения поста"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Добавить в базу", callback_data="admin_confirm_post")],
        [InlineKeyboardButton(text="❌ Отклонить", callback_data="admin_cancel_action")]
    ])
    return keyboard

def delete_confirm():
    """Клавиатура подтверждения удаления"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗑 Подтвердить удаление", callback_data="admin_confirm_delete")],
        [InlineKeyboardButton(text="❌ Отклонить действие", callback_data="admin_cancel_action")]
    ])
    return keyboard

def post_list_actions():
    """Клавиатура для действий со списком постов"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👁 Посмотреть пост полностью", callback_data="admin_view_post_detail")],
        [InlineKeyboardButton(text="🔙 Вернуться в предыдущее меню", callback_data="admin_posts")]
    ])
    return keyboard

def back_to_main_menu():
    """Клавиатура возврата в главное меню"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="admin_main_menu")]
    ])
    return keyboard

def admin_channel_settings():
    """Меню управления каналами"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить канал", callback_data="admin_add_channel")],
        [InlineKeyboardButton(text="📋 Список каналов", callback_data="admin_list_channels")],
        [InlineKeyboardButton(text="🗑 Удалить канал", callback_data="admin_delete_channel")],
        [InlineKeyboardButton(text="🏷 Управление категориями", callback_data="admin_categories")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="admin_main_menu")]
    ])
    return keyboard

def admin_category_settings():
    """Меню управления категориями"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить категорию", callback_data="admin_add_category")],
        [InlineKeyboardButton(text="📋 Список категорий", callback_data="admin_list_categories")],
        [InlineKeyboardButton(text="🗑 Удалить категорию", callback_data="admin_delete_category")],
        [InlineKeyboardButton(text="🔙 Вернуться к каналам", callback_data="admin_channels")]
    ])
    return keyboard

def admin_additional_settings():
    """Меню дополнительных настроек"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🤖 Управление промптом", callback_data="admin_prompt")],
        [InlineKeyboardButton(text="📊 Управление Гугл-таблицей", callback_data="admin_google_sheet")],
        [InlineKeyboardButton(text="🔢 Управление константами", callback_data="admin_constants")],
        [InlineKeyboardButton(text="📝 Управление справочным сообщением", callback_data="admin_help_message")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="admin_main_menu")]
    ])
    return keyboard

def admin_stats_menu():
    """Меню статистики"""
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Статистика пользователи и балансы", callback_data="admin_stats_users")],
        [InlineKeyboardButton(text="💰 Статистика заявок на вывод", callback_data="admin_stats_withdrawals")],
        [InlineKeyboardButton(text="📋 Статистика заданий", callback_data="admin_stats_tasks")],
        [InlineKeyboardButton(text="📢 Сделать рассылку", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="🔙 Вернуться в главное меню", callback_data="admin_main_menu")]
    ])
    return keyboard
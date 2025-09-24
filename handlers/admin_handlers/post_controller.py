from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import ADMIN_IDS
from .admin_keyboards import admin_post_settings, post_confirm, post_list_actions, back_to_main_menu, delete_confirm, admin_main_menu
from database.database import SessionLocal
from database.models import OurPost

# FSM состояния для управления постами
class AdminAddPost(StatesGroup):
    waiting_for_post = State()

class AdminListPost(StatesGroup):
    waiting_for_id = State()

class AdminDeletePost(StatesGroup):
    waiting_for_id = State()

post_router = Router()

# Обработчики управления постами
@post_router.callback_query(F.data == "admin_posts", F.from_user.id.in_(ADMIN_IDS))
async def admin_posts_callback(callback: CallbackQuery):
    await callback.message.edit_text("📝 Управление постами", reply_markup=admin_post_settings())

@post_router.callback_query(F.data == "admin_list_posts", F.from_user.id.in_(ADMIN_IDS))
async def admin_list_posts_callback(callback: CallbackQuery):
    db = SessionLocal()
    try:
        posts = db.query(OurPost).order_by(OurPost.created_at.desc()).all()
        if not posts:
            await callback.message.answer("📋 Список постов пуст", reply_markup=post_list_actions())
            return
        
        posts_text = "📋 Список постов:\n\n" + "\n".join([f"ID={p.post_id} - {p.created_at.strftime('%d.%m.%Y %H:%M')} - {p.text[:60]}{'...' if len(p.text) > 60 else ''}" for p in posts])
        await callback.message.answer(posts_text, reply_markup=post_list_actions())
    finally:
        db.close()

@post_router.callback_query(F.data == "admin_view_post_detail", F.from_user.id.in_(ADMIN_IDS))
async def admin_view_post_detail_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminListPost.waiting_for_id)
    await callback.message.edit_text("Введите ID поста в базе для детального просмотра, чтобы вернуться в главное меню вы всегда можете использовать команду 👉/start👈")

@post_router.message(StateFilter(AdminListPost.waiting_for_id), F.from_user.id.in_(ADMIN_IDS))
async def admin_post_id_handler(message: Message, state: FSMContext):
    try:
        post_id = int(message.text)
    except ValueError:
        await message.answer("Укажите корректный ID поста, чтобы вернуться в главное меню вы всегда можете использовать команду 👉/start👈")
        return
    
    db = SessionLocal()
    try:
        post = db.query(OurPost).filter(OurPost.post_id == post_id).first()
        if not post:
            await message.answer("Укажите корректный ID поста, чтобы вернуться в главное меню вы всегда можете использовать команду 👉/start👈")
            return
        
        if post.photo_id:
            await message.answer_photo(photo=post.photo_id, caption=post.text, reply_markup=back_to_main_menu())
        else:
            await message.answer(post.text, reply_markup=back_to_main_menu())
    finally:
        db.close()

@post_router.callback_query(F.data == "admin_delete_post", F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_post_callback(callback: CallbackQuery, state: FSMContext):
    db = SessionLocal()
    try:
        posts = db.query(OurPost).order_by(OurPost.created_at.desc()).all()
        if not posts:
            await callback.message.answer("📋 Список постов пуст", reply_markup=post_list_actions())
            return
        
        posts_text = "📋 Список постов:\n\n" + "\n".join([f"ID={p.post_id} - {p.created_at.strftime('%d.%m.%Y %H:%M')} - {p.text[:60]}{'...' if len(p.text) > 60 else ''}" for p in posts])
        await callback.message.answer(f"{posts_text}\n\nВведите id поста в базе для его удаления, чтобы посмотреть пост полностью воспользуйтесь кнопкой список постов из прошлого меню для возврата в главное меню 👉/start👈")
        await state.set_state(AdminDeletePost.waiting_for_id)
    finally:
        db.close()

@post_router.message(StateFilter(AdminDeletePost.waiting_for_id), F.from_user.id.in_(ADMIN_IDS))
async def admin_delete_id_handler(message: Message, state: FSMContext):
    try:
        post_id = int(message.text)
    except ValueError:
        await message.answer("Укажите корректный ID поста, чтобы вернуться в главное меню вы всегда можете использовать команду 👉/start👈")
        return
    
    db = SessionLocal()
    try:
        post = db.query(OurPost).filter(OurPost.post_id == post_id).first()
        if not post:
            await message.answer("Укажите корректный ID поста, чтобы вернуться в главное меню вы всегда можете использовать команду 👉/start👈")
            return
        
        await state.update_data(delete_post_id=post_id)
        if post.photo_id:
            await message.answer_photo(photo=post.photo_id, caption=post.text, reply_markup=delete_confirm())
        else:
            await message.answer(post.text, reply_markup=delete_confirm())
    finally:
        db.close()

@post_router.callback_query(F.data == "admin_add_post", F.from_user.id.in_(ADMIN_IDS))
async def admin_add_post_callback(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminAddPost.waiting_for_post)
    await state.update_data(post_text=None, post_photo_id=None)
    await callback.message.edit_text("Вы можете отправить сначала изображение или текст для поста, или сразу изображение с описанием. в любом порядке как вам удобно. (Помните что если текст вместе с фото то максимальная длина 1000 символов, а для простого текста 4000 символов)")

@post_router.message(StateFilter(AdminAddPost.waiting_for_post), F.from_user.id.in_(ADMIN_IDS))
async def admin_post_form_handler(message: Message, state: FSMContext):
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
            await message.answer_photo(photo=post_photo_id, caption=new_text, reply_markup=post_confirm())
        else:
            # Только текст
            await state.update_data(post_text=new_text)
            await message.answer("Проверьте ваш пост, вы можете добавить к нему изображение, или прислать новый текст на замену этому")
            await message.answer(new_text, reply_markup=post_confirm())
    
    elif message.photo:
        photo_id = message.photo[-1].file_id
        caption = message.caption or ""
        
        if caption:  # Фото с caption
            await state.update_data(post_photo_id=photo_id, post_text=caption)
            await message.answer("Вот ваш пост: вы можете отправить фото/текст на замену")
            await message.answer_photo(photo=photo_id, caption=caption, reply_markup=post_confirm())
        else:  # Фото без caption
            if post_text:
                # Уже есть текст, обновляем фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer("Вот ваш пост, вы можете прислать новый текст/фото на замену")
                await message.answer_photo(photo=photo_id, caption=post_text, reply_markup=post_confirm())
            else:
                # Только фото
                await state.update_data(post_photo_id=photo_id)
                await message.answer("Вот ваш пост вы можете прислать текст чтобы прикрепить его к посту, или новое фото на замену")
                await message.answer_photo(photo=photo_id, reply_markup=post_confirm())

@post_router.callback_query(F.data == "admin_confirm_post", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_post_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    post_text = data.get('post_text', '')
    post_photo_id = data.get('post_photo_id')
    
    db = SessionLocal()
    try:
        OurPost.create_post(db, post_text, post_photo_id)
        await state.clear()
        username = callback.from_user.username or "Администратор"
        await callback.message.answer(f"Пост успешно добавлен в базу данных. Добро пожаловать в главное меню, <b>{username}</b>!", reply_markup=admin_main_menu())
    finally:
        db.close()

@post_router.callback_query(F.data == "admin_confirm_delete", F.from_user.id.in_(ADMIN_IDS))
async def admin_confirm_delete_callback(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    post_id = data.get('delete_post_id')
    
    db = SessionLocal()
    try:
        db.query(OurPost).filter(OurPost.post_id == post_id).delete()
        db.commit()
        await state.clear()
        await callback.message.answer("Пост успешно удалён, вы вернулись в главное меню", reply_markup=admin_main_menu())
    finally:
        db.close()

@post_router.callback_query(F.data == "admin_cancel_action", F.from_user.id.in_(ADMIN_IDS))
async def admin_cancel_action_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    username = callback.from_user.username or "Администратор"
    await callback.message.answer(f"Вы сбросили действие. Добро пожаловать обратно в главное меню, <b>{username}</b>!", reply_markup=admin_main_menu())

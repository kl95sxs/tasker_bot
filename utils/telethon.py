from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
import asyncio
import os
from config import APP_ID, APP_HASH, PHONE_NUMBER

class TelethonClient:
    def __init__(self):
        self.client = None
        self.session_name = "telethon_session"
        self.is_authorized = False
    
    async def initialize(self):
        """Инициализация и авторизация Telethon клиента"""
        try:
            self.client = TelegramClient(self.session_name, APP_ID, APP_HASH)
            await self.client.start()
            
            if not await self.client.is_user_authorized():
                print("Telethon клиент не авторизован. Требуется авторизация...")
                await self._authorize()
            else:
                print("Telethon клиент успешно авторизован")
                self.is_authorized = True
                
        except Exception as e:
            print(f"Ошибка инициализации Telethon клиента: {e}")
            self.is_authorized = False
    
    async def _authorize(self):
        """Авторизация пользователя в Telethon"""
        try:
            if not PHONE_NUMBER:
                print("❌ PHONE_NUMBER не указан в конфигурации")
                return False
            
            print(f"Отправка кода на номер: {PHONE_NUMBER}")
            await self.client.send_code_request(PHONE_NUMBER)
            
            # Запрашиваем код от пользователя
            code = input("Введите код из SMS: ")
            
            try:
                await self.client.sign_in(PHONE_NUMBER, code)
                print("✅ Успешная авторизация!")
                self.is_authorized = True
                return True
                
            except SessionPasswordNeededError:
                # Если включена двухфакторная аутентификация
                password = input("Введите пароль двухфакторной аутентификации: ")
                await self.client.sign_in(password=password)
                print("✅ Успешная авторизация с 2FA!")
                self.is_authorized = True
                return True
                
        except Exception as e:
            print(f"❌ Ошибка авторизации: {e}")
            return False
    
    async def disconnect(self):
        """Отключение от Telegram"""
        if self.client:
            await self.client.disconnect()
            print("Telethon клиент отключен")
    
    async def delete_post_by_url(self, post_url):
        """
        Удаляет пост по ссылке
        Параметры:
        - post_url: ссылка на пост в формате https://t.me/channel/123
        """
        if not self.is_authorized or not self.client:
            return {"status": "error", "message": "Telethon клиент не авторизован"}
        
        try:
            import re
            
            # Извлекаем channel_username и message_id из ссылки
            link_pattern = r'https://t\.me/([^/]+)/(\d+)'
            match = re.match(link_pattern, post_url)
            if not match:
                return {"status": "error", "message": "Неверный формат ссылки"}
            
            channel_username = match.group(1)
            message_id = int(match.group(2))
            
            # Получаем сущность канала
            entity = await self.client.get_entity(f"@{channel_username}")
            
            # Удаляем сообщение
            await self.client.delete_messages(entity, message_id)
            
            return {"status": "success", "message": f"Пост {post_url} успешно удален"}
            
        except Exception as e:
            return {"status": "error", "message": f"Ошибка при удалении поста: {str(e)}"}
    
    async def check_subtask_report(self, subtask_id, our_post_url=None, executor_post_url=None):
        """
        Проверка отчета подзадачи
        Параметры:
        - subtask_id: ID подзадачи
        - our_post_url: ссылка на наш пост (если есть)
        - executor_post_url: ссылка на пост исполнителя
        """
        if not self.is_authorized or not self.client:
            return {"status": "error", "message": "Telethon клиент не авторизован"}
        
        try:
            # Импортируем модели для работы с БД
            import sys
            import os
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            if project_root not in sys.path:
                sys.path.insert(0, project_root)
            
            from database.database import SessionLocal
            from database.models import Subtask, Task, OurPost, User
            from config import BOT_TOKEN
            import requests
            import re
            
            db = SessionLocal()
            try:
                # Получаем подзадачу
                subtask = Subtask.get_by_id(db, subtask_id)
                if not subtask:
                    return {"status": "error", "message": f"Подзадача {subtask_id} не найдена"}
                
                # Получаем связанную задачу
                task = subtask.get_related_task(db)
                if not task:
                    return {"status": "error", "message": f"Задача для подзадачи {subtask_id} не найдена"}
                
                # Получаем пост для сравнения
                post = task.get_post(db)
                if not post:
                    return {"status": "error", "message": f"Пост для задачи {task.task_id} не найден"}
                
                print(f"Проверка отчета подзадачи {subtask_id}")
                print(f"  - Пост для сравнения: {post.text[:100]}...")
                print(f"  - Ссылка исполнителя: {executor_post_url}")
                
                # Проверяем ссылку исполнителя
                if not executor_post_url:
                    return {"status": "error", "message": "Ссылка на пост исполнителя не указана"}
                
                # Извлекаем channel_username и message_id из ссылки
                link_pattern = r'https://t\.me/([^/]+)/(\d+)'
                match = re.match(link_pattern, executor_post_url)
                if not match:
                    return {"status": "error", "message": "Неверный формат ссылки исполнителя"}
                
                channel_username = match.group(1)
                message_id = int(match.group(2))
                
                # Получаем сообщение через Telethon
                try:
                    # Получаем сущность канала
                    entity = await self.client.get_entity(f"@{channel_username}")
                    
                    # Получаем сообщение
                    message = await self.client.get_messages(entity, ids=message_id)
                    
                    if not message:
                        # Сообщение не найдено - проверка провалена
                        print(f"[Telethon] Сообщение не найдено, начинаем неудачную проверку для subtask_id={subtask_id}")
                        
                        # Обновляем подзадачу в текущей сессии
                        subtask.mark_as_verified_failed(db)
                        print(f"[Telethon] mark_as_verified_failed завершен")
                        
                        # Удаляем наш пост, если он был опубликован
                        if our_post_url:
                            delete_result = await self.delete_post_by_url(our_post_url)
                            print(f"Попытка удаления нашего поста: {delete_result}")
                        
                        return {
                            "status": "failed", 
                            "message": "Сообщение не найдено по указанной ссылке",
                            "subtask_data": {
                                "user_telegram_id": task.user_id,
                                "channel_username": subtask.channel_username
                            }
                        }
                    
                    # Сравниваем текст
                    executor_text = message.text or ""
                    reference_text = post.text or ""
                    
                    # Простое сравнение текстов (можно улучшить)
                    if executor_text.strip() == reference_text.strip():
                        # Проверка пройдена
                        print(f"[Telethon] Тексты совпадают, начинаем успешную проверку для subtask_id={subtask_id}")
                        
                        # Обновляем подзадачу в текущей сессии
                        subtask.mark_as_verified_success(db)
                        print(f"[Telethon] mark_as_verified_success завершен")
                        
                        print(f"[Telethon] Сессия закрыта, возвращаем результат")
                        return {
                            "status": "success", 
                            "message": "Проверка пройдена успешно",
                            "subtask_data": {
                                "user_telegram_id": task.user_id,
                                "channel_username": subtask.channel_username
                            }
                        }
                    else:
                        # Тексты не совпадают - проверка провалена
                        print(f"[Telethon] Тексты не совпадают, начинаем неудачную проверку для subtask_id={subtask_id}")
                        
                        # Обновляем подзадачу в текущей сессии
                        subtask.mark_as_verified_failed(db)
                        print(f"[Telethon] mark_as_verified_failed завершен")
                        
                        # Удаляем наш пост, если он был опубликован
                        if our_post_url:
                            delete_result = await self.delete_post_by_url(our_post_url)
                            print(f"Попытка удаления нашего поста: {delete_result}")
                        
                        return {
                            "status": "failed", 
                            "message": "Текст поста не соответствует эталону",
                            "subtask_data": {
                                "user_telegram_id": task.user_id,
                                "channel_username": subtask.channel_username
                            }
                        }
                
                except Exception as e:
                    # Ошибка при получении сообщения - проверка провалена
                    print(f"[Telethon] Ошибка при получении сообщения, начинаем неудачную проверку для subtask_id={subtask_id}: {str(e)}")
                    
                    # Обновляем подзадачу в текущей сессии
                    subtask.mark_as_verified_failed(db)
                    print(f"[Telethon] mark_as_verified_failed завершен")
                    
                    # Удаляем наш пост, если он был опубликован
                    if our_post_url:
                        delete_result = await self.delete_post_by_url(our_post_url)
                        print(f"Попытка удаления нашего поста: {delete_result}")
                    
                    return {
                        "status": "failed", 
                        "message": f"Ошибка при получении сообщения: {str(e)}",
                        "subtask_data": {
                            "user_telegram_id": task.user_id,
                            "channel_username": subtask.channel_username
                        }
                    }
                
            finally:
                # Убеждаемся, что основное соединение закрыто
                if 'db' in locals() and db:
                    db.close()
                
        except Exception as e:
            return {"status": "error", "message": f"Ошибка проверки: {str(e)}"}

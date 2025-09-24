from celery import Celery
from datetime import datetime, timedelta
import os
import sys

# Добавляем путь к корню проекта для импорта модулей
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Импортируем модули в начале файла
from database.models import Task
import requests
from config import BOT_TOKEN

class TaskerCelery:
    """Класс для управления Celery задачами"""
    
    def __init__(self, bot_instance):
        self.bot = bot_instance
        self.app = Celery(
            'tasker',
            broker='pyamqp://guest@localhost//',  # RabbitMQ по умолчанию
            backend='rpc://'
        )
        
        self._configure_celery()
        self._register_tasks()
    
    def _configure_celery(self):
        """Конфигурирует Celery приложение"""
        self.app.conf.update(
            task_serializer='json',
            accept_content=['json'],
            result_serializer='json',
            timezone='UTC',
            enable_utc=True,
            task_track_started=True,
            task_time_limit=30 * 60,  # 30 минут
            task_soft_time_limit=25 * 60,  # 25 минут
            worker_max_tasks_per_child=1000,
            
            # Настройки для Windows - используем solo pool
            worker_pool='solo',
            worker_concurrency=1,
            
            # Настройки надежности для RabbitMQ
            task_default_exchange='tasker_exchange',
            task_default_exchange_type='direct',
            task_default_routing_key='tasker',
            task_default_queue='tasker_queue',
            
            # Настройки очереди для надежности
            task_routes={
                'utils.celery.expire_task_and_subtasks': {'queue': 'tasker_queue'},
            },
            task_queues={
                'tasker_queue': {
                    'exchange': 'tasker_exchange',
                    'routing_key': 'tasker',
                },
            },
            
            # Настройки сообщений для надежности
            task_acks_late=True,  # Подтверждение после выполнения
            task_reject_on_worker_lost=True,  # Отклонение при потере воркера
            worker_prefetch_multiplier=1,  # Обрабатывать по одной задаче
        )
    
    def _register_tasks(self):
        """Регистрирует задачи Celery"""
        
        def send_expiration_notification(user_telegram_id, task_id):
            """Отправляет уведомление пользователю об истечении задачи через Telegram Bot API"""
            try:
                message_text = (
                    f"⏰ <b>Уведомление об истечении задачи</b> ⏰\n\n"
                    f"Срок действия активного рекламного поста истек.\n"
                    f"Все задачи, по которым не был сдан отчет, помечены как просроченные.\n\n"
                    f"Вы можете взять новый пост в главном меню."
                )
                
                # Топорная отправка через Telegram Bot API
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                data = {
                    'chat_id': user_telegram_id,
                    'text': message_text,
                    'parse_mode': 'HTML'
                }
                
                response = requests.post(url, data=data, timeout=10)
                if response.status_code == 200:
                    print(f"Уведомление отправлено пользователю {user_telegram_id}")
                else:
                    print(f"Ошибка отправки уведомления: {response.status_code} - {response.text}")
                
            except Exception as e:
                print(f"Ошибка отправки уведомления пользователю {user_telegram_id}: {e}")

        def send_check_result_notification(user_telegram_id, subtask_id, channel_username, success, message):
            """Отправляет уведомление о результате проверки задания через Telegram Bot API"""
            try:
                # Формируем сообщение
                if success:
                    status_emoji = "✅"
                    status_text = "ПРОЙДЕНА"
                    additional_text = "Вознаграждение начислено на ваш баланс!"
                else:
                    status_emoji = "❌"
                    status_text = "НЕ ПРОЙДЕНА"
                    additional_text = "Либо целевой канал удалил наш пост. либо вы отправили не верную ссылку. Проверьте пожалуйста ссылку и наличие поста в целевом канале. Если проверка отработала не корректно напишите на в поддержку /support. Попробуйте взять новое задание."
                
                message_text = (
                    f"{status_emoji} <b>Результат проверки задания</b>\n\n"
                    f"Задание #{subtask_id} | целевой канал: @{channel_username}\n"
                    f"Проверка: {status_text}\n\n"
                    f"{additional_text}"
                )
                
                # Отправляем через Telegram Bot API
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                data = {
                    'chat_id': user_telegram_id,
                    'text': message_text,
                    'parse_mode': 'HTML'
                }
                
                response = requests.post(url, data=data, timeout=10)
                if response.status_code == 200:
                    print(f"Результат проверки отправлен пользователю {user_telegram_id}")
                    return {"status": "success", "message": f"Результат отправлен пользователю"}
                else:
                    print(f"Ошибка отправки результата: {response.status_code} - {response.text}")
                    return {"status": "error", "message": f"Не удалось отправить результат"}
                    
            except Exception as e:
                print(f"Ошибка отправки результата: {e}")
                return {"status": "error", "message": f"Ошибка отправки: {str(e)}"}

        @self.app.task(bind=True, acks_late=True, reject_on_worker_lost=True)
        def expire_task_and_subtasks(self, task_id, user_telegram_id=None):
            """Отложенная задача для истечения срока выполнения задачи и подзадач"""
            try:
                result = Task.expire_task_and_subtasks_with_data(task_id, user_telegram_id, send_expiration_notification)
                
                if result.get("status") == "not_expired":
                    remaining_seconds = result.get("remaining_seconds", 0)
                    expire_task_and_subtasks.apply_async(
                        args=[task_id, user_telegram_id], 
                        countdown=remaining_seconds
                    )
                    return {"status": "rescheduled", "message": f"Rescheduled for {remaining_seconds} seconds"}
                
                return result
                
            except Exception as exc:
                self.retry(countdown=60, max_retries=3, exc=exc)
                return {"status": "error", "message": str(exc)}

        @self.app.task(bind=True, acks_late=True, reject_on_worker_lost=True)
        def check_subtask_report(self, subtask_id, our_post_url=None, executor_post_url=None):
            """Отложенная задача для проверки отчета подзадачи"""
            try:
                import time
                import asyncio
                from utils.telethon import TelethonClient
                
                # Небольшая задержка для избежания конфликтов с базой данных
                time.sleep(1)
                
                # Создаем новый экземпляр TelethonClient для воркера
                # (так как воркер работает в отдельном процессе)
                telethon_client = TelethonClient()
                
                # Инициализируем клиент в воркере
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(telethon_client.initialize())
                
                if not telethon_client.is_authorized:
                    return {"status": "error", "message": "Telethon клиент не авторизован в воркере"}
                
                # Вызываем проверку (асинхронную)
                result = loop.run_until_complete(telethon_client.check_subtask_report(subtask_id, our_post_url, executor_post_url))
                
                # Отключаем клиент
                loop.run_until_complete(telethon_client.disconnect())
                loop.close()
                
                # Отправляем уведомление пользователю
                if result.get("status") in ["success", "failed"]:
                    # Получаем данные для уведомления из результата
                    subtask_data = result.get("subtask_data", {})
                    user_telegram_id = subtask_data.get("user_telegram_id")
                    channel_username = subtask_data.get("channel_username")
                    success = result.get("status") == "success"
                    message = result.get("message", "")
                    
                    if user_telegram_id and channel_username:
                        send_check_result_notification(user_telegram_id, subtask_id, channel_username, success, message)
                
                return result
                
            except Exception as exc:
                self.retry(countdown=60, max_retries=3, exc=exc)
                return {"status": "error", "message": str(exc)}
    
    def schedule_task_expiration(self, task_id, delay_seconds, user_telegram_id=None):
        """Планирует истечение задачи с предподготовленными данными"""
        self.app.send_task(
            'utils.celery.expire_task_and_subtasks', 
            args=[task_id, user_telegram_id], 
            countdown=delay_seconds
        )
    
    def schedule_subtask_check(self, subtask_id, our_post_url=None, executor_post_url=None):
        """Планирует проверку отчета подзадачи"""
        import random
        import json
        
        # Читаем конфигурацию для получения диапазона времени
        try:
            with open("additional_config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
            
            delay_from_hours = config.get("random_check_delay_from", 2)
            delay_to_hours = config.get("random_check_delay_to", 12)
            
            # Генерируем случайное время в часах
            random_hours = random.uniform(delay_from_hours, delay_to_hours)
            delay_seconds = int(random_hours * 3600)  # Переводим в секунды
            
            print(f"Планирование проверки подзадачи {subtask_id} через {random_hours:.1f} часов ({delay_seconds} секунд)")
            
        except Exception as e:
            print(f"Ошибка чтения конфигурации: {e}")
            delay_seconds = 3600  # По умолчанию 1 час
        
        self.app.send_task(
            'utils.celery.check_subtask_report', 
            args=[subtask_id, our_post_url, executor_post_url], 
            countdown=delay_seconds
        )

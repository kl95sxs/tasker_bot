#!/usr/bin/env python
"""
Файл для запуска Celery воркера
"""
import sys
import os

# Добавляем путь к корню проекта
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Импортируем celery_app из utils.celery
from utils.celery import TaskerCelery

# Создаем временный экземпляр для получения celery_app
# В реальности воркер будет использовать существующий экземпляр
class DummyBot:
    def send_message(self, *args, **kwargs):
        pass

# Создаем временный экземпляр TaskerCelery для получения celery_app
dummy_bot = DummyBot()
celery_manager = TaskerCelery(dummy_bot)

# Экспортируем celery_app для запуска воркера
celery_app = celery_manager.app

if __name__ == '__main__':
    # Запуск воркера через Python
    celery_app.worker_main([
        'worker',
        '--pool=solo',
        '--loglevel=info',
        '--concurrency=1'
    ])

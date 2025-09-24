from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from datetime import datetime, timedelta
import re
import json
import os
# Импорт будет происходить внутри функции для избежания циклического импорта

Base = declarative_base()

def local_timestamp():
    """Возвращает текущее локальное время"""
    return datetime.now()

class User(Base):
    __tablename__ = 'users'
    
    telegram_id = Column(Integer, primary_key=True)
    username = Column(String, nullable=True)
    star_balance = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=local_timestamp)
    updated_at = Column(DateTime, default=local_timestamp, onupdate=local_timestamp)
    
    # Relationships
    tasks = relationship("Task", back_populates="user")
    special_tasks = relationship("SpecialTask", back_populates="user")
    withdraw_requests = relationship("WithdrawRequest", back_populates="user")

    
    
    @classmethod
    def get_or_register(cls, db, telegram_id: int, username: str = None):
        """Получает пользователя из базы или регистрирует нового"""
        user = db.query(cls).filter(cls.telegram_id == telegram_id).first()
        if not user:
            user = cls(telegram_id=telegram_id, username=username, star_balance=0)
            db.add(user)
            db.commit()
        return user
    
    def get_active_subtasks_count(self, db):
        """Получает количество активных subtask для пользователя"""
        active_tasks = db.query(Task).filter(
            Task.user_id == self.telegram_id,
            Task.is_active == 1
        ).all()
        
        active_subtasks_count = 0
        for task in active_tasks:
            subtasks = db.query(Subtask).filter(Subtask.task_id == task.task_id).count()
            active_subtasks_count += subtasks
        
        return active_subtasks_count
    
    @classmethod
    def get_by_telegram_id(cls, db, telegram_id):
        """Получает пользователя по telegram_id"""
        return db.query(cls).filter(cls.telegram_id == telegram_id).first()

class OurPost(Base):
    __tablename__ = 'our_posts'
    
    post_id = Column(Integer, primary_key=True, autoincrement=True)
    text = Column(Text, nullable=False)
    photo_id = Column(String)  # ID фото
    created_at = Column(DateTime, default=local_timestamp)
    
    # Relationships
    tasks = relationship("Task", back_populates="post")
    special_tasks = relationship("SpecialTask", back_populates="post")
    
    @classmethod
    def create_post(cls, db, text: str, photo_id: str = None):
        """Создает новый пост в базе данных"""
        new_post = cls(text=text, photo_id=photo_id)
        db.add(new_post)
        db.commit()
        return new_post
    
    @classmethod
    def get_random_post(cls, db):
        """Получает случайный пост"""
        try:
            posts = db.query(cls).all()
            if posts:
                import random
                return random.choice(posts)
            return None
        except Exception as e:
            return None

class Category(Base):
    __tablename__ = 'category'
    
    category_id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    
    # Relationships
    our_channels = relationship("OurChannel", back_populates="category")
    
    @classmethod
    def create_category(cls, db, name: str):
        """Создает новую категорию"""
        try:
            category = cls(name=name)
            db.add(category)
            db.commit()
            return category
        except Exception as e:
            db.rollback()
            return None
    
    @classmethod
    def get_all_categories(cls, db):
        """Получает все категории"""
        return db.query(cls).all()
    
    @classmethod
    def get_by_id(cls, db, category_id: int):
        """Получает категорию по ID"""
        return db.query(cls).filter(cls.category_id == category_id).first()
    
    @classmethod
    def get_by_name(cls, db, name: str):
        """Получает категорию по имени"""
        return db.query(cls).filter(cls.name == name).first()

class OurChannel(Base):
    __tablename__ = 'our_channels'
    
    channel_telegram_id = Column(Integer, primary_key=True)
    channel_username = Column(String, nullable=False, unique=True)
    title = Column(String)
    category_id = Column(Integer, ForeignKey('category.category_id'), nullable=True)
    created_at = Column(DateTime, default=local_timestamp)
    
    # Relationships
    category = relationship("Category", back_populates="our_channels")
    
    @classmethod
    def get_channel(cls, db, identifier):
        """Универсальный метод получения канала по telegram_id или username"""
        try:
            # Пытаемся найти по telegram_id (если identifier - число)
            telegram_id = int(identifier)
            return db.query(cls).filter(cls.channel_telegram_id == telegram_id).first()
        except ValueError:
            # Если не число, ищем по username
            return db.query(cls).filter(cls.channel_username == identifier).first()
    
    @classmethod
    def create_channel(cls, db, telegram_id: int, username: str, title: str = None, category_id: int = None):
        """Создание нового канала"""
        new_channel = cls(
            channel_telegram_id=telegram_id,
            channel_username=username,
            title=title,
            category_id=category_id
        )
        db.add(new_channel)
        db.commit()
        return new_channel
    
    @classmethod
    def get_all_channels(cls, db):
        """Получение всех каналов"""
        return db.query(cls).order_by(cls.created_at.desc()).all()
    
    @classmethod
    def get_channels_by_category(cls, db, category_id: int):
        """Получение каналов по категории"""
        return db.query(cls).filter(cls.category_id == category_id).all()
    
    @classmethod
    def delete_channel(cls, db, telegram_id: int):
        """Удаление канала по telegram_id"""
        channel = db.query(cls).filter(cls.channel_telegram_id == telegram_id).first()
        if channel:
            db.delete(channel)
            db.commit()
            return True
        return False

class Task(Base):
    __tablename__ = 'task'
    
    task_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False)
    post_id = Column(Integer, ForeignKey('our_posts.post_id'), nullable=False)
    subtasks_total = Column(Integer, nullable=False, default=0)
    subtasks_success = Column(Integer, nullable=False, default=0)
    subtasks_failed = Column(Integer, nullable=False, default=0)
    subtasks_pending = Column(Integer, nullable=False, default=0)
    is_active = Column(Integer, nullable=False, default=1)  # 1=активна, 0=неактивна
    created_at = Column(DateTime, default=local_timestamp)
    expires_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="tasks")
    post = relationship("OurPost", back_populates="tasks")
    subtasks = relationship("Subtask", back_populates="task")
    
    @classmethod
    def get_active_task(cls, db, user_id):
        """Получает активную задачу пользователя"""
        return db.query(cls).filter(cls.user_id == user_id, cls.is_active == 1).first()
    
    @classmethod
    def create_new_task(cls, db, user_id, post_id, task_lifetime_hours, celery_manager=None, user_telegram_id=None):
        """Создает новую задачу"""
        try:
            expires_at = datetime.now() + timedelta(hours=task_lifetime_hours)
            new_task = cls(
                user_id=user_id,
                post_id=post_id,
                is_active=1,
                expires_at=expires_at
            )
            db.add(new_task)
            db.commit()
            
            # Запускаем отложенную задачу для истечения срока с предподготовленными данными
            new_task.schedule_expiration_task(celery_manager, user_telegram_id)
            
            return new_task
        except Exception as e:
            db.rollback()
            return None
    
    def get_remaining_time(self):
        """Получает оставшееся время до истечения задачи в формате HH:MM"""
        if not self.expires_at:
            return None
        
        now = datetime.now()
        if self.expires_at <= now:
            return "00:00"  # Время истекло
        
        time_left = self.expires_at - now
        hours = int(time_left.total_seconds() // 3600)
        minutes = int((time_left.total_seconds() % 3600) // 60)
        return f"{hours:02d}:{minutes:02d}"
    
    def get_post(self, db):
        """Получает пост для задачи"""
        return db.query(OurPost).filter(OurPost.post_id == self.post_id).first()
    
    def schedule_expiration_task(self, celery_manager=None, user_telegram_id=None):
        """Запускает отложенную задачу для истечения срока выполнения"""
        try:
            if self.expires_at and celery_manager:
                # Вычисляем время до истечения в секундах
                current_time = datetime.now()
                if self.expires_at > current_time:
                    delay_seconds = (self.expires_at - current_time).total_seconds()
                    
                    # Запускаем отложенную задачу через менеджер с предподготовленными данными
                    celery_manager.schedule_task_expiration(self.task_id, delay_seconds, user_telegram_id)
                    
                    return True
            return False
        except Exception as e:
            return False
    
    @classmethod
    def expire_task_and_subtasks(cls, db, task_id):
        """Истекает срок выполнения задачи и переводит подзадачи в статус просрочен"""
        # Получаем задачу
        task = db.query(cls).filter(cls.task_id == task_id).first()
        if not task:
            return {"status": "error", "message": "Task not found"}
        
        # Проверяем, что задача еще активна и время истекло
        if task.is_active == 0:
            return {"status": "skipped", "message": "Task already inactive"}
        
        current_time = datetime.now()
        if task.expires_at > current_time:
            # Время еще не истекло
            remaining_seconds = (task.expires_at - current_time).total_seconds()
            return {"status": "not_expired", "remaining_seconds": remaining_seconds}
        
        # Время истекло - деактивируем задачу
        task.is_active = 0
        
        # Получаем все подзадачи в статусе "В работе" (1) и переводим в "Просрочен" (4)
        subtasks = db.query(Subtask).filter(
            Subtask.task_id == task_id,
            Subtask.status == 1
        ).all()
        
        for subtask in subtasks:
            subtask.status = 4  # Просрочен
            subtask.responded_at = current_time
            
            # Освобождаем канал в GoogleTableClone и обновляем статистику
            GoogleTableClone.release_channel_by_username(db, subtask.channel_username, 'failed')
        
        db.commit()
        
        return {
            "status": "success", 
            "message": f"Task {task_id} expired, {len(subtasks)} subtasks marked as overdue"
        }
    
    @classmethod
    def expire_task_and_subtasks_with_data(cls, task_id, user_telegram_id, notification_callback=None):
        """Истекает срок выполнения задачи с предподготовленными данными"""
        from .database import SessionLocal
        db = SessionLocal()
        try:
            result = cls.expire_task_and_subtasks(db, task_id)
            
            # Отправляем уведомление пользователю, если задача успешно истекла
            if result.get("status") == "success" and notification_callback and user_telegram_id:
                notification_callback(user_telegram_id, task_id)
            
            return result
        finally:
            db.close()

class Subtask(Base):
    __tablename__ = 'subtask'
    
    subtask_id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey('task.task_id'), nullable=False)
    channel_username = Column(String, nullable=False)
    status = Column(Integer, nullable=False, default=1)  # 1=в работе, 2=на проверке, 3=отказ, 4=просрочен, 5=выполнен, 6=проверка провалена
    executor_post_url = Column(String)
    our_post_url = Column(String)
    created_at = Column(DateTime, default=local_timestamp)
    responded_at = Column(DateTime)
    
    # Relationships
    task = relationship("Task", back_populates="subtasks")
    
    @classmethod
    def create_subtask(cls, db, task_id, channel_username):
        """Создает новую подзадачу и обновляет счетчик в задаче"""
        try:
            new_subtask = cls(
                task_id=task_id,
                channel_username=channel_username,
                status=1
            )
            db.add(new_subtask)
            
            # Увеличиваем счетчик подзадач в задаче
            task = db.query(Task).filter(Task.task_id == task_id).first()
            if task:
                task.subtasks_total += 1
            
            db.commit()
            return new_subtask
        except Exception as e:
            db.rollback()
            return None
    
    @classmethod
    def get_user_subtasks(cls, db, user_id):
        """Получает все подзадачи пользователя из активной задачи"""
        return db.query(cls).join(Task).filter(
            Task.user_id == user_id,
            Task.is_active == 1
        ).all()
    
    def get_related_task(self, db):
        """Получает связанную задачу для подзадачи"""
        return db.query(Task).filter(Task.task_id == self.task_id).first()
    
    @classmethod
    def get_by_id(cls, db, subtask_id):
        """Получает подзадачу по ID"""
        return db.query(cls).filter(cls.subtask_id == subtask_id).first()
    
    @classmethod
    def validate_user_subtask(cls, db, subtask_id, user_id):
        """Валидирует подзадачу: принадлежит ли она пользователю, активна ли, в статусе 'В работе'"""
        return db.query(cls).join(Task).filter(
            cls.subtask_id == subtask_id,
            Task.user_id == user_id,
            Task.is_active == 1,
            cls.status == 1  # Только подзадачи в статусе "В работе"
        ).first()
    
    def mark_as_failed(self, db):
        """Помечает подзадачу как неудачную (статус 3) и обновляет счетчики в задаче"""
        self.status = 3  # Отказ
        self.responded_at = datetime.now()
        
        # Получаем связанную задачу и увеличиваем счетчик неудач
        task = self.get_related_task(db)
        if task:
            task.subtasks_failed += 1
        
        # Освобождаем канал в GoogleTableClone и обновляем статистику
        GoogleTableClone.release_channel_by_username(db, self.channel_username, 'failed')
        
        db.commit()
    
    def mark_as_success(self, db):
        """Помечает подзадачу как успешную (статус 2) и обновляет счетчики в задаче"""
        self.status = 2  # На проверке
        self.responded_at = datetime.now()
        task = self.get_related_task(db)
        if task:
            task.subtasks_pending += 1  # Увеличиваем pending, так как задача на проверке
        
        db.commit()
    
    def mark_as_verified_success(self, db):
        """Помечает подзадачу как успешно проверенную (статус 5) и обновляет счетчики в задаче"""
        self.status = 5  # Выполнено
        
        task = self.get_related_task(db)
        if task:
            task.subtasks_pending -= 1
            task.subtasks_success += 1
            
            # Начисляем вознаграждение пользователю
            user = User.get_by_telegram_id(db, task.user_id)
            if user:
                try:
                    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'additional_config.json')
                    with open(config_path, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    star_award = config.get('star_award', 5)
                    user.star_balance += star_award
                except Exception as e:
                    user.star_balance += 5  # Значение по умолчанию
        
        # Освобождаем канал в GoogleTableClone и обновляем статистику
        GoogleTableClone.release_channel_by_username(db, self.channel_username, 'success')
        
        db.commit()
    
    def mark_as_verified_failed(self, db):
        """Помечает подзадачу как провалившую проверку (статус 6) и обновляет счетчики в задаче"""
        self.status = 6  # Проверка провалена
        task = self.get_related_task(db)
        if task:
            task.subtasks_pending -= 1
            task.subtasks_failed += 1
        
        # Освобождаем канал в GoogleTableClone и обновляем статистику
        GoogleTableClone.release_channel_by_username(db, self.channel_username, 'failed')
        
        db.commit()

class SpecialTask(Base):
    __tablename__ = 'special_task'
    
    special_task_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False)
    post_id = Column(Integer, ForeignKey('our_posts.post_id'), nullable=False)
    channel_username = Column(String, nullable=False)
    status = Column(Integer, nullable=False, default=1)  # 1=в работе, 2=согласован, 3=отказ, 4=просрочен
    executor_post_url = Column(String)
    our_post_url = Column(String)
    created_at = Column(DateTime, default=local_timestamp)
    responded_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="special_tasks")
    post = relationship("OurPost", back_populates="special_tasks")

class WithdrawRequest(Base):
    __tablename__ = 'withdraw_requests'
    
    request_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.telegram_id'), nullable=False)
    amount = Column(Integer, nullable=False)
    status = Column(Integer, nullable=False, default=0)  # 0=ожидает, 1=одобрено, 2=отклонено
    created_at = Column(DateTime, default=local_timestamp)
    processed_at = Column(DateTime)
    
    # Relationships
    user = relationship("User", back_populates="withdraw_requests")
    
    @classmethod
    def create_withdrawal_request(cls, db, user_id: int, amount: int):
        """Создает новую заявку на вывод"""
        withdraw_request = cls(
            user_id=user_id,
            amount=amount,
            status=0  # Ожидает обработки
        )
        db.add(withdraw_request)
        db.commit()
        return withdraw_request
    
    @classmethod
    def get_by_id(cls, db, request_id: int):
        """Получает заявку на вывод по ID"""
        return db.query(cls).filter(cls.request_id == request_id).first()
    
    @classmethod
    def get_pending_requests(cls, db, limit: int = 1):
        """Получает заявки на вывод со статусом 0 (ожидают обработки), начиная с самых старых"""
        return db.query(cls).filter(cls.status == 0).order_by(cls.created_at.asc()).limit(limit).all()
    
    def approve(self, db):
        """Одобряет заявку на вывод"""
        self.status = 1  # Одобрено
        self.processed_at = datetime.now()
        db.commit()
    
    def reject(self, db):
        """Отклоняет заявку на вывод и возвращает средства пользователю"""
        self.status = 2  # Отклонено
        self.processed_at = datetime.now()
        
        # Возвращаем средства пользователю
        if self.user:
            self.user.star_balance += self.amount
            db.commit()

class GoogleTableClone(Base):
    __tablename__ = 'google_table_clone'
    
    row_id = Column(Integer, primary_key=True, autoincrement=True, nullable=False)
    title = Column(Text, nullable=True)
    link = Column(Text, nullable=False)
    username = Column(String, nullable=True)  # Добавляем поле для username
    now_taken = Column(Integer, default=0)
    subtask_successful = Column(Integer)
    subtask_failed = Column(Integer)
    
    @classmethod
    def extract_username_from_link(cls, link):
        """Извлекает username из ссылки Telegram канала"""
        try:
            # Паттерн для извлечения username из ссылок типа https://t.me/channelname или @channelname
            pattern = r'(?:https?://t\.me/|@)([a-zA-Z0-9_]+)'
            match = re.search(pattern, link)
            if match:
                return match.group(1)
            return None
        except Exception as e:
            return None
    
    @classmethod
    def sync_from_google_sheet(cls, db, sheet_data):
        """Умная синхронизация базы данных с данными из Google Sheets"""
        try:
            # Получаем все существующие записи
            existing_records = {record.link: record for record in db.query(cls).all()}
            
            # Получаем ссылки из Google Sheets
            sheet_links = {row['link'] for row in sheet_data}
            
            # Счетчики для статистики
            added_count = 0
            deleted_count = 0
            protected_count = 0
            
            # Добавляем новые записи (которых нет в БД)
            for row_data in sheet_data:
                if row_data['link'] not in existing_records:
                    # Извлекаем username из ссылки
                    username = cls.extract_username_from_link(row_data['link'])
                    
                    new_row = cls(
                        title=row_data['title'],
                        link=row_data['link'],
                        username=username,
                        now_taken=0,
                        subtask_successful=0,
                        subtask_failed=0
                    )
                    db.add(new_row)
                    added_count += 1
            
            # Безопасно удаляем записи, которых нет в Google Sheets
            for link, record in existing_records.items():
                if link not in sheet_links:
                    # Проверяем, не занят ли канал активным заданием
                    if record.now_taken == 1:
                        protected_count += 1
                    else:
                        db.delete(record)
                        deleted_count += 1
            
            db.commit()
            
            # Возвращаем детальную статистику
            return {
                "success": True,
                "added": added_count,
                "deleted": deleted_count,
                "protected": protected_count
            }
        except Exception as e:
            db.rollback()
            return {
                "success": False,
                "error": str(e)
            }
    
    @classmethod
    def get_statistics_data(cls, db):
        """Получение данных статистики для экспорта в Google Sheets"""
        try:
            records = db.query(cls).all()
            return [
                {
                    'link': record.link,
                    'now_taken': record.now_taken or 0,
                    'subtask_successful': record.subtask_successful or 0,
                    'subtask_failed': record.subtask_failed or 0
                }
                for record in records
            ]
        except Exception as e:
            return []
    
    @classmethod
    def get_random_available_channel(cls, db):
        """Получение случайного доступного канала и сразу помечает как взятый"""
        try:
            available_channels = db.query(cls).filter(cls.now_taken == 0).all()
            if available_channels:
                import random
                channel = random.choice(available_channels)
                # Сразу помечаем как взятый
                channel.now_taken = 1
                db.commit()
                return channel
            return None
        except Exception as e:
            db.rollback()
            return None
    
    @classmethod
    def release_channel_by_username(cls, db, username, result=None):
        """Освобождает канал по username (устанавливает now_taken = 0) и обновляет статистику
        
        Args:
            db: Сессия базы данных
            username: Username канала
            result: Результат подзадачи ('success' или 'failed')
        """
        try:
            channel = db.query(cls).filter(cls.username == username).first()
            if channel:
                channel.now_taken = 0
                
                # Обновляем статистику в зависимости от результата
                if result == 'success':
                    channel.subtask_successful = (channel.subtask_successful or 0) + 1
                elif result == 'failed':
                    channel.subtask_failed = (channel.subtask_failed or 0) + 1
                
                return True
            else:
                return False
        except Exception as e:
            return False

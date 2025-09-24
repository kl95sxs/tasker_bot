import os
from dotenv import load_dotenv

load_dotenv()

# Переменные из .env
BOT_TOKEN = os.getenv('BOT_TOKEN')
APP_ID = os.getenv('APP_ID')
APP_HASH = os.getenv('APP_HASH')
PHONE_NUMBER = os.getenv('PHONE_NUMBER')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# Константы
ADMIN_IDS = []  # Замените на реальные ID админов
MODERATORS_CHAT_ID = 
GOOGLE_CREDENTIALS_FILE = 
SUPPORT_CONTACT = 

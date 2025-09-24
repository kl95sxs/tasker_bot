from google.oauth2 import service_account
from googleapiclient.discovery import build
from config import GOOGLE_CREDENTIALS_FILE
import os

class GoogleAPIClient:
    def __init__(self):
        self.credentials = None
        self.service = None
        self.drive_service = None
    
    def authenticate(self):
        """Авторизация в Google API через service account"""
        try:
            credentials_path = os.path.join(os.getcwd(), GOOGLE_CREDENTIALS_FILE)
            self.credentials = service_account.Credentials.from_service_account_file(
                credentials_path,
                scopes=['https://www.googleapis.com/auth/drive.readonly', 
                       'https://www.googleapis.com/auth/spreadsheets']
            )
            self.service = build('sheets', 'v4', credentials=self.credentials)
            self.drive_service = build('drive', 'v3', credentials=self.credentials)
            return True
        except Exception as e:
            print(f"Ошибка авторизации Google API: {e}")
            return False
    
    def get_google_sheets_list(self):
        """Получение списка Google Sheets файлов"""
        if not self.drive_service:
            if not self.authenticate():
                return None
        
        try:
            # Поиск файлов Google Sheets
            results = self.drive_service.files().list(
                q="mimeType='application/vnd.google-apps.spreadsheet'",
                fields="files(id, name, createdTime, modifiedTime)"
            ).execute()
            
            files = results.get('files', [])
            return files
        except Exception as e:
            print(f"Ошибка получения списка файлов: {e}")
            return None
    
    def get_file_info(self, file_id):
        """Получение информации о конкретном файле по ID"""
        if not self.drive_service:
            if not self.authenticate():
                return None
        
        try:
            file_info = self.drive_service.files().get(
                fileId=file_id,
                fields="id, name, mimeType"
            ).execute()
            
            # Проверяем, что это действительно Google Sheets
            if file_info.get('mimeType') == 'application/vnd.google-apps.spreadsheet':
                return file_info
            else:
                return None
        except Exception as e:
            print(f"Ошибка получения информации о файле: {e}")
            return None
    
    def get_sheet_data(self, file_id, sheet_name="Лист1"):
        """Получение всех данных из Google Sheets"""
        if not self.service:
            if not self.authenticate():
                return None
        
        try:
            # Получаем данные всего листа
            result = self.service.spreadsheets().values().get(
                spreadsheetId=file_id,
                range=sheet_name  # Просто название листа
            ).execute()
            
            values = result.get('values', [])
            
            # Фильтруем только заполненные строки
            filled_rows = []
            for row in values:
                if len(row) >= 2 and row[0].strip() and row[1].strip():
                    filled_rows.append({
                        'title': row[0].strip(),
                        'link': row[1].strip()
                    })
            
            return filled_rows
        except Exception as e:
            print(f"Ошибка получения данных из таблицы: {e}")
            return None
    
    def update_sheet_statistics(self, file_id, db_data, sheet_name="Лист1"):
        """Обновление статистики в Google Sheets"""
        if not self.service:
            if not self.authenticate():
                return None
        
        try:
            # Получаем данные всего листа
            result = self.service.spreadsheets().values().get(
                spreadsheetId=file_id,
                range=sheet_name  # Просто название листа
            ).execute()
            
            values = result.get('values', [])
            
            # Создаем словарь для быстрого поиска по link
            db_by_link = {record['link']: record for record in db_data}
            
            # Подготавливаем данные для обновления
            updates = []
            for i, row in enumerate(values):
                if len(row) >= 2 and row[1].strip():  # Есть link в столбце B
                    link = row[1].strip()
                    if link in db_by_link:
                        record = db_by_link[link]
                        
                        # Формируем строку для обновления (F, G, H)
                        row_num = i + 1  # Нумерация строк начинается с 1
                        now_taken_text = "сейчас в работе" if record['now_taken'] == 1 else "сейчас не взят"
                        
                        # Добавляем обновление для строки
                        updates.append({
                            'range': f"{sheet_name}!F{row_num}:H{row_num}",
                            'values': [[now_taken_text, record['subtask_successful'], record['subtask_failed']]]
                        })
            
            # Выполняем обновления
            if updates:
                body = {'valueInputOption': 'RAW', 'data': updates}
                self.service.spreadsheets().values().batchUpdate(
                    spreadsheetId=file_id,
                    body=body
                ).execute()
            
            return len(updates)
        except Exception as e:
            print(f"Ошибка обновления статистики в таблице: {e}")
            return None

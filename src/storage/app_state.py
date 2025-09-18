"""
Управление состоянием приложения и сброс данных
"""

import os
import json
import shutil
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

@dataclass
class AppStateData:
    """Данные о состоянии приложения"""
    first_run_completed: bool = False
    telegram_initialized: bool = False
    rss_initialized: bool = False
    web_initialized: bool = False
    
    # Информация о последнем сборе
    last_telegram_collection: Optional[str] = None
    last_rss_collection: Optional[str] = None
    last_web_collection: Optional[str] = None
    
    # Счетчики
    total_jobs_collected: int = 0
    total_notifications_sent: int =0
    
    # Информация о запуске
    app_started_at: Optional[str] = None
    last_restart: Optional[str] = None

class AppStateManager:
    """Менеджер состояния приложения"""
    
    def __init__(self, state_file: str = "data/app_state.json"):
        self.state_file = Path(state_file)
        self.state_data = AppStateData()
        
        # Создаем директорию если не существует
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Загружаем состояние
        self.load_state()
    
    def load_state(self) -> AppStateData:
        """Загружает состояние из файла"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                # Создаем объект состояния из словаря
                self.state_data = AppStateData(**data)
                logger.info("App state loaded from file")
                
            except Exception as e:
                logger.error(f"Error loading app state: {e}")
                self.state_data = AppStateData()
        else:
            logger.info("No existing app state found, creating new")
            self.state_data = AppStateData()
            self.save_state()
        
        return self.state_data
    
    def save_state(self):
        """Сохраняет состояние в файл"""
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(asdict(self.state_data), f, indent=2, ensure_ascii=False)
            logger.debug("App state saved")
        except Exception as e:
            logger.error(f"Error saving app state: {e}")
    
    def is_first_run(self) -> bool:
        """Проверяет, является ли это первым запуском"""
        return not self.state_data.first_run_completed
    
    def mark_first_run_complete(self):
        """Отмечает, что первый запуск завершен"""
        self.state_data.first_run_completed = True
        self.state_data.app_started_at = datetime.now().isoformat()
        self.save_state()
        logger.info("First run marked as complete")
    
    def is_collector_initialized(self, collector_type: str) -> bool:
        """Проверяет, инициализирован ли коллектор"""
        if collector_type == 'telegram':
            return self.state_data.telegram_initialized
        elif collector_type == 'rss':
            return self.state_data.rss_initialized
        elif collector_type == 'web':
            return self.state_data.web_initialized
        return False
    
    def mark_collector_initialized(self, collector_type: str):
        """Отмечает коллектор как инициализированный"""
        if collector_type == 'telegram':
            self.state_data.telegram_initialized = True
            self.state_data.last_telegram_collection = datetime.now().isoformat()
        elif collector_type == 'rss':
            self.state_data.rss_initialized = True
            self.state_data.last_rss_collection = datetime.now().isoformat()
        elif collector_type == 'web':
            self.state_data.web_initialized = True
            self.state_data.last_web_collection = datetime.now().isoformat()
        
        self.save_state()
        logger.info(f"{collector_type} collector marked as initialized")
    
    def update_collection_stats(self, collector_type: str, jobs_count: int):
        """Обновляет статистику сбора"""
        self.state_data.total_jobs_collected += jobs_count
        
        if collector_type == 'telegram':
            self.state_data.last_telegram_collection = datetime.now().isoformat()
        elif collector_type == 'rss':
            self.state_data.last_rss_collection = datetime.now().isoformat()
        elif collector_type == 'web':
            self.state_data.last_web_collection = datetime.now().isoformat()
        
        self.save_state()
    
    def increment_notifications_sent(self, count: int = 1):
        """Увеличивает счетчик отправленных уведомлений"""
        self.state_data.total_notifications_sent += count
        self.save_state()
    
    def get_state_info(self) -> Dict[str, Any]:
        """Возвращает информацию о состоянии"""
        return {
            'is_first_run': self.is_first_run(),
            'collectors_initialized': {
                'telegram': self.state_data.telegram_initialized,
                'rss': self.state_data.rss_initialized,
                'web': self.state_data.web_initialized
            },
            'last_collections': {
                'telegram': self.state_data.last_telegram_collection,
                'rss': self.state_data.last_rss_collection,
                'web': self.state_data.last_web_collection
            },
            'stats': {
                'total_jobs_collected': self.state_data.total_jobs_collected,
                'total_notifications_sent': self.state_data.total_notifications_sent
            },
            'app_info': {
                'started_at': self.state_data.app_started_at,
                'last_restart': self.state_data.last_restart
            }
        }

class DatabaseResetter:
    """Класс для сброса базы данных и состояния приложения"""
    
    def __init__(self, database_url: str = "sqlite+aiosqlite:///data/jobs.db"):
        self.database_url = database_url
        self.db_file = Path(database_url.replace("sqlite+aiosqlite:///", ""))
    
    def reset_database(self, confirm: bool = False):
        """Сбрасывает базу данных"""
        if not confirm:
            logger.warning("Database reset requires confirmation")
            return False
        
        try:
            if self.db_file.exists():
                # Создаем бэкап
                backup_name = f"{self.db_file.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
                backup_path = self.db_file.parent / backup_name
                
                shutil.copy2(self.db_file, backup_path)
                logger.info(f"Database backed up to: {backup_path}")
                
                # Удаляем основной файл
                self.db_file.unlink()
                logger.info("Database file removed")
            
            return True
            
        except Exception as e:
            logger.error(f"Error resetting database: {e}")
            return False
    
    def reset_app_state(self, confirm: bool = False):
        """Сбрасывает состояние приложения"""
        if not confirm:
            logger.warning("App state reset requires confirmation")
            return False
        
        try:
            state_manager = AppStateManager()
            
            # Создаем бэкап текущего состояния
            backup_name = f"app_state_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            backup_path = state_manager.state_file.parent / backup_name
            
            if state_manager.state_file.exists():
                shutil.copy2(state_manager.state_file, backup_path)
                logger.info(f"App state backed up to: {backup_path}")
            
            # Сбрасываем состояние
            state_manager.state_data = AppStateData()
            state_manager.save_state()
            
            logger.info("App state reset completed")
            return True
            
        except Exception as e:
            logger.error(f"Error resetting app state: {e}")
            return False
    
    def reset_logs(self, confirm: bool = False):
        """Сбрасывает логи"""
        if not confirm:
            logger.warning("Logs reset requires confirmation")
            return False
        
        try:
            logs_dir = Path("logs")
            if logs_dir.exists():
                # Создаем архив логов
                archive_name = f"logs_archive_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                archive_path = logs_dir.parent / f"{archive_name}.zip"
                
                import zipfile
                with zipfile.ZipFile(archive_path, 'w') as archive:
                    for log_file in logs_dir.glob("*.log*"):
                        archive.write(log_file, log_file.name)
                
                logger.info(f"Logs archived to: {archive_path}")
                
                # Удаляем старые логи
                for log_file in logs_dir.glob("*.log*"):
                    log_file.unlink()
                
                logger.info("Log files cleared")
            
            return True
            
        except Exception as e:
            logger.error(f"Error resetting logs: {e}")
            return False
    
    def reset_telegram_session(self, confirm: bool = False):
        """Удаляет файлы сессии Telegram"""
        if not confirm:
            logger.warning("Telegram session reset requires confirmation")
            return False
        
        try:
            session_files = list(Path(".").glob("*.session*"))
            
            for session_file in session_files:
                backup_name = f"{session_file.stem}_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}{session_file.suffix}"
                backup_path = session_file.parent / backup_name
                
                shutil.copy2(session_file, backup_path)
                logger.info(f"Session file backed up: {backup_path}")
                
                session_file.unlink()
                logger.info(f"Session file removed: {session_file}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error resetting Telegram session: {e}")
            return False
    
    def full_reset(self, confirm: bool = False):
        """Полный сброс всех данных"""
        if not confirm:
            logger.warning("Full reset requires confirmation")
            return False
        
        logger.info("Starting full application reset...")
        
        results = {
            'database': self.reset_database(confirm=True),
            'app_state': self.reset_app_state(confirm=True),
            'logs': self.reset_logs(confirm=True),
            'telegram_session': self.reset_telegram_session(confirm=True)
        }
        
        success_count = sum(results.values())
        total_count = len(results)
        
        logger.info(f"Full reset completed: {success_count}/{total_count} operations successful")
        
        for operation, success in results.items():
            status = "✅" if success else "❌"
            logger.info(f"  {status} {operation}")
        
        return success_count == total_count
# Миграции базы данных
import sqlite3
import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)

class DatabaseMigrator:
    """Класс для выполнения миграций базы данных"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def get_current_columns(self, table_name: str) -> List[str]:
        """Получает список текущих колонок в таблице"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = [column[1] for column in cursor.fetchall()]
            conn.close()
            return columns
        except Exception as e:
            logger.error(f"Error getting columns for table {table_name}: {e}")
            return []
    
    def add_column_if_not_exists(self, table_name: str, column_name: str, column_definition: str) -> bool:
        """Добавляет колонку в таблицу, если она не существует"""
        try:
            current_columns = self.get_current_columns(table_name)
            
            if column_name in current_columns:
                logger.info(f"Column {column_name} already exists in table {table_name}")
                return True
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_definition}")
            conn.commit()
            conn.close()
            
            logger.info(f"Successfully added column {column_name} to table {table_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding column {column_name} to table {table_name}: {e}")
            return False
    
    def run_migrations(self) -> bool:
        """Выполняет все необходимые миграции"""
        try:
            logger.info("Starting database migrations...")
            
            # Миграции для таблицы jobs
            jobs_migrations = [
                ("semantic_score", "FLOAT DEFAULT 0.0"),
                ("semantic_details", "JSON")
            ]
            
            for column_name, column_definition in jobs_migrations:
                success = self.add_column_if_not_exists("jobs", column_name, column_definition)
                if not success:
                    logger.error(f"Failed to migrate column {column_name}")
                    return False
            
            logger.info("All database migrations completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error during migrations: {e}")
            return False
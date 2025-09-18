# Модуль для работы с базой данных
import os
import logging
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
from sqlalchemy import create_engine, select, and_, or_
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta
from storage.models import Base, Job, TelegramSource, RSSSource, WebSource, UserFilter, JobProcessingLog, ScrapingSession, JobData, JobHash, WorkerStatus
from storage.migrations import DatabaseMigrator  # Add this import

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Менеджер для работы с базой данных"""
    
    def __init__(self, database_url: str = "sqlite+aiosqlite:///data/jobs.db"):
        self.database_url = database_url
        self.engine = None
        self.async_session = None
        
    async def initialize(self):
        """Инициализация подключения к базе данных"""
        # Создаем директорию для базы данных если её нет
        os.makedirs(os.path.dirname(self.database_url.replace("sqlite+aiosqlite:///", "")), exist_ok=True)
        
        self.engine = create_async_engine(
            self.database_url,
            echo=False,  # Установить True для отладки SQL запросов
            pool_pre_ping=True
        )
        
        self.async_session = sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
        
        # Создаем таблицы если их нет
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        # Выполняем миграции для существующих таблиц
        db_path = self.database_url.replace("sqlite+aiosqlite:///", "")
        if os.path.exists(db_path):
            migrator = DatabaseMigrator(db_path)
            migrator.run_migrations()
        
        logger.info("Database initialized successfully")
    
    @asynccontextmanager
    async def get_session(self):
        """Контекстный менеджер для получения сессии базы данных"""
        async with self.async_session() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
    
    # Методы для работы с вакансиями
    async def save_job(self, job_data: JobData) -> bool:
        """Сохраняет вакансию в базу данных"""
        try:
            async with self.get_session() as session:
                # Проверяем, есть ли уже такая вакансия
                existing = await session.execute(
                    select(Job).where(Job.source_url == job_data.source_url)
                )
                if existing.scalar_one_or_none():
                    logger.debug(f"Job already exists: {job_data.source_url}")
                    return False
                
                job = Job(
                    id=job_data.id,
                    title=job_data.title,
                    company=job_data.company,
                    description=job_data.description,
                    location=job_data.location,
                    salary=job_data.salary,
                    source_url=job_data.source_url,
                    source_type=job_data.source_type,
                    contact_info=job_data.contact_info,
                    tags=job_data.tags,
                    score=job_data.score,
                    semantic_score=job_data.semantic_score,  # Add semantic_score
                    semantic_details=job_data.semantic_details,  # Add semantic_details
                    processed_at=datetime.utcnow()
                )
                
                session.add(job)
                await session.commit()
                logger.info(f"Saved job: {job_data.title} at {job_data.company}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving job: {e}")
            return False
    
    async def get_unsent_jobs(self, limit: int = 50) -> List[Job]:
        """Получает неотправленные вакансии"""
        async with self.get_session() as session:
            result = await session.execute(
                select(Job)
                .where(and_(Job.is_sent == False, Job.is_archived == False))
                .order_by(Job.score.desc(), Job.created_at.desc())
                .limit(limit)
            )
            return result.scalars().all()

    async def job_hash_exists(self, job_hash: str) -> bool:
        """Проверяет, существует ли хэш вакансии"""
        async with self.get_session() as session:
            result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
            return result.scalar_one_or_none() is not None

    async def save_job_hash(self, job_hash: str, job_id: str) -> bool:
        """Сохраняет хэш вакансии"""
        try:
            async with self.get_session() as session:
                existing = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
                if existing.scalar_one_or_none():
                    return False
                session.add(JobHash(hash=job_hash, job_id=job_id))
                await session.commit()
                return True
        except Exception as e:
            logger.error(f"Error saving job hash: {e}")
            return False

    async def is_jobhash_sent(self, job_hash: str) -> bool:
        """Проверяет, помечен ли хэш как отправленный"""
        async with self.get_session() as session:
            result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
            row = result.scalar_one_or_none()
            return bool(row and getattr(row, 'is_sent', False))

    async def mark_jobhash_sent(self, job_hash: str) -> bool:
        """Помечает хэш как отправленный"""
        try:
            async with self.get_session() as session:
                result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
                row = result.scalar_one_or_none()
                if row:
                    row.is_sent = True
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error marking job hash as sent: {e}")
            return False
    
    async def mark_job_as_sent(self, job_id: str) -> bool:
        """Отмечает вакансию как отправленную"""
        try:
            async with self.get_session() as session:
                result = await session.execute(select(Job).where(Job.id == job_id))
                job = result.scalar_one_or_none()
                if job:
                    job.is_sent = True
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error marking job as sent: {e}")
            return False
    
    async def get_jobs_by_filter(self, job_filter: dict, limit: int = 100) -> List[Job]:
        """Получает вакансии по фильтру"""
        async with self.get_session() as session:
            query = select(Job).where(Job.is_archived == False)
            
            if job_filter.get('keywords_include'):
                # Простой поиск по ключевым словам в заголовке и описании
                keywords = job_filter['keywords_include']
                keyword_conditions = []
                for keyword in keywords:
                    keyword_conditions.append(
                        or_(
                            Job.title.ilike(f'%{keyword}%'),
                            Job.description.ilike(f'%{keyword}%')
                        )
                    )
                query = query.where(or_(*keyword_conditions))
            
            if job_filter.get('min_score'):
                query = query.where(Job.score >= job_filter['min_score'])
            
            if job_filter.get('require_contact'):
                query = query.where(Job.contact_info.isnot(None))
            
            query = query.order_by(Job.score.desc(), Job.created_at.desc()).limit(limit)
            
            result = await session.execute(query)
            return result.scalars().all()
    
    # Методы для работы с источниками
    async def save_telegram_source(self, channel_username: str, channel_id: str = None, channel_title: str = None) -> bool:
        """Сохраняет источник Telegram канала"""
        try:
            async with self.get_session() as session:
                # Проверяем, есть ли уже такой источник
                existing = await session.execute(
                    select(TelegramSource).where(TelegramSource.channel_username == channel_username)
                )
                if existing.scalar_one_or_none():
                    logger.debug(f"Telegram source already exists: {channel_username}")
                    return False
                
                source = TelegramSource(
                    channel_username=channel_username,
                    channel_id=channel_id,
                    channel_title=channel_title
                )
                
                session.add(source)
                await session.commit()
                logger.info(f"Saved Telegram source: {channel_username}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving Telegram source: {e}")
            return False
    
    async def get_active_telegram_sources(self) -> List[TelegramSource]:
        """Получает активные Telegram источники"""
        async with self.get_session() as session:
            result = await session.execute(
                select(TelegramSource).where(TelegramSource.is_active == True)
            )
            return result.scalars().all()
    
    async def update_telegram_source_last_message(self, channel_username: str, last_message_id: int) -> bool:
        """Обновляет ID последнего сообщения для Telegram источника"""
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(TelegramSource).where(TelegramSource.channel_username == channel_username)
                )
                source = result.scalar_one_or_none()
                if source:
                    source.last_message_id = last_message_id
                    source.last_updated = datetime.utcnow()
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error updating Telegram source: {e}")
            return False

    async def get_telegram_source(self, channel_username: str) -> Optional[TelegramSource]:
        """Возвращает запись источника Telegram по username (или None)"""
        async with self.get_session() as session:
            result = await session.execute(
                select(TelegramSource).where(TelegramSource.channel_username == channel_username)
            )
            return result.scalar_one_or_none()
    
    # Методы для логирования
    async def log_job_processing(self, job_id: str, step: str, status: str, details: dict = None):
        """Логирует шаг обработки вакансии"""
        try:
            async with self.get_session() as session:
                log_entry = JobProcessingLog(
                    job_id=job_id,
                    processing_step=step,
                    status=status,
                    details=details or {}
                )
                session.add(log_entry)
                await session.commit()
        except Exception as e:
            logger.error(f"Error logging job processing: {e}")
    
    async def cleanup_old_data(self, days_to_keep: int = 30):
        """Очищает старые данные"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            
            async with self.get_session() as session:
                # Архивируем старые вакансии
                old_jobs = await session.execute(
                    select(Job).where(Job.created_at < cutoff_date)
                )
                for job in old_jobs.scalars():
                    job.is_archived = True
                
                # Удаляем старые логи
                await session.execute(
                    JobProcessingLog.__table__.delete().where(
                        JobProcessingLog.created_at < cutoff_date
                    )
                )
                
                await session.commit()
                logger.info(f"Cleaned up data older than {days_to_keep} days")
                
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    async def close(self):
        """Закрывает соединение с базой данных"""
        if self.engine:
            await self.engine.dispose()
            logger.info("Database connection closed")

    # Heartbeat воркеров
    async def upsert_worker_heartbeat(self, worker_name: str, pid: int, status: str = 'running'):
        async with self.get_session() as session:
            result = await session.execute(select(WorkerStatus).where(WorkerStatus.worker_name == worker_name))
            ws = result.scalar_one_or_none()
            now = datetime.utcnow()
            if ws:
                ws.pid = pid
                ws.status = status
                ws.last_heartbeat = now
            else:
                ws = WorkerStatus(worker_name=worker_name, pid=pid, status=status, last_heartbeat=now, started_at=now)
                session.add(ws)
            await session.commit()

    # Модуль для работы с базой данных
import os
import logging
from typing import List, Optional, Dict, Any
from contextlib import asynccontextmanager
from sqlalchemy import create_engine, select, and_, or_, func
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta
from storage.models import Base, Job, TelegramSource, RSSSource, WebSource, UserFilter, JobProcessingLog, ScrapingSession, JobData, JobHash, WorkerStatus
from storage.migrations import DatabaseMigrator  # Add this import

logger = logging.getLogger(__name__)

class DatabaseManager:
    """Менеджер для работы с базой данных"""
    
    def __init__(self, database_url: str = "sqlite+aiosqlite:///data/jobs.db"):
        self.database_url = database_url
        self.engine = None
        self.async_session = None
        
    async def initialize(self):
        """Инициализация подключения к базе данных"""
        # Создаем директорию для базы данных если её нет
        os.makedirs(os.path.dirname(self.database_url.replace("sqlite+aiosqlite:///", "")), exist_ok=True)
        
        self.engine = create_async_engine(
            self.database_url,
            echo=False,  # Установить True для отладки SQL запросов
            pool_pre_ping=True
        )
        
        self.async_session = sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False
        )
        
        # Создаем таблицы если их нет
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        
        # Выполняем миграции для существующих таблиц
        db_path = self.database_url.replace("sqlite+aiosqlite:///", "")
        if os.path.exists(db_path):
            migrator = DatabaseMigrator(db_path)
            migrator.run_migrations()
        
        logger.info("Database initialized successfully")
    
    @asynccontextmanager
    async def get_session(self):
        """Контекстный менеджер для получения сессии базы данных"""
        async with self.async_session() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()
    
    # Методы для работы с вакансиями
    async def save_job(self, job_data: JobData) -> bool:
        """Сохраняет вакансию в базу данных"""
        try:
            async with self.get_session() as session:
                # Проверяем, есть ли уже такая вакансия
                existing = await session.execute(
                    select(Job).where(Job.source_url == job_data.source_url)
                )
                if existing.scalar_one_or_none():
                    logger.debug(f"Job already exists: {job_data.source_url}")
                    return False
                
                job = Job(
                    id=job_data.id,
                    title=job_data.title,
                    company=job.company,
                    description=job.description,
                    location=job.location,
                    salary=job.salary,
                    source_url=job.source_url,
                    source_type=job.source_type,
                    contact_info=job.contact_info,
                    tags=job.tags,
                    score=job.score,
                    semantic_score=job.semantic_score,  # Add semantic_score
                    semantic_details=job.semantic_details,  # Add semantic_details
                    processed_at=datetime.utcnow()
                )
                
                session.add(job)
                await session.commit()
                logger.info(f"Saved job: {job_data.title} at {job_data.company}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving job: {e}")
            return False
    
    async def get_unsent_jobs(self, limit: int = 50) -> List[Job]:
        """Получает неотправленные вакансии"""
        async with self.get_session() as session:
            result = await session.execute(
                select(Job)
                .where(and_(Job.is_sent == False, Job.is_archived == False))
                .order_by(Job.score.desc(), Job.created_at.desc())
                .limit(limit)
            )
            return result.scalars().all()

    async def job_hash_exists(self, job_hash: str) -> bool:
        """Проверяет, существует ли хэш вакансии"""
        async with self.get_session() as session:
            result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
            return result.scalar_one_or_none() is not None

    async def save_job_hash(self, job_hash: str, job_id: str) -> bool:
        """Сохраняет хэш вакансии"""
        try:
            async with self.get_session() as session:
                existing = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
                if existing.scalar_one_or_none():
                    return False
                session.add(JobHash(hash=job_hash, job_id=job_id))
                await session.commit()
                return True
        except Exception as e:
            logger.error(f"Error saving job hash: {e}")
            return False

    async def is_jobhash_sent(self, job_hash: str) -> bool:
        """Проверяет, помечен ли хэш как отправленный"""
        async with self.get_session() as session:
            result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
            row = result.scalar_one_or_none()
            return bool(row and getattr(row, 'is_sent', False))

    async def mark_jobhash_sent(self, job_hash: str) -> bool:
        """Помечает хэш как отправленный"""
        try:
            async with self.get_session() as session:
                result = await session.execute(select(JobHash).where(JobHash.hash == job_hash))
                row = result.scalar_one_or_none()
                if row:
                    row.is_sent = True
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error marking job hash as sent: {e}")
            return False
    
    async def mark_job_as_sent(self, job_id: str) -> bool:
        """Отмечает вакансию как отправленную"""
        try:
            async with self.get_session() as session:
                result = await session.execute(select(Job).where(Job.id == job_id))
                job = result.scalar_one_or_none()
                if job:
                    job.is_sent = True
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error marking job as sent: {e}")
            return False
    
    async def get_jobs_by_filter(self, job_filter: dict, limit: int = 100) -> List[Job]:
        """Получает вакансии по фильтру"""
        async with self.get_session() as session:
            query = select(Job).where(Job.is_archived == False)
            
            if job_filter.get('keywords_include'):
                # Простой поиск по ключевым словам в заголовке и описании
                keywords = job_filter['keywords']
                keyword_conditions = []
                for keyword in keywords:
                    keyword_conditions.append(
                        or_(
                            Job.title.ilike(f'%{keyword}%'),
                            Job.description.ilike(f'%{keyword}%')
                        )
                    )
                query = query.where(or_(*keyword_conditions))
            
            if job_filter.get('min_score'):
                query = query.where(Job.score >= job_filter['min_score'])
            
            if job_filter.get('require_contact'):
                query = query.where(Job.contact_info.isnot(None))
            
            query = query.order_by(Job.score.desc(), Job.created_at.desc()).limit(limit)
            
            result = await session.execute(query)
            return result.scalars().all()
    
    # Методы для работы с источниками
    async def save_telegram_source(self, channel_username: str, channel_id: str = None, channel_title: str = None) -> bool:
        """Сохраняет источник Telegram канала"""
        try:
            async with self.get_session() as session:
                # Проверяем, есть ли уже такой источник
                existing = await session.execute(
                    select(TelegramSource).where(TelegramSource.channel_username == channel_username)
                )
                if existing.scalar_one_or_none():
                    logger.debug(f"Telegram source already exists: {channel_username}")
                    return False
                
                source = TelegramSource(
                    channel_username=channel_username,
                    channel_id=channel_id,
                    channel_title=channel_title
                )
                
                session.add(source)
                await session.commit()
                logger.info(f"Saved Telegram source: {channel_username}")
                return True
                
        except Exception as e:
            logger.error(f"Error saving Telegram source: {e}")
            return False
    
    async def get_active_telegram_sources(self) -> List[TelegramSource]:
        """Получает активные Telegram источники"""
        async with self.get_session() as session:
            result = await session.execute(
                select(TelegramSource).where(TelegramSource.is_active == True)
            )
            return result.scalars().all()
    
    async def update_telegram_source_last_message(self, channel_username: str, last_message_id: int) -> bool:
        """Обновляет ID последнего сообщения для Telegram источника"""
        try:
            async with self.get_session() as session:
                result = await session.execute(
                    select(TelegramSource).where(TelegramSource.channel_username == channel_username)
                )
                source = result.scalar_one_or_none()
                if source:
                    source.last_message_id = last_message_id
                    source.last_updated = datetime.utcnow()
                    await session.commit()
                    return True
                return False
        except Exception as e:
            logger.error(f"Error updating Telegram source: {e}")
            return False

    async def get_telegram_source(self, channel_username: str) -> Optional[TelegramSource]:
        """Возвращает запись источника Telegram по username (или None)"""
        async with self.get_session() as session:
            result = await session.execute(
                select(TelegramSource).where(TelegramSource.channel_username == channel_username)
            )
            return result.scalar_one_or_none()
    
    # Методы для логирования
    async def log_job_processing(self, job_id: str, step: str, status: str, details: dict = None):
        """Логирует шаг обработки вакансии"""
        try:
            async with self.get_session() as session:
                log_entry = JobProcessingLog(
                    job_id=job_id,
                    processing_step=step,
                    status=status,
                    details=details or {}
                )
                session.add(log_entry)
                await session.commit()
        except Exception as e:
            logger.error(f"Error logging job processing: {e}")
    
    async def cleanup_old_data(self, days_to_keep: int = 30):
        """Очищает старые данные"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            
            async with self.get_session() as session:
                # Архивируем старые вакансии
                old_jobs = await session.execute(
                    select(Job).where(Job.created_at < cutoff_date)
                )
                for job in old_jobs.scalars():
                    job.is_archived = True
                
                # Удаляем старые логи
                await session.execute(
                    JobProcessingLog.__table__.delete().where(
                        JobProcessingLog.created_at < cutoff_date
                    )
                )
                
                await session.commit()
                logger.info(f"Cleaned up data older than {days_to_keep} days")
                
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    async def close(self):
        """Закрывает соединение с базой данных"""
        if self.engine:
            await self.engine.dispose()
            logger.info("Database connection closed")

    # Heartbeat воркеров
    async def upsert_worker_heartbeat(self, worker_name: str, pid: int, status: str = 'running'):
        async with self.get_session() as session:
            result = await session.execute(select(WorkerStatus).where(WorkerStatus.worker_name == worker_name))
            ws = result.scalar_one_or_none()
            now = datetime.utcnow()
            if ws:
                ws.pid = pid
                ws.status = status
                ws.last_heartbeat = now
            else:
                ws = WorkerStatus(worker_name=worker_name, pid=pid, status=status, last_heartbeat=now, started_at=now)
                session.add(ws)
            await session.commit()

    async def list_workers_status(self) -> list[dict]:
        async with self.get_session() as session:
            result = await session.execute(select(WorkerStatus))
            rows = []
            for ws in result.scalars().all():
                rows.append({
                    'worker_name': ws.worker_name,
                    'pid': ws.pid,
                    'status': ws.status,
                    'last_heartbeat': ws.last_heartbeat,
                    'started_at': ws.started_at,
                })
            return rows

    async def get_total_jobs_count(self) -> int:
        """Возвращает общее количество вакансий"""
        async with self.get_session() as session:
            result = await session.execute(select(func.count(Job.id)))
            return result.scalar_one()

    async def get_sent_jobs_count(self) -> int:
        """Возвращает количество отправленных вакансий"""
        async with self.get_session() as session:
            result = await session.execute(select(func.count(Job.id)).where(Job.is_sent == True))
            return result.scalar_one()

    async def get_hidden_jobs_count(self) -> int:
        """Возвращает количество скрытых (архивированных) вакансий"""
        async with self.get_session() as session:
            result = await session.execute(select(func.count(Job.id)).where(Job.is_archived == True))
            return result.scalar_one()

    async def get_letters_generated_count(self) -> int:
        """Возвращает количество вакансий, для которых было сгенерировано письмо"""
        async with self.get_session() as session:
            result = await session.execute(
                select(func.count(JobProcessingLog.id)).where(
                    JobProcessingLog.processing_step == 'letter_generated'
                )
            )
            return result.scalar_one()
# Модели данных для системы автоматизации поиска работы
from datetime import datetime
from typing import Optional, Dict, List, Any
from dataclasses import dataclass, field
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Float, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

Base = declarative_base()

@dataclass
class JobData:
    """Модель данных для вакансии (для внутреннего использования)"""
    id: str
    title: str
    company: str
    description: str
    location: Optional[str] = None
    salary: Optional[str] = None
    source_url: str = ""
    source_type: str = ""  # 'rss', 'telegram', 'web_scraping'
    contact_info: Optional[Dict[str, List[str]]] = None
    tags: List[str] = field(default_factory=list)
    score: float = 0.0  # Финальный семантический скор
    semantic_score: float = 0.0  # Детальный семантический скор
    semantic_details: Optional[Dict[str, Any]] = None  # Детали анализа
    created_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    
class Job(Base):
    """Таблица вакансий в базе данных"""
    __tablename__ = 'jobs'
    
    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    company = Column(String, nullable=False)
    description = Column(Text)
    location = Column(String)
    salary = Column(String)
    source_url = Column(String, unique=True, nullable=False)
    source_type = Column(String, nullable=False)
    contact_info = Column(JSON)  # {"telegram": [...], "email": [...], "phone": [...]}
    tags = Column(JSON)  # Список тегов
    score = Column(Float, default=0.0)
    semantic_score = Column(Float, default=0.0)  # Детальный семантический скор
    semantic_details = Column(JSON)  # Детали анализа
    created_at = Column(DateTime, default=func.now())
    processed_at = Column(DateTime)
    is_sent = Column(Boolean, default=False)
    is_archived = Column(Boolean, default=False)

class JobHash(Base):
    """Таблица уникальных хэшей вакансий для дедупликации"""
    __tablename__ = 'job_hashes'

    hash = Column(String, primary_key=True)
    job_id = Column(String, nullable=False)
    created_at = Column(DateTime, default=func.now())
    processed_at = Column(DateTime)
    is_sent = Column(Boolean, default=False)
    is_archived = Column(Boolean, default=False)
    
class WorkerStatus(Base):
    """Статусы воркеров и их heartbeat"""
    __tablename__ = 'worker_status'

    worker_name = Column(String, primary_key=True)
    pid = Column(Integer, nullable=False)
    status = Column(String, default='running')  # running|stopped|error
    last_heartbeat = Column(DateTime, default=func.now())
    started_at = Column(DateTime, default=func.now())

class TelegramSource(Base):
    """Таблица источников Telegram каналов"""
    __tablename__ = 'telegram_sources'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_username = Column(String, unique=True, nullable=False)
    channel_id = Column(String, unique=True)
    channel_title = Column(String)
    last_message_id = Column(Integer, default=0)
    last_updated = Column(DateTime, default=func.now())
    is_active = Column(Boolean, default=True)
    total_jobs_found = Column(Integer, default=0)

class RSSSource(Base):
    """Таблица источников RSS"""
    __tablename__ = 'rss_sources'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    url = Column(String, unique=True, nullable=False)
    last_updated = Column(DateTime)
    last_etag = Column(String)  # Для эффективной загрузки RSS
    last_modified = Column(String)
    is_active = Column(Boolean, default=True)
    total_jobs_found = Column(Integer, default=0)

class WebSource(Base):
    """Таблица источников веб-сайтов"""
    __tablename__ = 'web_sources'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    base_url = Column(String, nullable=False)
    scraper_type = Column(String, nullable=False)  # 'static', 'dynamic'
    last_scraped = Column(DateTime)
    is_active = Column(Boolean, default=True)
    total_jobs_found = Column(Integer, default=0)
    scraping_rules = Column(JSON)  # Правила парсинга для каждого сайта

class UserFilter(Base):
    """Таблица пользовательских фильтров"""
    __tablename__ = 'user_filters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    keywords_include = Column(JSON)  # Список ключевых слов для включения
    keywords_exclude = Column(JSON)  # Список ключевых слов для исключения
    min_salary = Column(Integer)
    max_salary = Column(Integer)
    locations = Column(JSON)  # Список локаций
    remote_only = Column(Boolean, default=False)
    min_score = Column(Float, default=0.0)
    require_contact = Column(Boolean, default=False)  # Требовать наличие контактов
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())

class JobProcessingLog(Base):
    """Таблица логов обработки вакансий"""
    __tablename__ = 'job_processing_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String, nullable=False)
    processing_step = Column(String, nullable=False)  # 'collected', 'filtered', 'scored', 'sent'
    status = Column(String, nullable=False)  # 'success', 'error', 'skipped'
    details = Column(JSON)  # Дополнительная информация
    created_at = Column(DateTime, default=func.now())

class ScrapingSession(Base):
    """Таблица сессий скрапинга"""
    __tablename__ = 'scraping_sessions'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    source_type = Column(String, nullable=False)  # 'telegram', 'rss', 'web'
    source_id = Column(Integer, nullable=False)
    started_at = Column(DateTime, default=func.now())
    finished_at = Column(DateTime)
    status = Column(String, nullable=False)  # 'running', 'completed', 'failed'
    jobs_collected = Column(Integer, default=0)
    errors = Column(JSON)  # Список ошибок

@dataclass  
class JobFilter:
    """Фильтр для вакансий (для внутреннего использования)"""
    keywords_include: List[str] = field(default_factory=list)
    keywords_exclude: List[str] = field(default_factory=list)
    min_salary: Optional[int] = None
    max_salary: Optional[int] = None
    locations: List[str] = field(default_factory=list)
    remote_only: bool = False
    min_score: float = 0.0
    require_contact: bool = False
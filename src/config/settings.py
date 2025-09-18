# Система конфигурации приложения
import os
import yaml
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

@dataclass
class TelegramConfig:
    """Конфигурация Telegram"""
    # Для Telethon (скрапинг) - убираем значения по умолчанию
    api_id: str
    api_hash: str
    phone: str
    # Для бота (уведомления) - убираем значения по умолчанию
    bot_token: str
    chat_id: str
    
    # Поля со значениями по умолчанию должны идти после обязательных
    session_name: str = "job_automation"
    
    # Каналы для мониторинга
    channels: List[str] = field(default_factory=list)
    
    # Настройки сбора
    initial_hours_back: int = 24
    regular_hours_back: int = 1
    max_messages_per_channel: int = 50

@dataclass
class TrelloConfig:
    """Конфигурация Trello"""
    api_key: str = ""
    token: str = ""
    board_id: str = ""
    default_list: str = "🆕 Новые вакансии"

@dataclass
class DatabaseConfig:
    """Конфигурация базы данных"""
    url: str = "sqlite+aiosqlite:///data/jobs.db"
    echo: bool = False
    pool_size: int = 10
    max_overflow: int = 20

@dataclass
class ScrapingConfig:
    """Конфигурация скрапинга"""
    # Общие настройки
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    request_delay: float = 2.0
    max_retries: int = 3
    timeout: int = 30
    
    # Настройки первого запуска
    initial_rss_days_back: int = 7
    initial_web_days_back: int = 3
    
    # Обычная работа
    regular_rss_days_back: int = 1
    regular_web_days_back: int = 1
    
    # RSS источники
    rss_sources: List[Dict[str, str]] = field(default_factory=list)
    
    # Веб-источники
    web_sources: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class FilteringConfig:
    """Конфигурация фильтрации"""
    # Ключевые слова для включения
    keywords_include: List[str] = field(default_factory=list)
    
    # Ключевые слова для исключения
    keywords_exclude: List[str] = field(default_factory=list)
    
    # Минимальный рейтинг
    min_score: float = 0.0
    
    # Требовать наличие контактов
    require_contact: bool = False
    
    # Только удаленная работа
    remote_only: bool = False
    
    # Предпочитаемые локации
    preferred_locations: List[str] = field(default_factory=list)

@dataclass
class SchedulingConfig:
    """Конфигурация планировщика"""
    # Интервалы проверки (в минутах)
    telegram_check_interval: int = 30
    rss_check_interval: int = 60
    web_scraping_interval: int = 120
    
    # Время отправки ежедневной сводки
    daily_summary_time: str = "09:00"
    
    # Максимальное количество вакансий за раз
    max_jobs_per_run: int = 50
    
    # Отправлять ли немедленные уведомления
    immediate_notifications: bool = True

@dataclass
class RabbitConfig:
    """Конфигурация очередей RabbitMQ"""
    url: str = "amqp://guest:guest@localhost/"
    queue_jobs_in: str = "jobs_in"
    queue_jobs_for_scoring: str = "jobs_for_scoring"
    queue_jobs_to_send: str = "jobs_to_send"

@dataclass
class LoggingConfig:
    """Конфигурация логирования"""
    level: str = "INFO"
    format: str = "{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name: <30} | {message}"
    file_path: str = "logs/job_automation.log"
    rotation: str = "1 day"
    retention: str = "30 days"

@dataclass
class AppConfig:
    """Основная конфигурация приложения"""
    # We can't use default_factory for TelegramConfig because it has required parameters
    # Instead, we'll initialize it in the ConfigManager
    telegram: TelegramConfig = None
    trello: TrelloConfig = field(default_factory=TrelloConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    scraping: ScrapingConfig = field(default_factory=ScrapingConfig)
    filtering: FilteringConfig = field(default_factory=FilteringConfig)
    scheduling: SchedulingConfig = field(default_factory=SchedulingConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    rabbit: RabbitConfig = field(default_factory=RabbitConfig)

    # Общие настройки
    environment: str = "development"
    debug: bool = False
    data_retention_days: int = 30

class ConfigManager:
    """Менеджер конфигурации"""
    
    def __init__(self, config_path: str = "config/settings.yaml"):
        self.config_path = Path(config_path)
        self.config: Optional[AppConfig] = None
    
    def load_config(self) -> AppConfig:
        """Загружает конфигурацию из файла и переменных окружения"""
        # Загружаем переменные окружения
        load_dotenv()
        
        # Создаем базовую конфигурацию
        config = AppConfig()
        # Initialize telegram config separately since it has required parameters
        config.telegram = TelegramConfig(
            api_id="", 
            api_hash="", 
            phone="", 
            bot_token="", 
            chat_id=""
        )
        
        # Загружаем из YAML файла если существует
        if self.config_path.exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                yaml_config = yaml.safe_load(f)
                config = self._merge_yaml_config(config, yaml_config)
        
        # Переопределяем значениями из переменных окружения
        config = self._override_with_env_vars(config)
        
        # Валидируем конфигурацию
        self._validate_config(config)
        
        self.config = config
        logger.info("Configuration loaded successfully")
        return config
    
    def _merge_yaml_config(self, config: AppConfig, yaml_config: Dict[str, Any]) -> AppConfig:
        """Объединяет базовую конфигурацию с YAML файлом"""
        # Telegram
        if 'telegram' in yaml_config:
            tg_config = yaml_config['telegram']
            config.telegram.api_id = tg_config.get('api_id', config.telegram.api_id)
            config.telegram.api_hash = tg_config.get('api_hash', config.telegram.api_hash)
            config.telegram.phone = tg_config.get('phone', config.telegram.phone)
            config.telegram.bot_token = tg_config.get('bot_token', config.telegram.bot_token)
            config.telegram.chat_id = tg_config.get('chat_id', config.telegram.chat_id)
            config.telegram.session_name = tg_config.get('session_name', config.telegram.session_name)
            config.telegram.initial_hours_back = tg_config.get('initial_hours_back', config.telegram.initial_hours_back)
            config.telegram.regular_hours_back = tg_config.get('regular_hours_back', config.telegram.regular_hours_back)
            config.telegram.max_messages_per_channel = tg_config.get('max_messages_per_channel', config.telegram.max_messages_per_channel)
        
        # Trello
        if 'trello' in yaml_config:
            trello_config = yaml_config['trello']
            config.trello.api_key = trello_config.get('api_key', config.trello.api_key)
            config.trello.token = trello_config.get('token', config.trello.token)
            config.trello.board_id = trello_config.get('board_id', config.trello.board_id)
            config.trello.default_list = trello_config.get('default_list', config.trello.default_list)
        
        # Database
        if 'database' in yaml_config:
            db_config = yaml_config['database']
            config.database.url = db_config.get('url', config.database.url)
            config.database.echo = db_config.get('echo', config.database.echo)
        
        # Scraping
        if 'scraping' in yaml_config:
            scraping_config = yaml_config['scraping']
            config.scraping.request_delay = scraping_config.get('request_delay', config.scraping.request_delay)
            config.scraping.max_retries = scraping_config.get('max_retries', config.scraping.max_retries)
            config.scraping.timeout = scraping_config.get('timeout', config.scraping.timeout)
            
            # Настройки первого запуска
            if 'initial_collection' in scraping_config:
                initial_config = scraping_config['initial_collection']
                config.scraping.initial_rss_days_back = initial_config.get('rss_days_back', config.scraping.initial_rss_days_back)
                config.scraping.initial_web_days_back = initial_config.get('web_days_back', config.scraping.initial_web_days_back)
            
            # Обычная работа
            if 'regular_collection' in scraping_config:
                regular_config = scraping_config['regular_collection']
                config.scraping.regular_rss_days_back = regular_config.get('rss_days_back', config.scraping.regular_rss_days_back)
                config.scraping.regular_web_days_back = regular_config.get('web_days_back', config.scraping.regular_web_days_back)
        
        # Filtering
        if 'filtering' in yaml_config:
            filter_config = yaml_config['filtering']
            config.filtering.keywords_include = filter_config.get('keywords_include', config.filtering.keywords_include)
            config.filtering.keywords_exclude = filter_config.get('keywords_exclude', config.filtering.keywords_exclude)
            config.filtering.min_score = filter_config.get('min_score', config.filtering.min_score)
            config.filtering.require_contact = filter_config.get('require_contact', config.filtering.require_contact)
            config.filtering.remote_only = filter_config.get('remote_only', config.filtering.remote_only)
            config.filtering.preferred_locations = filter_config.get('preferred_locations', config.filtering.preferred_locations)
        
        # Scheduling
        if 'scheduling' in yaml_config:
            sched_config = yaml_config['scheduling']
            config.scheduling.telegram_check_interval = sched_config.get('telegram_check_interval', config.scheduling.telegram_check_interval)
            config.scheduling.rss_check_interval = sched_config.get('rss_check_interval', config.scheduling.rss_check_interval)
            config.scheduling.web_scraping_interval = sched_config.get('web_scraping_interval', config.scheduling.web_scraping_interval)
            config.scheduling.daily_summary_time = sched_config.get('daily_summary_time', config.scheduling.daily_summary_time)
            config.scheduling.max_jobs_per_run = sched_config.get('max_jobs_per_run', config.scheduling.max_jobs_per_run)
            config.scheduling.immediate_notifications = sched_config.get('immediate_notifications', config.scheduling.immediate_notifications)

        # RabbitMQ
        if 'rabbit' in yaml_config:
            rb = yaml_config['rabbit']
            config.rabbit.url = rb.get('url', config.rabbit.url)
            config.rabbit.queue_jobs_in = rb.get('queue_jobs_in', config.rabbit.queue_jobs_in)
            config.rabbit.queue_jobs_for_scoring = rb.get('queue_jobs_for_scoring', config.rabbit.queue_jobs_for_scoring)
            config.rabbit.queue_jobs_to_send = rb.get('queue_jobs_to_send', config.rabbit.queue_jobs_to_send)

        # Global feature flags (удалено use_queues)
        
        # Logging
        if 'logging' in yaml_config:
            log_config = yaml_config['logging']
            config.logging.level = log_config.get('level', config.logging.level)
            config.logging.format = log_config.get('format', config.logging.format)
            config.logging.file_path = log_config.get('file_path', config.logging.file_path)
            config.logging.rotation = log_config.get('rotation', config.logging.rotation)
            config.logging.retention = log_config.get('retention', config.logging.retention)
        
        # General settings
        config.environment = yaml_config.get('environment', config.environment)
        config.debug = yaml_config.get('debug', config.debug)
        config.data_retention_days = yaml_config.get('data_retention_days', config.data_retention_days)
        
        return config
    
    def _override_with_env_vars(self, config: AppConfig) -> AppConfig:
        """Переопределяет конфигурацию переменными окружения"""
        # Telegram
        config.telegram.api_id = os.getenv('TELEGRAM_API_ID', config.telegram.api_id)
        config.telegram.api_hash = os.getenv('TELEGRAM_API_HASH', config.telegram.api_hash)
        config.telegram.phone = os.getenv('TELEGRAM_PHONE', config.telegram.phone)
        config.telegram.bot_token = os.getenv('TELEGRAM_BOT_TOKEN', config.telegram.bot_token)
        config.telegram.chat_id = os.getenv('TELEGRAM_CHAT_ID', config.telegram.chat_id)
        
        # Trello
        config.trello.api_key = os.getenv('TRELLO_API_KEY', config.trello.api_key)
        config.trello.token = os.getenv('TRELLO_TOKEN', config.trello.token)
        config.trello.board_id = os.getenv('TRELLO_BOARD_ID', config.trello.board_id)
        
        # Database
        config.database.url = os.getenv('DATABASE_URL', config.database.url)
        
        # General
        config.environment = os.getenv('ENVIRONMENT', config.environment)
        config.debug = os.getenv('DEBUG', str(config.debug)).lower() == 'true'
        # Queues (только URL и имена очередей)
        config.rabbit.url = os.getenv('RABBIT_URL', config.rabbit.url)
        config.rabbit.queue_jobs_in = os.getenv('RABBIT_QUEUE_JOBS_IN', config.rabbit.queue_jobs_in)
        config.rabbit.queue_jobs_for_scoring = os.getenv('RABBIT_QUEUE_JOBS_FOR_SCORING', config.rabbit.queue_jobs_for_scoring)
        config.rabbit.queue_jobs_to_send = os.getenv('RABBIT_QUEUE_JOBS_TO_SEND', config.rabbit.queue_jobs_to_send)
        
        # Logging level
        config.logging.level = os.getenv('LOG_LEVEL', config.logging.level)
        
        return config
    
    def _validate_config(self, config: AppConfig):
        """Валидирует конфигурацию"""
        errors = []
        
        # Проверяем обязательные поля для Telegram бота (не для скрапинга)
        if not config.telegram.bot_token:
            errors.append("TELEGRAM_BOT_TOKEN is required")
        if not config.telegram.chat_id:
            errors.append("TELEGRAM_CHAT_ID is required")
        
        # Проверяем Trello (опционально)
        if config.trello.api_key and not config.trello.token:
            errors.append("TRELLO_TOKEN is required when TRELLO_API_KEY is set")
        
        if errors:
            error_msg = "Configuration validation failed:\n" + "\n".join(errors)
            logger.error(error_msg)
            raise ValueError(error_msg)
    
    def save_default_config(self):
        """Сохраняет дефолтную конфигурацию в файл"""
        default_config = self._create_default_config_dict()
        
        # Создаем директорию если её нет
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(default_config, f, default_flow_style=False, allow_unicode=True, indent=2)
        
        logger.info(f"Default configuration saved to {self.config_path}")
    
    def _create_default_config_dict(self) -> Dict[str, Any]:
        """Создает словарь с дефолтной конфигурацией"""
        return {
            'telegram': {
                'api_id': '',
                'api_hash': '',
                'phone': '',
                'bot_token': '',
                'chat_id': '',
                'session_name': 'job_automation',
                'initial_hours_back': 24,
                'regular_hours_back': 1,
                'max_messages_per_channel': 50
            },
            'trello': {
                'api_key': '',
                'token': '',
                'board_id': '',
                'default_list': '🆕 Новые вакансии'
            },
            'database': {
                'url': 'sqlite+aiosqlite:///data/jobs.db',
                'echo': False
            },
            'scraping': {
                'request_delay': 2.0,
                'max_retries': 3,
                'timeout': 30
            },
            'filtering': {
                'keywords_include': [],
                'keywords_exclude': [],
                'min_score': 0.0,
                'require_contact': False,
                'remote_only': False,
                'preferred_locations': []
            },
            'scheduling': {
                'telegram_check_interval': 30,
                'rss_check_interval': 60,
                'web_scraping_interval': 120,
                'daily_summary_time': '09:00',
                'max_jobs_per_run': 50,
                'immediate_notifications': True
            },
            'rabbit': {
                'url': 'amqp://guest:guest@localhost/',
                'queue_jobs_in': 'jobs_in',
                'queue_jobs_for_scoring': 'jobs_for_scoring',
                'queue_jobs_to_send': 'jobs_to_send'
            },
            'logging': {
                'level': 'INFO',
                'file_path': 'logs/job_automation.log',
                'rotation': '1 day',
                'retention': '30 days'
            },
            'environment': 'development',
            'debug': False,
            'data_retention_days': 30
        }

# Глобальный экземпляр менеджера конфигурации
config_manager = ConfigManager()

def get_config() -> AppConfig:
    """Получает текущую конфигурацию"""
    if config_manager.config is None:
        return config_manager.load_config()
    return config_manager.config
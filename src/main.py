# Главное приложение для координации всех модулей
import asyncio
import signal
import sys
import os
import logging
from datetime import datetime, time
from typing import Dict, Any, Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

# Добавляем путь к src в sys.path
src_path = os.path.dirname(os.path.abspath(__file__))
if src_path not in sys.path:
    sys.path.insert(0, src_path)

# Импорты наших модулей
from config.settings import get_config, ConfigManager
from config.sources_manager import SourcesConfigManager
from storage.database import DatabaseManager
from storage.app_state import AppStateManager
from processors.job_processor import JobProcessor
from collectors.telegram_scraper import TelegramScraper
from collectors.rss_collector import RSSCollector
from collectors.web_scraper import WebScraper
from integrations.telegram_bot import TelegramNotifier
from integrations.trello_client import TrelloIntegration

class JobAutomationApp:
    """Главное приложение автоматизации поиска работы"""
    
    def __init__(self):
        self.config = None
        self.sources_config = None
        self.sources_manager = None
        self.db_manager = None
        self.state_manager = None
        self.job_processor = None
        self.telegram_scraper = None
        self.rss_collector = None
        self.web_scraper = None
        self.telegram_notifier = None
        self.trello_client = None
        self.scheduler = None
        self.is_running = False
    
    async def initialize(self):
        """Инициализация всех компонентов приложения"""
        logger.info("🚀 Initializing Job Automation App")
        
        # Создаем необходимые директории
        os.makedirs('data', exist_ok=True)
        os.makedirs('logs', exist_ok=True)
        
        # Загрузка конфигурации
        config_manager = ConfigManager()
        self.config = config_manager.load_config()
        
        # Загрузка конфигурации источников
        self.sources_manager = SourcesConfigManager()
        self.sources_config = self.sources_manager.load_sources_config()
        
        # Настройка логирования
        self._setup_logging()
        
        # Инициализация менеджера состояния
        self.state_manager = AppStateManager()
        
        # Инициализация базы данных
        self.db_manager = DatabaseManager(self.config.database.url)
        await self.db_manager.initialize()
        
        # Инициализация обработчика вакансий
        self.job_processor = JobProcessor(self.db_manager)
        
        # Инициализация коллекторов данных
        await self._initialize_collectors()
        
        # Инициализация интеграций
        await self._initialize_integrations()
        
        # Инициализация планировщика
        self._initialize_scheduler()
        
        logger.info("✅ All components initialized successfully")
    
    def _setup_logging(self):
        """Настройка системы логирования"""
        # Удаляем стандартный логгер loguru
        logger.remove()

        # Фильтр: пропускаем только логи семантического анализа
        def semantic_only_filter(record):
            try:
                name = record["name"]
                level_no = record["level"].no
            except Exception:
                return True
            # Всегда пропускаем предупреждения и выше для диагностики конфигурации
            if level_no >= 30:
                return True
            return (
                name.startswith("processors.semantic")
                or name.startswith("processors.scoring")
                or name.startswith("processors.enhanced_scorer")
                or name.startswith("processors.pipeline")
                or name.startswith("collectors.telegram_scraper")
            )

        # Добавляем консольный логгер
        logger.add(
            sys.stdout,
            format=self.config.logging.format,
            level=self.config.logging.level,
            colorize=True,
            filter=semantic_only_filter
        )

        # Добавляем файловый логгер
        logger.add(
            self.config.logging.file_path,
            format=self.config.logging.format,
            level=self.config.logging.level,
            rotation=self.config.logging.rotation,
            retention=self.config.logging.retention,
            compression="zip",
            filter=semantic_only_filter
        )

        # Перенаправляем стандартный logging в loguru
        class InterceptHandler(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                try:
                    level = logger.level(record.levelname).name
                except Exception:
                    level = record.levelno

                # Используем фиксированную глубину для корректного разрешения исходного модуля
                logger.opt(depth=6, exception=record.exc_info).log(level, record.getMessage())

        # Настраиваем корневой логгер стандартной библиотеки
        root_level = getattr(logging, str(self.config.logging.level).upper(), logging.INFO)
        logging.root.handlers = []
        logging.root.setLevel(root_level)
        logging.basicConfig(handlers=[InterceptHandler()], level=root_level)

        # Включаем пропагацию для модульных логгеров (если где-то висят старые хендлеры)
        for name in list(logging.Logger.manager.loggerDict.keys()):
            logger_obj = logging.getLogger(name)
            logger_obj.propagate = True
            logger_obj.handlers = []

        logger.info("📝 Logging system configured (with std logging intercept)")
    
    async def _initialize_collectors(self):
        """Инициализация коллекторов данных"""
        logger.info("🔍 Initializing data collectors")
        
        # Получаем API конфигурацию Telegram
        telegram_api_config = self.sources_manager.get_telegram_api_config()
        
        # Telegram скрапер
        if telegram_api_config['api_id'] and telegram_api_config['api_hash']:
            self.telegram_scraper = TelegramScraper(
                api_id=telegram_api_config['api_id'],
                api_hash=telegram_api_config['api_hash'],
                phone=telegram_api_config['phone']
            )
            await self.telegram_scraper.initialize()
            
            # Добавляем каналы из индивидуальной конфигурации
            enabled_channels = self.sources_config.get_enabled_telegram_channels()
            channel_names = [ch.name for ch in enabled_channels]
            if channel_names:
                await self.telegram_scraper.add_channels(channel_names)
            logger.info(f"📱 Telegram scraper initialized with {len(enabled_channels)} channels")
        else:
            logger.warning("⚠️ Telegram scraper not configured")
        
        # RSS коллектор
        self.rss_collector = RSSCollector()
        await self.rss_collector.initialize()
        
        # Добавляем RSS источники из индивидуальной конфигурации
        enabled_rss_sources = self.sources_config.get_enabled_rss_sources()
        if enabled_rss_sources:
            # Преобразуем в формат для старого метода
            rss_config_list = []
            for rss_source in enabled_rss_sources:
                rss_config_list.append({
                    'name': rss_source.name,
                    'url': rss_source.url,
                    'timeout': rss_source.timeout,
                    'max_retries': rss_source.max_retries
                })
            self.rss_collector.add_sources_from_config(rss_config_list)
        logger.info(f"📰 RSS collector initialized with {len(enabled_rss_sources)} sources")
        
        # Веб-скрапер
        self.web_scraper = WebScraper()
        await self.web_scraper.initialize()
        
        # Добавляем веб-источники из индивидуальной конфигурации
        enabled_web_sources = self.sources_config.get_enabled_web_sources()
        if enabled_web_sources:
            # Преобразуем в формат для старого метода
            web_config_list = []
            for web_source in enabled_web_sources:
                web_config_list.append({
                    'name': web_source.name,
                    'base_url': web_source.base_url,
                    'scraper_type': web_source.scraper_type,
                    'timeout': web_source.timeout,
                    'max_retries': web_source.max_retries,
                    'request_delay': web_source.request_delay,
                    'search_urls': web_source.search_urls
                })
            self.web_scraper.add_sources_from_config(web_config_list)
        logger.info(f"🌐 Web scraper initialized with {len(enabled_web_sources)} sources")
    
    async def _initialize_integrations(self):
        """Инициализация интеграций с внешними сервисами"""
        logger.info("🔌 Initializing integrations")
        
        # Получаем API конфигурацию Telegram
        telegram_api_config = self.sources_manager.get_telegram_api_config()
        
        # Telegram бот для уведомлений
        if telegram_api_config['bot_token'] and telegram_api_config['chat_id']:
            self.telegram_notifier = TelegramNotifier(
                bot_token=telegram_api_config['bot_token'],
                chat_id=telegram_api_config['chat_id'],
                db_manager=self.db_manager,
                force_collect_callback=self.force_collect
            )
            await self.telegram_notifier.initialize()
            logger.info("🤖 Telegram notifier initialized")
        else:
            logger.warning("⚠️ Telegram notifier not configured")
        
        # Trello клиент
        if self.config.trello.api_key and self.config.trello.token:
            try:
                self.trello_client = TrelloIntegration(
                    api_key=self.config.trello.api_key,
                    token=self.config.trello.token,
                    board_id=self.config.trello.board_id
                )
                await self.trello_client.initialize()
                logger.info("📋 Trello client initialized")
            except Exception as e:
                logger.warning(f"⚠️ Trello client initialization failed: {e}")
                logger.warning("⚠️ Continuing without Trello integration")
                self.trello_client = None
        else:
            logger.warning("⚠️ Trello client not configured")
    
    def _initialize_scheduler(self):
        """Инициализация планировщика задач с индивидуальными настройками"""
        logger.info("⏰ Initializing scheduler with individual source settings")
        
        self.scheduler = AsyncIOScheduler()
        
        # Добавляем задачи для каждого Telegram канала отдельно
        if self.telegram_scraper:
            for channel in self.sources_config.get_enabled_telegram_channels():
                self.scheduler.add_job(
                    self._collect_telegram_channel_jobs,
                    trigger=IntervalTrigger(minutes=channel.check_interval),
                    args=[channel],
                    id=f'telegram_channel_{channel.name}',
                    name=f'Telegram Channel: {channel.name}'
                )
                logger.info(f"⏰ Added Telegram channel job: {channel.name} (every {channel.check_interval} min)")
        
        # Добавляем задачи для каждого RSS источника отдельно
        for rss_source in self.sources_config.get_enabled_rss_sources():
            self.scheduler.add_job(
                self._collect_rss_source_jobs,
                trigger=IntervalTrigger(minutes=rss_source.check_interval),
                args=[rss_source],
                id=f'rss_source_{rss_source.name.replace(" ", "_")}',
                name=f'RSS Source: {rss_source.name}'
            )
            logger.info(f"⏰ Added RSS source job: {rss_source.name} (every {rss_source.check_interval} min)")
        
        # Добавляем задачи для каждого веб-источника отдельно
        for web_source in self.sources_config.get_enabled_web_sources():
            self.scheduler.add_job(
                self._collect_web_source_jobs,
                trigger=IntervalTrigger(minutes=web_source.check_interval),
                args=[web_source],
                id=f'web_source_{web_source.name.replace(" ", "_")}',
                name=f'Web Source: {web_source.name}'
            )
            logger.info(f"⏰ Added web source job: {web_source.name} (every {web_source.check_interval} min)")
        
        # Отправка уведомлений
        if self.config.scheduling.immediate_notifications:
            self.scheduler.add_job(
                self._send_notifications,
                trigger=IntervalTrigger(minutes=5),
                id='send_notifications',
                name='Send Job Notifications'
            )
        
        # Ежедневная сводка
        if self.config.scheduling.daily_summary_time:
            hour, minute = map(int, self.config.scheduling.daily_summary_time.split(':'))
            self.scheduler.add_job(
                self._send_daily_summary,
                trigger=CronTrigger(hour=hour, minute=minute),
                id='daily_summary',
                name='Daily Job Summary'
            )
        
        # Очистка старых данных
        self.scheduler.add_job(
            self._cleanup_old_data,
            trigger=CronTrigger(hour=2, minute=0),  # Каждый день в 2:00
            id='cleanup',
            name='Cleanup Old Data'
        )
        
        # Периодический отчет о статусе
        self.scheduler.add_job(
            self._report_status,
            trigger=IntervalTrigger(minutes=60),  # Каждые 60 минут
            id='status_report',
            name='Status Report'
        )
        
        total_jobs = len(self.scheduler.get_jobs())
        logger.info(f"⏰ Scheduler configured with {total_jobs} individual jobs")
    
    async def _collect_telegram_channel_jobs(self, channel_config):
        """Задача сбора вакансий из конкретного Telegram канала"""
        try:
            logger.info(f"📱 Starting Telegram collection for channel: {channel_config.name}")
            
            if not self.telegram_scraper:
                logger.warning("Telegram scraper not available")
                return
            
            # Проверяем, это первый запуск или нет
            channel_key = f'telegram_{channel_config.name}'
            is_initial = not self.state_manager.is_collector_initialized(channel_key)
            
            # Используем индивидуальную конфигурацию канала
            if is_initial:
                hours_back = channel_config.initial_hours_back
                limit = channel_config.max_messages
                logger.info(f".EVT Initial collection for {channel_config.name}: {hours_back}h back, max {limit}")
            else:
                hours_back = channel_config.regular_hours_back
                limit = min(channel_config.max_messages, 20)  # Меньше для обычных сборов
                logger.info(f"🔄 Regular collection for {channel_config.name}: {hours_back}h back")
            
            # Собираем сообщения из конкретного канала
            messages = await self.telegram_scraper.collect_from_channel(
                channel_name=channel_config.name,
                hours_back=hours_back,
                limit=limit
            )
            
            if messages:
                # Обрабатываем через pipeline
                result = await self.job_processor.process_jobs_pipeline(
                    telegram_messages=messages
                )
                logger.info(f"📱 Channel {channel_config.name} result: {result}")
                
                # Обновляем статистику
                self.state_manager.update_collection_stats('telegram', len(messages))
                
                # Отмечаем коллектор как инициализированный
                if is_initial:
                    self.state_manager.mark_collector_initialized(channel_key)
            else:
                logger.info(f"📱 No new messages in channel: {channel_config.name}")
                if is_initial:
                    self.state_manager.mark_collector_initialized(channel_key)
            
        except Exception as e:
            logger.error(f"❌ Error in Telegram channel {channel_config.name} collection: {e}")
    
    async def _collect_rss_source_jobs(self, rss_config):
        """Задача сбора вакансий из конкретного RSS источника"""
        try:
            logger.info(f"📰 Starting RSS collection for source: {rss_config.name}")
            
            # Проверяем, это первый запуск или нет
            source_key = f'rss_{rss_config.name.replace(" ", "_")}'
            is_initial = not self.state_manager.is_collector_initialized(source_key)
            
            # Определяем параметры сбора
            if is_initial:
                days_back = rss_config.initial_days_back
                logger.info(f".EVT Initial RSS collection for {rss_config.name}: {days_back} days back")
            else:
                days_back = rss_config.regular_days_back
                logger.info(f"🔄 Regular RSS collection for {rss_config.name}: {days_back} day(s) back")
            
            # Собираем из конкретного источника
            rss_items = await self.rss_collector.collect_from_source(
                source_name=rss_config.name,
                days_back=days_back,
                timeout=rss_config.timeout,
                max_retries=rss_config.max_retries
            )
            
            if rss_items:
                result = await self.job_processor.process_jobs_pipeline(
                    rss_items=rss_items
                )
                logger.info(f"📰 RSS source {rss_config.name} result: {result}")
                
                # Обновляем статистику
                self.state_manager.update_collection_stats('rss', len(rss_items))
                
                # Отмечаем коллектор как инициализированный
                if is_initial:
                    self.state_manager.mark_collector_initialized(source_key)
            else:
                logger.info(f"📰 No new RSS items from source: {rss_config.name}")
                if is_initial:
                    self.state_manager.mark_collector_initialized(source_key)
            
        except Exception as e:
            logger.error(f"❌ Error in RSS source {rss_config.name} collection: {e}")
    
    async def _collect_web_source_jobs(self, web_config):
        """Задача сбора вакансий с конкретного веб-сайта"""
        try:
            logger.info(f"🌐 Starting web collection for source: {web_config.name}")
            
            # Проверяем, это первый запуск или нет
            source_key = f'web_{web_config.name.replace(" ", "_")}'
            is_initial = not self.state_manager.is_collector_initialized(source_key)
            
            # Определяем параметры сбора
            if is_initial:
                days_back = web_config.initial_days_back
                logger.info(f".EVT Initial web collection for {web_config.name}: {days_back} days back")
            else:
                days_back = web_config.regular_days_back
                logger.info(f"🔄 Regular web collection for {web_config.name}: {days_back} day(s) back")
            
            # Собираем с конкретного сайта
            web_jobs = await self.web_scraper.collect_from_source(
                source_name=web_config.name,
                days_back=days_back,
                timeout=web_config.timeout,
                max_retries=web_config.max_retries,
                request_delay=web_config.request_delay
            )
            
            if web_jobs:
                result = await self.job_processor.process_jobs_pipeline(
                    web_jobs=web_jobs
                )
                logger.info(f"🌐 Web source {web_config.name} result: {result}")
                
                # Обновляем статистику
                self.state_manager.update_collection_stats('web', len(web_jobs))
                
                # Отмечаем коллектор как инициализированный
                if is_initial:
                    self.state_manager.mark_collector_initialized(source_key)
            else:
                logger.info(f"🌐 No new web jobs from source: {web_config.name}")
                if is_initial:
                    self.state_manager.mark_collector_initialized(source_key)
            
        except Exception as e:
            logger.error(f"❌ Error in web source {web_config.name} collection: {e}")
    
    async def _send_notifications(self):
        """Задача отправки уведомлений о новых вакансиях"""
        try:
            if not self.telegram_notifier:
                return
            
            # Получаем топ неотправленные вакансии
            top_jobs = await self.job_processor.get_top_jobs(limit=5)
            
            for job in top_jobs:
                await self.telegram_notifier.send_job_notification(job)
                await asyncio.sleep(1)  # Небольшая задержка между сообщениями
            
            if top_jobs:
                logger.info(f"📤 Sent {len(top_jobs)} job notifications")
            
        except Exception as e:
            logger.error(f"❌ Error sending notifications: {e}")
    
    async def _send_daily_summary(self):
        """Задача отправки ежедневной сводки"""
        try:
            if not self.telegram_notifier:
                return
            
            # Получаем вакансии за последние 24 часа
            recent_jobs = await self.job_processor.get_top_jobs(limit=20)
            
            await self.telegram_notifier.send_daily_summary(recent_jobs)
            logger.info(f"📊 Sent daily summary with {len(recent_jobs)} jobs")
            
        except Exception as e:
            logger.error(f"❌ Error sending daily summary: {e}")
    
    async def _cleanup_old_data(self):
        """Задача очистки старых данных"""
        try:
            logger.info("🧹 Starting data cleanup")
            
            await self.db_manager.cleanup_old_data(self.config.data_retention_days)
            
            if self.trello_client:
                await self.trello_client.cleanup_old_cards(self.config.data_retention_days)
            
            logger.info("🧹 Data cleanup completed")
            
        except Exception as e:
            logger.error(f"❌ Error during cleanup: {e}")
    
    async def _report_status(self):
        """Периодический отчет о статусе системы"""
        try:
            logger.info("📊 ===== STATUS REPORT =====")
            
            # Информация о компонентах
            components_status = [
                f"📱 Telegram Scraper: {'OK' if self.telegram_scraper else 'OFF'}",
                f"📰 RSS Collector: {'OK' if self.rss_collector else 'OFF'}",
                f"🌐 Web Scraper: {'OK' if self.web_scraper else 'OFF'}",
                f"🤖 Telegram Bot: {'OK' if self.telegram_notifier else 'OFF'}",
                f"📋 Trello: {'OK' if self.trello_client else 'OFF'}"
            ]
            
            for status in components_status:
                logger.info(f"🔍 {status}")
            
            # Информация о планировщике
            if self.scheduler:
                jobs_count = len(self.scheduler.get_jobs())
                logger.info(f"⏰ Scheduler: {jobs_count} individual jobs active")
            
            logger.info("📊 ===================================================")
            
        except Exception as e:
            logger.error(f"❌ Error generating status report: {e}")

    async def force_collect(self):
        """Принудительный сбор вакансий из всех источников"""
        try:
            logger.info("🔄 Starting force collection from all sources")
            
            # Сбрасываем дедупликатор для нового цикла
            self.job_processor.reset_deduplicator()
            
            # Счетчики для статистики
            total_collected = 0
            total_filtered = 0
            total_saved = 0
            
            # Сбор из Telegram каналов
            if self.telegram_scraper:
                for channel in self.sources_config.get_enabled_telegram_channels():
                    try:
                        logger.info(f"📱 Force collecting from Telegram channel: {channel.name}")
                        messages = await self.telegram_scraper.collect_from_channel(
                            channel_name=channel.name,
                            hours_back=channel.regular_hours_back,
                            limit=channel.max_messages
                        )
                        if messages:
                            result = await self.job_processor.process_jobs_pipeline(
                                telegram_messages=messages
                            )
                            total_collected += result.get('collected', 0)
                            total_filtered += result.get('filtered', 0)
                            total_saved += result.get('saved', 0)
                            logger.info(f"📱 Channel {channel.name} collected: {len(messages)} messages")
                    except Exception as e:
                        logger.error(f"❌ Error collecting from Telegram channel {channel.name}: {e}")
            
            # Сбор из RSS источников
            for rss_source in self.sources_config.get_enabled_rss_sources():
                try:
                    logger.info(f"📰 Force collecting from RSS source: {rss_source.name}")
                    rss_items = await self.rss_collector.collect_from_source(
                        source_name=rss_source.name,
                        days_back=rss_source.regular_days_back,
                        timeout=rss_source.timeout,
                        max_retries=rss_source.max_retries
                    )
                    if rss_items:
                        result = await self.job_processor.process_jobs_pipeline(
                            rss_items=rss_items
                        )
                        total_collected += result.get('collected', 0)
                        total_filtered += result.get('filtered', 0)
                        total_saved += result.get('saved', 0)
                        logger.info(f"📰 RSS source {rss_source.name} collected: {len(rss_items)} items")
                except Exception as e:
                    logger.error(f"❌ Error collecting from RSS source {rss_source.name}: {e}")
            
            # Сбор с веб-сайтов
            for web_source in self.sources_config.get_enabled_web_sources():
                try:
                    logger.info(f"🌐 Force collecting from web source: {web_source.name}")
                    web_jobs = await self.web_scraper.collect_from_source(
                        source_name=web_source.name,
                        days_back=web_source.regular_days_back,
                        timeout=web_source.timeout,
                        max_retries=web_source.max_retries,
                        request_delay=web_source.request_delay
                    )
                    if web_jobs:
                        result = await self.job_processor.process_jobs_pipeline(
                            web_jobs=web_jobs
                        )
                        total_collected += result.get('collected', 0)
                        total_filtered += result.get('filtered', 0)
                        total_saved += result.get('saved', 0)
                        logger.info(f"🌐 Web source {web_source.name} collected: {len(web_jobs)} jobs")
                except Exception as e:
                    logger.error(f"❌ Error collecting from web source {web_source.name}: {e}")
            
            result = {
                'collected': total_collected,
                'filtered': total_filtered,
                'saved': total_saved
            }
            
            logger.info(f"✅ Force collection completed: {result}")
            return result
            
        except Exception as e:
            logger.error(f"❌ Error in force collection: {e}")
            return None

    async def start(self):
        """Запуск приложения"""
        try:
            await self.initialize()
            
            # Запускаем планировщик
            self.scheduler.start()
            logger.info("🚀 Job Automation App started")
            
            # Запускаем Telegram бот если настроен
            if self.telegram_notifier:
                # Запускаем бот в фоне
                asyncio.create_task(self.telegram_notifier.start_bot())
            
            self.is_running = True
            
            # Отправляем стартовое уведомление с информацией об источниках
            if self.telegram_notifier:
                telegram_api_config = self.sources_manager.get_telegram_api_config()
                sources_info = self.sources_manager.get_sources_info()
                
                # Формируем сообщение о конфигурации
                config_msg = "🚀 <b>Бот автоматизации поиска работы запущен!</b>\n\n"
                config_msg += "🔧 <b>Конфигурация источников:</b>\n"
                
                # Telegram каналы
                if sources_info.get('telegram_channels', {}).get('enabled', 0) > 0:
                    tg_info = sources_info['telegram_channels']
                    config_msg += f"📱 Telegram: {tg_info['enabled']} каналов\n"
                
                # RSS источники
                if sources_info.get('rss_sources', {}).get('enabled', 0) > 0:
                    rss_info = sources_info['rss_sources']
                    config_msg += f"📰 RSS: {rss_info['enabled']} источников\n"
                
                # Веб-источники
                if sources_info.get('web_sources', {}).get('enabled', 0) > 0:
                    web_info = sources_info['web_sources']
                    config_msg += f"🌐 Web: {web_info['enabled']} сайтов\n"
                
                config_msg += "\n✅ Мониторинг вакансий активен с индивидуальными настройками!"
                
                await self.telegram_notifier.bot.send_message(
                    chat_id=telegram_api_config['chat_id'],
                    text=config_msg,
                    parse_mode='HTML'
                )
            
            # Выполняем первичный сбор данных
            await self._initial_data_collection()
            
        except Exception as e:
            logger.error(f"❌ Failed to start application: {e}")
            raise
    
    async def _initial_data_collection(self):
        """Первичный сбор данных при запуске с индивидуальными настройками"""
        if self.state_manager.is_first_run():
            logger.info(".EVT FIRST RUN: Starting initial data collection with individual source settings")
        else:
            logger.info("🔄 Starting regular data collection with individual source settings")
        
        # Сбрасываем дедупликатор для нового цикла
        self.job_processor.reset_deduplicator()
        
        # Запускаем все сборщики параллельно
        tasks = []
        
        # Сбор из Telegram каналов (каждый отдельно)
        if self.telegram_scraper:
            for channel in self.sources_config.get_enabled_telegram_channels():
                tasks.append(self._collect_telegram_channel_jobs(channel))
        
        # Сбор из RSS источников (каждый отдельно)
        for rss_source in self.sources_config.get_enabled_rss_sources():
            tasks.append(self._collect_rss_source_jobs(rss_source))
        
        # Сбор с веб-сайтов (каждый отдельно)
        for web_source in self.sources_config.get_enabled_web_sources():
            tasks.append(self._collect_web_source_jobs(web_source))
        
        # Ждем завершения всех задач
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Проверяем результаты
            errors = [r for r in results if isinstance(r, Exception)]
            success_count = len(results) - len(errors)
            
            if errors:
                logger.warning(f"Some collectors had errors: {len(errors)} errors, {success_count} successful")
            else:
                logger.info(f"All {success_count} individual collectors completed successfully")
        else:
            logger.warning("No individual sources configured for collection")
        
        # Отмечаем первый запуск как завершенный
        if self.state_manager.is_first_run():
            self.state_manager.mark_first_run_complete()
            logger.info("✅ First run completed successfully with individual source configuration")
        
        logger.info("✅ Individual data collection completed")
    
    async def stop(self):
        """Остановка приложения"""
        logger.info("🛑 Stopping Job Automation App")
        
        self.is_running = False
        
        # Останавливаем планировщик
        if self.scheduler and self.scheduler.running:
            self.scheduler.shutdown(wait=True)
        
        # Останавливаем компоненты
        if self.telegram_notifier:
            await self.telegram_notifier.stop_bot()
        
        if self.web_scraper:
            await self.web_scraper.close()
        
        if self.db_manager:
            await self.db_manager.close()
        
        logger.info("🛑 Application stopped")
    
    async def run_forever(self):
        """Запуск приложения в бесконечном цикле"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}")
            self.is_running = False
        
        # Настраиваем обработчики сигналов
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        await self.start()
        
        try:
            # Основной цикл приложения
            while self.is_running:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("⌨️ Keyboard interrupt received")
        finally:
            await self.stop()

async def main():
    """Главная функция"""
    app = JobAutomationApp()
    await app.run_forever()

if __name__ == "__main__":
    asyncio.run(main())
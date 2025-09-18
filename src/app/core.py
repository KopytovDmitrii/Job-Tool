# Основной класс приложения
import asyncio
import signal
from loguru import logger

# Импорты наших модулей
from .initialization import initialize_components
from .collector_manager import CollectorManager
from .integration_manager import IntegrationManager
from .worker_supervisor import WorkerSupervisor
from processors.job_processor import JobProcessor

class JobAutomationApp:
    """Главное приложение автоматизации поиска работы"""
    
    def __init__(self):
        self.config = None
        self.sources_config = None
        self.sources_manager = None
        self.db_manager = None
        self.state_manager = None
        self.job_processor = None
        self.is_running = False
        self.telegram_scraper = None
        self.rss_collector = None
        self.web_scraper = None
        self.telegram_notifier = None
        self.trello_client = None
        self.worker_supervisor = None
        self.collector_loops = []
    
    async def initialize(self):
        """Инициализация всех компонентов приложения"""
        logger.info("🚀 Initializing Job Automation App")
        
        # Инициализация основных компонентов
        initialized_components = await initialize_components()
        self.config = initialized_components['config']
        self.sources_config = initialized_components['sources_config']
        self.sources_manager = initialized_components['sources_manager']
        self.db_manager = initialized_components['db_manager']
        self.state_manager = initialized_components['state_manager']
        
        # Инициализация обработчика вакансий
        self.job_processor = JobProcessor(self.db_manager)
        
        # Инициализация коллекторов данных
        collector_manager = CollectorManager(self.sources_manager)
        self.telegram_scraper, self.rss_collector, self.web_scraper = await collector_manager.initialize_collectors()
        
        # Инициализация интеграций
        await self._initialize_integrations()
        
        # Новая архитектура: всегда очереди и циклы сборщиков (без APScheduler)
        logger.info("📨 Queue-first mode: starting workers & collector loops")
        await self._start_queue_workers()
        await self._start_collectors_loops()
        
        logger.info("✅ All components initialized successfully")
    
    

    

    

    async def start(self):
        """Запуск приложения"""
        try:
            await self.initialize()
            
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
            
            # В новой архитектуре первичный сбор идет в циклах
            
        except Exception as e:
            logger.error(f"❌ Failed to start application: {e}")
            raise

    # Инициализация интеграций
        integration_manager = IntegrationManager(self.config, self.sources_manager, self.db_manager)
        self.telegram_notifier, self.trello_client = await integration_manager.initialize_integrations()
        
        # Инициализация и запуск воркеров
        self.worker_supervisor = WorkerSupervisor()
        await self.worker_supervisor.start_queue_workers()
        
        # Новая архитектура: всегда очереди и циклы сборщиков (без APScheduler)
        logger.info("📨 Queue-first mode: starting collector loops")
        await self._start_collectors_loops()
        
        logger.info("✅ All components initialized successfully")

    async def _start_collectors_loops(self):
        """Запуск циклических сборщиков без планировщика (для режима очередей)"""
        # Telegram per-channel loops
        if self.telegram_scraper:
            for channel in self.sources_config.get_enabled_telegram_channels():
                self.queue_tasks.append(asyncio.create_task(self._telegram_channel_loop(channel)))
        # RSS per-source loops
        for rss_source in self.sources_config.get_enabled_rss_sources():
            self.queue_tasks.append(asyncio.create_task(self._rss_source_loop(rss_source)))
        # Web per-source loops
        for web_source in self.sources_config.get_enabled_web_sources():
            self.queue_tasks.append(asyncio.create_task(self._web_source_loop(web_source)))
        logger.info(f"🚚 Collector loops started: {len(self.queue_tasks)} tasks total")

    async def _telegram_channel_loop(self, channel_config):
        """Циклический сбор для одного Telegram канала"""
        while True:
            try:
                logger.info(f"[loop] Telegram collect: {channel_config.name}")
                # 1) Найдём entity канала среди уже добавленных
                entity = None
                try:
                    for ch in getattr(self.telegram_scraper, 'channels', []):
                        uname = getattr(ch, 'username', None)
                        title = getattr(ch, 'title', None)
                        if (uname and uname == channel_config.name) or (title and title == channel_config.name):
                            entity = ch
                            break
                except Exception:
                    entity = None
                if entity is None:
                    logger.warning(f"Telegram entity not resolved for '{channel_config.name}', skipping iteration")
                    await asyncio.sleep(max(1, channel_config.check_interval) * 60)
                    continue

                # 2) Прочитаем last_message_id из БД для инкрементального сбора
                last_id = None
                try:
                    src = await self.db_manager.get_telegram_source(channel_config.name)
                    if src and getattr(src, 'last_message_id', None):
                        last_id = int(src.last_message_id)
                except Exception as e:
                    logger.error(f"Failed to read last_message_id for {channel_config.name}: {e}")

                # 3) Соберём только новые сообщения
                messages = await self.telegram_scraper.collect_new_messages_from_channel(entity, last_message_id=last_id)

                # 4) Обработка и обновление last_message_id
                if messages:
                    await self.job_processor.process_jobs_pipeline(telegram_messages=messages)
                    try:
                        max_msg_id = max([m.get('message_id') or 0 for m in messages])
                        if max_msg_id:
                            ok = await self.db_manager.update_telegram_source_last_message(channel_config.name, int(max_msg_id))
                            if not ok:
                                # если записи нет — создадим источник для этого канала
                                try:
                                    await self.db_manager.save_telegram_source(channel_username=channel_config.name)
                                    await self.db_manager.update_telegram_source_last_message(channel_config.name, int(max_msg_id))
                                except Exception as e:
                                    logger.error(f"Failed to upsert telegram source {channel_config.name}: {e}")
                    except Exception as e:
                        logger.error(f"Failed to update last_message_id for {channel_config.name}: {e}")
            except Exception as e:
                logger.error(f"Loop error (telegram {channel_config.name}): {e}")
            await asyncio.sleep(max(1, channel_config.check_interval) * 60)

    async def _rss_source_loop(self, rss_config):
        """Циклический сбор для одного RSS источника"""
        while True:
            try:
                logger.info(f"[loop] RSS collect: {rss_config.name}")
                items = await self.rss_collector.collect_from_source(
                    source_name=rss_config.name,
                    days_back=rss_config.regular_days_back,
                    timeout=rss_config.timeout,
                    max_retries=rss_config.max_retries
                )
                if items:
                    await self.job_processor.process_jobs_pipeline(rss_items=items)
            except Exception as e:
                logger.error(f"Loop error (rss {rss_config.name}): {e}")
            await asyncio.sleep(max(1, rss_config.check_interval) * 60)

    async def _web_source_loop(self, web_config):
        """Циклический сбор для одного веб-источника"""
        while True:
            try:
                logger.info(f"[loop] Web collect: {web_config.name}")
                jobs = await self.web_scraper.collect_from_source(
                    source_name=web_config.name,
                    days_back=web_config.regular_days_back,
                    timeout=web_config.timeout,
                    max_retries=web_config.max_retries,
                    request_delay=web_config.request_delay
                )
                if jobs:
                    await self.job_processor.process_jobs_pipeline(web_jobs=jobs)
            except Exception as e:
                logger.error(f"Loop error (web {web_config.name}): {e}")
            await asyncio.sleep(max(1, web_config.check_interval) * 60)
    
    
    
    async def stop(self):
        """Остановка приложения"""
        logger.info("🛑 Stopping Job Automation App")
        
        self.is_running = False
        
        # Останавливаем компоненты
        if self.telegram_notifier:
            await self.telegram_notifier.stop_bot()
        
        if self.web_scraper:
            await self.web_scraper.close()
        
        if self.db_manager:
            await self.db_manager.close()
        
        # Отменяем задачи воркеров
        if self.worker_supervisor:
            for task in self.worker_supervisor.get_queue_tasks():
                task.cancel()
            await asyncio.gather(*self.worker_supervisor.get_queue_tasks(), return_exceptions=True)

        # Отменяем задачи циклов сборщиков
        for task in self.collector_loops:
            task.cancel()
        await asyncio.gather(*self.collector_loops, return_exceptions=True)
        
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
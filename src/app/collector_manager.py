from loguru import logger

from config.sources_manager import SourcesConfigManager
from collectors.telegram_scraper import TelegramScraper
from collectors.rss_collector import RSSCollector
from collectors.web_scraper import WebScraper

class CollectorManager:
    """Управляет инициализацией и доступом к коллекторам данных."""

    def __init__(self, sources_config_manager: SourcesConfigManager):
        self.sources_config_manager = sources_config_manager
        self.telegram_scraper: TelegramScraper = None
        self.rss_collector: RSSCollector = None
        self.web_scraper: WebScraper = None

    async def initialize_collectors(self):
        """Инициализация коллекторов данных"""
        logger.info("🔍 Initializing data collectors")
        
        # Получаем API конфигурацию Telegram
        telegram_api_config = self.sources_config_manager.get_telegram_api_config()
        
        # Telegram скрапер
        if telegram_api_config['api_id'] and telegram_api_config['api_hash']:
            self.telegram_scraper = TelegramScraper(
                api_id=telegram_api_config['api_id'],
                api_hash=telegram_api_config['api_hash'],
                phone=telegram_api_config['phone']
            )
            await self.telegram_scraper.initialize()
            
            # Добавляем каналы из индивидуальной конфигурации
            enabled_channels = self.sources_config_manager.get_enabled_telegram_channels()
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
        enabled_rss_sources = self.sources_config_manager.get_enabled_rss_sources()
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
        enabled_web_sources = self.sources_config_manager.get_enabled_web_sources()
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

        return self.telegram_scraper, self.rss_collector, self.web_scraper
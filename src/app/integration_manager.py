from loguru import logger

from config.settings import Config
from config.sources_manager import SourcesConfigManager
from storage.database import DatabaseManager
from integrations.telegram_bot import TelegramNotifier
from integrations.trello_client import TrelloIntegration

class IntegrationManager:
    """Управляет инициализацией и доступом к интеграциям с внешними сервисами."""

    def __init__(self, config: Config, sources_config_manager: SourcesConfigManager, db_manager: DatabaseManager):
        self.config = config
        self.sources_config_manager = sources_config_manager
        self.db_manager = db_manager
        self.telegram_notifier: TelegramNotifier = None
        self.trello_client: TrelloIntegration = None

    async def initialize_integrations(self):
        """Инициализация интеграций с внешними сервисами"""
        logger.info("🔌 Initializing integrations")
        
        # Получаем API конфигурацию Telegram
        telegram_api_config = self.sources_config_manager.get_telegram_api_config()
        
        # Telegram бот для уведомлений
        if telegram_api_config['bot_token'] and telegram_api_config['chat_id']:
            self.telegram_notifier = TelegramNotifier(
                bot_token=telegram_api_config['bot_token'],
                chat_id=telegram_api_config['chat_id'],
                db_manager=self.db_manager,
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

        return self.telegram_notifier, self.trello_client
# Модуль инициализации компонентов приложения
import os
import sys
import logging
from loguru import logger
from config.settings import ConfigManager
from config.sources_manager import SourcesConfigManager
from storage.database import DatabaseManager
from storage.app_state import AppStateManager

def setup_logging(config):
    """Настройка системы логирования"""
    # Удаляем стандартный логгер loguru
    logger.remove()

    # Фильтр: пропускаем только логи воркеров и очередей (и WARNING+ всегда)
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
            name.startswith("workers")
            or name.startswith("queues")
            or name.startswith("collectors")  # показываем INFO-логи сборщиков (в т.ч. OCR)
        )

    # Добавляем консольный логгер
    logger.add(
        sys.stdout,
        format=config.logging.format,
        level=config.logging.level,
        colorize=True,
        filter=semantic_only_filter
    )

    # Добавляем файловый логгер
    logger.add(
        config.logging.file_path,
        format=config.logging.format,
        level=config.logging.level,
        rotation=config.logging.rotation,
        retention=config.logging.retention,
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

    root_level = getattr(logging, str(config.logging.level).upper(), logging.INFO)
    logging.root.handlers = []
    logging.root.setLevel(root_level)
    logging.basicConfig(handlers=[InterceptHandler()], level=root_level)

    for name in list(logging.Logger.manager.loggerDict.keys()):
        logger_obj = logging.getLogger(name)
        logger_obj.propagate = True
        logger_obj.handlers = []

    logger.info("📝 Logging system configured (with std logging intercept)")

async def initialize_components():
    """Инициализация всех компонентов приложения"""
    logger.info("🚀 Initializing application components")
    
    # Создаем необходимые директории
    os.makedirs('data', exist_ok=True)
    os.makedirs('logs', exist_ok=True)
    
    # Загрузка конфигурации
    config_manager = ConfigManager()
    config = config_manager.load_config()
    
    # Загрузка конфигурации источников
    sources_manager = SourcesConfigManager()
    sources_config = sources_manager.load_sources_config()
    
    # Настройка логирования
    setup_logging(config)

    # Инициализация менеджера состояния
    state_manager = AppStateManager()
    
    # Инициализация базы данных
    db_manager = DatabaseManager(config.database.url)
    await db_manager.initialize()
    
    logger.info("✅ All components initialized successfully")
    
    return {
        'config': config,
        'sources_config': sources_config,
        'sources_manager': sources_manager,
        'db_manager': db_manager,
        'state_manager': state_manager
    }
"""
Менеджер конфигурации источников данных
"""

import os
import yaml
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

from .source_config import (
    SourceScheduleManager,
    TelegramChannelConfig,
    RSSSourceConfig,
    WebSourceConfig
)

logger = logging.getLogger(__name__)

class SourcesConfigManager:
    """Менеджер конфигурации источников"""
    
    def __init__(self, config_path: str = "config/sources.yaml"):
        self.config_path = Path(config_path)
        self.sources: Optional[SourceScheduleManager] = None
    
    def load_sources_config(self) -> SourceScheduleManager:
        """Загружает конфигурацию источников"""
        # Загружаем переменные окружения
        load_dotenv()
        
        # Создаем менеджер источников
        sources = SourceScheduleManager()
        
        # Загружаем из YAML файла если существует
        if self.config_path.exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                yaml_config = yaml.safe_load(f)
                sources = self._parse_yaml_config(yaml_config)
        else:
            logger.warning(f"Sources config file not found: {self.config_path}")
            sources = self._create_default_sources()
        
        # Валидируем конфигурацию
        errors = sources.validate_config()
        if errors:
            error_msg = "Sources configuration validation failed:\n" + "\n".join(errors)
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        self.sources = sources
        logger.info(f"Sources loaded: {len(sources.telegram_channels)} Telegram, {len(sources.rss_sources)} RSS, {len(sources.web_sources)} Web")
        return sources
    
    def _parse_yaml_config(self, yaml_config: Dict[str, Any]) -> SourceScheduleManager:
        """Парсит YAML конфигурацию в объекты источников"""
        sources = SourceScheduleManager()
        
        # Парсим Telegram каналы
        if 'telegram' in yaml_config and 'channels' in yaml_config['telegram']:
            telegram_channels = yaml_config['telegram']['channels']
            if isinstance(telegram_channels, list):
                for ch_config in telegram_channels:
                    if isinstance(ch_config, dict):
                        channel = self._parse_telegram_channel(ch_config)
                        sources.telegram_channels.append(channel)
                    elif isinstance(ch_config, str):
                        # Старый формат - просто список имен
                        channel = TelegramChannelConfig(name=ch_config)
                        sources.telegram_channels.append(channel)
        
        # Парсим RSS источники
        if 'rss_sources' in yaml_config and isinstance(yaml_config['rss_sources'], list):
            for rss_config in yaml_config['rss_sources']:
                rss_source = self._parse_rss_source(rss_config)
                sources.rss_sources.append(rss_source)
        
        # Парсим веб-источники
        if 'web_sources' in yaml_config and isinstance(yaml_config['web_sources'], list):
            for web_config in yaml_config['web_sources']:
                web_source = self._parse_web_source(web_config)
                sources.web_sources.append(web_source)
        
        return sources
    
    def _parse_telegram_channel(self, config: Dict[str, Any]) -> TelegramChannelConfig:
        """Парсит конфигурацию Telegram канала"""
        return TelegramChannelConfig(
            name=config.get('name', ''),
            enabled=config.get('enabled', True),
            initial_hours_back=config.get('initial_hours_back', 24),
            regular_hours_back=config.get('regular_hours_back', 1),
            max_messages=config.get('max_messages', 50),
            check_interval=config.get('check_interval', 30),
            priority=config.get('priority', 1),
            keywords_include=config.get('keywords_include', []),
            keywords_exclude=config.get('keywords_exclude', []),
            min_score_override=config.get('min_score_override')
        )
    
    def _parse_rss_source(self, config: Dict[str, Any]) -> RSSSourceConfig:
        """Парсит конфигурацию RSS источника"""
        return RSSSourceConfig(
            name=config.get('name', ''),
            url=config.get('url', ''),
            enabled=config.get('enabled', True),
            initial_days_back=config.get('initial_days_back', 7),
            regular_days_back=config.get('regular_days_back', 1),
            check_interval=config.get('check_interval', 60),
            priority=config.get('priority', 1),
            timeout=config.get('timeout', 30),
            max_retries=config.get('max_retries', 3),
            user_agent=config.get('user_agent'),
            headers=config.get('headers', {}),
            keywords_include=config.get('keywords_include', []),
            keywords_exclude=config.get('keywords_exclude', []),
            min_score_override=config.get('min_score_override')
        )
    
    def _parse_web_source(self, config: Dict[str, Any]) -> WebSourceConfig:
        """Парсит конфигурацию веб-источника"""
        return WebSourceConfig(
            name=config.get('name', ''),
            base_url=config.get('base_url', ''),
            enabled=config.get('enabled', True),
            scraper_type=config.get('scraper_type', 'static'),
            initial_days_back=config.get('initial_days_back', 3),
            regular_days_back=config.get('regular_days_back', 1),
            check_interval=config.get('check_interval', 120),
            priority=config.get('priority', 2),
            timeout=config.get('timeout', 60),
            max_retries=config.get('max_retries', 2),
            request_delay=config.get('request_delay', 2.0),
            search_urls=config.get('search_urls', []),
            selectors=config.get('selectors', {}),
            user_agent=config.get('user_agent'),
            headers=config.get('headers', {}),
            wait_for_selector=config.get('wait_for_selector'),
            scroll_to_bottom=config.get('scroll_to_bottom', False),
            keywords_include=config.get('keywords_include', []),
            keywords_exclude=config.get('keywords_exclude', []),
            min_score_override=config.get('min_score_override')
        )
    
    def _create_default_sources(self) -> SourceScheduleManager:
        """Создает конфигурацию источников по умолчанию"""
        sources = SourceScheduleManager()
        
        # Дефолтные Telegram каналы
        default_channels = [
            TelegramChannelConfig(name='python_jobs', priority=1),
            TelegramChannelConfig(name='django_jobs', priority=2),
            TelegramChannelConfig(name='remote_python_jobs', priority=1, check_interval=20),
        ]
        sources.telegram_channels = default_channels
        
        # Дефолтные RSS источники
        default_rss = [
            RSSSourceConfig(
                name='Habr Career',
                url='https://career.habr.com/vacancies.rss',
                priority=1
            ),
        ]
        sources.rss_sources = default_rss
        
        return sources
    
    def get_telegram_api_config(self) -> Dict[str, str]:
        """Получает настройки Telegram API из переменных окружения"""
        return {
            'api_id': os.getenv('TELEGRAM_API_ID', ''),
            'api_hash': os.getenv('TELEGRAM_API_HASH', ''),
            'phone': os.getenv('TELEGRAM_PHONE', ''),
            'bot_token': os.getenv('TELEGRAM_BOT_TOKEN', ''),
            'chat_id': os.getenv('TELEGRAM_CHAT_ID', '')
        }
    
    def get_sources_info(self) -> Dict[str, Any]:
        """Возвращает информацию о настроенных источниках"""
        if not self.sources:
            return {}
        
        return {
            'telegram_channels': {
                'total': len(self.sources.telegram_channels),
                'enabled': len(self.sources.get_enabled_telegram_channels()),
                'channels': [
                    {
                        'name': ch.name,
                        'enabled': ch.enabled,
                        'check_interval': ch.check_interval,
                        'priority': ch.priority
                    }
                    for ch in self.sources.telegram_channels
                ]
            },
            'rss_sources': {
                'total': len(self.sources.rss_sources),
                'enabled': len(self.sources.get_enabled_rss_sources()),
                'sources': [
                    {
                        'name': src.name,
                        'enabled': src.enabled,
                        'check_interval': src.check_interval,
                        'priority': src.priority
                    }
                    for src in self.sources.rss_sources
                ]
            },
            'web_sources': {
                'total': len(self.sources.web_sources),
                'enabled': len(self.sources.get_enabled_web_sources()),
                'sources': [
                    {
                        'name': src.name,
                        'enabled': src.enabled,
                        'check_interval': src.check_interval,
                        'priority': src.priority
                    }
                    for src in self.sources.web_sources
                ]
            }
        }
    
    def save_sources_config(self):
        """Сохраняет текущую конфигурацию источников в файл"""
        if not self.sources:
            logger.warning("No sources configuration to save")
            return
        
        config_dict = self._sources_to_yaml_dict()
        
        # Создаем директорию если её нет
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(self.config_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_dict, f, default_flow_style=False, allow_unicode=True, indent=2)
        
        logger.info(f"Sources configuration saved to {self.config_path}")
    
    def _sources_to_yaml_dict(self) -> Dict[str, Any]:
        """Преобразует источники в словарь для YAML"""
        config = {
            'telegram': {
                # API credentials будут браться из .env файла
                'channels': []
            },
            'rss_sources': [],
            'web_sources': []
        }
        
        # Telegram каналы
        for channel in self.sources.telegram_channels:
            channel_dict = {
                'name': channel.name,
                'enabled': channel.enabled,
                'initial_hours_back': channel.initial_hours_back,
                'regular_hours_back': channel.regular_hours_back,
                'max_messages': channel.max_messages,
                'check_interval': channel.check_interval,
                'priority': channel.priority
            }
            config['telegram']['channels'].append(channel_dict)
        
        # RSS источники
        for source in self.sources.rss_sources:
            source_dict = {
                'name': source.name,
                'url': source.url,
                'enabled': source.enabled,
                'initial_days_back': source.initial_days_back,
                'regular_days_back': source.regular_days_back,
                'check_interval': source.check_interval,
                'priority': source.priority,
                'timeout': source.timeout,
                'max_retries': source.max_retries
            }
            config['rss_sources'].append(source_dict)
        
        # Веб-источники
        for source in self.sources.web_sources:
            source_dict = {
                'name': source.name,
                'base_url': source.base_url,
                'enabled': source.enabled,
                'scraper_type': source.scraper_type,
                'initial_days_back': source.initial_days_back,
                'regular_days_back': source.regular_days_back,
                'check_interval': source.check_interval,
                'priority': source.priority,
                'timeout': source.timeout,
                'max_retries': source.max_retries,
                'request_delay': source.request_delay,
                'search_urls': source.search_urls
            }
            config['web_sources'].append(source_dict)
        
        return config
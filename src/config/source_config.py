"""
Модели конфигурации для индивидуальных источников данных
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

@dataclass
class TelegramChannelConfig:
    """Конфигурация отдельного Telegram канала"""
    name: str
    enabled: bool = True
    initial_hours_back: int = 24
    regular_hours_back: int = 1
    max_messages: int = 50
    check_interval: int = 30  # минуты
    priority: int = 1  # 1-высший, 5-низший
    
    # Дополнительные настройки фильтрации для канала
    keywords_include: List[str] = field(default_factory=list)
    keywords_exclude: List[str] = field(default_factory=list)
    min_score_override: Optional[float] = None

@dataclass
class RSSSourceConfig:
    """Конфигурация отдельного RSS источника"""
    name: str
    url: str
    enabled: bool = True
    initial_days_back: int = 7
    regular_days_back: int = 1
    check_interval: int = 60  # минуты
    priority: int = 1
    timeout: int = 30
    max_retries: int = 3
    
    # HTTP настройки
    user_agent: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    
    # Фильтрация для источника
    keywords_include: List[str] = field(default_factory=list)
    keywords_exclude: List[str] = field(default_factory=list)
    min_score_override: Optional[float] = None

@dataclass
class WebSourceConfig:
    """Конфигурация отдельного веб-скрапера"""
    name: str
    base_url: str
    enabled: bool = True
    scraper_type: str = 'static'  # 'static' или 'dynamic'
    initial_days_back: int = 3
    regular_days_back: int = 1
    check_interval: int = 120  # минуты
    priority: int = 2
    timeout: int = 60
    max_retries: int = 2
    request_delay: float = 2.0
    
    # URL для поиска
    search_urls: List[str] = field(default_factory=list)
    
    # Селекторы для парсинга (если нужны)
    selectors: Dict[str, str] = field(default_factory=dict)
    
    # HTTP настройки
    user_agent: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    
    # Настройки для динамического скрапинга (Playwright)
    wait_for_selector: Optional[str] = None
    scroll_to_bottom: bool = False
    
    # Фильтрация для источника
    keywords_include: List[str] = field(default_factory=list)
    keywords_exclude: List[str] = field(default_factory=list)
    min_score_override: Optional[float] = None

@dataclass
class SourceScheduleManager:
    """Менеджер расписания для источников"""
    telegram_channels: List[TelegramChannelConfig] = field(default_factory=list)
    rss_sources: List[RSSSourceConfig] = field(default_factory=list)
    web_sources: List[WebSourceConfig] = field(default_factory=list)
    
    def get_enabled_telegram_channels(self) -> List[TelegramChannelConfig]:
        """Возвращает только включенные Telegram каналы"""
        return [ch for ch in self.telegram_channels if ch.enabled]
    
    def get_enabled_rss_sources(self) -> List[RSSSourceConfig]:
        """Возвращает только включенные RSS источники"""
        return [src for src in self.rss_sources if src.enabled]
    
    def get_enabled_web_sources(self) -> List[WebSourceConfig]:
        """Возвращает только включенные веб-источники"""
        return [src for src in self.web_sources if src.enabled]
    
    def get_sources_by_priority(self, source_type: str = 'all') -> List[Any]:
        """Возвращает источники отсортированные по приоритету"""
        sources = []
        
        if source_type in ['all', 'telegram']:
            sources.extend(self.get_enabled_telegram_channels())
        if source_type in ['all', 'rss']:
            sources.extend(self.get_enabled_rss_sources())
        if source_type in ['all', 'web']:
            sources.extend(self.get_enabled_web_sources())
        
        return sorted(sources, key=lambda x: x.priority)
    
    def get_channel_by_name(self, name: str) -> Optional[TelegramChannelConfig]:
        """Находит Telegram канал по имени"""
        for channel in self.telegram_channels:
            if channel.name == name:
                return channel
        return None
    
    def get_rss_source_by_name(self, name: str) -> Optional[RSSSourceConfig]:
        """Находит RSS источник по имени"""
        for source in self.rss_sources:
            if source.name == name:
                return source
        return None
    
    def get_web_source_by_name(self, name: str) -> Optional[WebSourceConfig]:
        """Находит веб-источник по имени"""
        for source in self.web_sources:
            if source.name == name:
                return source
        return None
    
    def get_next_check_intervals(self) -> Dict[str, List[Dict[str, Any]]]:
        """Возвращает интервалы проверки для планировщика"""
        intervals = {
            'telegram': [],
            'rss': [],
            'web': []
        }
        
        for channel in self.get_enabled_telegram_channels():
            intervals['telegram'].append({
                'name': channel.name,
                'interval': channel.check_interval,
                'priority': channel.priority
            })
        
        for source in self.get_enabled_rss_sources():
            intervals['rss'].append({
                'name': source.name,
                'interval': source.check_interval,
                'priority': source.priority
            })
        
        for source in self.get_enabled_web_sources():
            intervals['web'].append({
                'name': source.name,
                'interval': source.check_interval,
                'priority': source.priority
            })
        
        return intervals
    
    def validate_config(self) -> List[str]:
        """Валидирует конфигурацию источников"""
        errors = []
        
        # Проверяем Telegram каналы
        for channel in self.telegram_channels:
            if not channel.name:
                errors.append("Telegram channel name cannot be empty")
            if channel.check_interval < 1:
                errors.append(f"Telegram channel {channel.name}: check_interval must be >= 1")
            if channel.priority < 1 or channel.priority > 5:
                errors.append(f"Telegram channel {channel.name}: priority must be between 1-5")
        
        # Проверяем RSS источники
        for source in self.rss_sources:
            if not source.name:
                errors.append("RSS source name cannot be empty")
            if not source.url:
                errors.append(f"RSS source {source.name}: URL cannot be empty")
            if source.check_interval < 5:
                errors.append(f"RSS source {source.name}: check_interval must be >= 5")
        
        # Проверяем веб-источники
        for source in self.web_sources:
            if not source.name:
                errors.append("Web source name cannot be empty")
            if not source.base_url:
                errors.append(f"Web source {source.name}: base_url cannot be empty")
            if source.scraper_type not in ['static', 'dynamic']:
                errors.append(f"Web source {source.name}: scraper_type must be 'static' or 'dynamic'")
        
        return errors
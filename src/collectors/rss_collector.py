# RSS коллектор для сбора вакансий из RSS фидов
import asyncio
import logging
from typing import List, Optional, Dict, Any
import feedparser
import httpx
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class RSSCollector:
    """Коллектор для сбора вакансий из RSS фидов"""
    
    def __init__(self):
        self.sources = []
        self.session = None
        
    async def initialize(self):
        """Инициализация HTTP клиента"""
        self.session = httpx.AsyncClient(
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            },
            timeout=30.0
        )
        logger.info("RSS collector initialized")
    
    def add_source(self, name: str, url: str, last_etag: str = None, last_modified: str = None):
        """Добавляет RSS источник"""
        source = {
            'name': name,
            'url': url,
            'last_etag': last_etag,
            'last_modified': last_modified
        }
        self.sources.append(source)
        logger.info(f"Added RSS source: {name}")
    
    def add_sources_from_config(self, rss_sources: List[Dict[str, str]]):
        """Добавляет источники из конфигурации"""
        for source_config in rss_sources:
            self.add_source(
                name=source_config.get('name', 'Unknown'),
                url=source_config.get('url')
            )
    
    async def collect_from_source(self, source_name: str, days_back: int = 1,
                                timeout: int = 30, max_retries: int = 3) -> List[Dict[str, Any]]:
        """Собирает вакансии из конкретного RSS источника"""
        # Найти источник по имени
        source = None
        for src in self.sources:
            if src['name'] == source_name:
                source = src
                break
        
        if not source:
            logger.warning(f"RSS source not found: {source_name}")
            return []
        
        logger.info(f"Collecting from RSS source: {source_name}")
        
        # Используем существующий метод
        return await self._collect_from_source(source, days_back=days_back)
    
    async def collect_from_source(self, source_name: str, days_back: int = 1,
                                timeout: int = 30, max_retries: int = 3) -> List[Dict[str, Any]]:
        """Собирает вакансии из конкретного RSS источника"""
        # Найти источник по имени
        source = None
        for src in self.sources:
            if src['name'] == source_name:
                source = src
                break
        
        if not source:
            logger.warning(f"RSS source not found: {source_name}")
            return []
        
        logger.info(f"Collecting from RSS source: {source_name}")
        
        # Используем существующий метод
        return await self._collect_from_source(source, days_back=days_back)
        
    
    async def _collect_from_source(self, source: Dict[str, Any], days_back: int = 7) -> List[Dict[str, Any]]:
        """Собирает вакансии из одного RSS источника"""
        try:
            logger.info(f"Fetching RSS feed: {source['name']}")
            
            # Подготовка заголовков для условного GET
            headers = {}
            if source.get('last_etag'):
                headers['If-None-Match'] = source['last_etag']
            if source.get('last_modified'):
                headers['If-Modified-Since'] = source['last_modified']
            
            response = await self.session.get(source['url'], headers=headers)
            
            # Проверяем статус ответа
            if response.status_code == 304:
                logger.info(f"RSS feed not modified: {source['name']}")
                return []
            
            if response.status_code != 200:
                logger.warning(f"HTTP {response.status_code} for {source['name']}")
                return []
            
            # Парсим RSS
            feed_content = response.text
            feed = feedparser.parse(feed_content)
            
            if feed.bozo:
                logger.warning(f"Malformed RSS feed: {source['name']}")
            
            # Обновляем ETag и Last-Modified для источника
            if 'etag' in response.headers:
                source['last_etag'] = response.headers['etag']
            if 'last-modified' in response.headers:
                source['last_modified'] = response.headers['last-modified']
            
            jobs = []
            cutoff_time = datetime.now() - timedelta(days=days_back)  # Определяем по параметру
            
            logger.info(f"Processing RSS entries for {source['name']} (cutoff: {cutoff_time})")
            
            for entry in feed.entries:
                try:
                    # Проверяем дату публикации
                    published_time = None
                    if hasattr(entry, 'published_parsed') and entry.published_parsed:
                        published_time = datetime(*entry.published_parsed[:6])
                    elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
                        published_time = datetime(*entry.updated_parsed[:6])
                    
                    if published_time and published_time < cutoff_time:
                        continue
                    
                    # Извлекаем данные вакансии
                    job_data = {
                        'title': entry.get('title', 'Без названия'),
                        'description': self._extract_description(entry),
                        'link': entry.get('link', ''),
                        'published': published_time,
                        'source_name': source['name'],
                        'source_url': source['url'],
                        'source_type': 'rss',
                        'tags': self._extract_tags(entry),
                        'company': self._extract_company(entry),
                        'location': self._extract_location(entry),
                        'salary': self._extract_salary(entry)
                    }
                    
                    jobs.append(job_data)
                    
                except Exception as e:
                    logger.error(f"Error processing RSS entry: {e}")
                    continue
            
            logger.info(f"Collected {len(jobs)} jobs from {source['name']}")
            return jobs
            
        except Exception as e:
            logger.error(f"Error fetching RSS feed {source['name']}: {e}")
            return []
    
    def _extract_description(self, entry) -> str:
        """Извлекает описание из RSS записи"""
        # Пробуем разные поля для описания
        description = ''
        
        if hasattr(entry, 'description'):
            description = entry.description
        elif hasattr(entry, 'summary'):
            description = entry.summary
        elif hasattr(entry, 'content') and entry.content:
            description = entry.content[0].value if entry.content else ''
        
        # Очищаем HTML теги если есть
        if description:
            import re
            description = re.sub(r'<[^>]+>', '', description)
            description = description.strip()
        
        return description
    
    def _extract_tags(self, entry) -> List[str]:
        """Извлекает теги из RSS записи"""
        tags = []
        
        if hasattr(entry, 'tags'):
            for tag in entry.tags:
                if hasattr(tag, 'term'):
                    tags.append(tag.term)
                elif isinstance(tag, str):
                    tags.append(tag)
        
        # Дополнительно ищем теги в категориях
        if hasattr(entry, 'category'):
            if isinstance(entry.category, str):
                tags.append(entry.category)
            elif isinstance(entry.category, list):
                tags.extend(entry.category)
        
        return tags
    
    def _extract_company(self, entry) -> str:
        """Извлекает название компании из RSS записи"""
        # Пробуем найти компанию в разных полях
        if hasattr(entry, 'author'):
            return entry.author
        
        # Ищем в заголовке паттерны типа "Компания ищет"
        title = entry.get('title', '')
        import re
        
        company_patterns = [
            r'([А-Я][а-я\w\s\-\.]{2,30})\s+(?:ищет|приглашает|нужен)',
            r'Вакансия\s+в\s+([А-Я][а-я\w\s\-\.]{2,30})',
            r'([А-Я][а-я\w\s\-\.]{2,30})\s*[-–]\s*вакансия'
        ]
        
        for pattern in company_patterns:
            match = re.search(pattern, title)
            if match:
                return match.group(1).strip()
        
        return 'Компания не указана'
    
    def _extract_location(self, entry) -> Optional[str]:
        """Извлекает локацию из RSS записи"""
        text = f"{entry.get('title', '')} {self._extract_description(entry)}"
        
        location_patterns = [
            r'(?:г\.|город|локация)\s*([А-Я][а-я\-\s]{3,30})',
            r'(Москва|Санкт-Петербург|Екатеринбург|Новосибирск|Казань|Нижний Новгород)',
            r'(удаленно|remote|remotely|дистанционно)'
        ]
        
        import re
        for pattern in location_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_salary(self, entry) -> Optional[str]:
        """Извлекает информацию о зарплате из RSS записи"""
        text = f"{entry.get('title', '')} {self._extract_description(entry)}"
        
        salary_patterns = [
            r'(\d+)\s*-\s*(\d+)\s*(?:руб|рублей|₽|k|тыс)',
            r'от\s*(\d+)\s*(?:руб|рублей|₽|k|тыс)',
            r'до\s*(\d+)\s*(?:руб|рублей|₽|k|тыс)',
            r'\$(\d+)\s*-\s*\$?(\d+)',
            r'от\s*\$(\d+)',
            r'зарплата[:\s]*(\d+[\d\s\-]*(?:руб|₽|\$))'
        ]
        
        import re
        for pattern in salary_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)
        
        return None
    
    async def close(self):
        """Закрывает HTTP клиент"""
        if self.session:
            await self.session.aclose()
            logger.info("RSS collector closed")
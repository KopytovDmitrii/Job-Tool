# Веб-скрапер для сбора вакансий с сайтов
import asyncio
import logging
from typing import List, Optional, Dict
import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from urllib.parse import urljoin

logger = logging.getLogger(__name__)

class WebScraper:
    """Скрапер для сбора вакансий с веб-сайтов"""
    
    def __init__(self):
        self.session = None
        self.playwright = None
        self.browser = None
        self.sources = []
    
    async def initialize(self):
        """Инициализация HTTP клиента и браузера"""
        self.session = httpx.AsyncClient(
            headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            },
            timeout=30.0
        )
        
        # Инициализация Playwright для динамических сайтов
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        
        logger.info("Web scraper initialized")
    
    def add_sources_from_config(self, web_sources: List[Dict]):
        """Добавляет источники из конфигурации"""
        for source_config in web_sources:
            self.add_source(
                name=source_config.get('name', 'Unknown'),
                base_url=source_config.get('base_url'),
                scraper_type=source_config.get('scraper_type', 'requests'),
                timeout=source_config.get('timeout', 30),
                max_retries=source_config.get('max_retries', 3),
                request_delay=source_config.get('request_delay', 1),
                search_urls=source_config.get('search_urls', [])
            )
    
    def add_source(self, name: str, base_url: str, scraper_type: str = 'requests', 
                   timeout: int = 30, max_retries: int = 3, request_delay: int = 1,
                   search_urls: List[str] = None):
        """Добавляет веб-источник для скрапинга"""
        source = {
            'name': name,
            'base_url': base_url,
            'scraper_type': scraper_type,
            'timeout': timeout,
            'max_retries': max_retries,
            'request_delay': request_delay,
            'search_urls': search_urls or []
        }
        self.sources.append(source)
        logger.info(f"Added web source: {name}")
    
    async def scrape_habr_career(self) -> List[Dict]:
        """Скрапит вакансии с Habr Career"""
        jobs = []
        try:
            url = "https://career.habr.com/vacancies?q=python"
            response = await self.session.get(url)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            vacancy_cards = soup.find_all('div', class_='vacancy-card')[:10]
            
            for card in vacancy_cards:
                title_elem = card.find('a', class_='vacancy-card__title-link')
                title = title_elem.get_text(strip=True) if title_elem else 'Без названия'
                
                company_elem = card.find('div', class_='vacancy-card__company-title')
                company = company_elem.get_text(strip=True) if company_elem else 'Компания не указана'
                
                job_url = ''
                if title_elem and title_elem.get('href'):
                    job_url = urljoin('https://career.habr.com', title_elem['href'])
                
                jobs.append({
                    'title': title,
                    'company': company,
                    'description': '',
                    'url': job_url,
                    'source_name': 'Habr Career',
                    'source_type': 'web_scraping'
                })
            
            logger.info(f"Scraped {len(jobs)} jobs from Habr Career")
            
        except Exception as e:
            logger.error(f"Error scraping Habr Career: {e}")
        
        return jobs
    
    
    
    async def scrape_with_playwright(self, url: str) -> str:
        """Скрапит страницу с помощью Playwright для динамического контента"""
        try:
            page = await self.browser.new_page()
            await page.goto(url)
            await page.wait_for_load_state('networkidle')
            content = await page.content()
            await page.close()
            return content
        except Exception as e:
            logger.error(f"Error scraping {url} with Playwright: {e}")
            return ""
    
    async def collect_from_source(self, source_name: str, days_back: int = 1, 
                                timeout: int = 30, max_retries: int = 3, 
                                request_delay: int = 1) -> List[Dict]:
        """Собирает вакансии из конкретного веб-источника"""
        # Найти источник по имени
        source = None
        for src in self.sources:
            if src['name'] == source_name:
                source = src
                break
        
        if not source:
            logger.warning(f"Web source not found: {source_name}")
            return []
        
        logger.info(f"Collecting from web source: {source_name}")
        
        # В зависимости от источника выбираем метод скрапинга
        if 'habr' in source_name.lower():
            return await self.scrape_habr_career()
        else:
            logger.info(f"Scraping not implemented for: {source_name}")
            return []
    
    
    
    async def close(self):
        """Закрывает все соединения"""
        if self.session:
            await self.session.aclose()
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
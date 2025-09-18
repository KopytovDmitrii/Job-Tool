# Система дедупликации вакансий
import logging
import re
from typing import List, Set
from storage.models import JobData

logger = logging.getLogger(__name__)

class Deduplicator:
    """Система дедупликации вакансий"""
    
    def __init__(self):
        self.seen_urls: Set[str] = set()
        self.seen_hashes: Set[str] = set()
    
    def deduplicate(self, jobs: List[JobData]) -> List[JobData]:
        """Удаляет дубликаты из списка вакансий"""
        unique_jobs = []
        
        for job in jobs:
            if self._is_duplicate(job):
                logger.debug(f"Duplicate job filtered: {job.title} at {job.company}")
                continue
            
            unique_jobs.append(job)
            self._add_to_seen(job)
        
        logger.info(f"Deduplication: {len(jobs)} -> {len(unique_jobs)} jobs")
        return unique_jobs
    
    def _is_duplicate(self, job: JobData) -> bool:
        """Проверяет, является ли вакансия дубликатом"""
        # Проверка по URL
        if job.source_url in self.seen_urls:
            return True
        
        # Проверка по хешу содержимого
        content_hash = self._calculate_content_hash(job)
        if content_hash in self.seen_hashes:
            return True
        
        return False
    
    def _add_to_seen(self, job: JobData):
        """Добавляет вакансию в список увиденных"""
        self.seen_urls.add(job.source_url)
        content_hash = self._calculate_content_hash(job)
        self.seen_hashes.add(content_hash)
    
    def _calculate_content_hash(self, job: JobData) -> str:
        """Вычисляет хеш содержимого вакансии"""
        # Простой способ - хеш от заголовка и компании
        content = f"{job.title.lower().strip()}{job.company.lower().strip()}"
        # Убираем лишние пробелы и символы
        content = re.sub(r'\s+', ' ', content)
        content = re.sub(r'[^\w\s]', '', content)
        
        return str(hash(content))
    
    def reset(self):
        """Сбрасывает кэш увиденных вакансий"""
        self.seen_urls.clear()
        self.seen_hashes.clear()
        logger.info("Deduplicator cache reset")
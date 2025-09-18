# Основной модуль обработки вакансий
import logging
from typing import List, Dict, Any, Optional
from storage.models import JobData, JobFilter
from storage.database import DatabaseManager
from processors.pipeline import JobProcessingPipeline

logger = logging.getLogger(__name__)

class JobProcessor:
    """Основной процессор для обработки вакансий с семантическим анализом"""
    
    def __init__(self, db_manager: DatabaseManager, enable_semantic: bool = True):
        self.pipeline = JobProcessingPipeline(db_manager, enable_semantic)
        self.db_manager = db_manager
    
    async def process_jobs_pipeline(self, 
                                  telegram_messages: List[Dict[str, Any]] = None,
                                  rss_items: List[Dict[str, Any]] = None,
                                  web_jobs: List[Dict[str, Any]] = None,
                                  custom_filters: List[JobFilter] = None) -> Dict[str, int]:
        """Полный пайплайн обработки вакансий"""
        return await self.pipeline.process_jobs_pipeline(
            telegram_messages, rss_items, web_jobs, custom_filters
        )
    
    async def get_top_jobs(self, limit: int = 10) -> List[JobData]:
        """Получает топ вакансии для отправки уведомлений"""
        logger.info(f"Getting top {limit} jobs...")
        unsent_jobs = await self.db_manager.get_unsent_jobs(limit)
        
        # Конвертируем в JobData
        job_data_list = []
        for job in unsent_jobs:
            job_data = JobData(
                id=job.id,
                title=job.title,
                company=job.company,
                description=job.description,
                location=job.location,
                salary=job.salary,
                source_url=job.source_url,
                source_type=job.source_type,
                contact_info=job.contact_info,
                tags=job.tags or [],
                score=job.score,
                created_at=job.created_at,
                processed_at=job.processed_at
            )
            job_data_list.append(job_data)
        
        logger.info(f"Retrieved {len(job_data_list)} top jobs")
        return job_data_list
    
    async def mark_jobs_as_sent(self, job_ids: List[str]):
        """Отмечает вакансии как отправленные"""
        logger.info(f"Marking {len(job_ids)} jobs as sent...")
        for job_id in job_ids:
            await self.db_manager.mark_job_as_sent(job_id)
        
        logger.info(f"Marked {len(job_ids)} jobs as sent")
    
    def reset_deduplicator(self):
        """Сбрасывает дедупликатор (для нового цикла обработки)"""
        self.pipeline.reset_deduplicator()

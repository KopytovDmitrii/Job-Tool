# Семантический скоринг вакансий
import logging
import os
from typing import List
from storage.models import JobData
from processors.semantic.core import SemanticAnalyzer

logger = logging.getLogger(__name__)

class SemanticScorer:
    """Скорер вакансий с использованием семантического анализа"""
    
    def __init__(self):
        self.semantic_analyzer = SemanticAnalyzer()
        self.debug_semantic = os.getenv('DEBUG_SEMANTIC', '').lower() == 'true'
        self._initialized = False
        
        if self.debug_semantic:
            logger.info("DEBUG_SEMANTIC mode enabled for scoring")
    
    async def _ensure_initialized(self):
        """Убеждается, что анализатор инициализирован"""
        if not self._initialized:
            try:
                await self.semantic_analyzer.initialize()
                self._initialized = True
                logger.info("Semantic analyzer initialized successfully")
            except Exception as e:
                logger.error(f"Error initializing semantic analyzer: {e}")
                raise
    
    async def score_jobs(self, jobs: List[JobData]) -> List[JobData]:
        """
        Оценивает список вакансий используя семантический анализ
        
        Args:
            jobs: Список вакансий для оценки
            
        Returns:
            Список вакансий с обновленными скорами
        """
        if not jobs:
            return jobs
        
        # Убеждаемся, что анализатор инициализирован
        await self._ensure_initialized()
        
        logger.info(f"Scoring {len(jobs)} jobs with semantic analysis")
        
        try:
            # Анализируем вакансии семантически
            analyzed_jobs = await self.semantic_analyzer.analyze_multiple_jobs(jobs)
            
            # Сортируем по итоговому скору
            sorted_jobs = sorted(analyzed_jobs, key=lambda x: x.score, reverse=True)
            
            logger.info(f"Semantic scoring completed. Top score: {sorted_jobs[0].score if sorted_jobs else 0}")
            return sorted_jobs
            
        except Exception as e:
            logger.error(f"Error in semantic scoring: {e}")
            # Fallback - все вакансии получают базовый скор
            for job in jobs:
                job.score = 0.5
            return jobs
    
    async def score_single_job(self, job: JobData) -> JobData:
        """
        Оценивает одну вакансию
        
        Args:
            job: Вакансия для оценки
            
        Returns:
            Вакансия с обновленным скором
        """
        # Убеждаемся, что анализатор инициализирован
        await self._ensure_initialized()
        
        try:
            # Анализируем одну вакансию
            analyzed_job = await self.semantic_analyzer.calculate_semantic_score(job)
            # Если скор отсутствует (ошибка LLM), не присваиваем 0.5 молча
            if getattr(analyzed_job, 'score', None) is None and getattr(analyzed_job, 'semantic_score', None) is None:
                logger.critical(f"LLM score is None for '{job.title}'. LLM unavailable. Not assigning fallback score.")
                return analyzed_job
            logger.info(f"Job scored: {job.title} - Semantic: {analyzed_job.score}")
            return analyzed_job
            
        except Exception as e:
            logger.critical(f"Error scoring single job (LLM first): {e}")
            # Не назначаем хардкод при общей ошибке, отдадим как есть
            return job
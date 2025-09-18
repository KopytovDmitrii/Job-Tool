# Семантическая фильтрация вакансий
import logging
import os
from typing import List, Optional
from storage.models import JobData, JobFilter
from processors.resume_manager import ResumeManager

logger = logging.getLogger(__name__)

class SemanticFilter:
    """Система семантической фильтрации вакансий"""
    
    def __init__(self):
        self.resume_manager = ResumeManager()
        self.debug_semantic = os.getenv('DEBUG_SEMANTIC', '').lower() == 'true'
        self._initialized = False
        self._user_preferences = None
    
    async def _ensure_initialized(self):
        """Убеждается, что фильтр инициализирован"""
        if not self._initialized:
            try:
                # Загружаем пользовательские предпочтения
                self._user_preferences = await self.resume_manager.get_user_preferences()
                self._initialized = True
                logger.info("Semantic filter initialized successfully")
            except Exception as e:
                logger.error(f"Error initializing semantic filter: {e}")
                raise
    
    async def apply_filters(self, jobs: List[JobData], filters: List[JobFilter] = None) -> List[JobData]:
        """Применяет семантические фильтры к списку вакансий"""
        if not jobs:
            return jobs
        
        # Убеждаемся, что фильтр инициализирован
        await self._ensure_initialized()
        
        logger.info(f"Applying semantic filters to {len(jobs)} job(s)")
        
        if self.debug_semantic:
            logger.debug(f"User preferences loaded: focus_areas={self._user_preferences.focus_areas}, "
                        f"preferred_roles={self._user_preferences.preferred_roles}")
        
        filtered_jobs = []
        
        for i, job in enumerate(jobs):
            if self.debug_semantic:
                logger.debug(f"Processing job {i+1}/{len(jobs)}: {job.title}")
            
            if await self._job_passes_semantic_filter(job, self._user_preferences):
                filtered_jobs.append(job)
                if self.debug_semantic:
                    logger.debug(f"Job passed semantic filter: {job.title}")
            else:
                if self.debug_semantic:
                    logger.debug(f"Job filtered out by semantic filter: {job.title}")
        
        logger.info(f"Semantic filtering complete: {len(jobs)} -> {len(filtered_jobs)} jobs")
        return filtered_jobs
    
    async def _job_passes_semantic_filter(self, job: JobData, user_preferences) -> bool:
        """Проверяет, проходит ли вакансия семантический фильтр"""
        try:
            logger.info(f"🔍 Фильтрация вакансии: '{job.title}' (скор: {job.score:.3f})")
            
            job_text = f"{job.title} {job.description}".lower()
            
            if self.debug_semantic:
                logger.debug(f"Analyzing job: {job.title}")
                logger.debug(f"Job score: {job.score}")
                logger.debug(f"Job semantic_score: {getattr(job, 'semantic_score', 'N/A')}")
            
            # Проверка минимального семантического скора
            min_semantic_score = user_preferences.semantic_scoring.get('min_semantic_score', 0.4)
            semantic_score = getattr(job, 'semantic_score', job.score)

            # Если скор отсутствует (None) или равен 0.0 (ещё не считан) — НЕ отфильтровывать только по скору
            if semantic_score is not None and semantic_score > 0.0:
                logger.debug(f"📉 Проверка минимального скоринга: {semantic_score} >= {min_semantic_score}")
                if self.debug_semantic:
                    logger.debug(f"Semantic score check: {semantic_score} >= {min_semantic_score}")
                if semantic_score < min_semantic_score:
                    if self.debug_semantic:
                        logger.debug(f"Job filtered out - semantic score too low: {semantic_score}")
                    logger.info(f"   ❌ Отклонена: низкий семантический скор ({semantic_score} < {min_semantic_score})")
                    return False
            
            # Проверка предпочитаемых ролей
            preferred_roles = [role.lower() for role in user_preferences.preferred_roles]
            role_match = any(role in job_text for role in preferred_roles)
            
            logger.debug(f"💼 Проверка предпочитаемых ролей: {role_match} (роли: {preferred_roles})")
            
            if self.debug_semantic:
                logger.debug(f"Preferred role check: {role_match} (roles: {preferred_roles})")
            
            # Проверка фокусных областей
            focus_areas = [area.lower() for area in user_preferences.focus_areas]
            focus_match = any(area in job_text for area in focus_areas)
            
            logger.debug(f"🎯 Проверка фокусных областей: {focus_match} (области: {focus_areas})")
            
            if self.debug_semantic:
                logger.debug(f"Focus area check: {focus_match} (areas: {focus_areas})")
            
            # Проверка негативных ключевых слов
            negative_keywords = [kw.lower() for kw in user_preferences.negative_keywords]
            has_negative = any(kw in job_text for kw in negative_keywords)
            
            logger.debug(f"🚫 Проверка негативных ключевых слов: {has_negative} (слова: {negative_keywords})")
            
            if self.debug_semantic:
                logger.debug(f"Negative keywords check: {has_negative} (keywords: {negative_keywords})")
            
            if has_negative:
                if self.debug_semantic:
                    logger.debug(f"Job filtered out - contains negative keywords")
                logger.info(f"   ❌ Отклонена: содержит негативные ключевые слова")
                return False
            
            # Вакансия должна соответствовать хотя бы одному критерию
            passes_filter = role_match or focus_match or semantic_score >= 0.7
            
            logger.debug(f"🏁 Финальное решение фильтрации: {passes_filter}")
            
            if self.debug_semantic:
                logger.debug(f"Final filter decision: {passes_filter}")
            
            if passes_filter:
                logger.info(f"   ✅ Принята: соответствует критериям фильтрации")
            else:
                logger.info(f"   ❌ Отклонена: не соответствует критериям фильтрации")
            
            return passes_filter
            
        except Exception as e:
            logger.error(f"Error in semantic filtering for job {job.id}: {e}")
            # В случае ошибки используем базовый скор
            result = job.score >= 0.5
            logger.debug(f"   Использован fallback: {result}")
            return result

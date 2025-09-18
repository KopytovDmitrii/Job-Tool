# Улучшенная система скоринга с семантическим анализом
import logging
from typing import List, Dict, Any, Optional
from storage.models import JobData
from processors.semantic_analyzer import SemanticAnalyzer
from processors.resume_manager import ResumeManager

logger = logging.getLogger(__name__)

class EnhancedJobScorer:
    """Улучшенный скорер, использующий семантический анализ"""
    
    def __init__(self, semantic_analyzer: SemanticAnalyzer = None):
        """
        Инициализация улучшенного скорера
        
        Args:
            semantic_analyzer: Экземпляр семантического анализатора
        """
        # Семантический анализатор
        self.semantic_analyzer = semantic_analyzer
        
        # Менеджер резюме для получения весов
        self.resume_manager = ResumeManager()
        
        # Настройки по умолчанию
        self.default_weights = {
            'semantic_weight': 1.0,
            'min_semantic_score': 0.5
        }
        
        logger.info("EnhancedJobScorer initialized")
    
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
        
        logger.info(f"Scoring {len(jobs)} jobs with enhanced scorer")
        
        try:
            # Получаем веса из конфигурации
            weights = await self._get_scoring_weights()
            logger.info(f"Using scoring weights: {weights}")
            
            # Вычисляем семантические скоры (если доступен анализатор)
            if self.semantic_analyzer:
                logger.info("Calculating semantic scores...")
                jobs_with_semantic = await self.semantic_analyzer.analyze_multiple_jobs(jobs)
                logger.info(f"Semantic analysis completed for {len(jobs_with_semantic)} jobs")
            else:
                logger.warning("Semantic analyzer not available - using basic scores only")
                jobs_with_semantic = jobs
                for job in jobs_with_semantic:
                    job.semantic_score = 0.5  # Fallback
            
            # Сортируем по итоговому скору
            sorted_jobs = sorted(jobs_with_semantic, key=lambda x: x.score, reverse=True)
            
            logger.info(f"Enhanced scoring completed. Top score: {sorted_jobs[0].score if sorted_jobs else 0}")
            return sorted_jobs
            
        except Exception as e:
            logger.error(f"Error in enhanced scoring: {e}")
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
        try:
            # Получаем веса
            weights = await self._get_scoring_weights()
            logger.debug(f"Scoring single job with weights: {weights}")
            
            # Семантический скор
            if self.semantic_analyzer:
                semantic_score = await self.semantic_analyzer.calculate_semantic_score(job)
                logger.debug(f"Semantic score for '{job.title}': {semantic_score}")
            else:
                semantic_score = 0.5
                logger.debug(f"Using fallback semantic score for '{job.title}': {semantic_score}")
            
            # Сохраняем скор
            job.semantic_score = semantic_score
            job.score = semantic_score
            
            logger.info(f"Job scored: {job.title} - Semantic: {semantic_score}")
            return job
            
        except Exception as e:
            logger.error(f"Error scoring single job: {e}")
            # Не назначаем хардкод 0.5 при ошибке LLM
            logger.error(f"LLM unavailable or error occurred for '{job.title}'. Score not assigned.")
            return job
    
    async def _get_scoring_weights(self) -> Dict[str, float]:
        """
        Получает веса для скоринга из конфигурации
        
        Returns:
            Словарь с весами
        """
        try:
            # Пытаемся получить веса из менеджера резюме
            weights = self.resume_manager.get_semantic_weights()
            logger.debug(f"Loaded weights from resume manager: {weights}")
            return weights
        except Exception as e:
            logger.warning(f"Could not get weights from resume manager: {e}")
            logger.debug(f"Using default weights: {self.default_weights}")
            return self.default_weights
    
    def get_scoring_strategy(self) -> str:
        """
        Возвращает текущую стратегию скоринга
        
        Returns:
            Описание стратегии
        """
        if self.semantic_analyzer:
            return "Enhanced (Semantic Only)"
        else:
            return "Basic Only"
    
    async def get_scoring_analytics(self) -> Dict[str, Any]:
        """
        Возвращает аналитику по скорингу
        
        Returns:
            Словарь с аналитикой
        """
        try:
            weights = await self._get_scoring_weights()
            
            analytics = {
                'strategy': self.get_scoring_strategy(),
                'weights': weights,
                'semantic_available': self.semantic_analyzer is not None,
            }
            
            # Добавляем аналитику семантического анализатора
            if self.semantic_analyzer:
                semantic_analytics = self.semantic_analyzer.get_analytics()
                analytics['semantic_analytics'] = semantic_analytics
            
            logger.debug(f"Scoring analytics: {analytics}")
            return analytics
            
        except Exception as e:
            logger.error(f"Error getting scoring analytics: {e}")
            return {'error': str(e)}
    
    async def adjust_weights(self, semantic_weight: float, min_semantic_score: float = None):
        """
        Настраивает веса скоринга
        
        Args:
            semantic_weight: Вес семантического скора
            min_semantic_score: Минимальный семантический скор
        """
        try:
            # Нормализуем вес
            semantic_weight = max(0.0, min(1.0, semantic_weight))
            
            # Обновляем веса по умолчанию
            self.default_weights['semantic_weight'] = semantic_weight
            
            if min_semantic_score is not None:
                self.default_weights['min_semantic_score'] = min_semantic_score
            
            logger.info(f"Scoring weights adjusted: semantic={semantic_weight}, min_semantic={min_semantic_score}")
            
        except Exception as e:
            logger.error(f"Error adjusting weights: {e}")
    
    def validate_configuration(self) -> Dict[str, Any]:
        """
        Проверяет конфигурацию скорера
        
        Returns:
            Результат валидации
        """
        issues = []
        
        # Проверяем доступность семантического анализатора
        if not self.semantic_analyzer:
            issues.append("Semantic analyzer not configured - using basic scoring only")
        
        logger.info(f"Configuration validation - Valid: {len(issues) == 0}, Issues: {issues}")
        return {
            'valid': len(issues) == 0,
            'issues': issues,
            'strategy': self.get_scoring_strategy()
        }
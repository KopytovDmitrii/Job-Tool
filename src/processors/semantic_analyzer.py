# Семантический анализатор для сопоставления вакансий и резюме
import logging
from typing import List, Dict, Any, Optional
from storage.models import JobData
from processors.semantic.core import SemanticAnalyzer as CoreSemanticAnalyzer

logger = logging.getLogger(__name__)

class SemanticAnalyzer:
    """Основной компонент для семантического анализа вакансий"""
    
    def __init__(self, config_path: str = None):
        """
        Инициализация семантического анализатора
        
        Args:
            config_path: Путь к файлу конфигурации
        """
        self.core_analyzer = CoreSemanticAnalyzer(config_path)
        logger.info("SemanticAnalyzer (wrapper) initialized")
    
    async def initialize(self):
        """Инициализация анализатора"""
        await self.core_analyzer.initialize()
        logger.info("SemanticAnalyzer (wrapper) initialized successfully")
    
    async def close(self):
        """Закрытие анализатора"""
        await self.core_analyzer.close()
        logger.info("SemanticAnalyzer (wrapper) closed")
    
    async def calculate_semantic_score(self, job: JobData) -> float:
        """
        Вычисляет семантический скор соответствия вакансии резюме
        
        Args:
            job: Данные вакансии
            
        Returns:
            Семантический скор от 0.0 до 1.0
        """
        try:
            # Используем новый анализатор
            analyzed_job = await self.core_analyzer.calculate_semantic_score(job)
            return analyzed_job.semantic_score
            
        except Exception as e:
            logger.error(f"Error calculating semantic score for job {job.id}: {e}")
            return 0.0
    
    async def analyze_multiple_jobs(self, jobs: List[JobData]) -> List[JobData]:
        """
        Анализирует множество вакансий параллельно
        
        Args:
            jobs: Список вакансий
            
        Returns:
            Список вакансий с заполненными семантическими скорами
        """
        return await self.core_analyzer.analyze_multiple_jobs(jobs)
    
    async def reload_user_data(self):
        """Перезагружает данные пользователя"""
        await self.core_analyzer.reload_user_data()
        logger.info("User data reloaded")
    
    def get_analytics(self) -> Dict[str, Any]:
        """
        Возвращает аналитику семантического анализа
        
        Returns:
            Словарь с аналитикой
        """
        return self.core_analyzer.get_analytics()
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
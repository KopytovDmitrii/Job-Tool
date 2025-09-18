# Основной компонент семантического анализатора
import logging
import asyncio
from typing import List, Dict, Any, Optional
from storage.models import JobData
from processors.resume_manager import ResumeManager, UserPreferences
from processors.semantic.chains import SemanticChainManager

logger = logging.getLogger(__name__)

class SemanticAnalyzer:
    """Основной компонент для семантического анализа вакансий"""
    
    def __init__(self, config_path: str = None):
        """
        Инициализация семантического анализатора
        
        Args:
            config_path: Путь к файлу конфигурации
        """
        # Инициализируем компоненты
        self.resume_manager = ResumeManager()
        self.chain_manager = SemanticChainManager(config_path)
        
        # Кэшированные данные
        self._resume_text: Optional[str] = None
        self._user_preferences: Optional[UserPreferences] = None
        
        logger.info("SemanticAnalyzer initialized")
    
    async def initialize(self):
        """Инициализация анализатора"""
        try:
            # Инициализируем менеджер цепочек
            await self.chain_manager.initialize()
            
            # Загружаем резюме и предпочтения
            await self._load_user_data()
            
            # Проверяем соединение
            connection_ok = await self.chain_manager.check_connection()
            if not connection_ok:
                logger.warning("Semantic analysis connection failed - will use fallback scores")
            
            logger.info("SemanticAnalyzer initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing SemanticAnalyzer: {e}")
            raise
    
    async def close(self):
        """Закрытие анализатора"""
        try:
            await self.chain_manager.close()
            logger.info("SemanticAnalyzer closed")
        except Exception as e:
            logger.error(f"Error closing SemanticAnalyzer: {e}")
    
    async def calculate_semantic_score(self, job: JobData) -> JobData:
        """
        Вычисляет семантический скор соответствия вакансии резюме
        
        Args:
            job: Данные вакансии
            
        Returns:
            Вакансия с заполненным семантическим скором
        """
        try:
            logger.info(f"=== STEP 2: Семантический анализ вакансии ===")
            logger.info(f"Анализ вакансии: {job.title}")
            
            # Проверяем, что у нас есть резюме
            if not self._resume_text:
                logger.warning(f"No resume text available - using fallback score. Resume text length: {len(self._resume_text) if self._resume_text else 0}")
                logger.warning(f"Resume file path: {self.resume_manager.resume_file}")
                logger.warning(f"Resume file exists: {self.resume_manager.resume_file.exists()}")
                job.score = 0.5
                job.semantic_score = 0.5
                return job
            
            # Подготавливаем текст вакансии
            job_text = self._prepare_job_text(job)
            logger.debug(f"Подготовлен текст вакансии ({len(job_text)} символов)")
            
            # Получаем предпочтения пользователя
            preferences_dict = self._get_preferences_dict()
            logger.debug(f"Получены пользовательские предпочтения: {list(preferences_dict.keys())}")
            
            logger.info("📤 Отправка запроса к LLM для анализа соответствия...")
            # Вычисляем семантический скор через цепочки
            semantic_score = await self.chain_manager.analyze_job_match(
                job_text, self._resume_text, preferences_dict
            )
            # Если LLM вернул ошибку/None — логируем и не назначаем скор
            if semantic_score is None:
                logger.critical(f"LLM returned no score (None) for '{job.title}'. Skipping score assignment.")
                job.semantic_score = None
                job.score = None
                return job
            logger.info(f"📥 Получен базовый семантический скор: {semantic_score}")
            
            # Применяем дополнительные модификаторы
            logger.info("🔧 Применение модификаторов на основе предпочтений...")
            modified_score = self._apply_preference_modifiers(semantic_score, job)
            
            # Сохраняем скоры
            job.semantic_score = modified_score
            job.score = modified_score
            
            logger.info(f"📊 Финальный скор для '{job.title}': {semantic_score} → {modified_score}")
            logger.debug(f"Semantic score for {job.title}: {semantic_score} -> {modified_score}")
            return job
            
        except Exception as e:
            logger.error(f"Error calculating semantic score for job {job.id}: {e}")
            # При общей ошибке не назначаем хардкорный скор
            return job
    
    async def analyze_multiple_jobs(self, jobs: List[JobData]) -> List[JobData]:
        """
        Анализирует множество вакансий параллельно
        
        Args:
            jobs: Список вакансий
            
        Returns:
            Список вакансий с заполненными семантическими скорами
        """
        if not jobs:
            return jobs
        
        logger.info(f"Analyzing {len(jobs)} jobs with semantic analysis")
        
        # Создаем задачи для параллельной обработки
        tasks = []
        for job in jobs:
            task = asyncio.create_task(self.calculate_semantic_score(job))
            tasks.append(task)
        
        # Ждем завершения всех задач
        analyzed_jobs = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Обрабатываем результаты
        result_jobs = []
        for i, result in enumerate(analyzed_jobs):
            if isinstance(result, Exception):
                logger.error(f"Error analyzing job {jobs[i].id}: {result}")
                # Используем оригинальную вакансию с fallback скором
                jobs[i].semantic_score = 0.0
                jobs[i].score = 0.0
                result_jobs.append(jobs[i])
            else:
                result_jobs.append(result)
        
        logger.info(f"Semantic analysis completed for {len(result_jobs)} jobs")
        return result_jobs
    
    async def reload_user_data(self):
        """Перезагружает данные пользователя"""
        await self._load_user_data()
        logger.info("User data reloaded")
    
    def get_analytics(self) -> Dict[str, Any]:
        """
        Возвращает аналитику семантического анализа
        
        Returns:
            Словарь с аналитикой
        """
        chain_stats = self.chain_manager.get_chain_stats()
        resume_summary = self.resume_manager.get_summary()
        
        return {
            'semantic_analyzer': {
                'resume_loaded': bool(self._resume_text),
                'preferences_loaded': bool(self._user_preferences),
                'connected': True,
            },
            'chain_stats': chain_stats,
            'resume_summary': resume_summary
        }
    
    async def _load_user_data(self):
        """Загружает данные пользователя"""
        try:
            # Загружаем резюме
            self._resume_text = await self.resume_manager.get_resume_text()
            
            # Загружаем предпочтения
            self._user_preferences = await self.resume_manager.get_user_preferences()
            
            logger.info(f"User data loaded - Resume text length: {len(self._resume_text) if self._resume_text else 0}")
            if not self._resume_text:
                logger.warning("Resume text is empty after loading!")
                # Log the file path for debugging
                logger.warning(f"Resume file path: {self.resume_manager.resume_file}")
                logger.warning(f"Resume file exists: {self.resume_manager.resume_file.exists()}")
            
        except Exception as e:
            logger.error(f"Error loading user data: {e}")
            self._resume_text = ""
            self._user_preferences = UserPreferences()
    
    def _prepare_job_text(self, job: JobData) -> str:
        """
        Подготавливает текст вакансии для анализа
        
        Args:
            job: Данные вакансии
            
        Returns:
            Подготовленный текст
        """
        # Объединяем всю информацию о вакансии
        job_text_parts = [
            f"Вакансия: {job.title}",
            f"Компания: {job.company}"
        ]
        
        if job.description:
            job_text_parts.append(f"Описание: {job.description}")
        
        if job.location:
            job_text_parts.append(f"Локация: {job.location}")
        
        if job.salary:
            job_text_parts.append(f"Зарплата: {job.salary}")
        
        if job.tags:
            job_text_parts.append(f"Теги: {', '.join(job.tags)}")
        
        job_text = "\n".join(job_text_parts)
        
        # Ограничиваем длину
        max_length = 2000
        if len(job_text) > max_length:
            job_text = job_text[:max_length] + "..."
        
        return job_text
    
    def _get_preferences_dict(self) -> Dict[str, Any]:
        """Конвертирует предпочтения в словарь"""
        if not self._user_preferences:
            return {}
        
        return {
            'focus_areas': self._user_preferences.focus_areas,
            'preferred_roles': self._user_preferences.preferred_roles,
            'technology_priorities': self._user_preferences.technology_priorities,
            'management_focus': self._user_preferences.management_focus,
            'minimum_level': self._user_preferences.minimum_level
        }
    
    def _apply_preference_modifiers(self, base_score: float, job: JobData) -> float:
        """
        Применяет модификаторы на основе пользовательских предпочтений
        
        Args:
            base_score: Базовый семантический скор
            job: Данные вакансии
            
        Returns:
            Модифицированный скор
        """
        if not self._user_preferences:
            logger.debug("ℹ️  Нет пользовательских предпочтений, возвращаем базовый скор")
            return base_score
        
        logger.info(f"🔧 Применение модификаторов к скору {base_score:.3f}")
        score = base_score
        
        # Бонус за предпочитаемые роли
        if self.resume_manager.is_preferred_role(job.title):
            score += 0.1
            logger.debug(f"   ➕ Бонус за предпочитаемую роль: +0.1 → {score:.3f}")
        
        # Бонус/штраф за ключевые слова
        job_text_lower = f"{job.title} {job.description}".lower()
        
        # Позитивные ключевые слова
        for keyword in self._user_preferences.additional_keywords:
            if keyword.lower() in job_text_lower:
                score += 0.05
                logger.debug(f"   ➕ Бонус за ключевое слово '{keyword}': +0.05 → {score:.3f}")
        
        # Негативные ключевые слова
        for keyword in self._user_preferences.negative_keywords:
            if keyword.lower() in job_text_lower:
                score -= 0.1
                logger.debug(f"   ➖ Штраф за негативное слово '{keyword}': -0.1 → {score:.3f}")
        
        # Бонус за технологии с высоким приоритетом
        if job.tags:
            for tag in job.tags:
                priority = self.resume_manager.get_priority_score_for_technology(tag)
                if priority > 0.8:
                    score += 0.05
                    logger.debug(f"   ➕ Бонус за приоритетную технологию '{tag}': +0.05 → {score:.3f}")
        
        # Нормализуем итоговый скор
        final_score = max(0.0, min(1.0, score))
        logger.info(f"🏁 Финальный модифицированный скор: {base_score:.3f} → {final_score:.3f}")
        
        return final_score
    
    async def __aenter__(self):
        """Async context manager entry"""
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.close()
# Менеджер цепочек LLM для семантического анализа
import logging
import os
from typing import Dict, Any, Optional
from models.lm_studio_client import LMStudioClient
from models.response_cache import ResponseCache, CachedLMStudioClient

logger = logging.getLogger(__name__)

class SemanticChainManager:
    """Менеджер цепочек LLM для семантического анализа"""
    
    def __init__(self, config_path: str = None):
        """
        Инициализация менеджера цепочек
        
        Args:
            config_path: Путь к файлу конфигурации
        """
        # Создаем LM Studio клиент
        self.lm_client = LMStudioClient(config_path)
        
        # Создаем кэш
        self.cache = ResponseCache(self.lm_client.config)
        
        # Создаем кэшированный клиент
        self.cached_client = CachedLMStudioClient(self.lm_client, self.cache)
        
        # Режим отладки
        self.debug_semantic = os.getenv('DEBUG_SEMANTIC', '').lower() == 'true'
        
        logger.info("SemanticChainManager initialized")
    
    async def initialize(self):
        """Инициализация менеджера цепочек"""
        try:
            # Инициализируем LM Studio клиент
            await self.cached_client.initialize()
            
            logger.info("SemanticChainManager initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing SemanticChainManager: {e}")
            raise
    
    async def close(self):
        """Закрытие менеджера цепочек"""
        try:
            await self.cached_client.close()
            logger.info("SemanticChainManager closed")
        except Exception as e:
            logger.error(f"Error closing SemanticChainManager: {e}")
    
    async def analyze_job_match(self, job_text: str, resume_text: str, preferences: Dict[str, Any]) -> float:
        """
        Анализирует соответствие вакансии резюме через цепочки LLM
        
        Args:
            job_text: Текст вакансии
            resume_text: Текст резюме
            preferences: Предпочтения пользователя
            
        Returns:
            Семантический скор от 0.0 до 1.0
        """
        try:
            logger.info("=== STEP 2.1: Запуск цепочек LLM для анализа ===")
            if self.debug_semantic:
                logger.debug("Starting semantic analysis with LLM chains")
                logger.debug(f"Job text length: {len(job_text)}")
                logger.debug(f"Resume text length: {len(resume_text)}")
            
            # 1. Базовый семантический анализ
            logger.info("🧠 Выполнение базового семантического анализа...")
            base_score = await self._base_semantic_analysis(job_text, resume_text, preferences)
            logger.info(f"📈 Базовый скор: {base_score}")
            
            if self.debug_semantic:
                logger.debug(f"Base semantic score: {base_score}")
            
            # 2. Нормализация терминов (если включена)
            logger.info("🔄 Выполнение нормализации терминов...")
            normalized_score = await self._term_normalization_analysis(job_text, resume_text, base_score)
            logger.info(f"📊 Нормализованный скор: {normalized_score}")
            
            if self.debug_semantic:
                logger.debug(f"Normalized semantic score: {normalized_score}")
            
            # 3. Детальный анализ (если включена)
            logger.info("🔍 Выполнение детального анализа...")
            detailed_score = await self._detailed_analysis(job_text, resume_text, preferences, normalized_score)
            logger.info(f"🎯 Детальный скор: {detailed_score}")
            
            if self.debug_semantic:
                logger.debug(f"Detailed semantic score: {detailed_score}")
            
            # Возвращаем финальный скор
            final_score = detailed_score
            
            logger.info(f"🏁 Финальный семантический скор: {final_score}")
            if self.debug_semantic:
                logger.debug(f"Final semantic score: {final_score}")
            
            return final_score
            
        except Exception as e:
            logger.critical(f"LLM chain analysis failed: {e}")
            # Не возвращаем хардкод 0.5 при ошибке LLM, сигнализируем отсутствием скора
            return None
    
    async def _base_semantic_analysis(self, job_text: str, resume_text: str, preferences: Dict[str, Any]) -> float:
        """
        Базовый семантический анализ
        
        Args:
            job_text: Текст вакансии
            resume_text: Текст резюме
            preferences: Предпочтения пользователя
            
        Returns:
            Базовый семантический скор
        """
        try:
            if self.debug_semantic:
                logger.debug("Running base semantic analysis")
            
            # Подготавливаем промпт для базового анализа
            prompt = self._prepare_base_analysis_prompt(job_text, resume_text, preferences)
            
            if self.debug_semantic:
                logger.debug(f"Base analysis prompt: {prompt[:200]}...")
            
            logger.info("📡 Отправка запроса к LLM Studio API...")
            logger.debug(f"Параметры запроса: max_tokens={10}, temperature={0.1}")
            
            # Выполняем анализ через LLM (используем правильный метод)
            score = await self.cached_client.analyze_job_match(job_text, resume_text, preferences)
            
            logger.info("✅ Получен ответ от LLM")
            if self.debug_semantic:
                logger.debug(f"Base analysis score: {score}")
            
            logger.info(f"🧮 Расчетный скор: {score}")
            if self.debug_semantic:
                logger.debug(f"Parsed base score: {score}")
            
            return score
            
        except Exception as e:
            logger.critical(f"Base semantic analysis failed: {e}")
            return None
    
    async def _term_normalization_analysis(self, job_text: str, resume_text: str, base_score: float) -> float:
        """
        Анализ с нормализацией терминов
        
        Args:
            job_text: Текст вакансии
            resume_text: Текст резюме
            base_score: Базовый скор
            
        Returns:
            Нормализованный семантический скор
        """
        try:
            if self.debug_semantic:
                logger.debug("Running term normalization analysis")
            
            # Пока используем базовый скор, в будущем можно добавить нормализацию
            return base_score
            
        except Exception as e:
            logger.error(f"Error in term normalization analysis: {e}")
            return base_score
    
    async def _detailed_analysis(self, job_text: str, resume_text: str, preferences: Dict[str, Any], base_score: float) -> float:
        """
        Детальный анализ
        
        Args:
            job_text: Текст вакансии
            resume_text: Текст резюме
            preferences: Предпочтения пользователя
            base_score: Базовый скор
            
        Returns:
            Детальный семантический скор
        """
        try:
            if self.debug_semantic:
                logger.debug("Running detailed analysis")
            
            # Пока используем базовый скор, в будущем можно добавить детальный анализ
            return base_score
            
        except Exception as e:
            logger.error(f"Error in detailed analysis: {e}")
            return base_score
    
    def _prepare_base_analysis_prompt(self, job_text: str, resume_text: str, preferences: Dict[str, Any]) -> str:
        """
        Подготавливает промпт для базового семантического анализа
        
        Args:
            job_text: Текст вакансии
            resume_text: Текст резюме
            preferences: Предпочтения пользователя
            
        Returns:
            Промпт для LLM
        """
        prompt = f"""
        Проанализируй соответствие вакансии и резюме.

        Резюме кандидата:
        {resume_text}

        Описание вакансии:
        {job_text}

        Оцени соответствие от 0 до 1, где:
        - 0.9-1.0: Идеальное соответствие
        - 0.7-0.8: Хорошее соответствие  
        - 0.5-0.6: Частичное соответствие
        - 0.0-0.4: Слабое соответствие

        Учитывай:
        - Смысловое соответствие ролей
        - Релевантность навыков
        - Уровень позиции
        - Фокус на менеджменте для CTO/Tech Lead позиций

        Ответь только числом от 0 до 1.
        """
        
        return prompt.strip()
    
    def _parse_score_response(self, response: Dict[str, Any]) -> float:
        """
        Парсит скор из ответа LLM
        
        Args:
            response: Ответ от LLM
            
        Returns:
            Скор от 0.0 до 1.0
        """
        try:
            # Извлекаем текст ответа
            if 'choices' in response and len(response['choices']) > 0:
                content = response['choices'][0]['message']['content']
            else:
                content = str(response)
            
            logger.debug(f"📄 Ответ от LLM для парсинга: {content}")
            
            # Ищем число от 0 до 1 в ответе
            import re
            numbers = re.findall(r'\d*\.?\d+', content)
            
            for number_str in numbers:
                try:
                    number = float(number_str)
                    if 0.0 <= number <= 1.0:
                        logger.info(f"🧮 Распознан скор из ответа LLM: {number}")
                        return number
                except ValueError:
                    continue
            
            # Если не нашли число в диапазоне 0-1, возвращаем 0.5
            logger.warning(f"⚠️  Не удалось распознать скор из ответа, используем fallback: 0.5")
            logger.debug(f"Содержимое ответа: {content}")
            return 0.5
            
        except Exception as e:
            logger.error(f"Error parsing score from response: {e}")
            return 0.5
    
    async def check_connection(self) -> bool:
        """
        Проверяет соединение с LLM сервисом
        
        Returns:
            True если соединение успешно, иначе False
        """
        try:
            return await self.lm_client.check_connection()
        except Exception as e:
            logger.error(f"Connection check failed: {e}")
            return False
    
    def get_chain_stats(self) -> Dict[str, Any]:
        """
        Возвращает статистику по цепочкам
        
        Returns:
            Словарь со статистикой
        """
        cache_stats = self.cached_client.get_cache_stats()
        
        return {
            'cache_stats': cache_stats,
            'debug_mode': self.debug_semantic
        }
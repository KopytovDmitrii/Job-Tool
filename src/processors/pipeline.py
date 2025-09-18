# Основной пайплайн обработки вакансий
import logging
import asyncio
from typing import List, Dict, Any, Optional
from storage.models import JobData, JobFilter
from storage.database import DatabaseManager
from processors.parsing import JobParser
from processors.filtering.semantic import SemanticFilter
from processors.scoring import SemanticScorer
from processors.filtering.deduplication import Deduplicator
from models.lm_studio_client import LMStudioClient
from config.settings import get_config
from queues.rabbit import RabbitClient

logger = logging.getLogger(__name__)

class JobProcessingPipeline:
    """Основной пайплайн для обработки вакансий с семантическим анализом"""
    
    def __init__(self, db_manager: DatabaseManager, enable_semantic: bool = True):
        self.db_manager = db_manager
        self.parser = JobParser()
        self.deduplicator = Deduplicator()
        self.config = get_config()
        self.rabbit: RabbitClient | None = None
        # Всегда работаем через очереди — инициализируем клиента Rabbit
        try:
            self.rabbit = RabbitClient(self.config.rabbit.url)
        except Exception as e:
            logger.error(f"Failed to initialize Rabbit client: {e}")
            self.rabbit = None
    
    def _initialize_semantic_analysis(self):
        """Инициализация семантического анализа"""
        try:
            logger.info("Initializing semantic analysis...")
            
            # Создаем семантический фильтр и скорер
            self.semantic_filter = SemanticFilter()
            self.semantic_scorer = SemanticScorer()
            
            logger.info("Semantic analysis initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize semantic analysis: {e}")
            logger.warning("Falling back to basic processing only")
            self.semantic_filter = None
            self.semantic_scorer = None
            self.enable_semantic = False
        
        # Инициализация клиента LLM для обогащения полей вакансии
        try:
            self.lm_client = LMStudioClient()
        except Exception as e:
            logger.error(f"Failed to initialize LM client for enrichment: {e}")
            self.lm_client = None
    
    async def _process_telegram_messages(self, messages: List[Dict[str, Any]]) -> List[JobData]:
        """Обрабатывает сообщения из Telegram каналов"""
        logger.info(f"=== STEP 1: Получение новых вакансий из Telegram каналов ===")
        logger.info(f"Processing {len(messages)} Telegram messages...")
        
        jobs = []
        for i, message in enumerate(messages):
            try:
                logger.debug(f"Parsing Telegram message {i+1}/{len(messages)}")
                job = self.parser.parse_telegram_message(message)
                if job:
                    jobs.append(job)
                    await self.db_manager.log_job_processing(
                        job.id, 'parsed', 'success', {'source': 'telegram'}
                    )
                    logger.info(f"✅ Successfully parsed job from Telegram: {job.title}")
                    logger.debug(f"   Job ID: {job.id}")
                    logger.debug(f"   Company: {job.company}")
                    logger.debug(f"   Description length: {len(job.description) if job.description else 0} chars")
                else:
                    logger.debug(f"❌ Failed to parse job from Telegram message {i+1}")
            except Exception as e:
                logger.error(f"Error parsing Telegram message: {e}")
                await self.db_manager.log_job_processing(
                    'unknown', 'parsed', 'error', {'error': str(e), 'source': 'telegram'}
                )
        
        logger.info(f"📊 Collected {len(jobs)} jobs from Telegram messages")
        return jobs
    
    async def _process_rss_items(self, rss_items: List[Dict[str, Any]]) -> List[JobData]:
        """Обрабатывает элементы из RSS фидов"""
        logger.info(f"Processing {len(rss_items)} RSS items")
        
        jobs = []
        for i, item in enumerate(rss_items):
            try:
                logger.debug(f"Parsing RSS item {i+1}/{len(rss_items)}")
                job = self.parser.parse_rss_item(item)
                if job:
                    jobs.append(job)
                    await self.db_manager.log_job_processing(
                        job.id, 'parsed', 'success', {'source': 'rss'}
                    )
                    logger.debug(f"Successfully parsed job from RSS: {job.title}")
                else:
                    logger.debug(f"Failed to parse job from RSS item {i+1}")
            except Exception as e:
                logger.error(f"Error parsing RSS item: {e}")
                await self.db_manager.log_job_processing(
                    'unknown', 'parsed', 'error', {'error': str(e), 'source': 'rss'}
                )
        
        logger.info(f"Parsed {len(jobs)} jobs from RSS items")
        return jobs
    
    async def _process_web_jobs(self, web_jobs: List[Dict[str, Any]]) -> List[JobData]:
        """Обрабатывает вакансии с веб-сайтов"""
        logger.info(f"Processing {len(web_jobs)} web jobs")
        
        jobs = []
        for i, web_job in enumerate(web_jobs):
            try:
                logger.debug(f"Parsing web job {i+1}/{len(web_jobs)}")
                job = self.parser.parse_web_job(web_job)
                if job:
                    jobs.append(job)
                    await self.db_manager.log_job_processing(
                        job.id, 'parsed', 'success', {'source': 'web'}
                    )
                    logger.debug(f"Successfully parsed job from web: {job.title}")
                else:
                    logger.debug(f"Failed to parse job from web job {i+1}")
            except Exception as e:
                logger.error(f"Error parsing web job: {e}")
                await self.db_manager.log_job_processing(
                    'unknown', 'parsed', 'error', {'error': str(e), 'source': 'web'}
                )
        
        logger.info(f"Parsed {len(jobs)} jobs from web sources")
        return jobs
    
    async def _filter_and_score_jobs(self, jobs: List[JobData], custom_filters: List[JobFilter] = None) -> List[JobData]:
        """Фильтрует и оценивает вакансии с использованием семантического анализа"""
        if not jobs:
            return []
        
        logger.info(f"=== STEP 3: Фильтрация и оценка {len(jobs)} вакансий ===")
        
        # LLM-first: асинхронное обогащение недостающих полей (title/company/tags/location/salary/contact_info)
        enriched_jobs = []
        if self.lm_client and hasattr(self.lm_client, 'extract_job_fields'):
            async def enrich_job(job: JobData) -> JobData:
                try:
                    needs_title = not job.title or not job.title.strip()
                    needs_company = not job.company or not job.company.strip()
                    needs_tags = not job.tags
                    needs_location = not job.location
                    needs_salary = not job.salary
                    needs_contacts = not job.contact_info
                    if any([needs_title, needs_company, needs_tags, needs_location, needs_salary, needs_contacts]):
                        result = await self.lm_client.extract_job_fields(job.description or "")
                        if needs_title:
                            job.title = result.get('title') or job.title or 'Вакансия без названия'
                        if needs_company:
                            job.company = result.get('company') or job.company or 'Компания не указана'
                        if needs_tags and isinstance(result.get('tags'), list):
                            job.tags = list(set([t for t in result['tags'] if t]))
                        if needs_location:
                            job.location = result.get('location') or job.location
                        if needs_salary:
                            job.salary = result.get('salary') or job.salary
                        if needs_contacts and isinstance(result.get('contact_info'), dict):
                            # Нормализуем словарь контактов: оставляем только непустые списки
                            ci = {k: v for k, v in result.get('contact_info', {}).items() if v}
                            job.contact_info = ci or job.contact_info
                        return job
                except Exception as e:
                    logger.critical(f"Failed to enrich job fields via LLM: {e}")
                    return job
                
            enriched_jobs = await asyncio.gather(*[enrich_job(j) for j in jobs])
        else:
            enriched_jobs = jobs
        
        # Дедупликация
        logger.info("🗂️  Начало дедупликации...")
        unique_jobs = self.deduplicator.deduplicate(enriched_jobs)
        logger.info(f"📊 После дедупликации: {len(unique_jobs)} вакансий (удалено {len(jobs) - len(unique_jobs)} дубликатов)")
        
        for job in unique_jobs:
            await self.db_manager.log_job_processing(
                job.id, 'deduplicated', 'success'
            )
        
        # ВАЖНО: не применяем семантическую фильтрацию ДО скоринга — сначала считаем скор
        # (иначе при отсутствии LLM всё отфильтровывается). Фильтрация — после скоринга ниже.
        
        # Семантический скоринг
        if self.semantic_scorer:
            logger.info("⭐ Использование семантического скоринга...")
            logger.info(f"📥 На вход скоринга передано вакансий: {len(unique_jobs)}")
            scored_jobs = await self.semantic_scorer.score_jobs(unique_jobs)
            logger.info(f"📊 Семантический скоринг завершен для {len(scored_jobs)} вакансий")
            # Если скор отсутствует из-за недоступности LLM — логируем и оставляем без изменения
            for job in scored_jobs:
                if getattr(job, 'score', None) is None:
                    logger.error(f"LLM score missing for '{job.title}'. Job will be kept without semantic score.")
        else:
            # Fallback - все вакансии получают базовый скор
            for job in unique_jobs:
                job.score = 0.5
            scored_jobs = unique_jobs
            logger.info(f"📊 Базовый скоринг завершен для {len(scored_jobs)} вакансий")
        
        # ЛЛМ-first: если скора нет — считаем это критом и НЕ продолжаем молча
        for job in scored_jobs:
            score_details = {
                'final_score': job.score,
                'semantic_score': getattr(job, 'semantic_score', job.score)
            }
            await self.db_manager.log_job_processing(
                job.id, 'scored', 'success', score_details
            )
            if job.score is not None:
                logger.debug(f"   '{job.title}' - Скор: {job.score:.3f}")
            else:
                logger.critical(f"   '{job.title}' - Скор отсутствует (LLM недоступна)")
        
        # Семантическая фильтрация (после скоринга)
        logger.info("🔍 Применение семантических фильтров...")
        if self.semantic_filter:
            # Исключаем вакансии без скора из семантической фильтрации
            scored_with_values = [j for j in scored_jobs if j.score is not None]
            filtered_jobs = await self.semantic_filter.apply_filters(scored_with_values, custom_filters)
        else:
            # Fallback - фильтруем по минимальному скору 0.3
            filtered_jobs = [job for job in scored_jobs if (job.score is not None and job.score >= 0.3)]
        logger.info(f"📊 После фильтрации: {len(filtered_jobs)} вакансий (отфильтровано {len(scored_jobs) - len(filtered_jobs)} вакансий)")
        
        # Логируем результаты фильтрации
        for job in filtered_jobs:
            await self.db_manager.log_job_processing(
                job.id, 'filtered', 'success', {'passed_filter': True}
            )
            logger.info(f"✅ Вакансия прошла фильтр: '{job.title}' (скор: {job.score:.3f})")
        
        # Фильтруем те, что не прошли
        filtered_out_jobs = [job for job in scored_jobs if job not in filtered_jobs]
        for job in filtered_out_jobs:
            await self.db_manager.log_job_processing(
                job.id, 'filtered', 'skipped', {'passed_filter': False}
            )
            logger.info(f"❌ Вакансия не прошла фильтр: '{job.title}' (скор: {job.score:.3f})")
        
        return filtered_jobs
    
    async def _save_jobs(self, jobs: List[JobData]) -> int:
        """Сохраняет вакансии в базу данных"""
        if not jobs:
            return 0
        
        logger.info(f"=== STEP 4: Сохранение {len(jobs)} вакансий в базу данных ===")
        saved_count = 0
        for i, job in enumerate(jobs):
            try:
                logger.debug(f"💾 Сохранение вакансии {i+1}/{len(jobs)}: {job.title}")
                was_saved = await self.db_manager.save_job(job)
                if was_saved:
                    saved_count += 1
                    await self.db_manager.log_job_processing(
                        job.id, 'saved', 'success'
                    )
                    logger.info(f"✅ Успешно сохранена вакансия: {job.title}")
                    logger.debug(f"   ID: {job.id}")
                    logger.debug(f"   Скор: {job.score:.3f}")
                    logger.debug(f"   Источник: {job.source_type}")
                else:
                    await self.db_manager.log_job_processing(
                        job.id, 'saved', 'skipped', {'reason': 'already_exists'}
                    )
                    logger.info(f"ℹ️  Вакансия уже существует в базе: {job.title}")
            except Exception as e:
                logger.error(f"❌ Ошибка сохранения вакансии {job.id}: {e}")
                await self.db_manager.log_job_processing(
                    job.id, 'saved', 'error', {'error': str(e)}
                )
        
        logger.info(f"📊 Сохранено {saved_count} новых вакансий в базу данных")
        return saved_count
    
    async def process_jobs_pipeline(self, 
                                  telegram_messages: List[Dict[str, Any]] = None,
                                  rss_items: List[Dict[str, Any]] = None,
                                  web_jobs: List[Dict[str, Any]] = None,
                                  custom_filters: List[JobFilter] = None) -> Dict[str, int]:
        """Полный пайплайн обработки вакансий"""
        logger.info("Starting jobs processing pipeline...")
        all_jobs = []
        
        # Обрабатываем каждый тип источника
        if telegram_messages:
            logger.info(f"Processing {len(telegram_messages)} Telegram messages...")
            telegram_jobs = await self._process_telegram_messages(telegram_messages)
            all_jobs.extend(telegram_jobs)
            logger.info(f"Collected {len(telegram_jobs)} jobs from Telegram")
        
        if rss_items:
            logger.info(f"Processing {len(rss_items)} RSS items...")
            rss_jobs = await self._process_rss_items(rss_items)
            all_jobs.extend(rss_jobs)
            logger.info(f"Collected {len(rss_jobs)} jobs from RSS")
        
        if web_jobs:
            logger.info(f"Processing {len(web_jobs)} web jobs...")
            web_jobs_processed = await self._process_web_jobs(web_jobs)
            all_jobs.extend(web_jobs_processed)
            logger.info(f"Collected {len(web_jobs_processed)} jobs from web sources")
        
        logger.info(f"Total jobs collected: {len(all_jobs)}")
        
        if not all_jobs:
            logger.info("No jobs collected, returning empty result")
            return {
                'collected': 0,
                'filtered': 0,
                'saved': 0
            }
        
        # Публикуем в очередь и выходим (новая архитектура)
        if self.rabbit:
            logger.info("Queue mode enabled: publishing jobs to RabbitMQ and exiting pipeline")
            try:
                await self.rabbit.connect()
                queue_name = self.config.rabbit.queue_jobs_in
                published = 0
                for job in all_jobs:
                    payload = {
                        'id': job.id,
                        'title': job.title,
                        'company': job.company,
                        'description': job.description,
                        'location': job.location,
                        'salary': job.salary,
                        'source_url': job.source_url,
                        'source_type': job.source_type,
                        'contact_info': job.contact_info,
                        'tags': job.tags,
                        'created_at': job.created_at.isoformat() if job.created_at else None
                    }
                    await self.rabbit.publish_json(queue_name, payload)
                    published += 1
                logger.info(f"Published {published} jobs to queue '{queue_name}'")
                # В очередном режиме не выполняем скоринг/фильтрацию/сохранение
                return {
                    'collected': len(all_jobs),
                    'filtered': 0,
                    'saved': 0
                }
            except Exception as e:
                logger.critical(f"Failed to publish jobs to queue: {e}")
                # Крит-фейл пайплайна, чтобы не терять данные в новой архитектуре
                raise
    
    def reset_deduplicator(self):
        """Сбрасывает дедупликатор (для нового цикла обработки)"""
        self.deduplicator.reset()
        logger.info("Deduplicator reset")
# Telegram бот для отправки уведомлений о вакансиях
import asyncio
import logging
from typing import List, Optional, Dict, Any, Callable
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode
from storage.models import JobData
from storage.database import DatabaseManager
from models.lm_studio_client import LMStudioClient
from models.response_cache import ResponseCache, CachedLMStudioClient

logger = logging.getLogger(__name__)

class TelegramNotifier:
    """Бот для отправки уведомлений о вакансиях с LLM интеграцией"""
    
    def __init__(self, bot_token: str, chat_id: str, db_manager: DatabaseManager, 
                 force_collect_callback: Optional[Callable] = None):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.db_manager = db_manager
        self.force_collect_callback = force_collect_callback
        self.bot = None
        self.application = None
        
        # LLM клиент для генерации писем
        self.lm_client = None
        self.cached_client = None
        
        # Инициализируем LLM клиент
        asyncio.create_task(self._initialize_llm_client())
    
    async def initialize(self):
        """Инициализация Telegram бота"""
        self.bot = Bot(token=self.bot_token)
        self.application = Application.builder().token(self.bot_token).build()
        
        # Добавляем обработчики команд
        self.application.add_handler(CommandHandler("start", self._start_command))
        self.application.add_handler(CommandHandler("help", self._help_command))
        self.application.add_handler(CommandHandler("force_collect", self._force_collect_command))
        self.application.add_handler(CommandHandler("stats", self._stats_command))
        self.application.add_handler(CallbackQueryHandler(self._handle_callback))
        
        logger.info("Telegram notifier initialized")
    
    async def send_job_notification(self, job: JobData) -> bool:
        """Отправляет уведомление о вакансии"""
        try:
            logger.info(f"=== STEP 5: Отправка вакансии в Telegram канал ===")
            logger.info(f"📤 Отправка уведомления о вакансии: {job.title}")
            
            message_text = self._format_job_message(job)
            keyboard = self._create_job_keyboard(job)
            
            logger.debug(f"📝 Форматированное сообщение ({len(message_text)} символов)")
            logger.debug(f"🔗 Источник: {job.source_url}")
            logger.debug(f"⭐ Скор: {job.score:.3f}")
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message_text,
                parse_mode=ParseMode.HTML,
                reply_markup=keyboard,
                disable_web_page_preview=True
            )
            
            # Отмечаем вакансию как отправленную
            await self.db_manager.mark_job_as_sent(job.id)
            
            logger.info(f"✅ Уведомление успешно отправлено в Telegram: {job.title}")
            logger.info(f"📨 Отправлена в чат: {self.chat_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Ошибка отправки уведомления о вакансии: {e}")
            return False
    
    async def send_daily_summary(self, jobs: List[JobData]) -> bool:
        """Отправляет ежедневную сводку вакансий"""
        try:
            if not jobs:
                message = "📊 <b>Дневная сводка</b>\n\nНовых вакансий не найдено."
            else:
                message = f"📊 <b>Дневная сводка</b>\n\nНайдено {len(jobs)} новых вакансий:\n\n"
                
                for i, job in enumerate(jobs[:10], 1):  # Показываем только топ-10
                    score_emoji = self._get_score_emoji(job.score)
                    message += f"{i}. {score_emoji} <b>{job.title}</b> - {job.company}\n"
                    if job.salary:
                        message += f"   💰 {job.salary}\n"
                    message += f"   ⭐ Рейтинг: {job.score:.2f}\n\n"
                
                if len(jobs) > 10:
                    message += f"... и еще {len(jobs) - 10} вакансий"
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logger.info(f"Sent daily summary with {len(jobs)} jobs")
            return True
            
        except Exception as e:
            logger.error(f"Error sending daily summary: {e}")
            return False
    
    def _format_job_message(self, job: JobData) -> str:
        """Форматирует сообщение о вакансии"""
        score_emoji = self._get_score_emoji(job.score)
        
        message = f"{score_emoji} <b>{job.title}</b>\n"
        message += f"🏢 <b>Компания:</b> {job.company}\n"
        
        if job.salary:
            message += f"💰 <b>Зарплата:</b> {job.salary}\n"
        
        if job.location:
            message += f"📍 <b>Локация:</b> {job.location}\n"
        
        # Показываем контактную информацию
        if job.contact_info:
            contacts = []
            if job.contact_info.get('telegram'):
                for tg in job.contact_info['telegram']:
                    contacts.append(f"Telegram: @{tg}")
            if job.contact_info.get('email'):
                for email in job.contact_info['email']:
                    contacts.append(f"Email: {email}")
            if job.contact_info.get('phone'):
                for phone in job.contact_info['phone']:
                    contacts.append(f"Телефон: {phone}")
            
            if contacts:
                message += f"📞 <b>Контакты:</b>\n" + "\n".join(contacts) + "\n"
        
        # Показываем теги
        if job.tags:
            tags_str = " ".join([f"#{tag}" for tag in job.tags[:5]])
            message += f"🏷️ {tags_str}\n"
        
        message += f"⭐ <b>Рейтинг:</b> {job.score:.2f}\n"
        message += f"📅 <b>Источник:</b> {job.source_type}\n"
        
        # Добавляем краткое описание
        if job.description:
            description = job.description[:300] + "..." if len(job.description) > 300 else job.description
            message += f"\n📝 <b>Описание:</b>\n{description}\n"
        
        message += f"\n🔗 <a href='{job.source_url}'>Ссылка на вакансию</a>"
        
        return message
    
    def _create_job_keyboard(self, job: JobData) -> InlineKeyboardMarkup:
        """Создает клавиатуру с кнопками для вакансии (только 2 кнопки)"""
        keyboard = [
            [
                InlineKeyboardButton("✉️ Создать письмо", callback_data=f"letter_{job.id}"),
                InlineKeyboardButton("🗑️ Скрыть", callback_data=f"hide_{job.id}")
            ]
        ]
        
        return InlineKeyboardMarkup(keyboard)
    
    def _get_score_emoji(self, score: float) -> str:
        """Возвращает эмодзи в зависимости от рейтинга"""
        if score >= 0.8:
            return "🔥"
        elif score >= 0.6:
            return "⭐"
        elif score >= 0.4:
            return "👍"
        else:
            return "📄"
    
    async def _start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        message = (
            "🤖 <b>Бот автоматизации поиска работы</b>\n\n"
            "Этот бот отправляет уведомления о новых вакансиях с семантическим анализом.\n\n"
            "Доступные команды:\n"
            "/help - показать справку\n"
            "/stats - статистика по вакансиям\n"
            "/force_collect - принудительный сбор вакансий"
        )
        
        await update.message.reply_text(message, parse_mode=ParseMode.HTML)
    
    async def _help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /help"""
        message = (
            "🆘 <b>Справка</b>\n\n"
            "Бот автоматически находит и отправляет вакансии с семантическим анализом.\n\n"
            "<b>Кнопки под сообщениями:</b>\n"
            "✉️ Создать письмо - генерирует персонализированное сопроводительное письмо \u0447ерез LLM\n"
            "🗑️ Скрыть - отмечает вакансию как неинтересную и скрывает\n\n"
            "<b>Рейтинг вакансий (семантический + классический):</b>\n"
            "🔥 - идеальное соответствие (0.8+)\n"
            "⭐ - хорошее соответствие (0.6+)\n"
            "👍 - подходящая вакансия (0.4+)\n"
            "📄 - обычная вакансия\n\n"
            "<b>Команды:</b>\n"
            "/force_collect - принудительный сбор вакансий\n"
            "/stats - статистика по работе бота"
        )
        
        await update.message.reply_text(message, parse_mode=ParseMode.HTML)
    
    async def _handle_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик нажатий на кнопки"""
        query = update.callback_query
        await query.answer()
        
        callback_data = query.data
        action, job_id = callback_data.split('_', 1)
        
        if action == "letter":
            await self._handle_letter_action(query, job_id)
        elif action == "hide":
            await self._handle_hide_action(query, job_id)
    

    async def _handle_letter_action(self, query, job_id: str):
        """Обработка создания сопроводительного письма через LLM"""
        try:
            # Отправляем сообщение о генерации
            await query.message.reply_text("⌛ Генерирую персонализированное письмо...")
            
            # Получаем данные вакансии
            job_data = await self._get_job_data(job_id)
            if not job_data:
                await query.message.reply_text("❌ Вакансия не найдена")
                return
            
            # Генерируем письмо через LLM
            letter_text = await self._generate_ai_cover_letter(job_data)
            
            # Отмечаем в базе как обработанную
            await self.db_manager.mark_job_as_processed(job_id, 'letter_generated')
            
            # Отправляем письмо
            message = f"✉️ <b>Персонализированное письмо:</b>\n\n{letter_text}"
            await query.message.reply_text(message, parse_mode=ParseMode.HTML)
            
        except Exception as e:
            logger.error(f"Error handling letter action: {e}")
            await query.message.reply_text("❌ Ошибка при генерации письма")
    
    async def _handle_hide_action(self, query, job_id: str):
        """Обработка скрытия вакансии с отметкой в БД"""
        try:
            # Отмечаем в базе как скрытую
            await self.db_manager.mark_job_as_hidden(job_id)
            
            # Логируем действие
            await self.db_manager.log_job_processing(
                job_id, 'hidden_by_user', 'success', {'action': 'hide_button'}
            )
            
            # Удаляем сообщение
            await query.message.delete()
            
        except Exception as e:
            logger.error(f"Error handling hide action: {e}")
            await query.message.reply_text("❌ Ошибка при скрытии вакансии")
    

    async def start_bot(self):
        """Запускает бота в режиме polling"""
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        
        logger.info("Telegram bot started")
    
    async def stop_bot(self):
        """Останавливает бота"""
        try:
            if self.cached_client:
                await self.cached_client.close()
            
            if self.application:
                await self.application.updater.stop()
                await self.application.stop()
                await self.application.shutdown()
            
            logger.info("Telegram bot stopped")
        except Exception as e:
            logger.error(f"Error stopping bot: {e}")
    
    async def _initialize_llm_client(self):
        """Инициализация LLM клиента для генерации писем"""
        try:
            logger.info("Initializing LLM client for cover letter generation...")
            
            # Создаем LM Studio клиент
            self.lm_client = LMStudioClient()
            
            # Создаем кэш
            cache = ResponseCache(self.lm_client.config)
            
            # Создаем кэшированный клиент
            self.cached_client = CachedLMStudioClient(self.lm_client, cache)
            await self.cached_client.initialize()
            
            logger.info("LLM client initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM client: {e}")
            logger.warning("Cover letter generation will use fallback templates")
            self.lm_client = None
            self.cached_client = None
    
    async def _force_collect_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /force_collect"""
        try:
            await update.message.reply_text("🔄 Начинаю принудительный сбор вакансий...")
            
            if self.force_collect_callback:
                # Вызываем callback для сбора вакансий
                result = await self.force_collect_callback()
                
                if result:
                    collected = result.get('collected', 0)
                    filtered = result.get('filtered', 0)
                    saved = result.get('saved', 0)
                    
                    message = (
                        f"✅ Сбор завершен!\n\n"
                        f"📈 Собрано: {collected}\n"
                        f"✨ Отфильтровано: {filtered}\n"
                        f"💾 Сохранено новых: {saved}"
                    )
                else:
                    message = "❌ Ошибка при сборе вакансий"
            else:
                message = "❌ Сбор вакансий не настроен"
            
            await update.message.reply_text(message)
            
        except Exception as e:
            logger.error(f"Error in force collect command: {e}")
            await update.message.reply_text("❌ Ошибка при выполнении команды")
    
    async def _stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /stats"""
        try:
            # Получаем статистику из базы данных
            stats = await self._get_bot_statistics()
            
            message = (
                f"📈 <b>Статистика бота</b>\n\n"
                f"📋 Всего вакансий: {stats.get('total_jobs', 0)}\n"
                f"📤 Отправлено: {stats.get('sent_jobs', 0)}\n"
                f"🗑️ Скрыто: {stats.get('hidden_jobs', 0)}\n"
                f"✉️ Писем сгенерировано: {stats.get('letters_generated', 0)}\n\n"
                f"🤖 <b>LLM статистика:</b>\n"
                f"✅ Состояние: {'✅ Активен' if self.cached_client else '❌ Недоступен'}\n"
            )
            
            # Добавляем статистику кэша если LLM активен
            if self.cached_client:
                cache_stats = self.cached_client.get_cache_stats()
                message += (
                    f"💾 Кэш ответов: {cache_stats.get('valid_entries', 0)}\n"
                    f"🎯 Hit ratio: {cache_stats.get('hit_ratio', 0):.1%}\n"
                )
            
            await update.message.reply_text(message, parse_mode=ParseMode.HTML)
            
        except Exception as e:
            logger.error(f"Error in stats command: {e}")
            await update.message.reply_text("❌ Ошибка при получении статистики")
    
    async def _get_job_data(self, job_id: str) -> Optional[JobData]:
        """Получает данные вакансии из базы"""
        try:
            # TODO: Реализовать получение данных вакансии из базы
            job = await self.db_manager.get_job_by_id(job_id)
            if job:
                return JobData(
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
            return None
        except Exception as e:
            logger.error(f"Error getting job data: {e}")
            return None
    
    async def _generate_ai_cover_letter(self, job_data: JobData) -> str:
        """Генерирует письмо через LLM"""
        try:
            if not self.cached_client:
                return self._generate_fallback_cover_letter(job_data)
            
            # Подготавливаем текст вакансии
            job_text = f"Вакансия: {job_data.title}\nКомпания: {job_data.company}\n"
            if job_data.description:
                job_text += f"Описание: {job_data.description[:1000]}\n"
            if job_data.salary:
                job_text += f"Зарплата: {job_data.salary}\n"
            
            # Заглушка для резюме (в реальной реализации будет браться из конфига)
            resume_text = "Опытный Python разработчик с навыками backend-разработки и технического лидерства."
            
            # Генерируем письмо
            letter = await self.cached_client.generate_cover_letter(
                job_text, resume_text, job_data.title, job_data.company
            )
            
            return letter
            
        except Exception as e:
            logger.error(f"Error generating AI cover letter: {e}")
            return self._generate_fallback_cover_letter(job_data)
    
    def _generate_fallback_cover_letter(self, job_data: JobData) -> str:
        """Генерирует простое fallback письмо"""
        return f"""Здравствуйте!

Меня заинтересовала вакансия "{job_data.title}" в {job_data.company}.

Я опытный Python разработчик с навыками в backend-разработке и техническом лидерстве. Имею богатый опыт в проектировании архитектуры, управлении командой и внедрении best practices.

Готов обсудить детали сотрудничества и рассказать о своем опыте подробнее.

С уважением"""
    
    async def _get_bot_statistics(self) -> Dict[str, Any]:
        """Получает статистику работы бота"""
        try:
            total_jobs = await self.db_manager.get_total_jobs_count()
            sent_jobs = await self.db_manager.get_sent_jobs_count()
            hidden_jobs = await self.db_manager.get_hidden_jobs_count()
            letters_generated = await self.db_manager.get_letters_generated_count()

            return {
                'total_jobs': total_jobs,
                'sent_jobs': sent_jobs,
                'hidden_jobs': hidden_jobs,
                'letters_generated': letters_generated
            }
        except Exception as e:
            logger.error(f"Error getting bot statistics: {e}")
            return {}
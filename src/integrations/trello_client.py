# Интеграция с Trello для создания карточек вакансий
import asyncio
import logging
from typing import Optional, Dict, Any
from trello import TrelloClient as TrelloAPIClient
from datetime import datetime
from storage.models import JobData

logger = logging.getLogger(__name__)

class TrelloIntegration:
    """Клиент для интеграции с Trello"""
    
    def __init__(self, api_key: str, token: str, board_id: str):
        self.api_key = api_key
        self.token = token
        self.board_id = board_id
        self.client = None
        self.board = None
        self.lists = {}
    
    async def initialize(self):
        """Инициализация клиента Trello"""
        try:
            self.client = TrelloAPIClient(
                api_key=self.api_key,
                token=self.token
            )
            
            self.board = self.client.get_board(self.board_id)
            
            # Получаем списки на доске
            board_lists = self.board.list_lists()
            for board_list in board_lists:
                self.lists[board_list.name] = board_list
            
            # Создаем базовые списки если их нет
            await self._ensure_basic_lists()
            
            logger.info("Trello client initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing Trello client: {e}")
            raise
    
    async def _ensure_basic_lists(self):
        """Создает базовые списки если их нет"""
        required_lists = [
            "🆕 Новые вакансии",
            "📋 К рассмотрению", 
            "✉️ Отправлено резюме",
            "📞 Собеседование",
            "✅ Принято",
            "❌ Отклонено"
        ]
        
        for list_name in required_lists:
            if list_name not in self.lists:
                try:
                    new_list = self.board.add_list(list_name)
                    self.lists[list_name] = new_list
                    logger.info(f"Created Trello list: {list_name}")
                except Exception as e:
                    logger.error(f"Error creating list {list_name}: {e}")
    
    async def create_job_card(self, job: JobData, list_name: str = "🆕 Новые вакансии") -> Optional[str]:
        """Создает карточку вакансии в Trello"""
        try:
            if list_name not in self.lists:
                logger.error(f"List '{list_name}' not found")
                return None
            
            target_list = self.lists[list_name]
            
            # Формируем название карточки
            card_name = f"{job.title} - {job.company}"
            if len(card_name) > 100:
                card_name = card_name[:97] + "..."
            
            # Формируем описание карточки
            description = self._format_job_description(job)
            
            # Создаем карточку
            card = target_list.add_card(
                name=card_name,
                desc=description
            )
            
            # Добавляем метки
            await self._add_labels_to_card(card, job)
            
            # Добавляем чек-лист
            await self._add_checklist_to_card(card, job)
            
            logger.info(f"Created Trello card: {card_name}")
            return card.url
            
        except Exception as e:
            logger.error(f"Error creating Trello card: {e}")
            return None
    
    def _format_job_description(self, job: JobData) -> str:
        """Форматирует описание вакансии для Trello"""
        description_parts = []
        
        # Основная информация
        description_parts.append(f"**Компания:** {job.company}")
        
        if job.salary:
            description_parts.append(f"**Зарплата:** {job.salary}")
        
        if job.location:
            description_parts.append(f"**Локация:** {job.location}")
        
        # Контактная информация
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
                description_parts.append("**Контакты:**")
                description_parts.extend(contacts)
        
        # Теги
        if job.tags:
            tags_str = ", ".join(job.tags[:10])
            description_parts.append(f"**Технологии:** {tags_str}")
        
        # Рейтинг
        description_parts.append(f"**Рейтинг:** {job.score:.2f}")
        
        # Ссылка на источник
        description_parts.append(f"**Ссылка:** {job.source_url}")
        
        # Дата находки
        if job.created_at:
            date_str = job.created_at.strftime("%d.%m.%Y %H:%M")
            description_parts.append(f"**Найдено:** {date_str}")
        
        # Описание вакансии
        if job.description:
            description_text = job.description[:500] + "..." if len(job.description) > 500 else job.description
            description_parts.append("---")
            description_parts.append("**Описание:**")
            description_parts.append(description_text)
        
        return "\n".join(description_parts)
    
    async def _add_labels_to_card(self, card, job: JobData):
        """Добавляет метки к карточке"""
        try:
            # Получаем доступные метки на доске
            board_labels = self.board.get_labels()
            label_map = {label.name: label for label in board_labels}
            
            # Создаем метки если их нет
            labels_to_add = []
            
            # Метка по рейтингу
            if job.score >= 0.8:
                score_label = "🔥 Топ вакансия"
            elif job.score >= 0.6:
                score_label = "⭐ Хорошая"
            else:
                score_label = "📄 Обычная"
            
            if score_label not in label_map:
                label_map[score_label] = self.board.add_label(score_label, "green" if job.score >= 0.8 else "yellow" if job.score >= 0.6 else "orange")
            labels_to_add.append(label_map[score_label])
            
            # Метка по типу источника
            source_labels = {
                'telegram': '📱 Telegram',
                'rss': '📰 RSS', 
                'web_scraping': '🌐 Web'
            }
            
            source_label = source_labels.get(job.source_type, job.source_type)
            if source_label not in label_map:
                label_map[source_label] = self.board.add_label(source_label, "blue")
            labels_to_add.append(label_map[source_label])
            
            # Метка для удаленной работы
            if job.tags and any(tag in ['remote', 'удаленно'] for tag in job.tags):
                remote_label = "🏠 Удаленно"
                if remote_label not in label_map:
                    label_map[remote_label] = self.board.add_label(remote_label, "purple")
                labels_to_add.append(label_map[remote_label])
            
            # Добавляем метки к карточке
            for label in labels_to_add:
                card.add_label(label)
                
        except Exception as e:
            logger.error(f"Error adding labels to card: {e}")
    
    async def _add_checklist_to_card(self, card, job: JobData):
        """Добавляет чек-лист к карточке"""
        try:
            checklist_items = [
                "📄 Изучить требования",
                "📝 Подготовить резюме",
                "✉️ Написать сопроводительное письмо",
                "📧 Отправить заявку",
                "⏰ Ждать ответа",
            ]
            
            # Если есть контакты, добавляем прямой контакт
            if job.contact_info and any(contacts for contacts in job.contact_info.values() if contacts):
                checklist_items.insert(3, "📞 Связаться напрямую")
            
            checklist = card.add_checklist("Этапы подачи заявки", checklist_items)
            
        except Exception as e:
            logger.error(f"Error adding checklist to card: {e}")
    
    async def move_card_to_list(self, card_id: str, list_name: str) -> bool:
        """Перемещает карточку в другой список"""
        try:
            if list_name not in self.lists:
                logger.error(f"List '{list_name}' not found")
                return False
            
            card = self.client.get_card(card_id)
            target_list = self.lists[list_name]
            
            card.change_list(target_list.id)
            
            logger.info(f"Moved card to list: {list_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error moving card: {e}")
            return False
    
    async def update_card_progress(self, card_id: str, status: str, notes: str = "") -> bool:
        """Обновляет прогресс по карточке"""
        try:
            card = self.client.get_card(card_id)
            
            # Добавляем комментарий о статусе
            timestamp = datetime.now().strftime("%d.%m.%Y %H:%M")
            comment = f"**{timestamp}** - {status}"
            if notes:
                comment += f"\n{notes}"
            
            card.comment(comment)
            
            logger.info(f"Updated card progress: {status}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating card progress: {e}")
            return False
    
    async def get_board_stats(self) -> Dict[str, int]:
        """Получает статистику по доске"""
        try:
            stats = {}
            
            for list_name, board_list in self.lists.items():
                cards = board_list.list_cards()
                stats[list_name] = len(cards)
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting board stats: {e}")
            return {}
    
    async def cleanup_old_cards(self, days_to_keep: int = 30):
        """Очищает старые карточки"""
        try:
            cutoff_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            cutoff_date = cutoff_date.replace(day=cutoff_date.day - days_to_keep)
            
            archived_count = 0
            
            for list_name, board_list in self.lists.items():
                if list_name in ["✅ Принято", "❌ Отклонено"]:
                    cards = board_list.list_cards()
                    
                    for card in cards:
                        # Получаем дату создания карточки
                        card_date = datetime.fromtimestamp(card.date_last_activity.timestamp())
                        
                        if card_date < cutoff_date:
                            card.set_closed(True)
                            archived_count += 1
            
            logger.info(f"Archived {archived_count} old cards")
            
        except Exception as e:
            logger.error(f"Error cleaning up old cards: {e}")
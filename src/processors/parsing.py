"""
LLM-first парсер вакансий: без локальных эвристик и регулярных выражений.
Задача модуля — нормализовать входные данные разных источников
и сформировать минимальный JobData. Извлечение сущностей (title/company/
location/salary/tags/contact_info) выполняется исключительно LLM на этапах обогащения.
"""

import logging
import uuid
from datetime import datetime
from typing import Dict, Any, Optional

from storage.models import JobData

logger = logging.getLogger(__name__)


class JobParser:
    """LLM-first парсер без эвристик."""

    def parse_telegram_message(self, message: Dict[str, Any]) -> Optional[JobData]:
        """Нормализует сырое телеграм-сообщение в минимальный JobData.

        Никаких локальных эвристик: только перенос исходных полей.
        Все сущности будет извлекать LLM позже.
        """
        try:
            # Стабильные поля из нашего TelegramScraper
            tg_message_id = message.get("message_id") or message.get("id")
            channel_username = message.get("channel_username") or message.get("channel") or ""
            text = message.get("text", "")
            title = message.get("title") or "Вакансия"
            date = message.get("date") or datetime.now()

            # Стабильные идентификаторы
            if tg_message_id is None:
                # как крайний случай, но лучше всегда иметь message_id
                tg_message_id = str(uuid.uuid4())

            # Источник URL: используем переданный из скрапера, либо строим детерминированно
            source_url = message.get("source_url")
            if not source_url:
                if channel_username:
                    source_url = f"https://t.me/{channel_username}/{tg_message_id}"
                else:
                    # приватные каналы без username — сохраняем стабильный суррогат
                    source_url = f"telegram://c/{message.get('channel_id', '')}/{tg_message_id}"

            job = JobData(
                id=f"tg_{channel_username}_{tg_message_id}" if channel_username else f"tg_{tg_message_id}",
                title=title,
                company="",  # LLM заполнит позже
                description=text,
                location=None,  # LLM заполнит позже
                salary=None,  # LLM заполнит позже
                source_url=source_url,
                source_type="telegram",
                contact_info=None,  # LLM заполнит позже
                tags=[],  # LLM заполнит позже
                created_at=date,
            )

            return job
        except Exception as e:
            logger.error(f"Error parsing Telegram message: {e}")
            return None

    def parse_rss_item(self, item: Dict[str, Any]) -> Optional[JobData]:
        """Нормализует RSS-элемент в минимальный JobData без локального парсинга."""
        try:
            item_id = item.get("id") or str(uuid.uuid4())
            title = item.get("title") or "Вакансия без названия"
            description = item.get("description", "")
            link = item.get("link", "")
            pub_date = item.get("pub_date") or datetime.now()

            job = JobData(
                id=f"rss_{item_id}",
                title=title,
                company="",  # LLM заполнит позже
                description=description,
                location=None,  # LLM заполнит позже
                salary=None,  # LLM заполнит позже
                source_url=link,
                source_type="rss",
                contact_info=None,  # LLM заполнит позже
                tags=[],  # LLM заполнит позже
                created_at=pub_date,
            )

            return job
        except Exception as e:
            logger.error(f"Error parsing RSS item: {e}")
            return None

    def parse_web_job(self, web_job: Dict[str, Any]) -> Optional[JobData]:
        """Нормализует вакансию с сайта в минимальный JobData без локального парсинга."""
        try:
            job_id = web_job.get("id") or str(uuid.uuid4())
            title = web_job.get("title") or "Вакансия без названия"
            description = web_job.get("description", "")
            link = web_job.get("link") or web_job.get("url", "")

            job = JobData(
                id=f"web_{job_id}",
                title=title,
                company="",  # LLM заполнит позже
                description=description,
                location=None,  # LLM заполнит позже
                salary=None,  # LLM заполнит позже
                source_url=link,
                source_type="web",
                contact_info=None,  # LLM заполнит позже
                tags=[],  # LLM заполнит позже
                created_at=datetime.now(),
            )

            return job
        except Exception as e:
            logger.error(f"Error parsing web job: {e}")
            return None
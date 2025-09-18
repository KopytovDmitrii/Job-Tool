import asyncio
import logging
import sys
import os
from pathlib import Path
from typing import Dict, Any

# Обеспечиваем доступ к пакетам из src при прямом запуске файла
SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config.settings import get_config
from queues.rabbit import RabbitClient
from storage.database import DatabaseManager
from storage.models import JobData
from integrations.telegram_bot import TelegramNotifier
from storage.database import DatabaseManager
import contextlib

# Базовая настройка логирования при прямом запуске
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _payload_to_jobdata(payload: Dict[str, Any]) -> JobData:
    return JobData(
        id=payload.get('id', ''),
        title=payload.get('title', 'Вакансия'),
        company=payload.get('company', '') or '',
        description=payload.get('description', '') or '',
        location=payload.get('location'),
        salary=payload.get('salary'),
        source_url=payload.get('source_url', ''),
        source_type=payload.get('source_type', ''),
        contact_info=payload.get('contact_info'),
        tags=payload.get('tags') or [],
        score=payload.get('score'),
        semantic_score=payload.get('semantic_score'),
    )


async def run():
    logger.warning("[sender_worker] starting...")
    config = get_config()
    db = DatabaseManager(config.database.url)
    await db.initialize()

    rabbit = RabbitClient(config.rabbit.url)
    await rabbit.connect()

    # Инициализация TelegramNotifier
    notifier = None
    try:
        notifier = TelegramNotifier(
            bot_token=config.telegram.bot_token,
            chat_id=config.telegram.chat_id,
            db_manager=db,
        )
        await notifier.initialize()
    except Exception as e:
        logger.error(f"Failed to init TelegramNotifier: {e}")
        notifier = None

    async def handle(payload: Dict[str, Any]) -> bool:
        try:
            job = _payload_to_jobdata(payload)

            # Идемпотентность по job_hash (если есть)
            job_hash = payload.get('job_hash')
            if job_hash:
                try:
                    if await db.is_jobhash_sent(job_hash):
                        logger.info(f"Duplicate send prevented by job_hash flag: {job_hash}")
                        return True
                except Exception as e:
                    logger.error(f"is_jobhash_sent error: {e}")

            saved = await db.save_job(job)
            if not saved:
                logger.info("Job already exists in DB, skipping send")
                # Даже если запись уже есть, считаем сообщение обработанным.
                # Отметим хэш как отправленный, чтобы не слать повторно.
                if job_hash:
                    await db.mark_jobhash_sent(job_hash)
                return True

            if notifier:
                await notifier.send_job_notification(job)
            else:
                logger.warning("Notifier not available; job saved without send")

            # Помечаем хэш как отправленный
            if job_hash:
                await db.mark_jobhash_sent(job_hash)

            return True
        except Exception as e:
            logger.exception(f"Error in sender worker: {e}")
            return True

    # Heartbeat
    async def heartbeat():
        name = 'sender_worker'
        pid = os.getpid()
        try:
            while True:
                await db.upsert_worker_heartbeat(name, pid, status='running')
                await asyncio.sleep(10)
        except asyncio.CancelledError:
            await db.upsert_worker_heartbeat(name, pid, status='stopped')
            raise
        except Exception as e:
            logger.error(f"heartbeat error: {e}")
            await db.upsert_worker_heartbeat(name, pid, status='error')

    hb_task = asyncio.create_task(heartbeat())

    try:
        await rabbit.consume_json(config.rabbit.queue_jobs_to_send, handle)
    finally:
        if hb_task and (not hb_task.cancelled()):
            hb_task.cancel()
            with contextlib.suppress(Exception):
                await hb_task


if __name__ == "__main__":
    asyncio.run(run())

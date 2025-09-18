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
from storage.models import JobData
from processors.scoring import SemanticScorer
from storage.database import DatabaseManager
import contextlib

# Базовая настройка логирования при прямом запуске
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _payload_to_job(payload: Dict[str, Any]) -> JobData:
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
    )


async def run():
    logger.warning("[scoring_worker] starting...")
    config = get_config()
    rabbit = RabbitClient(config.rabbit.url)
    await rabbit.connect()

    try:
        scorer = SemanticScorer()
        # лениво инициализируется внутри, логика scorer сама залогирует ошибки
    except Exception as e:
        logger.critical(f"SemanticScorer init failed: {e}")
        sys.exit(1)

    # Heartbeat
    db = DatabaseManager(config.database.url)
    await db.initialize()
    async def heartbeat():
        name = 'scoring_worker'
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

    async def handle(payload: Dict[str, Any]) -> bool:
        try:
            job = _payload_to_job(payload)
            scored = await scorer.score_single_job(job)
            out = payload.copy()
            out['score'] = scored.score
            out['semantic_score'] = scored.semantic_score
            await rabbit.publish_json(config.rabbit.queue_jobs_to_send, out)
            logger.info(f"Scored job published to send queue: {job.title} ({job.id})")
            return True
        except Exception as e:
            logger.exception(f"Error in scoring worker: {e}")
            return True

    try:
        await rabbit.consume_json(config.rabbit.queue_jobs_for_scoring, handle)
    finally:
        if not hb_task.cancelled():
            hb_task.cancel()
            with contextlib.suppress(Exception):
                await hb_task


if __name__ == "__main__":
    asyncio.run(run())

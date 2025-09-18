import asyncio
import logging
import hashlib
import os
import sys
from pathlib import Path
from typing import Dict, Any
import contextlib

# Обеспечиваем доступ к пакетам из src при прямом запуске файла
SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config.settings import get_config
from queues.rabbit import RabbitClient
from storage.database import DatabaseManager
from models.lm_studio_client import LMStudioClient

# Базовая настройка логирования при прямом запуске
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _normalize_text(s: str | None) -> str:
    return (s or "").strip().lower()


def _stable_identity(payload: Dict[str, Any]) -> str:
    """Возвращает стабильный идентификатор источника для хэширования.
    Приоритет: source_url -> id -> job_hash_seed.
    """
    ident = payload.get("source_url") or payload.get("id") or payload.get("job_hash_seed")
    return _normalize_text(ident)


def _make_hash_pre(payload: Dict[str, Any]) -> str:
    """Детерминированный хэш на основе стабильного идентификатора и описания.
    ВАЖНО: вызывается ДО обогащения LLM, чтобы изменение title/company не влияло на хэш.
    """
    ident = _stable_identity(payload)
    description = _normalize_text(payload.get("description"))[:1000]
    base = f"{ident}|{description}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


async def run():
    logger.warning("[hash_maker] starting...")
    config = get_config()
    db = DatabaseManager(config.database.url)
    await db.initialize()

    rabbit = RabbitClient(config.rabbit.url)
    await rabbit.connect()

    # LLM-first: инициализация LLM обязательна
    try:
        # Зафиксируем старт до инициализации LLM
        try:
            await db.upsert_worker_heartbeat('hash_maker', os.getpid(), status='starting')
        except Exception:
            pass
        lm_client = LMStudioClient()
        # Обязательный метод извлечения сущностей
        if not hasattr(lm_client, 'extract_job_fields'):
            logger.critical("LMStudioClient missing required method 'extract_job_fields' for LLM-first pipeline")
            raise RuntimeError("LLM method extract_job_fields is required")
    except Exception as e:
        logger.critical(f"LM client init failed in hash_maker: {e}")
        # Немедленное завершение процесса — LLM-first режим
        sys.exit(1)

    async def heartbeat():
        name = 'hash_maker'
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
            # Нормализация входных данных: поддержка Telegram полей
            if not payload.get('description') and payload.get('text'):
                payload['description'] = payload['text']
            if not payload.get('id') and payload.get('message_id'):
                payload['id'] = str(payload['message_id'])
            # Синтетический seed, если нет source_url/id
            if not _stable_identity(payload):
                seed_parts = [
                    'tg',
                    str(payload.get('channel_username') or ''),
                    str(payload.get('channel_id') or ''),
                    str(payload.get('message_id') or ''),
                ]
                payload['job_hash_seed'] = ':'.join(seed_parts)

            # 1) Дедупликация: считаем ХЭШ ДО обогащения, чтобы результат LLM не влиял на стабильность
            job_hash = _make_hash_pre(payload)
            logger.info(f"[hash_maker] computed hash={job_hash} ident='{_stable_identity(payload)}'")
            exists = await db.job_hash_exists(job_hash)
            if exists:
                logger.info("Duplicate job detected by hash, skipping")
                return True

            # 2) Фиксируем хэш в БД до дальнейшей обработки
            await db.save_job_hash(job_hash, payload.get('id') or "")

            # 3) Обогащение полей (не влияет на хэш)
            try:
                result = await lm_client.extract_job_fields(payload.get('description') or "")
                payload.setdefault('title', result.get('title'))
                payload.setdefault('company', result.get('company'))
                payload.setdefault('location', result.get('location'))
                if not payload.get('tags') and isinstance(result.get('tags'), list):
                    payload['tags'] = result.get('tags')
            except Exception as e:
                logger.critical(f"LLM enrichment failed in hash_maker: {e}")
                sys.exit(2)

            # 4) Добавляем хэш в сообщение дальше по цепочке
            payload['job_hash'] = job_hash
            await rabbit.publish_json(config.rabbit.queue_jobs_for_scoring, payload)
            logger.info("Job passed to scoring queue")
            return True
        except Exception as e:
            logger.exception(f"Error in hash_maker handler: {e}")
            return True  # не ре-кьюим, чтобы не зациклить

    try:
        await rabbit.consume_json(config.rabbit.queue_jobs_in, handle)
    finally:
        if not hb_task.cancelled():
            hb_task.cancel()
            with contextlib.suppress(Exception):
                await hb_task


if __name__ == "__main__":
    asyncio.run(run())

import asyncio
import sys
import os
from loguru import logger

class WorkerSupervisor:
    """Управляет запуском и перезапуском воркеров в отдельных процессах."""

    def __init__(self):
        self.queue_tasks = []

    async def _supervise_worker(self, name: str, path: str):
        backoff = 1
        max_backoff = 30
        while True:
            try:
                logger.warning(f"[supervisor] starting {name} process...")
                proc = await asyncio.create_subprocess_exec(
                    sys.executable,
                    path,
                    cwd=os.path.dirname(os.path.dirname(os.path.dirname(__file__))), # project root
                    stdout=None,
                    stderr=None,
                )
                logger.warning(f"[supervisor] {name} started pid={proc.pid}")
                rc = await proc.wait()
                logger.error(f"[supervisor] {name} exited with code {rc}")
            except Exception as ex:
                logger.critical(f"[supervisor] {name} spawn error: {ex}")
            await asyncio.sleep(backoff)
            backoff = min(max_backoff, backoff * 2)

    async def start_queue_workers(self):
        """Запуск воркеров как отдельных процессов с авто‑рестартом"""
        try:
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__))) # <project>
            worker_hash = os.path.join(project_root, 'src', 'workers', 'hash_maker.py')
            worker_score = os.path.join(project_root, 'src', 'workers', 'scoring_worker.py')
            worker_send = os.path.join(project_root, 'src', 'workers', 'sender_worker.py')

            t1 = asyncio.create_task(self._supervise_worker('hash_maker', worker_hash))
            t2 = asyncio.create_task(self._supervise_worker('scoring_worker', worker_score))
            t3 = asyncio.create_task(self._supervise_worker('sender_worker', worker_send))
            self.queue_tasks.extend([t1, t2, t3])
            logger.warning("📨 Queue workers supervisor started (subprocess mode)")
        except Exception as e:
            logger.error(f"❌ Failed to start worker supervisor: {e}")

    def get_queue_tasks(self):
        return self.queue_tasks
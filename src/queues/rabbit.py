# Простая обёртка над aio-pika для работы с RabbitMQ
import asyncio
import json
import logging
import time
from typing import Callable, Awaitable, Any, Dict
from urllib.parse import urlparse

import aio_pika

logger = logging.getLogger(__name__)


class RabbitClient:
    def __init__(self, url: str):
        self.url = url
        self.connection: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractChannel | None = None
        parsed = urlparse(url)
        self._host = parsed.hostname or "<unknown>"
        self._vhost = parsed.path or "/"

    async def connect(self, retries: int = 5, base_delay: float = 1.0):
        if self.connection and not self.connection.is_closed:
            return
        attempt = 0
        while True:
            try:
                logger.info(f"Connecting to RabbitMQ host={self._host} vhost={self._vhost}")
                self.connection = await aio_pika.connect_robust(self.url)
                self.channel = await self.connection.channel()
                # Последовательная обработка сообщений
                await self.channel.set_qos(prefetch_count=1)
                logger.info("RabbitMQ connected")
                return
            except Exception as e:
                attempt += 1
                if attempt > retries:
                    logger.critical(f"RabbitMQ connect failed after {retries} retries: {e}")
                    raise
                delay = base_delay * (2 ** (attempt - 1))
                logger.error(f"RabbitMQ connect error: {e}. Retry {attempt}/{retries} in {delay:.1f}s")
                await asyncio.sleep(delay)

    async def close(self):
        try:
            if self.channel and not self.channel.is_closed:
                await self.channel.close()
            if self.connection and not self.connection.is_closed:
                await self.connection.close()
            logger.info("RabbitMQ connection closed")
        except Exception as e:
            logger.error(f"Error closing RabbitMQ connection: {e}")

    async def declare_queue(self, name: str, durable: bool = True):
        assert self.channel is not None
        return await self.channel.declare_queue(name, durable=durable)

    async def publish_json(self, queue_name: str, payload: Dict[str, Any]):
        if not self.channel or self.channel.is_closed:
            await self.connect()
        try:
            await self.declare_queue(queue_name)
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            message = aio_pika.Message(body=body, content_type="application/json")
            await self.channel.default_exchange.publish(message, routing_key=queue_name)
            logger.debug(f"Published message to {queue_name} ({len(body)} bytes)")
        except Exception as e:
            logger.error(f"Publish failed ({queue_name}), reconnecting: {e}")
            # try one reconnect
            await self.connect()
            await self.declare_queue(queue_name)
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            message = aio_pika.Message(body=body, content_type="application/json")
            await self.channel.default_exchange.publish(message, routing_key=queue_name)
            logger.debug(f"Published after reconnect to {queue_name} ({len(body)} bytes)")

    async def consume_json(self, queue_name: str, handler: Callable[[Dict[str, Any]], Awaitable[bool]]):
        """
        Подписка на очередь. handler должен вернуть True для ack, False для nack.
        Сообщения обрабатываются последовательно (prefetch=1).
        """
        logger.warning(f"[queues] starting consumer on '{queue_name}'...")
        await self.declare_queue(queue_name)
        assert self.channel is not None
        queue = await self.channel.declare_queue(queue_name, durable=True)
        logger.warning(f"[queues] consumer attached to '{queue_name}' (durable)")

        async with queue.iterator() as queue_iter:
            logger.warning(f"[queues] consuming from '{queue_name}' (iterator started)")
            async for message in queue_iter:
                async with message.process(requeue=False):
                    try:
                        if message.content_type == "application/json":
                            data = json.loads(message.body.decode("utf-8"))
                        else:
                            data = json.loads(message.body.decode("utf-8"))
                        ok = await handler(data)
                        if not ok:
                            logger.error("Handler returned False; message considered processed to avoid poison loop")
                        # message.process контекст менеджер сам делает ack
                    except Exception as e:
                        logger.exception(f"Error handling message from {queue_name}: {e}")
                        # по умолчанию не ре-кьюим, чтобы не зациклить
                        continue

# Telegram скрапер для сбора вакансий из Telegram каналов
import asyncio
import re
import logging
from typing import List, Optional, Dict
from telethon import TelegramClient
from telethon.events import NewMessage
import pytz
import numpy as np
import cv2

try:
    import easyocr  # OCR для извлечения текста с изображений
except Exception:  # мягкий фоллбек: работаем без OCR, если отсутствует зависимость
    easyocr = None

logger = logging.getLogger(__name__)

class TelegramScraper:
    """Скрапер для сбора вакансий из Telegram каналов"""
    
    def __init__(self, api_id: str, api_hash: str, phone: str):
        # Преобразуем api_id в целое число, если это возможно
        try:
            self.api_id = int(api_id) if isinstance(api_id, str) and api_id.isdigit() else api_id
        except (ValueError, TypeError):
            self.api_id = api_id
        self.api_hash = api_hash
        self.phone = phone
        self.client = None
        self.channels = []
        # Lazy-инициализация OCR reader'a
        self._ocr_reader = None
    
    async def initialize(self):
        """Инициализация Telegram клиента"""
        # Проверяем, что api_id является числом
        if isinstance(self.api_id, str) and not self.api_id.isdigit():
            raise ValueError(f"Invalid Telegram API ID: {self.api_id}. Must be a numeric value.")
        
        api_id = int(self.api_id) if isinstance(self.api_id, str) else self.api_id
        self.client = TelegramClient('session_name', api_id, self.api_hash)
        await self.client.start(phone=self.phone)
        logger.info("Telegram client initialized")
    
    async def add_channels(self, channel_identifiers: List[str]):
        """Добавляет каналы для мониторинга (поддержка username, t.me ссылки, либо точного названия)"""
        for ident in channel_identifiers:
            entity = None
            # 1) Прямая попытка через get_entity (поддерживает @username и ссылки)
            try:
                entity = await self.client.get_entity(ident)
            except Exception:
                entity = None
            # 2) Поиск по диалогам по title, если не нашли
            if entity is None:
                try:
                    dialogs = await self.client.get_dialogs()
                    ident_lower = ident.lower()
                    for d in dialogs:
                        title = getattr(d.entity, 'title', '') or getattr(d.entity, 'username', '') or ''
                        if title and title.lower() == ident_lower:
                            entity = d.entity
                            break
                    # Доп. эвристика: contains match
                    if entity is None:
                        for d in dialogs:
                            title = getattr(d.entity, 'title', '') or ''
                            if title and ident_lower in title.lower():
                                entity = d.entity
                                break
                except Exception as e:
                    logger.warning(f"Dialogs fetch/search failed for '{ident}': {e}")

            if entity is not None:
                self.channels.append(entity)
                title = getattr(entity, 'title', None) or getattr(entity, 'username', None) or str(entity)
                logger.info(f"Added channel: {ident} -> {title}")
            else:
                logger.error(f"Failed to resolve channel '{ident}'. Use @username or t.me link or exact title from your dialogs.")
    
    def extract_contacts(self, text: str) -> Dict[str, List[str]]:
        """Извлекает контактную информацию из текста сообщения"""
        contacts = {
            'telegram': [],
            'email': [],
            'phone': []
        }
        
        # Telegram usernames and links
        telegram_patterns = [
            r'@([a-zA-Z0-9_]{5,32})',
            r't\.me/([a-zA-Z0-9_]{5,32})',
            r'telegram\.me/([a-zA-Z0-9_]{5,32})'
        ]
        
        for pattern in telegram_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            contacts['telegram'].extend(matches)
        
        # Email addresses
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        contacts['email'] = re.findall(email_pattern, text)
        
        # Phone numbers (Russian format primarily)
        phone_patterns = [
            r'\+7\d{10}',
            r'8\d{10}',
            r'\+7\s?\(\d{3}\)\s?\d{3}-?\d{2}-?\d{2}'
        ]
        
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            contacts['phone'].extend(matches)
        
        return contacts
    
    

    async def _maybe_ocr_message_images(self, message) -> str:
        """Если в сообщении есть изображение(я), пытаемся извлечь текст через OCR.
        Возвращает распознанный текст либо пустую строку.
        """
        # Нет OCR — выходим
        if easyocr is None:
            return ""
        # Определяем, есть ли в сообщении фото/картинка
        has_image = False
        try:
            if getattr(message, 'photo', None):
                has_image = True
            # Документы-изображения (например, PNG/JPG присланы как файл)
            doc = getattr(message, 'document', None)
            if doc and any((getattr(attr, 'mime_type', '') or '').startswith('image/') for attr in [doc]):
                has_image = True
        except Exception:
            has_image = False
        if not has_image:
            return ""

        # Лениво создаём OCR reader (GPU если доступен, иначе CPU)
        if self._ocr_reader is None:
            try:
                # Пытаемся GPU
                self._ocr_reader = easyocr.Reader(['ru', 'en'], gpu=True)
                logger.info("EasyOCR reader initialized with GPU")
            except Exception:
                try:
                    self._ocr_reader = easyocr.Reader(['ru', 'en'], gpu=False)
                    logger.info("EasyOCR reader initialized (CPU mode)")
                except Exception as e:
                    logger.warning(f"EasyOCR initialization failed: {e}")
                    return ""

        # Скачиваем медиа в память
        try:
            img_bytes = await self.client.download_media(message, file=bytes)
            if not img_bytes:
                return ""
            # Декодируем как изображение через OpenCV
            np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
            img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            if img is None:
                return ""
        except Exception as e:
            logger.warning(f"Failed to download/decode image for OCR: {e}")
            return ""

        # OCR — синхронная операция, отправляем в пул исполнителей
        loop = asyncio.get_running_loop()
        try:
            results = await loop.run_in_executor(None, self._ocr_reader.readtext, img)
            texts = []
            for item in results:
                # EasyOCR возвращает [(bbox, text, prob), ...] или словари в новых версиях
                try:
                    if isinstance(item, (list, tuple)) and len(item) >= 2:
                        texts.append(str(item[1]).strip())
                    elif isinstance(item, dict) and 'text' in item:
                        texts.append(str(item['text']).strip())
                except Exception:
                    continue
            ocr_text = "\n".join([t for t in texts if t])
            # Небольшая нормализация
            ocr_text = re.sub(r"\n{3,}", "\n\n", ocr_text or "").strip()
            if ocr_text:
                logger.info(f"OCR extracted {len(ocr_text)} chars from image")
            return ocr_text
        except Exception as e:
            logger.warning(f"EasyOCR readtext failed: {e}")
            return ""
    
    
            
    def _is_job_message(self, text: str) -> bool:
        """Определяет, является ли сообщение вакансией"""
        if not text:
            return False
            
        job_keywords = [
            'вакансия', 'ищем', 'требуется', 'нужен', 'разработчик',
            'программист', 'python', 'javascript', 'react', 'vue',
            'backend', 'frontend', 'fullstack', 'удаленно', 'remote',
            'зарплата', 'salary', 'оклад', 'от', 'до', 'руб', '$'
        ]
        
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in job_keywords)
    
    
    
    
    
    def _build_message_url(self, channel, message_id: int) -> str:
        """Строит URL сообщения"""
        if hasattr(channel, 'username') and channel.username:
            return f"https://t.me/{channel.username}/{message_id}"
        else:
            return f"https://t.me/c/{channel.id}/{message_id}"
    
    
    
    async def collect_new_messages_from_channel(self, channel, last_message_id: Optional[int] = None) -> List[Dict]:
        """Собирает новые сообщения с конкретного канала"""
        collected_messages = []
        
        try:
            channel_name = getattr(channel, 'title', getattr(channel, 'username', 'Unknown'))
            
            # Определяем, с какого сообщения начать
            if last_message_id:
                min_id = last_message_id
                logger.info(f"Collecting new messages from {channel_name} since message {last_message_id}")
            else:
                min_id = 0
                logger.info(f"Collecting recent messages from {channel_name} (no previous state)")
            
            message_count = 0
            async for message in self.client.iter_messages(channel, min_id=min_id, limit=100):
                # Собираем полный текст: сообщение + OCR при наличии изображения
                full_text = message.text or ""
                try:
                    ocr_text = await self._maybe_ocr_message_images(message)
                    if ocr_text:
                        full_text = (full_text + "\n\n" + ocr_text).strip()
                except Exception as e:
                    logger.warning(f"OCR failed in collect_new_messages_from_channel: {e}")

                if full_text and self._is_job_message(full_text):
                    contacts = self.extract_contacts(full_text)
                    
                    message_data = {
                        'text': full_text,
                        'channel_id': channel.id,
                        'channel_username': getattr(channel, 'username', None),
                        'channel_title': channel_name,
                        'message_id': message.id,
                        'date': message.date,
                        'contacts': contacts,
                        'source_type': 'telegram',
                        'source_url': self._build_message_url(channel, message.id)
                    }
                    
                    collected_messages.append(message_data)
                    message_count += 1
                    
            logger.info(f"Collected {message_count} new job messages from {channel_name}")
            
        except Exception as e:
            logger.error(f"Error collecting from channel {channel}: {e}")
        
        return collected_messages
    
    

    async def close(self):
        """Закрывает соединение с Telegram"""
        if self.client and self.client.is_connected():
            await self.client.disconnect()
            logger.info("Telegram client disconnected")
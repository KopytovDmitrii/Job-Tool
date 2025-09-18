# Улучшение системы фильтрации вакансий с семантическим анализом

## Анализ существующей функциональности Telegram кнопок

### Текущие кнопки в системе

```mermaid
flowchart TD
    A[Уведомление о вакансии] --> B[4 кнопки]
    
    B --> C["📋 Создать в Trello"]
    B --> D["❤️ В избранное"]
    B --> E["✉️ Создать письмо"]
    B --> F["🗑️ Скрыть"]
    
    C --> C1[Простой шаблон]
    D --> D1[Простое сообщение]
    E --> E1[Простой шаблон]
    F --> F1[Удаление сообщения]
    
    subgraph "Проблемы текущей реализации"
        G[Нет связи с базой данных]
        H[Нет LLM интеграции]
        I[Нет персонализации]
        J[Нет отслеживания состояния]
    end
```

### Обновленная функциональность кнопок

На основании анализа оставляем только две кнопки:

```mermaid
flowchart TD
    A[Уведомление о вакансии] --> B[2 основные кнопки]
    
    B --> E["✉️ Создать письмо"]
    B --> F["🗑️ Скрыть"]
    
    E --> E1[LLM генерация]
    E1 --> E2[Персонализированное письмо]
    E2 --> E3[Отправка в чат]
    
    F --> F1[Отметка в БД]
    F1 --> F2[Удаление сообщения]
    F2 --> F3[Исключение из будущих сообщений]
    
    subgraph "Последующие этапы"
        G["📋 Создать в Trello"]
        H["❤️ Избранное"]
        I["🔄 Принудительный сбор"]
    end
```

## Обзор

Данный документ описывает улучшение существующей системы фильтрации вакансий путем добавления семантического анализа на основе пользовательского резюме и локальной языковой модели. Система будет анализировать смысловое соответствие между текстом резюме и описаниями вакансий, а также предоставлять возможность принудительного запуска сбора вакансий для тестирования.

## Архитектура

### Текущее состояние системы

```mermaid
flowchart TD
    A[Сбор вакансий] --> B[Парсинг]
    B --> C[Дедупликация]
    C --> D[Правила скоринга]
    D --> E[Фильтрация]
    E --> F[Уведомления]
    
    subgraph "Текущий скоринг"
        D1[Ключевые слова]
        D2[Контакты]
        D3[Технологии]
        D4[Компании]
    end
    
    D1 --> D
    D2 --> D
    D3 --> D
    D4 --> D
```

### Новая архитектура с семантическим анализом

```mermaid
flowchart TD
    A[Сбор вакансий] --> B[Парсинг]
    B --> C[Дедупликация]
    C --> D[Семантический анализ]
    D --> E[Комбинированный скоринг]
    E --> F[Фильтрация]
    F --> G[Уведомления]
    
    subgraph "Семантический блок"
        H[Резюме пользователя]
        I[Пользовательские предпочтения]
        J[Локальная LLM]
        K[Векторные эмбеддинги]
        L[Similarity Score]
    end
    
    subgraph "Телеграм команды"
        M[/force_collect]
        N[/test_channel]
        O[Кнопка принудительного сбора]
    end
    
    H --> D
    I --> D
    J --> K
    K --> L
    L --> E
    
    M --> A
    N --> A
    O --> A
```

## Компоненты системы

### 1. Модуль семантического анализа

#### SemanticAnalyzer
Основной компонент для семантического сравнения текстов:

```mermaid
classDiagram
    class SemanticAnalyzer {
        +model: LocalLLM
        +resume_text: str
        +user_preferences: UserPreferences
        +calculate_semantic_score(job: JobData) : float
        +extract_key_concepts(text: str) : List[str]
        +compare_texts(text1: str, text2: str) : float
        +load_resume(file_path: str) : void
    }
    
    class LMStudioClient {
        +base_url: str
        +api_key: str
        +model_name: str
        +analyze_job_match(job_text: str, resume_text: str) : float
        +extract_key_concepts(text: str) : List[str]
        +compare_semantic_similarity(text1: str, text2: str) : float
        +send_request(prompt: str) : dict
    }
    
    class UserPreferences {
        +focus_areas: List[str]
        +preferred_roles: List[str]
        +technology_priorities: Dict[str, float]
        +management_focus: bool
    }
    
    SemanticAnalyzer --> LMStudioClient
    SemanticAnalyzer --> UserPreferences
```

#### Интеграция с LM Studio

Использование LM Studio для запуска локальной языковой модели через API:

| Модель | Размер | Подходит для GTX 1070 | Назначение |
|--------|--------|----------------------|------------|
| Llama-3.2-3B-Instruct | 3.2GB | ✅ Да | Семантический анализ текста |
| Qwen2.5-3B-Instruct | 3.1GB | ✅ Да | Многоязычный анализ |
| Phi-3.5-mini-instruct | 3.8GB | ✅ Да | Быстрый анализ |
| gemma-2-2b-it | 2.6GB | ✅ Да | Легковесное решение |
| Mistral-7B-Instruct-v0.3 | 7.2GB | ⚠️ Ограниченно | Максимальное качество |

### 2. Модуль управления резюме

#### ResumeManager
Управление пользовательским резюме и предпочтениями:

```mermaid
flowchart LR
    A[resume.txt] --> B[ResumeManager]
    C[preferences.yaml] --> B
    B --> D[Извлечение навыков]
    B --> E[Определение опыта]
    B --> F[Роли и позиции]
    
    D --> G[Семантический профиль]
    E --> G
    F --> G
```

#### Структура файлов конфигурации

```
config/
├── resume.txt                 # Текст резюме пользователя
├── user_preferences.yaml      # Пользовательские предпочтения
└── semantic_model_config.yaml # Настройки модели
```

### 3. Обновленный модуль скоринга

#### EnhancedJobScorer
Комбинирует классический и семантический скоринг:

```mermaid
flowchart TD
    A[JobData] --> B[Классический скор]
    A --> C[Семантический скор]
    
    B --> D[Весовая комбинация]
    C --> D
    
    D --> E[Финальный скор]
    
    subgraph "Веса"
        F[Classic: 0.4]
        G[Semantic: 0.6]
    end
    
    F --> D
    G --> D
```

### 4. Телеграм команды для тестирования

#### Новые команды в TelegramNotifier

```mermaid
sequenceDiagram
    participant U as Пользователь
    participant TB as TelegramBot
    participant MA as MainApp
    participant TS as TelegramScraper
    
    U->>TB: /force_collect
    TB->>MA: trigger_manual_collection()
    MA->>TS: collect_from_test_channel()
    TS-->>MA: collected_jobs
    MA-->>TB: collection_result
    TB-->>U: "Собрано X вакансий"
    
    U->>TB: Кнопка "🔄 Принудительный сбор"
    TB->>MA: trigger_collection_with_channel()
    MA->>TS: collect_from_specific_channel()
    TS-->>U: "Начат сбор из канала X"
```

## Настройка и запуск LM Studio

### Установка LM Studio

1. **Скачивание**: Загрузите LM Studio с официального сайта https://lmstudio.ai
2. **Установка**: Запустите установочный файл и следуйте инструкциям
3. **Первый запуск**: Откройте LM Studio и дождитесь инициализации

### Загрузка модели

```mermaid
flowchart TD
    A[Открыть LM Studio] --> B[Перейти в раздел "Search"]
    B --> C[Найти модель]
    C --> D[Выбрать подходящую модель]
    D --> E[Нажать "Download"]
    E --> F[Дождаться загрузки]
    F --> G[Модель готова к использованию]
    
    subgraph "Рекомендуемые модели"
        H["llama-3.2-3b-instruct"]
        I["qwen2.5-3b-instruct"]
        J["phi-3.5-mini-instruct"]
    end
```

### Запуск сервера

1. **Загрузка модели**: 
   - Перейдите в раздел "Chat"
   - Выберите загруженную модель (например, llama-3.2-3b-instruct)
   - Нажмите "Load Model"

2. **Запуск API сервера**:
   - Перейдите в раздел "Local Server"
   - Нажмите "Start Server"
   - Сервер будет доступен по адресу `http://localhost:1234`

3. **Проверка работы**:
   ```bash
   curl http://localhost:1234/v1/models
   ```

### Оптимальные настройки для GTX 1070

```yaml
# В LM Studio -> Settings
GPU Settings:
  gpu_layers: 20-25    # Использовать GPU для большинства слоев
  context_length: 2048 # Ограничить контекст для экономии памяти
  batch_size: 512      # Оптимальный размер батча
  
Performance:
  threads: 4           # CPU потоки для части обработки
  rope_freq_base: 10000
  rope_freq_scale: 1.0
```

## Техническая реализация

### 1. Структура модулей

```
src/
├── processors/
│   ├── semantic_analyzer.py      # Семантический анализ
│   ├── enhanced_scorer.py        # Обновленный скоринг
│   └── resume_manager.py         # Управление резюме
├── models/
│   ├── lm_studio_client.py      # Клиент для LM Studio API
│   └── response_cache.py         # Кэш ответов LLM
├── config/
│   ├── resume.txt               # Резюме пользователя
│   ├── user_preferences.yaml    # Предпочтения
│   └── semantic_config.yaml     # Настройки модели
└── integrations/
    └── telegram_bot.py          # Обновленный бот
```

### 2. Алгоритм семантического скоринга

```mermaid
flowchart TD
    A[Текст вакансии] --> B[Предобработка]
    C[Текст резюме] --> D[Предобработка]
    
    B --> E[Генерация эмбеддингов]
    D --> F[Генерация эмбеддингов]
    
    E --> G[Косинусное сходство]
    F --> G
    
    G --> H[Нормализация 0-1]
    
    I[Пользовательские предпочтения] --> J[Взвешивание по фокусу]
    H --> J
    
    J --> K[Финальный семантический скор]
```

### 3. Интеграция с существующей системой

#### Обновление JobProcessor

```python
class EnhancedJobProcessor(JobProcessor):
    def __init__(self, db_manager: DatabaseManager):
        super().__init__(db_manager)
        self.semantic_analyzer = SemanticAnalyzer()
        self.enhanced_scorer = EnhancedJobScorer()
        
    async def filter_and_score_jobs(self, jobs: List[JobData]) -> List[JobData]:
        # Существующая логика дедупликации
        unique_jobs = self.deduplicator.deduplicate(jobs)
        
        # Семантический анализ через LM Studio
        for job in unique_jobs:
            job.semantic_score = await self.semantic_analyzer.calculate_semantic_score(job)
        
        # Комбинированный скоринг
        scored_jobs = self.enhanced_scorer.score_jobs(unique_jobs)
        
        # Существующая фильтрация
        filtered_jobs = self.filter_engine.apply_filters(scored_jobs)
        
        return filtered_jobs
```

#### Клиент для LM Studio

```python
import aiohttp
import asyncio
import json
from typing import Dict, Any, Optional

class LMStudioClient:
    def __init__(self, base_url: str, api_key: str, model_name: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model_name = model_name
        self.session = None
    
    async def initialize(self):
        """Инициализация HTTP сессии"""
        connector = aiohttp.TCPConnector(limit=10)
        timeout = aiohttp.ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={"Authorization": f"Bearer {self.api_key}"}
        )
    
    async def analyze_job_match(self, job_text: str, resume_text: str) -> float:
        """Анализ соответствия вакансии резюме"""
        prompt = self._build_analysis_prompt(job_text, resume_text)
        
        try:
            response = await self._send_completion_request(prompt)
            score = self._parse_score_response(response)
            return max(0.0, min(1.0, score))
        except Exception as e:
            logger.error(f"Error in LM Studio analysis: {e}")
            return 0.0  # Fallback score
    
    async def _send_completion_request(self, prompt: str) -> Dict[str, Any]:
        """Отправка запроса к LM Studio API"""
        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.1,  # Низкая температура для стабильности
            "max_tokens": 10,    # Ожидаем только число
            "stream": False
        }
        
        async with self.session.post(
            f"{self.base_url}/chat/completions",
            json=payload
        ) as response:
            response.raise_for_status()
            return await response.json()
    
    def _build_analysis_prompt(self, job_text: str, resume_text: str) -> str:
        """Построение промпта для анализа"""
        return f"""
Проанализируй соответствие вакансии и резюме.

Резюме кандидата:
{resume_text[:1000]}  # Ограничиваем размер

Описание вакансии:
{job_text[:1000]}

Оцени соответствие от 0 до 1, где:
- 0.9-1.0: Идеальное соответствие
- 0.7-0.8: Хорошее соответствие  
- 0.5-0.6: Частичное соответствие
- 0.0-0.4: Слабое соответствие

Учитывай:
- Смысловое соответствие ролей
- Релевантность навыков
- Уровень позиции
- Фокус на менеджменте для CTO/Tech Lead позиций

Ответь только числом от 0 до 1.
"""
    
    async def generate_cover_letter(self, job_text: str, resume_text: str, 
                                   job_title: str, company_name: str) -> str:
        """Генерация персонализированного сопроводительного письма"""
        prompt = self._build_cover_letter_prompt(job_text, resume_text, job_title, company_name)
        
        try:
            response = await self._send_completion_request(prompt)
            cover_letter = self._parse_cover_letter_response(response)
            return cover_letter
        except Exception as e:
            logger.error(f"Error generating cover letter: {e}")
            return self._fallback_cover_letter(job_title, company_name)
    
    def _build_cover_letter_prompt(self, job_text: str, resume_text: str, 
                                 job_title: str, company_name: str) -> str:
        """Построение промпта для генерации письма"""
        return f"""
Создай персонализированное сопроводительное письмо.

Моё резюме:
{resume_text[:1000]}

Описание вакансии:
{job_text[:1000]}

Компания: {company_name}
Позиция: {job_title}

Требования к письму:
- Профессиональный стиль
- Конкретные примеры из моего опыта
- Подчёркивание соответствия моих навыков требованиям
- Объём не более 300 слов
- Указание мотивации работать в этой компании

Особенности для менеджерских позиций:
- Подчеркнуть опыт управления командой
- Привести примеры успешных проектов
- Отметить навыки стратегического планирования

Напиши письмо на русском языке.
"""
    
    def _parse_cover_letter_response(self, response: Dict[str, Any]) -> str:
        """Парсинг ответа с сопроводительным письмом"""
        try:
            content = response['choices'][0]['message']['content'].strip()
            return content
        except (KeyError, IndexError) as e:
            logger.error(f"Error parsing cover letter response: {e}")
            return "Ошибка генерации письма"
    
    def _fallback_cover_letter(self, job_title: str, company_name: str) -> str:
        """Резервный шаблон письма"""
        return f"""
Здравствуйте!

Меня заинтересовала ваша вакансия "{job_title}" в компании {company_name}.

Я опытный технический руководитель с 8+ годами опыта в разработке и управлении командами. У меня есть опыт работы с React, Vue.js, Python и современными DevOps решениями.

Мои основные компетенции:
- Руководство командами разработки
- Архитектура высоконагруженных систем
- Техническое планирование и roadmap

Буду рад обсудить возможность сотрудничества.

С уважением
""".strip()
#### Обновленный TelegramNotifier

```python
class EnhancedTelegramNotifier(TelegramNotifier):
    def __init__(self, bot_token: str, chat_id: str, db_manager: DatabaseManager, 
                 lm_studio_client: LMStudioClient, resume_manager: ResumeManager):
        super().__init__(bot_token, chat_id, db_manager)
        self.lm_studio_client = lm_studio_client
        self.resume_manager = resume_manager
    
    def _create_job_keyboard(self, job: JobData) -> InlineKeyboardMarkup:
        """Создаёт обновлённую клавиатуру с 2 кнопками"""
        keyboard = [
            [
                InlineKeyboardButton("✉️ Создать письмо", callback_data=f"letter_{job.id}"),
                InlineKeyboardButton("🗑️ Скрыть", callback_data=f"hide_{job.id}")
            ],
            [
                InlineKeyboardButton("🔄 Принудительный сбор", callback_data="force_collect"),
                InlineKeyboardButton("🧠 Детали анализа", callback_data=f"analysis_{job.id}")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    async def _handle_letter_action(self, query, job_id: str):
        """Обработка создания LLM-генерируемого письма"""
        try:
            # Получаем данные о вакансии
            job = await self.db_manager.get_job_by_id(job_id)
            if not job:
                await query.message.reply_text("❌ Вакансия не найдена")
                return
            
            # Получаем резюме
            resume_text = self.resume_manager.get_resume_text()
            
            # Отправляем сообщение о начале генерации
            status_message = await query.message.reply_text("⚙️ Генерирую персонализированное письмо...")
            
            # Генерируем письмо через LLM
            cover_letter = await self.lm_studio_client.generate_cover_letter(
                job_text=job.description,
                resume_text=resume_text,
                job_title=job.title,
                company_name=job.company
            )
            
            # Удаляем статусное сообщение
            await status_message.delete()
            
            # Отправляем письмо
            letter_message = f"✉️ <b>Персонализированное сопроводительное письмо:</b>\n\n{cover_letter}"
            
            await query.message.reply_text(
                letter_message,
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📎 Копировать", callback_data=f"copy_letter_{job_id}")]
                ])
            )
            
            # Логируем генерацию
            await self.db_manager.log_job_processing(
                job_id, 'cover_letter_generated', 'success', 
                {'letter_length': len(cover_letter)}
            )
            
        except Exception as e:
            logger.error(f"Error generating cover letter: {e}")
            await query.message.reply_text("❌ Ошибка при генерации письма")
    
    async def _handle_hide_action(self, query, job_id: str):
        """Обновлённая обработка скрытия вакансии"""
        try:
            # Отмечаем вакансию как скрытую в БД
            await self.db_manager.mark_job_as_hidden(job_id)
            
            # Логируем действие
            await self.db_manager.log_job_processing(
                job_id, 'hidden_by_user', 'success', 
                {'hidden_at': datetime.now().isoformat()}
            )
            
            # Удаляем сообщение
            await query.message.delete()
            
            # Отправляем подтверждение
            await query.message.reply_text("🗑️ Вакансия скрыта. Она не будет показываться в будущих уведомлениях.")
            
        except Exception as e:
            logger.error(f"Error hiding job: {e}")
            await query.message.reply_text("❌ Ошибка при скрытии вакансии")
    
    async def _handle_force_collect_action(self, query):
        """Обработка принудительного сбора"""
        try:
            # Показываем кнопки выбора тестовых каналов
            keyboard = [
                [InlineKeyboardButton("💬 Тестовый канал 1", callback_data="collect_test1")],
                [InlineKeyboardButton("💬 Тестовый канал 2", callback_data="collect_test2")],
                [InlineKeyboardButton("🔄 Все каналы", callback_data="collect_all")]
            ]
            
            await query.message.reply_text(
                "🔄 <b>Принудительный сбор вакансий</b>\n\nВыберите источник:",
                parse_mode=ParseMode.HTML,
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            
        except Exception as e:
            logger.error(f"Error in force collect: {e}")
```

## Конфигурация пользователя

### user_preferences.yaml

```yaml
# Фокусные области для семантического анализа
focus_areas:
  - "технический менеджмент"
  - "team lead"
  - "архитектура системы"
  - "руководство командой"

# Предпочитаемые роли (вес в семантическом анализе)
preferred_roles:
  senior_technical_lead: 1.0
  team_lead: 0.9
  senior_developer: 0.7
  architect: 0.8

# Приоритеты технологий (для взвешивания)
technology_priorities:
  management_skills: 1.0      # Наивысший приоритет
  system_architecture: 0.8
  react: 0.6                  # Знакомая технология
  vue: 0.6                    # Знакомая технология
  angular: 0.4                # Менее знакомая
  golang: 0.3                 # Незнакомая, но не критично
  python: 0.9                 # Сильная сторона

# Фокус на менеджменте
management_focus: true

# Минимальный порог семантического соответствия
min_semantic_score: 0.4

# Веса для комбинированного скоринга
scoring_weights:
  classic_score: 0.4
  semantic_score: 0.6
```

### semantic_config.yaml

```yaml
# Конфигурация LM Studio
lm_studio:
  base_url: "http://localhost:1234/v1"  # Стандартный порт LM Studio
  api_key: "lm-studio"  # API ключ (если требуется)
  model_name: "llama-3.2-3b-instruct"  # Название модели в LM Studio
  timeout: 30  # Таймаут запроса в секундах
  max_retries: 3

# Настройки промптов
prompts:
  job_analysis: |
    Проанализируй соответствие вакансии и резюме.
    
    Резюме кандидата:
    {resume_text}
    
    Описание вакансии:
    {job_text}
    
    Оцени соответствие от 0 до 1, где:
    - 0.9-1.0: Идеальное соответствие
    - 0.7-0.8: Хорошее соответствие
    - 0.5-0.6: Частичное соответствие
    - 0.0-0.4: Слабое соответствие
    
    Учитывай:
    - Смысловое соответствие ролей
    - Релевантность навыков
    - Уровень позиции
    - Фокус на менеджменте для CTO/Tech Lead позиций
    
    Ответь только числом от 0 до 1.

  cover_letter_generation: |
    Создай персонализированное сопроводительное письмо.
    
    Моё резюме:
    {resume_text}
    
    Описание вакансии:
    {job_text}
    
    Компания: {company_name}
    Позиция: {job_title}
    
    Требования к письму:
    - Профессиональный стиль
    - Конкретные примеры из моего опыта
    - Подчёркивание соответствия моих навыков требованиям
    - Объём не более 300 слов
    - Указание мотивации работать в этой компании
    
    Особенности для менеджерских позиций:
    - Подчеркнуть опыт управления командой
    - Привести примеры успешных проектов
    - Отметить навыки стратегического планирования
    
    Напиши письмо на русском языке.

  concept_extraction: |
    Извлеки ключевые концепции из следующего текста:
    
    {text}
    
    Верни список основных понятий, навыков и технологий через запятую.

# Настройки предобработки текста
preprocessing:
  remove_html: true
  max_text_length: 2000  # Ограничение для LLM
  min_text_length: 50

# Кэширование ответов
cache:
  enable: true
  max_size: 500  # Максимум запросов в кэше
  ttl_hours: 24   # Время жизни кэша
  cache_file: "data/llm_cache.json"
```

### resume.txt

```
Ведущий разработчик и технический руководитель с 8+ годами опыта.

ОПЫТ РАБОТЫ:
- Руководство командами разработки (5-12 человек)
- Архитектура высоконагруженных систем
- Техническое планирование и roadmap
- Менторинг и развитие разработчиков

ТЕХНИЧЕСКИЕ НАВЫКИ:
- Frontend: React, Vue.js, TypeScript
- Backend: Python, Node.js, микросервисы
- DevOps: Docker, Kubernetes, CI/CD
- Базы данных: PostgreSQL, Redis, MongoDB

УПРАВЛЕНЧЕСКИЕ НАВЫКИ:
- Agile/Scrum процессы
- Техническое интервьюирование
- Планирование спринтов
- Код-ревью и менторинг

ФОКУС КАРЬЕРЫ:
Ищу позицию технического руководителя (CTO, Tech Lead, Engineering Manager) 
с фокусом на стратегическое развитие продукта и команды.
```

## Обновления интерфейса

### Обновленные команды Telegram бота

#### Команды для управления

```
/force_collect - Принудительный сбор вакансий
/test_channel <канал> - Тест сбора из конкретного канала
/semantic_test <текст> - Тест семантического анализа
/update_resume - Обновить резюме
/show_preferences - Показать текущие предпочтения
```

#### Обновлённые кнопки в сообщениях

```mermaid
flowchart LR
    A[Уведомление о вакансии] --> B["✉️ Создать письмо"]
    A --> C["🗑️ Скрыть"]
    A --> D["🔄 Принудительный сбор"]
    
    B --> E[Генерация LLM письма]
    C --> F[Отметка в БД + Удаление]
    D --> G[Запуск сбора с выбором канала]
```

### Обновлённое сообщение о вакансии

```
🔥 Senior Technical Lead - TechCorp
🏢 Компания: TechCorp
💰 Зарплата: 300-400k RUB
📍 Локация: Удаленно

📞 Контакты:
Telegram: @hr_techcorp

🏷️ #senior #teamlead #management

⭐ Рейтинг: 0.85
🧠 Семантическое соответствие: 0.92 (отлично!)
📈 Соответствие профилю: 95%

💡 Анализ: Вакансия идеально подходит под ваш профиль технического руководителя. 
Высокое соответствие по управленческим навыкам и архитектуре систем.

🔗 Ссылка на вакансию

[✉️ Создать письмо] [🗑️ Скрыть]
[🔄 Принудительный сбор] [🧠 Детали анализа]
```

#### Обновления в базе данных

Новые поля для модели JobData:

```python
class JobData:
    # Существующие поля...
    semantic_score: float = 0.0        # Семантический скор
    is_hidden: bool = False             # Скрыта пользователем
    cover_letter_generated: bool = False # Письмо сгенерировано
    analysis_details: str = ""          # Детали семантического анализа
```

Новые методы в DatabaseManager:

```python
async def mark_job_as_hidden(self, job_id: str) -> bool:
    """Отмечает вакансию как скрытую"""
    
async def get_visible_jobs(self, limit: int = 10) -> List[JobData]:
    """Получает только нескрытые вакансии"""
    
async def save_cover_letter(self, job_id: str, letter_text: str) -> bool:
    """Сохраняет сгенерированное письмо"""
```

## Тестирование

### Обновлённые юнит-тесты

```
tests/
├── test_semantic_analyzer.py     # Тесты семантического анализа
├── test_enhanced_scorer.py       # Тесты комбинированного скоринга
├── test_resume_manager.py        # Тесты управления резюме
├── test_lm_studio_client.py      # Тесты LM Studio клиента
├── test_telegram_buttons.py      # Тесты обновлённых кнопок
└── test_cover_letter_generation.py # Тесты генерации писем
```

### Тестовые сценарии для кнопок

```mermaid
flowchart TD
    A[Нажатие "Создать письмо"] --> B[Проверка наличия резюме]
    B --> C[Запрос к LM Studio]
    C --> D[Парсинг ответа]
    D --> E[Отправка письма]
    
    F[Нажатие "Скрыть"] --> G[Обновление БД]
    G --> H[Удаление сообщения]
    H --> I[Подтверждение]
    
    J[Нажатие "Принудительный сбор"] --> K[Выбор канала]
    K --> L[Запуск сбора]
    L --> M[Отчёт о результатах]
```

### Интеграционные тесты

```mermaid
flowchart TD
    A[Тест полного пайплайна] --> B[Загрузка тестового резюме]
    B --> C[Семантический анализ тестовых вакансий]
    C --> D[Проверка скоринга]
    D --> E[Валидация результатов]
    
    F[Тест команд Telegram] --> G[/force_collect]
    G --> H[Проверка сбора]
    H --> I[Валидация уведомлений]
```

## Производительность

### Оптимизации для работы с LM Studio

| Компонент | Оптимизация | Потребление памяти |
|-----------|-------------|--------------------|
| LM Studio сервер | Запуск модели 3B | ~4GB VRAM |
| Кэш ответов | JSON файл | ~50MB RAM |
| API клиент | Асинхронные запросы | ~10MB RAM |
| **Итого GPU** | | **~4GB из 8GB** |
| **Итого RAM** | | **~60MB** |

### Мониторинг производительности

```mermaid
flowchart LR
    A[Время обработки] --> B[Логирование]
    C[Использование GPU] --> B
    D[Качество скоринга] --> B
    E[Точность семантики] --> B
    
    B --> F[Метрики в Telegram]
    B --> G[Файлы логов]
```

## Безопасность и конфиденциальность

### Обработка резюме

- Резюме хранится локально в зашифрованном виде
- Эмбеддинги кэшируются без исходного текста
- Возможность быстрого удаления персональных данных

### Конфигурация секретов

```yaml
# В .env файле
LM_STUDIO_BASE_URL=http://localhost:1234/v1
LM_STUDIO_API_KEY=lm-studio
LM_STUDIO_MODEL=llama-3.2-3b-instruct
RESUME_ENCRYPTION_KEY=your_secure_key
ENABLE_SEMANTIC_ANALYSIS=true
LLM_CACHE_DIR=data/llm_cache
```
# Инструмент автоматизации поиска работы - Дизайн-документ

## Обзор

Локальная система автоматизации поиска вакансий с приоритетом на Telegram-каналы и веб-скрапинг популярных job-сайтов. Цель - получать высококачественные вакансии с минимальными усилиями и автоматически уведомлять пользователя через личный Telegram-канал.

**Тип проекта**: Backend-сервис + CLI инструмент
**Развертывание**: Локальный ПК пользователя
**Архитектура**: Модульный монолит

## Замечания по исходной идее

### Сильные стороны
- ✅ Четкая бизнес-цель: минимизация усилий при поиске работы
- ✅ Фокус на Telegram-каналы как источник прямых контактов рекрутеров
- ✅ Локальное развертывание - контроль над данными
- ✅ Интеграция с Trello для управления процессом

### Критические замечания и риски

#### 🚨 Высокие риски
1. **Блокировка Telegram аккаунта** - использование пользовательского аккаунта для массового чтения может привести к бану
2. **Нарушение ToS сайтов** - скрапинг может нарушать условия использования
3. **Правовые риски GDPR/персданные** - сбор контактов рекрутеров требует осторожности
4. **Нестабильность парсинга** - изменения в API/структуре сайтов ломают функционал

#### ⚠️ Технические сложности
1. **Сложность настройки Telethon** - требует техническую экспертизу
2. **Поддержка множественных источников** - каждый сайт требует отдельной логики
3. **Качество извлечения контактов** - много ложных срабатываний
4. **Локальные ресурсы** - embeddings и ML модели нагружают систему

## Упрощенный план реализации (MVP)

### Фаза 1: Минимальный прототип (1-2 недели)
```mermaid
graph LR
    A[RSS/Atom фиды] --> B[Простой парсер]
    B --> C[Фильтрация по ключевым словам]
    C --> D[Telegram бот уведомления]
    D --> E[Ручное создание Trello карточек]
```

**Технологии**: Python + feedparser + python-telegram-bot + requests

#### Источники данных (безопасные):
- RSS фиды job-сайтов (где доступны)
- Публичные API с бесплатными лимитами
- Простые статические страницы без anti-bot защиты

#### Функционал:
- Мониторинг 2-3 RSS источников
- Простая фильтрация по ключевым словам (Python, Remote, etc.)
- Отправка уведомлений в Telegram
- Кнопка для ручного создания Trello карточки

### Фаза 2: Базовый веб-скрапинг (2-3 недели)
```mermaid
graph LR
    A[RSS фиды] --> D[Объединенный процессор]
    B[Простой HTTP скрапинг] --> D
    C[Базовая дедупликация] --> D
    D --> E[Scoring система]
    E --> F[Telegram уведомления]
    F --> G[Автоматическое создание Trello]
```

**Добавляем**: requests + BeautifulSoup + SQLite

#### Новый функционал:
- Скрапинг 1-2 простых job-сайтов
- SQLite база для дедупликации
- Простая система скоринга
- Автоматическое создание Trello карточек

### Фаза 3: Продвинутые возможности (3-4 недели)
```mermaid
graph TB
    A[Множественные источники] --> B[Продвинутый парсер]
    B --> C[ML классификация]
    C --> D[Семантический поиск]
    D --> E[Персонализированные уведомления]
    E --> F[Полная Trello интеграция]
```

**Добавляем**: sentence-transformers + более сложная логика

#### Расширенный функционал:
- Больше источников данных
- Семантический анализ вакансий
- Улучшенная дедупликация
- Настраиваемые фильтры

## Архитектура упрощенной версии

### Компоненты системы

```mermaid
graph TB
    subgraph "Data Sources"
        A[RSS Feeds]
        B[Simple Web Scraping]
    end
    
    subgraph "Core Processing"
        C[Data Collector]
        D[Job Parser]
        E[Filter Engine]
        F[Deduplicator]
    end
    
    subgraph "Storage"
        G[SQLite DB]
        H[Local Files]
    end
    
    subgraph "Output"
        I[Telegram Bot]
        J[Trello API]
    end
    
    A --> C
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> I
    I --> J
```

### Структура проекта
```
job-automation-tool/
├── src/
│   ├── collectors/          # RSS и веб-скрапинг
│   │   ├── __init__.py
│   │   ├── rss_collector.py
│   │   └── web_scraper.py
│   ├── processors/          # Обработка данных
│   │   ├── __init__.py
│   │   ├── job_parser.py
│   │   ├── filter_engine.py
│   │   └── deduplicator.py
│   ├── integrations/        # Внешние сервисы
│   │   ├── __init__.py
│   │   ├── telegram_bot.py
│   │   └── trello_client.py
│   ├── storage/            # Хранение данных
│   │   ├── __init__.py
│   │   ├── database.py
│   │   └── models.py
│   └── main.py            # Главный запускающий файл
├── config/
│   ├── settings.py
│   └── sources.yaml       # Конфигурация источников
├── data/                  # Локальные данные
├── logs/                  # Логи
├── requirements.txt
└── README.md
```

## Модели данных

### Job (Вакансия)
```python
@dataclass
class Job:
    id: str
    title: str
    company: str
    description: str
    location: str
    salary: Optional[str]
    source_url: str
    source_type: str  # 'rss', 'web_scraping'
    contact_info: Optional[Dict]  # email, telegram, phone
    tags: List[str]
    score: float
    created_at: datetime
    processed_at: datetime
```

### JobFilter (Фильтр)
```python
@dataclass
class JobFilter:
    keywords_include: List[str]
    keywords_exclude: List[str]
    min_salary: Optional[int]
    max_salary: Optional[int]
    locations: List[str]
    remote_only: bool
    min_score: float
```

## Безопасная стратегия сбора данных

### Приоритет источников (по безопасности):

1. **RSS/Atom фиды** (Самый безопасный)
   - hh.ru RSS
   - Habr Career RSS
   - GitHub Jobs (если доступен)

2. **Публичные API** (Безопасный)
   - HeadHunter API (бесплатный лимит)
   - SuperJob API (бесплатный лимит)

3. **Простой HTTP скрапинг** (Умеренный риск)
   - Статические страницы без защиты
   - С соблюдением politeness (delays, user-agent)

4. **Telegram каналы** (Высокий риск - отложить)
   - Оставить на последующие фазы
   - Рассмотреть альтернативы (Telegram Web, публичные экспорты)

### Мер предосторожности:
- Кеширование результатов (минимизация запросов)
- Randomized delays между запросами
- Rotating User-Agent
- Respectful rate limiting
- Мониторинг ошибок и автоматическое отключение при блокировках

## Детальный план реализации

### Фаза 1: Минимальный прототип (СЕЙЧАС)

#### День 1: Настройка проекта
- [x] Создание структуры проекта
- [ ] requirements.txt с базовыми зависимостями
- [ ] Базовые конфигурационные файлы
- [ ] .gitignore для Python проекта

#### День 2-3: RSS коллектор
- [ ] Модуль RSS коллектора
- [ ] Парсинг RSS фидов (hh.ru, habr.com)
- [ ] Базовая модель данных Job
- [ ] SQLite база данных и миграции

#### День 4-5: Telegram бот
- [ ] Настройка Telegram бота
- [ ] Модуль отправки уведомлений
- [ ] Форматирование сообщений о вакансиях
- [ ] Inline кнопки для действий

#### День 6-7: Интеграция и тестирование
- [ ] Основной цикл обработки
- [ ] Простая фильтрация по ключевым словам
- [ ] Дедупликация по URL
- [ ] Тестирование на реальных данных

### Фаза 2: Расширение функционала (СЛЕДУЮЩАЯ)
- [ ] Trello интеграция
- [ ] Веб-скрапинг дополнительных источников
- [ ] Улучшенная система фильтрации
- [ ] Система скоринга вакансий

### Фаза 3: Продвинутые возможности (БУДУЩЕЕ)
- [ ] Семантический анализ вакансий
- [ ] ML классификация
- [ ] Персонализированные уведомления
- [ ] Веб-интерфейс для настройки

## Технологический стек (упрощенный)

### Основа:
- **Python 3.9+** - основной язык
- **SQLite** - локальная база данных
- **APScheduler** - планировщик задач
- **asyncio** - асинхронная обработка

### Библиотеки:
- **feedparser** - работа с RSS
- **requests** + **BeautifulSoup** - веб-скрапинг
- **python-telegram-bot** - Telegram интеграция
- **py-trello** - Trello API
- **pydantic** - валидация данных
- **loguru** - логирование

### Развертывание:
- **systemd service** (Linux) / **Windows Service**
- **Docker** (опционально)
- Конфигурация через YAML файлы

## Мониторинг и безопасность

### Мониторинг:
- Логирование всех операций
- Метрики производительности
- Счетчики ошибок по источникам
- Алерты при критических ошибках

### Безопасность:
- Хранение API ключей в переменных окружения
- Ограничение прав доступа к файлам
- Регулярное резервное копирование базы данных
- Мониторинг блокировок и автоматическое отключение

## Альтернативы Telegram каналам

Вместо рискованного скрапинга Telegram каналов:

1. **Telegram Web экспорт** - ручной экспорт истории каналов
2. **Публичные агрегаторы** - сайты, которые уже собирают данные из каналов
3. **RSS мониторинг** - некоторые каналы имеют RSS версии
4. **Уведомления от знакомых** - просить друзей пересылать интересные вакансии

## Запуск и развертывание

### Требования к системе:
- Python 3.9+
- 500MB свободного места
- Стабильное интернет-соединение
- Telegram Bot Token
- Trello API ключи

### Команды запуска:
```bash
# Установка зависимостей
pip install -r requirements.txt

# Инициализация базы данных
python src/main.py init

# Запуск в режиме демона
python src/main.py start --daemon

# Остановка
python src/main.py stop
```

### Конфигурация (config/settings.py):
```python
# Telegram настройки
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

# Trello настройки (для фазы 2)
TRELLO_API_KEY = os.getenv('TRELLO_API_KEY')
TRELLO_TOKEN = os.getenv('TRELLO_TOKEN')
TRELLO_BOARD_ID = os.getenv('TRELLO_BOARD_ID')

# Настройки сбора данных
CHECK_INTERVAL = 3600  # каждый час
MAX_JOBS_PER_RUN = 50
RATE_LIMIT_DELAY = 2  # секунды между запросами
```

## Детальная архитектура данных

### Схема базы данных

```sql
-- Таблица вакансий
CREATE TABLE jobs (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    company TEXT NOT NULL,
    description TEXT,
    location TEXT,
    salary TEXT,
    source_url TEXT UNIQUE NOT NULL,
    source_type TEXT NOT NULL,
    contact_info TEXT, -- JSON
    tags TEXT, -- JSON array
    score REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP,
    is_sent BOOLEAN DEFAULT FALSE
);

-- Таблица источников RSS
CREATE TABLE rss_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT UNIQUE NOT NULL,
    last_updated TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);

-- Таблица фильтров пользователя
CREATE TABLE user_filters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keywords_include TEXT, -- JSON array
    keywords_exclude TEXT, -- JSON array
    min_salary INTEGER,
    max_salary INTEGER,
    locations TEXT, -- JSON array
    remote_only BOOLEAN DEFAULT FALSE,
    min_score REAL DEFAULT 0.0,
    is_active BOOLEAN DEFAULT TRUE
);
```

### API endpoints (внутренние)

```python
# Внутренние методы для модулей
class JobProcessor:
    def collect_rss_jobs() -> List[Job]
    def filter_jobs(jobs: List[Job]) -> List[Job]
    def deduplicate_jobs(jobs: List[Job]) -> List[Job]
    def score_jobs(jobs: List[Job]) -> List[Job]
    def save_jobs(jobs: List[Job]) -> None
    def get_unsent_jobs() -> List[Job]
    def mark_as_sent(job_id: str) -> None

class TelegramNotifier:
    def send_job_notification(job: Job) -> bool
    def format_job_message(job: Job) -> str
    def create_inline_keyboard(job: Job) -> InlineKeyboard
```

## Workflow диаграммы

### Основной процесс обработки
```mermaid
flowchart TD
    A[Запуск по расписанию] --> B[Сбор RSS данных]
    B --> C[Парсинг вакансий]
    C --> D[Применение фильтров]
    D --> E[Дедупликация]
    E --> F[Скоринг]
    F --> G[Сохранение в БД]
    G --> H[Получение неотправленных]
    H --> I[Отправка в Telegram]
    I --> J[Отметка как отправлено]
    J --> K[Логирование]
```

### Обработка Telegram уведомлений
```mermaid
flowchart TD
    A[Новая вакансия] --> B[Форматирование сообщения]
    B --> C[Добавление inline кнопок]
    C --> D[Отправка в чат]
    D --> E[Ожидание действия пользователя]
    E --> F{Действие?}
    F -->|Создать Trello| G[Создание карточки]
    F -->|Пропустить| H[Отметка как пропущено]
    F -->|Важно| I[Повышение приоритета]
    G --> J[Подтверждение]
    H --> J
    I --> J
```

### Процесс фильтрации
```mermaid
flowchart TD
    A[Входящая вакансия] --> B{Содержит ключевые слова?}
    B -->|Да| C{Не содержит исключения?}
    B -->|Нет| Z[Отклонить]
    C -->|Да| D{Подходящая зарплата?}
    C -->|Нет| Z
    D -->|Да| E{Подходящая локация?}
    D -->|Нет| Z
    E -->|Да| F[Принять]
    E -->|Нет| G{Remote разрешен?}
    G -->|Да и Remote| F
    G -->|Нет| Z
```

## Обработка ошибок и восстановление

### Стратегии обработки ошибок

1. **RSS недоступен**
   - Retry с экспоненциальной задержкой
   - Пропуск источника после 3 неудач
   - Логирование и уведомление администратора

2. **Telegram API недоступен**
   - Буферизация сообщений в БД
   - Повторная отправка при восстановлении
   - Fallback на email уведомления

3. **База данных недоступна**
   - Временное хранение в файлах
   - Автоматическое восстановление при запуске
   - Backup и восстановление данных

### Мониторинг и логирование

```python
# Структура логов
class LogEntry:
    timestamp: datetime
    level: str  # INFO, WARNING, ERROR
    module: str  # rss_collector, telegram_bot, etc.
    message: str
    data: Optional[dict]
    
# Метрики для мониторинга
class Metrics:
    jobs_collected_total: int
    jobs_filtered_out: int
    jobs_sent_telegram: int
    errors_count: int
    last_successful_run: datetime
```

## Конфигурация развертывания

### Docker Compose (опционально)
```yaml
version: '3.8'
services:
  job-automation:
    build: .
    environment:
      - TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
      - TELEGRAM_CHAT_ID=${TELEGRAM_CHAT_ID}
    volumes:
      - ./data:/app/data
      - ./logs:/app/logs
      - ./config:/app/config
    restart: unless-stopped
```

### Systemd Service
```ini
[Unit]
Description=Job Automation Tool
After=network.target

[Service]
Type=simple
User=jobbot
WorkingDirectory=/opt/job-automation
Environment=PYTHONPATH=/opt/job-automation
ExecStart=/opt/job-automation/venv/bin/python src/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

## Безопасность и приватность

### Защита данных
- Шифрование чувствительных данных в БД
- Ротация логов (максимум 30 дней)
- Анонимизация контактной информации
- Безопасное хранение API ключей

### Соблюдение ограничений
- Rate limiting для всех внешних API
- Уважение к robots.txt
- Минимизация сохраняемых персональных данных
- Автоматическое удаление старых записей (>90 дней)

## Расширения и интеграции

### Готовность к расширению
Система спроектирована для легкого добавления:
- Новых источников данных (plugin архитектура)
- Дополнительных каналов уведомлений
- ML моделей для улучшения фильтрации
- Веб-интерфейса для настройки

### Возможные интеграции
- **Email** - резервный канал уведомлений
- **Slack** - корпоративные уведомления
- **Notion** - альтернатива Trello
- **Calendar** - планирование собеседований
- **CV databases** - автоматическая подача резюме
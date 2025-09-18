# Дизайн документ: Реорганизация системы конфигурации

## 1. Обзор

В текущей реализации проекта существует проблема с дублированием и неправильным распределением конфигурационных параметров. Особенно это заметно в файлах `config/settings.yaml` и `config/sources.yaml`, где дублируются параметры Telegram API. 

Цель данного документа - описать реорганизацию системы конфигурации таким образом, чтобы:
1. Устранить дублирование параметров
2. Правильно распределить параметры по соответствующим файлам
3. Обеспечить обязательность критически важных параметров
4. Удалить значения по умолчанию для обязательных параметров

## 2. Архитектура конфигурации

### 2.1 Иерархия конфигурации

Будет сохранена следующая иерархия конфигурации:
1. Значения по умолчанию в коде (dataclass)
2. YAML файлы конфигурации
3. Переменные окружения (наивысший приоритет)

### 2.2 Структура конфигурационных файлов

#### config/settings.yaml
Будет содержать общие настройки приложения:
- Настройки Telegram (без API ключей)
- Настройки Trello
- Настройки базы данных
- Настройки скрапинга (общие)
- Настройки фильтрации
- Настройки планировщика
- Настройки логирования
- Общие настройки приложения

#### config/sources.yaml
Будет содержать только настройки источников данных:
- Telegram каналы
- RSS источники
- Веб-источники
- Настройки расписания источников

#### config/scoring_config.yaml
Будет содержать настройки скоринга (остается без изменений)

#### Переменные окружения (.env)
Будет содержать только секретные данные:
- TELEGRAM_API_ID
- TELEGRAM_API_HASH
- TELEGRAM_PHONE
- TELEGRAM_BOT_TOKEN
- TELEGRAM_CHAT_ID
- TRELLO_API_KEY
- TRELLO_TOKEN
- TRELLO_BOARD_ID
- DATABASE_URL

### 2.3 Классификация параметров

#### Обязательные параметры (приложение не запускается без них):
- TELEGRAM_API_ID
- TELEGRAM_API_HASH
- TELEGRAM_BOT_TOKEN
- TELEGRAM_CHAT_ID

#### Опциональные параметры:
- Все остальные параметры, включая настройки скоринга, фильтрации и т.д.

## 3. Изменения в конфигурационных файлах

### 3.1 config/settings.yaml

Удалим дублирующиеся параметры Telegram API:
```yaml
telegram:
  # Удалены api_id, api_hash, phone - будут браться только из переменных окружения
  bot_token: ''
  chat_id: ''
  
  # Остальные параметры остаются
  session_name: "job_automation"
  initial_hours_back: 24
  regular_hours_back: 1
  max_messages_per_channel: 50

# Остальные секции остаются без изменений
```

### 3.2 config/sources.yaml

Удалим дублирующиеся параметры Telegram API:
```yaml
telegram:
  # Удалены api_id, api_hash, phone, bot_token, chat_id - будут браться только из переменных окружения
  # Остается только channels
  channels:
    - name: 'testTGjobs'
      enabled: true
      # ... остальные параметры канала
```

## 4. Изменения в коде

### 4.1 src/config/settings.py

Изменения в классе `TelegramConfig`:
```python
@dataclass
class TelegramConfig:
    """Конфигурация Telegram"""
    # Для Telethon (скрапинг) - убираем значения по умолчанию
    api_id: str
    api_hash: str
    phone: str
    session_name: str = "job_automation"
    
    # Для бота (уведомления) - убираем значения по умолчанию
    bot_token: str
    chat_id: str
    
    # Остальные параметры остаются без изменений
```

Изменения в методе валидации:
```python
def _validate_config(self, config: AppConfig):
    """Валидирует конфигурацию"""
    errors = []
    
    # Проверяем обязательные поля для Telegram
    if not config.telegram.api_id:
        errors.append("TELEGRAM_API_ID is required")
    if not config.telegram.api_hash:
        errors.append("TELEGRAM_API_HASH is required")
    if not config.telegram.bot_token:
        errors.append("TELEGRAM_BOT_TOKEN is required")
    if not config.telegram.chat_id:
        errors.append("TELEGRAM_CHAT_ID is required")
    
    # Остальная валидация остается без изменений
```

### 4.2 src/config/sources_manager.py

Изменения в методе получения конфигурации Telegram API:
```python
def get_telegram_api_config(self) -> Dict[str, str]:
    """Получает настройки Telegram API из переменных окружения"""
    return {
        'api_id': os.getenv('TELEGRAM_API_ID'),
        'api_hash': os.getenv('TELEGRAM_API_HASH'),
        'phone': os.getenv('TELEGRAM_PHONE'),
        'bot_token': os.getenv('TELEGRAM_BOT_TOKEN'),
        'chat_id': os.getenv('TELEGRAM_CHAT_ID')
    }
```

## 5. Модель данных

### 5.1 UML диаграмма классов конфигурации

```mermaid
classDiagram
    class AppConfig {
        +TelegramConfig telegram
        +TrelloConfig trello
        +DatabaseConfig database
        +ScrapingConfig scraping
        +FilteringConfig filtering
        +SchedulingConfig scheduling
        +LoggingConfig logging
        +str environment
        +bool debug
        +int data_retention_days
    }
    
    class TelegramConfig {
        +str api_id
        +str api_hash
        +str phone
        +str session_name
        +str bot_token
        +str chat_id
        +List~str~ channels
        +int initial_hours_back
        +int regular_hours_back
        +int max_messages_per_channel
    }
    
    class TrelloConfig {
        +str api_key
        +str token
        +str board_id
        +str default_list
    }
    
    class DatabaseConfig {
        +str url
        +bool echo
        +int pool_size
        +int max_overflow
    }
    
    class SourceScheduleManager {
        +List~TelegramChannelConfig~ telegram_channels
        +List~RSSSourceConfig~ rss_sources
        +List~WebSourceConfig~ web_sources
    }
    
    class TelegramChannelConfig {
        +str name
        +bool enabled
        +int initial_hours_back
        +int regular_hours_back
        +int max_messages
        +int check_interval
        +int priority
    }
    
    class RSSSourceConfig {
        +str name
        +str url
        +bool enabled
        +int initial_days_back
        +int regular_days_back
        +int check_interval
        +int priority
        +int timeout
        +int max_retries
    }
    
    class WebSourceConfig {
        +str name
        +str base_url
        +bool enabled
        +str scraper_type
        +int initial_days_back
        +int regular_days_back
        +int check_interval
        +int priority
        +int timeout
        +int max_retries
        +float request_delay
    }
    
    AppConfig --> TelegramConfig
    AppConfig --> TrelloConfig
    AppConfig --> DatabaseConfig
    AppConfig --> ScrapingConfig
    AppConfig --> FilteringConfig
    AppConfig --> SchedulingConfig
    AppConfig --> LoggingConfig
    SourceScheduleManager --> TelegramChannelConfig
    SourceScheduleManager --> RSSSourceConfig
    SourceScheduleManager --> WebSourceConfig
```

## 6. Тестирование

### 6.1 Unit-тесты

Необходимо обновить существующие unit-тесты для проверки:
1. Обязательность параметров Telegram API
2. Правильную загрузку конфигурации из переменных окружения
3. Корректную работу валидации конфигурации
4. Правильное разделение параметров между файлами конфигурации

### 6.2 Интеграционные тесты

Необходимо проверить:
1. Запуск приложения с минимальным набором обязательных параметров
2. Корректную работу всех компонентов после реорганизации конфигурации
3. Правильное чтение параметров из соответствующих файлов
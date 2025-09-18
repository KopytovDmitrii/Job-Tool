#!/usr/bin/env python3
"""
Скрипт запуска приложения Job Automation Tool (queue-first архитектура)
"""

import sys
import os
import asyncio

# Добавляем корневую директорию проекта в Python path
project_root = os.path.dirname(os.path.abspath(__file__))
src_path = os.path.join(project_root, 'src')
if src_path not in sys.path:
    sys.path.insert(0, src_path)

# Корректная политика цикла событий на Windows для поддержки asyncio subprocess
# На Windows subprocess корректно поддерживается ProactorEventLoop
if os.name == 'nt':
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    except Exception:
        pass

# Импортируем приложение новой архитектуры очередей
from app.core import JobAutomationApp


async def _main():
    app = JobAutomationApp()
    await app.run_forever()


if __name__ == "__main__":
    print("🚀 Запуск Job Automation Tool (queue-first)...")
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        print("\n👋 Приложение остановлено пользователем")
    except Exception as e:
        print(f"❌ Ошибка запуска: {e}")
        sys.exit(1)
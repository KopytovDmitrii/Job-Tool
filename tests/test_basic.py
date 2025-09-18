# Базовые тесты для проверки структуры проекта
import pytest
import os
import sys
from pathlib import Path

# Добавляем src в путь для импортов
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

def test_project_structure():
    """Тест структуры проекта"""
    # Проверяем наличие основных директорий
    assert (project_root / "src").exists()
    assert (project_root / "config").exists()
    assert (project_root / "tests").exists()
    assert (project_root / "requirements.txt").exists()
    assert (project_root / "README.md").exists()
    assert (project_root / ".gitignore").exists()

def test_src_structure():
    """Тест структуры src директории"""
    src_path = project_root / "src"
    
    # Основные модули
    assert (src_path / "collectors").exists()
    assert (src_path / "processors").exists()
    assert (src_path / "integrations").exists()
    assert (src_path / "storage").exists()
    assert (src_path / "config").exists()
    assert (src_path / "main.py").exists()

def test_imports():
    """Тест базовых импортов"""
    try:
        from config.settings import get_config, ConfigManager
        from storage.models import JobData, JobFilter
        from storage.database import DatabaseManager
        from processors.parsing import JobParser
        from processors.filtering.deduplication import Deduplicator
        print("✅ All imports successful")
    except ImportError as e:
        pytest.fail(f"Import failed: {e}")

def test_config_loading():
    """Тест загрузки конфигурации"""
    from config.settings import ConfigManager
    
    config_manager = ConfigManager()
    
    # Проверяем что можно создать дефолтную конфигурацию
    try:
        default_config = config_manager._create_default_config_dict()
        assert 'telegram' in default_config
        assert 'trello' in default_config
        assert 'database' in default_config
        assert 'filtering' in default_config
        print("✅ Config structure is valid")
    except Exception as e:
        pytest.fail(f"Config loading failed: {e}")

if __name__ == "__main__":
    test_project_structure()
    test_src_structure()
    test_imports()
    test_config_loading()
    print("🎉 All tests passed!")
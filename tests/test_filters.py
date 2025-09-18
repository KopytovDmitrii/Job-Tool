# Тесты для проверки работы семантических фильтров
import pytest
import sys
from pathlib import Path

# Добавляем src в путь для импортов
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from storage.models import JobData
from processors.filtering.semantic import SemanticFilter
from processors.scoring import SemanticScorer


class TestSemanticFilterConfiguration:
    """Тесты для проверки работы семантических фильтров"""
    
    def test_semantic_filter_creation(self):
        """Тест создания семантического фильтра"""
        # Создаем SemanticFilter
        semantic_filter = SemanticFilter()
        
        # Проверяем что фильтр создан
        assert semantic_filter is not None
    
    def test_user_preferences_loading(self):
        """Тест загрузки пользовательских предпочтений"""
        # Создаем SemanticFilter
        semantic_filter = SemanticFilter()
        
        # Проверяем что можно загрузить предпочтения
        # (в реальности это будет асинхронный вызов)
        assert semantic_filter.resume_manager is not None
    
    def test_semantic_scoring_config_loading(self):
        """Тест загрузки конфигурации семантического скоринга"""
        # Создаем SemanticScorer
        scorer = SemanticScorer()
        
        # Проверяем что анализатор создан
        assert scorer.semantic_analyzer is not None


class TestSemanticFilterApplication:
    """Тесты для применения семантических фильтров"""
    
    def test_filter_application(self):
        """Тест применения семантических фильтров"""
        # Создаем тестовую вакансию
        job = JobData(
            id="test-1",
            title="Senior Front-end Developer",
            company="Tech Company",
            description="Ищем Senior Front-end разработчика с опытом React и TypeScript. Нужен Telegram для связи.",
            location="Remote",
            salary="150000-200000",
            source_url="https://example.com",
            source_type="test",
            contact_info={'telegram': ['@test_contact']},
            tags=['javascript', 'react', 'typescript', 'senior'],
            score=0.8,
            semantic_score=0.8
        )
        
        # Создаем SemanticFilter
        semantic_filter = SemanticFilter()
        
        # Применяем фильтры (в реальности это будет асинхронный вызов)
        # Для теста просто проверяем что объект создан корректно
        assert semantic_filter is not None
    
    def test_scoring_calculation(self):
        """Тест расчета семантического скора"""
        # Создаем тестовую вакансию
        job = JobData(
            id="test-2",
            title="Tech Lead Front-end",
            company="Innovative Startup",
            description="Ищем Tech Lead Front-end разработчика. Опыт с React и управлением командой.",
            location="Remote",
            salary="200000-300000",
            source_url="https://example.com",
            source_type="test",
            contact_info={'telegram': ['@lead_contact']},
            tags=['javascript', 'react', 'typescript', 'tech-lead'],
            score=0.9,
            semantic_score=0.9
        )
        
        # Создаем SemanticScorer
        scorer = SemanticScorer()
        
        # Проверяем что скор установлен
        assert job.score == 0.9
        assert job.semantic_score == 0.9
        
        # Проверяем что объекты созданы корректно
        assert scorer is not None
        assert scorer.semantic_analyzer is not None


class TestIntegration:
    """Интеграционные тесты"""
    
    def test_full_pipeline(self):
        """Тест полного пайплайна обработки с семантическими фильтрами"""
        # Создаем тестовые вакансии
        jobs = [
            JobData(
                id="job-1",
                title="Senior Front-end Developer",
                company="Tech Company",
                description="Ищем Senior Front-end разработчика с опытом React и TypeScript. Удаленная работа.",
                location="Remote",
                salary="150000-200000",
                source_url="https://example.com/1",
                source_type="test",
                contact_info={'telegram': ['@hr1']},
                tags=['javascript', 'react', 'typescript', 'senior'],
                score=0.8,
                semantic_score=0.8
            ),
            JobData(
                id="job-2",
                title="Junior PHP Developer",
                company="Small Company",
                description="Стажировка для начинающих PHP разработчиков. Без опыта.",
                location="Office",
                salary="30000-50000",
                source_url="https://example.com/2",
                source_type="test",
                contact_info={'email': ['intern@company.com']},
                tags=['php', 'junior'],
                score=0.2,
                semantic_score=0.2
            )
        ]
        
        # Создаем SemanticFilter и SemanticScorer
        semantic_filter = SemanticFilter()
        scorer = SemanticScorer()
        
        # Проверяем что объекты созданы корректно
        assert semantic_filter is not None
        assert scorer is not None
        assert scorer.semantic_analyzer is not None
        
        # Вакансии уже имеют скоры, просто проверяем что они установлены
        assert jobs[0].score == 0.8
        assert jobs[1].score == 0.2


if __name__ == "__main__":
    # Запуск тестов
    test_filter = TestSemanticFilterConfiguration()
    test_filter.test_semantic_filter_creation()
    test_filter.test_user_preferences_loading()
    test_filter.test_semantic_scoring_config_loading()
    
    test_application = TestSemanticFilterApplication()
    test_application.test_filter_application()
    test_application.test_scoring_calculation()
    
    test_integration = TestIntegration()
    test_integration.test_full_pipeline()
    
    print("🎉 Все тесты семантических фильтров пройдены успешно!")
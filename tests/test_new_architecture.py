# Тесты для проверки новой архитектуры
import pytest
import sys
from pathlib import Path

# Добавляем src в путь для импортов
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "src"))

from storage.models import JobData
from processors.pipeline import JobProcessingPipeline
from processors.filtering.semantic import SemanticFilter
from processors.scoring import SemanticScorer
from processors.filtering.deduplication import Deduplicator

def test_new_architecture_components():
    """Тест создания компонентов новой архитектуры"""
    # Тест создания пайплайна
    # Note: This would require a database manager mock
    # pipeline = JobProcessingPipeline(None)
    # assert pipeline is not None
    
    # Тест создания семантического фильтра
    semantic_filter = SemanticFilter()
    assert semantic_filter is not None
    
    # Тест создания семантического скорера
    semantic_scorer = SemanticScorer()
    assert semantic_scorer is not None
    
    # Тест создания дедупликатора
    deduplicator = Deduplicator()
    assert deduplicator is not None

def test_job_data_model():
    """Тест модели данных вакансии с новыми полями"""
    job = JobData(
        id="test-1",
        title="Senior Front-end Developer",
        company="Tech Company",
        description="Ищем Senior Front-end разработчика с опытом React и TypeScript",
        location="Remote",
        salary="150000-200000",
        source_url="https://example.com",
        source_type="test",
        contact_info={'telegram': ['@test_contact']},
        tags=['javascript', 'react', 'typescript', 'senior'],
        score=0.8,
        semantic_score=0.8,
        semantic_details={"analysis": "good match"}
    )
    
    assert job.score == 0.8
    assert job.semantic_score == 0.8
    assert job.semantic_details == {"analysis": "good match"}

if __name__ == "__main__":
    test_new_architecture_components()
    test_job_data_model()
    print("🎉 Все тесты новой архитектуры пройдены успешно!")
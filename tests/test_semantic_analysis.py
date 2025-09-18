# Тесты для семантического анализа вакансий
import pytest
import asyncio
import yaml
import tempfile
import os
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from typing import Dict, Any

# Импорты компонентов для тестирования
from storage.models import JobData
from processors.resume_manager import ResumeManager, UserPreferences
from processors.semantic_analyzer import SemanticAnalyzer
from processors.enhanced_scorer import EnhancedJobScorer
from models.lm_studio_client import LMStudioClient
from models.response_cache import ResponseCache


class TestResumeManager:
    """Тесты для менеджера резюме"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_dir = Path(self.temp_dir)
        self.resume_manager = ResumeManager(str(self.config_dir))
        
        # Создаем тестовые файлы
        self.resume_text = """
        Опытный Python разработчик с 5 годами опыта.
        Навыки: Python, Django, PostgreSQL, Docker.
        Опыт управления командой до 5 человек.
        """
        
        self.preferences_data = {
            'focus_areas': ['Python development', 'Team leadership'],
            'preferred_roles': ['Senior Developer', 'Tech Lead'],
            'technology_priorities': {'python': 1.0, 'django': 0.9},
            'management_focus': True,
            'semantic_scoring': {'semantic_weight': 1.0}
        }
    
    def teardown_method(self):
        """Очистка после теста"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    @pytest.mark.asyncio
    async def test_save_and_load_resume(self):
        """Тест сохранения и загрузки резюме"""
        # Сохраняем резюме
        await self.resume_manager.save_resume(self.resume_text)
        
        # Загружаем и проверяем
        loaded_resume = await self.resume_manager.get_resume_text()
        assert loaded_resume.strip() == self.resume_text.strip()
    
    @pytest.mark.asyncio
    async def test_save_and_load_preferences(self):
        """Тест сохранения и загрузки предпочтений"""
        # Создаем объект предпочтений
        preferences = UserPreferences(
            focus_areas=self.preferences_data['focus_areas'],
            preferred_roles=self.preferences_data['preferred_roles'],
            technology_priorities=self.preferences_data['technology_priorities'],
            management_focus=self.preferences_data['management_focus'],
            semantic_scoring=self.preferences_data['semantic_scoring']
        )
        
        # Сохраняем
        await self.resume_manager.save_preferences(preferences)
        
        # Загружаем и проверяем
        loaded_preferences = await self.resume_manager.get_user_preferences()
        assert loaded_preferences.focus_areas == preferences.focus_areas
        assert loaded_preferences.technology_priorities == preferences.technology_priorities
    
    def test_extract_key_skills(self):
        """Тест извлечения ключевых навыков"""
        skills = self.resume_manager.extract_key_skills(self.resume_text)
        
        # Проверяем что Python найден
        assert 'python' in [skill.lower() for skill in skills]
        assert 'django' in [skill.lower() for skill in skills]
    
    def test_determine_experience_level(self):
        """Тест определения уровня опыта"""
        # Тест для senior уровня
        senior_resume = "Senior Python Developer with 8 years experience"
        level = self.resume_manager.determine_experience_level(senior_resume)
        assert level == 'senior'
        
        # Тест для lead уровня
        lead_resume = "Tech Lead with team management experience"
        level = self.resume_manager.determine_experience_level(lead_resume)
        assert level == 'lead'
    
    def test_get_priority_score_for_technology(self):
        """Тест получения приоритетного скора для технологии"""
        # Сначала загрузим предпочтения
        self.resume_manager._user_preferences = UserPreferences(
            technology_priorities={'python': 1.0, 'django': 0.8}
        )
        
        assert self.resume_manager.get_priority_score_for_technology('python') == 1.0
        assert self.resume_manager.get_priority_score_for_technology('django') == 0.8
        assert self.resume_manager.get_priority_score_for_technology('unknown') == 0.5


class TestLMStudioClient:
    """Тесты для LM Studio клиента"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        # Создаем конфигурацию
        self.config = {
            'lm_studio': {
                'base_url': 'http://localhost:1234',
                'model_name': 'test-model',
                'timeout': 30,
                'temperature': 0.1,
                'max_tokens': 10
            },
            'error_handling': {
                'max_retries': 2,
                'retry_delay': 1,
                'fallback_score': 0.0
            }
        }
        
        # Создаем временный файл конфигурации
        self.temp_config_file = tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False)
        yaml.dump(self.config, self.temp_config_file)
        self.temp_config_file.close()
    
    def teardown_method(self):
        """Очистка после теста"""
        os.unlink(self.temp_config_file.name)
    
    @patch('models.lm_studio_client.aiohttp.ClientSession')
    def test_client_initialization(self, mock_session):
        """Тест инициализации клиента"""
        client = LMStudioClient(self.temp_config_file.name)
        
        assert client.base_url == 'http://localhost:1234'
        assert client.model_name == 'test-model'
        assert client.timeout == 30
    
    @pytest.mark.asyncio
    @patch('models.lm_studio_client.aiohttp.ClientSession')
    async def test_analyze_job_match_success(self, mock_session_class):
        """Тест успешного анализа соответствия вакансии"""
        # Мокаем HTTP ответ
        mock_response = AsyncMock()
        mock_response.json.return_value = {
            'choices': [{'message': {'content': '0.85'}}]
        }
        mock_response.raise_for_status.return_value = None
        
        mock_session = AsyncMock()
        mock_session.post.return_value.__aenter__.return_value = mock_response
        mock_session_class.return_value = mock_session
        
        # Создаем клиент и тестируем
        client = LMStudioClient(self.temp_config_file.name)
        client.session = mock_session
        
        job_text = "Python Developer position at TechCorp"
        resume_text = "Experienced Python developer"
        
        score = await client.analyze_job_match(job_text, resume_text)
        
        assert score == 0.85
        assert 0.0 <= score <= 1.0
    
    @pytest.mark.asyncio
    @patch('models.lm_studio_client.aiohttp.ClientSession')
    async def test_analyze_job_match_error(self, mock_session_class):
        """Тест обработки ошибки при анализе"""
        # Мокаем ошибку HTTP
        mock_session = AsyncMock()
        mock_session.post.side_effect = Exception("Connection error")
        mock_session_class.return_value = mock_session
        
        client = LMStudioClient(self.temp_config_file.name)
        client.session = mock_session
        
        score = await client.analyze_job_match("job", "resume")
        
        # Должен вернуть fallback скор
        assert score == 0.0
    
    def test_parse_score_response(self):
        """Тест парсинга скора из ответа LLM"""
        client = LMStudioClient(self.temp_config_file.name)
        
        # Тест корректного ответа
        response = {'choices': [{'message': {'content': '0.75'}}]}
        score = client._parse_score_response(response)
        assert score == 0.75
        
        # Тест некорректного ответа
        response = {'choices': [{'message': {'content': 'invalid'}}]}
        score = client._parse_score_response(response)
        assert score == 0.0


class TestResponseCache:
    """Тесты для кэша ответов"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        self.temp_dir = tempfile.mkdtemp()
        self.cache_config = {
            'response_cache': {
                'enabled': True,
                'ttl_hours': 1,
                'max_size': 100,
                'cache_file': os.path.join(self.temp_dir, 'test_cache.json')
            }
        }
        self.cache = ResponseCache(self.cache_config)
    
    def teardown_method(self):
        """Очистка после теста"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    @pytest.mark.asyncio
    async def test_cache_set_and_get(self):
        """Тест сохранения и получения из кэша"""
        prompt = "Test prompt"
        result = "Test result"
        
        # Сохраняем в кэш
        await self.cache.set(prompt, result)
        
        # Получаем из кэша
        cached_result = await self.cache.get(prompt)
        
        assert cached_result == result
    
    @pytest.mark.asyncio
    async def test_cache_miss(self):
        """Тест промаха кэша"""
        result = await self.cache.get("non-existent prompt")
        assert result is None
    
    def test_generate_cache_key(self):
        """Тест генерации ключа кэша"""
        prompt1 = "Test prompt"
        prompt2 = "Test prompt"
        prompt3 = "Different prompt"
        
        key1 = self.cache._generate_cache_key(prompt1)
        key2 = self.cache._generate_cache_key(prompt2)
        key3 = self.cache._generate_cache_key(prompt3)
        
        # Одинаковые промпты должны давать одинаковые ключи
        assert key1 == key2
        
        # Разные промпты должны давать разные ключи
        assert key1 != key3
    
    def test_cache_stats(self):
        """Тест получения статистики кэша"""
        stats = self.cache.get_stats()
        
        assert 'enabled' in stats
        assert 'total_entries' in stats
        assert 'max_size' in stats
        assert stats['enabled'] == True


class TestEnhancedJobScorer:
    """Тесты для улучшенного скорера"""
    
    def setup_method(self):
        """Настройка перед каждым тестом"""
        # Мокаем семантический анализатор
        self.mock_semantic_analyzer = AsyncMock()
        self.mock_semantic_analyzer.calculate_semantic_score.return_value = 0.8
        self.mock_semantic_analyzer.analyze_multiple_jobs.return_value = []
        
        self.scorer = EnhancedJobScorer(self.mock_semantic_analyzer)
        
        # Тестовая вакансия
        self.test_job = JobData(
            id="test-1",
            title="Senior Python Developer",
            company="TechCorp",
            description="We are looking for a Senior Python Developer with Django experience",
            location="Remote",
            salary="$5000-7000",
            source_url="https://example.com/job/1",
            source_type="test",
            contact_info={'email': ['hr@techcorp.com']},
            tags=['python', 'django', 'remote'],
            score=0.0
        )
    
    @pytest.mark.asyncio
    async def test_score_single_job(self):
        """Тест оценки одной вакансии"""
        # Мокаем получение весов
        with patch.object(self.scorer, '_get_scoring_weights') as mock_weights:
            mock_weights.return_value = {
                'semantic_weight': 1.0,
                'min_semantic_score': 0.5
            }
            
            scored_job = await self.scorer.score_single_job(self.test_job)
            
            # Проверяем что скор был рассчитан
            assert scored_job.score > 0
            assert hasattr(scored_job, 'semantic_score')
            assert scored_job.semantic_score == 0.8
    
    @pytest.mark.asyncio 
    async def test_score_jobs_list(self):
        """Тест оценки списка вакансий"""
        jobs = [self.test_job]
        
        # Настраиваем мок анализатора
        self.mock_semantic_analyzer.analyze_multiple_jobs.return_value = jobs
        
        with patch.object(self.scorer, '_get_scoring_weights') as mock_weights:
            mock_weights.return_value = {
                'semantic_weight': 1.0,
                'min_semantic_score': 0.5
            }
            
            scored_jobs = await self.scorer.score_jobs(jobs)
            
            assert len(scored_jobs) == 1
            assert scored_jobs[0].score > 0
    
    def test_calculate_combined_score(self):
        """Тест расчета комбинированного скора"""
        weights = {
            'semantic_weight': 1.0,
            'min_semantic_score': 0.5
        }
        
        # Тест нормального комбинирования
        scorer = EnhancedJobScorer()
        combined = scorer._calculate_combined_score(0.7, 0.8, weights)
        expected = 0.8  # Только семантический скор
        assert abs(combined - expected) < 0.01
        
        # Тест штрафа за низкий семантический скор
        combined = scorer._calculate_combined_score(0.7, 0.2, weights)
        assert combined < 0.7  # Должен быть штраф
    
    def test_get_scoring_strategy(self):
        """Тест получения стратегии скоринга"""
        strategy = self.scorer.get_scoring_strategy()
        assert strategy == "Enhanced (Semantic Only)"
        
        # Тест без семантического анализатора
        scorer_no_semantic = EnhancedJobScorer(None)
        strategy = scorer_no_semantic.get_scoring_strategy()
        assert strategy == "Basic Only"


class TestIntegration:
    """Интеграционные тесты"""
    
    @pytest.mark.asyncio
    async def test_full_semantic_pipeline(self):
        """Тест полного пайплайна семантического анализа"""
        # Создаем временную директорию для конфигурации
        temp_dir = tempfile.mkdtemp()
        config_dir = Path(temp_dir)
        
        try:
            # Создаем файлы конфигурации
            resume_file = config_dir / "resume.txt"
            resume_file.write_text("Experienced Python developer with Django skills")
            
            preferences_file = config_dir / "user_preferences.yaml"
            preferences_data = {
                'focus_areas': ['Python development'],
                'technology_priorities': {'python': 1.0},
                'semantic_scoring': {'semantic_weight': 1.0}
            }
            preferences_file.write_text(yaml.dump(preferences_data))
            
            # Создаем компоненты
            resume_manager = ResumeManager(str(config_dir))
            
            # Проверяем загрузку данных
            resume_text = await resume_manager.get_resume_text()
            preferences = await resume_manager.get_user_preferences()
            
            assert "Python developer" in resume_text
            assert preferences.focus_areas == ['Python development']
            
            # Проверяем извлечение навыков
            skills = resume_manager.extract_key_skills()
            assert 'python' in [skill.lower() for skill in skills]
            
        finally:
            # Очистка
            import shutil
            shutil.rmtree(temp_dir)


# Фикстуры для pytest
@pytest.fixture
def sample_job_data():
    """Фикстура с примером данных вакансии"""
    return JobData(
        id="sample-job-1",
        title="Python Backend Developer", 
        company="Tech Startup",
        description="Looking for Python developer with FastAPI experience",
        location="Remote",
        salary="$4000-6000",
        source_url="https://example.com/job",
        source_type="test",
        contact_info={'telegram': ['@hr_contact']},
        tags=['python', 'fastapi', 'backend'],
        score=0.0
    )


@pytest.fixture
def mock_lm_studio_response():
    """Фикстура с мок-ответом от LM Studio"""
    return {
        'choices': [
            {
                'message': {
                    'content': '0.75'
                }
            }
        ]
    }


# Параметризованные тесты
@pytest.mark.parametrize("semantic_score,base_score,expected_range", [
    (0.8, 0.7, (0.7, 0.9)),  # Хорошие скоры
    (0.3, 0.8, (0.0, 0.5)),  # Низкий семантический скор
    (0.9, 0.5, (0.8, 1.0)),  # Высокий семантический скор
])
def test_score_combinations(semantic_score, base_score, expected_range):
    """Параметризованный тест комбинаций скоров"""
    scorer = EnhancedJobScorer()
    weights = {
        'semantic_weight': 1.0,
        'min_semantic_score': 0.5
    }
    
    combined = scorer._calculate_combined_score(base_score, semantic_score, weights)
    
    assert expected_range[0] <= combined <= expected_range[1]


if __name__ == "__main__":
    # Запуск тестов
    pytest.main([__file__, "-v"])
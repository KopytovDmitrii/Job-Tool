# Менеджер резюме и пользовательских предпочтений
import yaml
import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

@dataclass
class UserPreferences:
    """Пользовательские предпочтения для семантического анализа"""
    focus_areas: List[str] = field(default_factory=list)
    preferred_roles: List[str] = field(default_factory=list)
    technology_priorities: Dict[str, float] = field(default_factory=dict)
    management_focus: bool = False
    minimum_level: str = "middle"
    additional_keywords: List[str] = field(default_factory=list)
    negative_keywords: List[str] = field(default_factory=list)
    semantic_scoring: Dict[str, float] = field(default_factory=dict)

class ResumeManager:
    """Менеджер резюме и пользовательских предпочтений"""
    
    def __init__(self, config_dir: str = None):
        """
        Инициализация менеджера резюме
        
        Args:
            config_dir: Директория с конфигурационными файлами
        """
        if config_dir is None:
            config_dir = Path(__file__).parent.parent.parent / "config"
        
        self.config_dir = Path(config_dir)
        self.resume_file = self.config_dir / "resume.txt"
        self.preferences_file = self.config_dir / "user_preferences.yaml"
        
        # Кэшированные данные
        self._resume_text: Optional[str] = None
        self._user_preferences: Optional[UserPreferences] = None
        self._resume_last_modified: Optional[float] = None
        self._preferences_last_modified: Optional[float] = None
        
        logger.info(f"ResumeManager initialized with config dir: {self.config_dir}")
    
    async def get_resume_text(self, force_reload: bool = False) -> str:
        """
        Получает текст резюме
        
        Args:
            force_reload: Принудительная перезагрузка из файла
            
        Returns:
            Текст резюме
        """
        try:
            # Проверяем, нужно ли перезагружать
            if force_reload or self._should_reload_resume():
                await self._load_resume()
            
            return self._resume_text or ""
            
        except Exception as e:
            logger.error(f"Error getting resume text: {e}")
            return ""
    
    async def get_user_preferences(self, force_reload: bool = False) -> UserPreferences:
        """
        Получает пользовательские предпочтения
        
        Args:
            force_reload: Принудительная перезагрузка из файла
            
        Returns:
            Объект пользовательских предпочтений
        """
        try:
            # Проверяем, нужно ли перезагружать
            if force_reload or self._should_reload_preferences():
                await self._load_preferences()
            
            return self._user_preferences or UserPreferences()
            
        except Exception as e:
            logger.error(f"Error getting user preferences: {e}")
            return UserPreferences()
    
    async def save_resume(self, resume_text: str):
        """
        Сохраняет текст резюме
        
        Args:
            resume_text: Новый текст резюме
        """
        try:
            # Создаем директорию если нужно
            self.config_dir.mkdir(parents=True, exist_ok=True)
            
            # Сохраняем в файл
            with open(self.resume_file, 'w', encoding='utf-8') as f:
                f.write(resume_text)
            
            # Обновляем кэш
            self._resume_text = resume_text
            self._resume_last_modified = self.resume_file.stat().st_mtime
            
            logger.info("Resume text saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving resume: {e}")
            raise
    
    async def save_preferences(self, preferences: UserPreferences):
        """
        Сохраняет пользовательские предпочтения
        
        Args:
            preferences: Объект предпочтений для сохранения
        """
        try:
            # Создаем директорию если нужно
            self.config_dir.mkdir(parents=True, exist_ok=True)
            
            # Конвертируем в словарь
            preferences_dict = {
                'focus_areas': preferences.focus_areas,
                'preferred_roles': preferences.preferred_roles,
                'technology_priorities': preferences.technology_priorities,
                'management_focus': preferences.management_focus,
                'minimum_level': preferences.minimum_level,
                'additional_keywords': preferences.additional_keywords,
                'negative_keywords': preferences.negative_keywords,
                'semantic_scoring': preferences.semantic_scoring
            }
            
            # Сохраняем в YAML файл
            with open(self.preferences_file, 'w', encoding='utf-8') as f:
                yaml.dump(preferences_dict, f, default_flow_style=False, 
                         allow_unicode=True, indent=2)
            
            # Обновляем кэш
            self._user_preferences = preferences
            self._preferences_last_modified = self.preferences_file.stat().st_mtime
            
            logger.info("User preferences saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving preferences: {e}")
            raise
    
    def extract_key_skills(self, resume_text: str = None) -> List[str]:
        """
        Извлекает ключевые навыки из резюме
        
        Args:
            resume_text: Текст резюме (если None, использует загруженный)
            
        Returns:
            Список ключевых навыков
        """
        if resume_text is None:
            resume_text = self._resume_text or ""
        
        # Простое извлечение навыков на основе ключевых слов
        skills = []
        resume_lower = resume_text.lower()
        
        # Технические навыки
        tech_skills = [
            'python', 'django', 'fastapi', 'flask', 'postgresql', 'redis',
            'docker', 'kubernetes', 'aws', 'microservices', 'rest api',
            'graphql', 'react', 'typescript', 'nodejs', 'mongodb',
            'elasticsearch', 'rabbitmq', 'celery', 'nginx', 'linux'
        ]
        
        for skill in tech_skills:
            if skill in resume_lower:
                skills.append(skill)
        
        # Управленческие навыки
        management_skills = [
            'team lead', 'tech lead', 'management', 'leadership',
            'архитектура', 'code review', 'наставничество'
        ]
        
        for skill in management_skills:
            if skill in resume_lower:
                skills.append(skill)
        
        return list(set(skills))  # Убираем дубликаты
    
    def determine_experience_level(self, resume_text: str = None) -> str:
        """
        Определяет уровень опыта на основе резюме
        
        Args:
            resume_text: Текст резюме
            
        Returns:
            Уровень опыта (junior/middle/senior/lead)
        """
        if resume_text is None:
            resume_text = self._resume_text or ""
        
        resume_lower = resume_text.lower()
        
        # Ищем упоминания уровня
        if any(word in resume_lower for word in ['lead', 'cto', 'principal', 'architect']):
            return 'lead'
        elif any(word in resume_lower for word in ['senior', 'ведущий', '8 год', '7 год', '6 год']):
            return 'senior'
        elif any(word in resume_lower for word in ['middle', '4 год', '5 год', '3 год']):
            return 'middle'
        else:
            return 'junior'
    
    def get_priority_score_for_technology(self, technology: str) -> float:
        """
        Получает приоритетный скор для технологии
        
        Args:
            technology: Название технологии
            
        Returns:
            Скор приоритета (0.0-1.0)
        """
        if self._user_preferences and self._user_preferences.technology_priorities:
            return self._user_preferences.technology_priorities.get(technology.lower(), 0.5)
        return 0.5
    
    def is_preferred_role(self, job_title: str) -> bool:
        """
        Проверяет, является ли роль предпочитаемой
        
        Args:
            job_title: Название вакансии
            
        Returns:
            True если роль предпочитаема
        """
        if not self._user_preferences or not self._user_preferences.preferred_roles:
            return False
        
        job_title_lower = job_title.lower()
        return any(
            role.lower() in job_title_lower 
            for role in self._user_preferences.preferred_roles
        )
    
    def get_semantic_weights(self) -> Dict[str, float]:
        """
        Получает веса для семантического скоринга
        
        Returns:
            Словарь с весами
        """
        if self._user_preferences and self._user_preferences.semantic_scoring:
            return self._user_preferences.semantic_scoring
        
        # Дефолтные веса
        return {
            'semantic_weight': 0.6,
            'min_semantic_score': 0.4
        }
    
    async def _load_resume(self):
        """Загружает резюме из файла"""
        try:
            if self.resume_file.exists():
                with open(self.resume_file, 'r', encoding='utf-8') as f:
                    self._resume_text = f.read().strip()
                
                self._resume_last_modified = self.resume_file.stat().st_mtime
                logger.info("Resume loaded successfully")
            else:
                logger.warning(f"Resume file not found: {self.resume_file}")
                self._resume_text = ""
                
        except Exception as e:
            logger.error(f"Error loading resume: {e}")
            self._resume_text = ""
    
    async def _load_preferences(self):
        """Загружает предпочтения из файла"""
        try:
            if self.preferences_file.exists():
                with open(self.preferences_file, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f)
                
                # Создаем объект предпочтений
                self._user_preferences = UserPreferences(
                    focus_areas=data.get('focus_areas', []),
                    preferred_roles=data.get('preferred_roles', []),
                    technology_priorities=data.get('technology_priorities', {}),
                    management_focus=data.get('management_focus', False),
                    minimum_level=data.get('minimum_level', 'middle'),
                    additional_keywords=data.get('additional_keywords', []),
                    negative_keywords=data.get('negative_keywords', []),
                    semantic_scoring=data.get('semantic_scoring', {})
                )
                
                self._preferences_last_modified = self.preferences_file.stat().st_mtime
                logger.info("User preferences loaded successfully")
            else:
                logger.warning(f"Preferences file not found: {self.preferences_file}")
                self._user_preferences = UserPreferences()
                
        except Exception as e:
            logger.error(f"Error loading preferences: {e}")
            self._user_preferences = UserPreferences()
    
    def _should_reload_resume(self) -> bool:
        """Проверяет, нужно ли перезагружать резюме"""
        if self._resume_text is None:
            return True
        
        if not self.resume_file.exists():
            return False
        
        try:
            current_mtime = self.resume_file.stat().st_mtime
            return current_mtime != self._resume_last_modified
        except:
            return True
    
    def _should_reload_preferences(self) -> bool:
        """Проверяет, нужно ли перезагружать предпочтения"""
        if self._user_preferences is None:
            return True
        
        if not self.preferences_file.exists():
            return False
        
        try:
            current_mtime = self.preferences_file.stat().st_mtime
            return current_mtime != self._preferences_last_modified
        except:
            return True
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Возвращает сводную информацию о резюме и предпочтениях
        
        Returns:
            Словарь с информацией
        """
        resume_text = self._resume_text or ""
        preferences = self._user_preferences or UserPreferences()
        
        return {
            'resume_loaded': bool(self._resume_text),
            'resume_length': len(resume_text),
            'preferences_loaded': bool(self._user_preferences),
            'key_skills': self.extract_key_skills(resume_text),
            'experience_level': self.determine_experience_level(resume_text),
            'focus_areas_count': len(preferences.focus_areas),
            'preferred_roles_count': len(preferences.preferred_roles),
            'technology_priorities_count': len(preferences.technology_priorities),
            'management_focus': preferences.management_focus,
            'semantic_weights': self.get_semantic_weights(),
            'resume_file_exists': self.resume_file.exists(),
            'preferences_file_exists': self.preferences_file.exists()
        }
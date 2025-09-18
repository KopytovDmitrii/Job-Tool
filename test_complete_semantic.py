# Test script to debug the complete semantic analysis pipeline
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Set debug semantic flag to see detailed logs
os.environ['DEBUG_SEMANTIC'] = 'true'

from loguru import logger
import sys
import logging

# Configure logging to show in console with DEBUG level
logger.remove()
logger.add(
    sys.stdout,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name} | {function}:{line} | {message}",
    level="DEBUG",
    colorize=True
)

# Also configure the standard logging to show debug messages
logging.basicConfig(level=logging.DEBUG)

from processors.filtering.semantic import SemanticFilter
from processors.scoring import SemanticScorer
from processors.resume_manager import ResumeManager
from storage.models import JobData

async def test_complete_semantic_pipeline():
    """Test the complete semantic analysis pipeline"""
    print("\n" + "="*80)
    print("TESTING COMPLETE SEMANTIC ANALYSIS PIPELINE")
    print("="*80)
    
    try:
        # Initialize semantic scorer
        print("\n1. Initializing semantic scorer...")
        semantic_scorer = SemanticScorer()
        await semantic_scorer._ensure_initialized()
        print("✓ Semantic scorer initialized")
        
        # Initialize semantic filter
        print("\n2. Initializing semantic filter...")
        semantic_filter = SemanticFilter()
        await semantic_filter._ensure_initialized()
        print("✓ Semantic filter initialized")
        
        # Check user preferences
        print("\n3. Checking user preferences...")
        resume_manager = ResumeManager()
        user_preferences = await resume_manager.get_user_preferences()
        print(f"Preferred roles: {user_preferences.preferred_roles}")
        print(f"Focus areas: {user_preferences.focus_areas}")
        print(f"Min semantic score: {user_preferences.semantic_scoring.get('min_semantic_score', 0.5)}")
        print(f"Negative keywords: {user_preferences.negative_keywords}")
        
        # Create a test job without negative keywords
        print("\n4. Creating test job without negative keywords...")
        test_job = JobData(
            id="test_job_001",
            title="Tech Lead Front-end Developer",
            company="Tech Innovations Inc.",
            description="""We are looking for a Tech Lead Front-end Developer to join our team. 
            The candidate should have extensive experience with modern JavaScript frameworks, 
            state management, component architecture, and performance optimization. 
            Knowledge of TypeScript is required.
            
            Responsibilities:
            - Lead frontend development team
            - Develop and maintain frontend applications using React and Vue.js
            - Collaborate with UX/UI designers to implement responsive interfaces
            - Optimize applications for maximum speed and scalability
            - Participate in code reviews and contribute to best practices
            - Technical management and mentoring developers
            
            Requirements:
            - Several years of experience in frontend development
            - Strong proficiency in React and Vue.js
            - Experience with TypeScript
            - Knowledge of state management libraries (Redux, Vuex)
            - Familiarity with build tools (Webpack, Vite)
            - Experience with testing frameworks (Jest, Vitest)
            - Technical leadership experience
            
            Contact: careers@techinnovations.com
            Salary: 150,000 - 200,000 RUB/year
            Location: Remote
            
            Keywords: Tech Lead, Front-end architecture, Technical management""",
            location="Remote",
            salary="150,000 - 200,000 RUB/year",
            source_url="https://test-job-board.com/job/001",
            source_type="test",
            contact_info={"email": ["careers@techinnovations.com"]},
            tags=["React", "Vue.js", "TypeScript", "Frontend", "JavaScript", "Tech Lead"],
            score=0.0,
            semantic_score=0.0,
            semantic_details=None,
            created_at=None,
            processed_at=None
        )
        print(f"✓ Created test job: {test_job.title}")
        
        # Enable debug mode for both components
        semantic_scorer.debug_semantic = True
        semantic_filter.debug_semantic = True
        
        # Score the job
        print("\n5. Scoring job with semantic analysis...")
        print("-" * 50)
        
        scored_job = await semantic_scorer.score_single_job(test_job)
        
        print("-" * 50)
        print(f"   Job title: {scored_job.title}")
        print(f"   Job score: {scored_job.score}")
        print(f"   Job semantic_score: {getattr(scored_job, 'semantic_score', 'N/A')}")
        
        # Test the filter
        print("\n6. Testing semantic filter...")
        print("-" * 50)
        
        result = await semantic_filter._job_passes_semantic_filter(scored_job, user_preferences)
        
        print("-" * 50)
        print("\n7. Results:")
        print(f"   Job passes filter: {result}")
        print(f"   Final job score: {scored_job.score}")
        print(f"   Final job semantic_score: {getattr(scored_job, 'semantic_score', 'N/A')}")
        
        print("\n" + "="*80)
        print("TEST COMPLETED SUCCESSFULLY")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Error during test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_complete_semantic_pipeline())
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Set debug semantic flag
os.environ['DEBUG_SEMANTIC'] = 'true'

from loguru import logger
import sys

# Configure logging to show in console
logger.remove()
logger.add(
    sys.stdout,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name} | {function}:{line} | {message}",
    level="DEBUG",
    colorize=True
)

from processors.semantic.core import SemanticAnalyzer
from storage.models import JobData

async def test_semantic_analysis():
    try:
        print("\n=== Testing Semantic Analysis with Detailed Logging ===\n")
        
        sa = SemanticAnalyzer()
        await sa.initialize()
        print("✓ Semantic analyzer initialized")
        
        # Create a test job with correct parameters
        job = JobData(
            id="test_001",
            title="Senior Frontend Developer",
            company="Tech Corp",
            description="We are looking for a Senior Frontend Developer with experience in Vue.js, React, and modern JavaScript frameworks. Candidate should have experience with state management, component architecture, and performance optimization.",
            location="Remote",
            salary="Competitive",
            source_url="",
            source_type="test",
            contact_info=None,
            tags=["Vue.js", "React", "JavaScript", "Frontend"],
            score=0.0,
            semantic_score=0.0,
            semantic_details=None,
            created_at=None,
            processed_at=None
        )
        
        print(f"Analyzing job: {job.title}")
        print(f"Job description: {job.description[:100]}...")
        
        # Analyze the job
        analyzed_job = await sa.calculate_semantic_score(job)
        
        print(f"\n✓ Analysis complete!")
        print(f"Semantic score: {analyzed_job.semantic_score}")
        print(f"Final score: {analyzed_job.score}")
        
        await sa.close()
        return 'Done'
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 'Error'

if __name__ == "__main__":
    result = asyncio.run(test_semantic_analysis())
    print(f"\nTest result: {result}")
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from storage.database import DatabaseManager
from storage.models import JobData
from datetime import datetime

async def test_database_fix():
    """Test that the database fix works correctly"""
    try:
        # Initialize database manager
        db_manager = DatabaseManager("sqlite+aiosqlite:///data/jobs.db")
        await db_manager.initialize()
        
        # Create a test job with semantic fields
        test_job = JobData(
            id="test-job-001",
            title="Python Developer",
            company="Test Company",
            description="Looking for a Python developer with experience in Django and Flask",
            location="Remote",
            salary="$100,000 - $150,000",
            source_url="https://test-source.com/job-001",
            source_type="web_scraping",
            contact_info={"email": ["hr@testcompany.com"]},
            tags=["python", "django", "flask", "remote"],
            score=8.5,
            semantic_score=9.2,
            semantic_details={"experience_match": 0.9, "skill_match": 0.85},
            created_at=datetime.now(),
            processed_at=datetime.now()
        )
        
        # Try to save the job
        result = await db_manager.save_job(test_job)
        print(f"Job save result: {result}")
        
        if result:
            print("✅ Database fix is working correctly!")
        else:
            print("❌ Failed to save job")
        
        # Close database connection
        await db_manager.close()
        
    except Exception as e:
        print(f"❌ Error during test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_database_fix())
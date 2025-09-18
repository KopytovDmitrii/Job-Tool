# Test script to demonstrate detailed logging in the job processing pipeline
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Set debug semantic flag to see detailed logs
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

from processors.job_processor import JobProcessor
from storage.database import DatabaseManager

async def test_job_processing_pipeline():
    """Test the complete job processing pipeline with detailed logging"""
    print("\n" + "="*80)
    print("TESTING JOB PROCESSING PIPELINE WITH DETAILED LOGGING")
    print("="*80)
    
    try:
        # Initialize database
        print("\n1. Initializing database...")
        db_manager = DatabaseManager("sqlite+aiosqlite:///data/jobs.db")
        await db_manager.initialize()
        print("✓ Database initialized")
        
        # Initialize job processor
        print("\n2. Initializing job processor...")
        job_processor = JobProcessor(db_manager)
        print("✓ Job processor initialized")
        
        # Create test data that matches user preferences
        print("\n3. Creating test data that matches user preferences...")
        test_telegram_messages = [
            {
                'id': 'test_msg_001',
                'text': """Senior Front-end Developer - Tech Lead Position
                
                We are looking for a Senior Front-end Developer to join our team as a Tech Lead. 
                The candidate should have extensive experience with modern JavaScript frameworks, 
                state management, component architecture, and performance optimization. 
                Knowledge of TypeScript is required.
                
                Responsibilities:
                - Lead frontend development team
                - Develop and maintain frontend applications using React and Vue.js
                - Collaborate with UX/UI designers to implement responsive interfaces
                - Optimize applications for maximum speed and scalability
                - Participate in code reviews and contribute to best practices
                - Technical management and mentoring junior developers
                
                Requirements:
                - 5+ years of experience in frontend development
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
                'date': '2025-09-10',
                'sender': 'Tech Innovations Inc.',
                'url': 'https://test-job-board.com/job/001'
            }
        ]
        print(f"✓ Created test telegram message with preferred keywords")
        
        # Process the job through the pipeline
        print("\n4. Processing job through pipeline...")
        print("-" * 50)
        
        # This will trigger all the detailed logging
        result = await job_processor.process_jobs_pipeline(
            telegram_messages=test_telegram_messages
        )
        
        print("-" * 50)
        print("\n5. Results:")
        print(f"   Collected: {result.get('collected', 0)}")
        print(f"   Filtered: {result.get('filtered', 0)}")
        print(f"   Saved: {result.get('saved', 0)}")
        
        print("\n" + "="*80)
        print("TEST COMPLETED SUCCESSFULLY")
        print("="*80)
        
    except Exception as e:
        print(f"\n❌ Error during test: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Clean up
        print("\n6. Cleaning up...")

if __name__ == "__main__":
    asyncio.run(test_job_processing_pipeline())
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Set up basic logging
import logging
logging.basicConfig(level=logging.DEBUG)

async def test_pipeline():
    """Test pipeline functionality"""
    print("=== Testing Pipeline ===")
    
    # Import after logging setup
    from storage.database import DatabaseManager
    from processors.job_processor import JobProcessor
    
    try:
        # Initialize database manager
        db_manager = DatabaseManager("sqlite+aiosqlite:///data/jobs.db")
        await db_manager.initialize()
        print("Database manager initialized")
        
        # Initialize job processor
        job_processor = JobProcessor(db_manager)
        print("Job processor initialized")
        
        # Test the pipeline method
        print("Testing process_jobs_pipeline method...")
        method_exists = hasattr(job_processor, 'process_jobs_pipeline')
        print(f"Method exists: {method_exists}")
        
        if method_exists:
            # Try to call it with no arguments
            result = await job_processor.process_jobs_pipeline()
            print(f"Method call successful: {result}")
        else:
            print("Available methods:")
            for attr in dir(job_processor):
                if not attr.startswith('_'):
                    print(f"  {attr}")
        
        # Close database
        await db_manager.close()
        print("Test completed successfully")
        
    except Exception as e:
        print(f"Error in test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_pipeline())
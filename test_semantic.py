import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from processors.semantic.core import SemanticAnalyzer

async def test_semantic_analyzer():
    try:
        print("Initializing SemanticAnalyzer...")
        sa = SemanticAnalyzer()
        await sa.initialize()
        print("Semantic analyzer initialized successfully")
        
        analytics = sa.get_analytics()
        print(f"Analytics: {analytics}")
        
        # Check if resume is loaded
        if hasattr(sa, '_resume_text') and sa._resume_text:
            print(f"Resume loaded successfully, length: {len(sa._resume_text)}")
        else:
            print("Resume not loaded")
            
        await sa.close()
        return 'Done'
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 'Error'

if __name__ == "__main__":
    result = asyncio.run(test_semantic_analyzer())
    print(result)
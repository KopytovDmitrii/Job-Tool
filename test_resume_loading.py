import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from processors.resume_manager import ResumeManager
from processors.semantic.core import SemanticAnalyzer

async def test_resume_loading():
    """Test resume loading in actual application context"""
    print("Testing resume loading...")
    
    # Test ResumeManager directly
    print("\n1. Testing ResumeManager:")
    resume_manager = ResumeManager()
    print(f"Config directory: {resume_manager.config_dir}")
    print(f"Resume file path: {resume_manager.resume_file}")
    print(f"Resume file exists: {resume_manager.resume_file.exists()}")
    
    resume_text = await resume_manager.get_resume_text()
    print(f"Resume text loaded: {bool(resume_text)}")
    print(f"Resume text length: {len(resume_text)}")
    if resume_text:
        print(f"First 100 chars: {resume_text[:100]}")
    
    # Test SemanticAnalyzer
    print("\n2. Testing SemanticAnalyzer:")
    try:
        async with SemanticAnalyzer() as analyzer:
            print("SemanticAnalyzer initialized successfully")
            print(f"Resume text in analyzer: {bool(analyzer._resume_text)}")
            print(f"Resume text length in analyzer: {len(analyzer._resume_text) if analyzer._resume_text else 0}")
            
            if analyzer._resume_text:
                print(f"First 100 chars in analyzer: {analyzer._resume_text[:100]}")
            else:
                print("No resume text in analyzer!")
                
            # Check analytics
            analytics = analyzer.get_analytics()
            print(f"Analytics resume loaded: {analytics.get('semantic_analyzer', {}).get('resume_loaded', False)}")
            print(f"Resume summary loaded: {analytics.get('resume_summary', {}).get('resume_loaded', False)}")
            print(f"Resume file exists according to summary: {analytics.get('resume_summary', {}).get('resume_file_exists', False)}")
            
    except Exception as e:
        print(f"Error with SemanticAnalyzer: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_resume_loading())
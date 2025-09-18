import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_resume_path():
    """Test resume file path resolution"""
    # Calculate the path the ResumeManager would use
    resume_manager_path = Path(__file__).parent / "src" / "processors" / "resume_manager.py"
    print(f"ResumeManager file path: {resume_manager_path}")
    
    # Calculate config directory as ResumeManager does
    config_dir = Path(__file__).parent / "config"
    print(f"Config directory: {config_dir}")
    
    # Check if config directory exists
    print(f"Config directory exists: {config_dir.exists()}")
    
    # Check resume file path
    resume_file = config_dir / "resume.txt"
    print(f"Resume file path: {resume_file}")
    print(f"Resume file exists: {resume_file.exists()}")
    
    if resume_file.exists():
        try:
            with open(resume_file, 'r', encoding='utf-8') as f:
                content = f.read()
                print(f"Resume file size: {len(content)} characters")
                print(f"First 100 chars: {content[:100]}")
        except Exception as e:
            print(f"Error reading resume file: {e}")
    else:
        print("Resume file not found!")
        # List contents of config directory
        if config_dir.exists():
            print("Contents of config directory:")
            for item in config_dir.iterdir():
                print(f"  {item.name}")

if __name__ == "__main__":
    test_resume_path()
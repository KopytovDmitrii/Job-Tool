import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_resume_simple():
    """Simple test for resume file access"""
    # Test the exact path resolution used by ResumeManager
    config_dir = Path(__file__).parent / "config"
    resume_file = config_dir / "resume.txt"
    
    print(f"Script location: {__file__}")
    print(f"Config directory: {config_dir}")
    print(f"Config directory exists: {config_dir.exists()}")
    print(f"Resume file path: {resume_file}")
    print(f"Resume file exists: {resume_file.exists()}")
    
    if resume_file.exists():
        try:
            with open(resume_file, 'r', encoding='utf-8') as f:
                content = f.read()
                print(f"Resume content length: {len(content)}")
                print("Resume file can be read successfully!")
                return True
        except Exception as e:
            print(f"Error reading resume file: {e}")
            return False
    else:
        print("Resume file does not exist!")
        # List contents of config directory
        if config_dir.exists():
            print("Contents of config directory:")
            for item in config_dir.iterdir():
                print(f"  {item.name}")
        return False

if __name__ == "__main__":
    test_resume_simple()
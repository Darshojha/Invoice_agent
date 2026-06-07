"""Verify project installation and setup."""
import os
import sys
from pathlib import Path

def check_python_version():
    """Check Python version."""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 9):
        print("❌ Python 3.9+ required")
        return False
    print(f"✅ Python {version.major}.{version.minor}.{version.micro}")
    return True

def check_dependencies():
    """Check installed dependencies."""
    required = [
        'fastapi', 'uvicorn', 'openai', 'pydantic',
        'pdfplumber', 'pytesseract', 'pillow', 'pandas',
        'requests', 'tenacity', 'python_dotenv'
    ]
    
    missing = []
    for package in required:
        try:
            __import__(package.replace('-', '_'))
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package}")
            missing.append(package)
    
    return len(missing) == 0

def check_env_file():
    """Check .env file exists."""
    if Path('.env').exists():
        print("✅ .env file exists")
        with open('.env') as f:
            content = f.read()
            if 'OPENAI_API_KEY' in content and content.split('OPENAI_API_KEY=')[1].strip():
                print("✅ OPENAI_API_KEY is set")
                return True
            else:
                print("⚠️  OPENAI_API_KEY not configured in .env")
                return False
    else:
        print("❌ .env file missing (copy from .env.example)")
        return False

def check_project_structure():
    """Check project structure."""
    required_dirs = [
        'app', 'app/agents', 'app/schemas', 'app/services',
        'app/utils', 'tests', 'logs'
    ]
    
    required_files = [
        'app/main.py',
        'requirements.txt',
        'README.md',
        'pytest.ini'
    ]
    
    for directory in required_dirs:
        if Path(directory).exists():
            print(f"✅ {directory}/")
        else:
            print(f"❌ {directory}/ missing")
            return False
    
    for file in required_files:
        if Path(file).exists():
            print(f"✅ {file}")
        else:
            print(f"❌ {file} missing")
            return False
    
    return True

def check_openai_api():
    """Check OpenAI API connectivity."""
    try:
        import openai
        if os.getenv('OPENAI_API_KEY'):
            openai.api_key = os.getenv('OPENAI_API_KEY')
            # Try to list models (lightweight check)
            models = openai.Model.list()
            print("✅ OpenAI API connectivity verified")
            return True
        else:
            print("⚠️  OPENAI_API_KEY not set in environment")
            return False
    except Exception as e:
        print(f"❌ OpenAI API error: {str(e)}")
        return False

def main():
    """Run all checks."""
    print("\n" + "="*50)
    print("Invoice Intelligence Agent - Setup Verification")
    print("="*50 + "\n")
    
    checks = [
        ("Python Version", check_python_version),
        ("Project Structure", check_project_structure),
        ("Dependencies", check_dependencies),
        ("Environment Configuration", check_env_file),
        ("OpenAI API", check_openai_api),
    ]
    
    results = []
    for name, check_func in checks:
        print(f"\n{name}:")
        print("-" * 30)
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"❌ Check failed: {str(e)}")
            results.append((name, False))
    
    print("\n" + "="*50)
    print("Summary:")
    print("="*50)
    
    for name, result in results:
        status = "✅ Pass" if result else "❌ Fail"
        print(f"{status} - {name}")
    
    all_passed = all(result for _, result in results)
    
    print("\n" + "="*50)
    if all_passed:
        print("✅ All checks passed! Ready to start:")
        print("   python run.py")
        print("   Then visit: http://localhost:8000/docs")
    else:
        print("❌ Some checks failed. Please fix issues above.")
        print("\nCommon fixes:")
        print("1. Copy .env.example to .env: cp .env.example .env")
        print("2. Install dependencies: pip install -r requirements.txt")
        print("3. Add OPENAI_API_KEY to .env")
        sys.exit(1)
    print("="*50 + "\n")

if __name__ == "__main__":
    main()

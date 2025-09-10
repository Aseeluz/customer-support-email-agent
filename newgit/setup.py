#!/usr/bin/env python3
"""
Setup script for Customer Support Email Agent
"""

import os
import sys
import subprocess
from pathlib import Path

def run_command(command, description):
    """Run a command and handle errors"""
    print(f"🔄 {description}...")
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed: {e.stderr}")
        return False

def check_python_version():
    """Check if Python version is 3.8+"""
    if sys.version_info < (3, 8):
        print("❌ Python 3.8 or higher is required")
        return False
    print(f"✅ Python {sys.version.split()[0]} detected")
    return True

def check_postgresql():
    """Check if PostgreSQL is available"""
    try:
        result = subprocess.run(["psql", "--version"], capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ PostgreSQL detected: {result.stdout.strip()}")
            return True
    except FileNotFoundError:
        pass
    
    print("❌ PostgreSQL not found. Please install PostgreSQL 12+")
    return False

def create_env_file():
    """Create .env file from template"""
    env_file = Path(".env")
    if env_file.exists():
        print("✅ .env file already exists")
        return True
    
    env_content = """# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/customer_support

# Gmail API Configuration
GMAIL_CLIENT_ID=your_gmail_client_id
GMAIL_CLIENT_SECRET=your_gmail_client_secret
GMAIL_REDIRECT_URI=http://localhost:8000/auth/callback

# OpenAI Configuration
OPENAI_API_KEY=your_openai_api_key

# Application Configuration
SECRET_KEY=your_secret_key_here
DEBUG=True
"""
    
    try:
        with open(env_file, 'w') as f:
            f.write(env_content)
        print("✅ .env file created. Please update with your actual values.")
        return True
    except Exception as e:
        print(f"❌ Failed to create .env file: {e}")
        return False

def install_dependencies():
    """Install Python dependencies"""
    return run_command("pip install -r requirements.txt", "Installing Python dependencies")

def create_directories():
    """Create necessary directories"""
    directories = ["static", "templates", "chroma_db"]
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
    print("✅ Created necessary directories")
    return True

def setup_database():
    """Initialize database tables"""
    try:
        from database import create_tables
        create_tables()
        print("✅ Database tables created")
        return True
    except Exception as e:
        print(f"❌ Failed to create database tables: {e}")
        print("Please ensure PostgreSQL is running and DATABASE_URL is correct in .env")
        return False

def main():
    """Main setup function"""
    print("🚀 Setting up Customer Support Email Agent...")
    print("=" * 50)
    
    # Check prerequisites
    if not check_python_version():
        sys.exit(1)
    
    if not check_postgresql():
        print("⚠️  PostgreSQL not found. Please install it before continuing.")
        print("   Visit: https://www.postgresql.org/download/")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # Setup steps
    steps = [
        ("Creating directories", create_directories),
        ("Creating .env file", create_env_file),
        ("Installing dependencies", install_dependencies),
        ("Setting up database", setup_database),
    ]
    
    failed_steps = []
    for description, func in steps:
        if not func():
            failed_steps.append(description)
    
    print("\n" + "=" * 50)
    if failed_steps:
        print("❌ Setup completed with errors:")
        for step in failed_steps:
            print(f"   - {step}")
        print("\nPlease fix the errors above and run setup again.")
        sys.exit(1)
    else:
        print("🎉 Setup completed successfully!")
        print("\nNext steps:")
        print("1. Update .env file with your actual API keys and database credentials")
        print("2. Set up Gmail API credentials in Google Cloud Console")
        print("3. Run: python main.py")
        print("4. Open: http://localhost:8000")

if __name__ == "__main__":
    main()

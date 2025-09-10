# Demo configuration - works without external APIs
import os

class DemoConfig:
    # Database
    DATABASE_URL = "sqlite:///./customer_support.db"
    
    # Gmail API (Demo mode - will show setup instructions)
    GMAIL_CLIENT_ID = "demo_client_id"
    GMAIL_CLIENT_SECRET = "demo_client_secret"
    GMAIL_REDIRECT_URI = "http://localhost:8000/auth/callback"
    
    # OpenAI (Demo mode - will use fallback categorization)
    OPENAI_API_KEY = "demo_api_key"
    
    # Application
    SECRET_KEY = "demo-secret-key-for-testing"
    DEBUG = True
    
    # Demo mode flag
    DEMO_MODE = True

# Local configuration file - copy this to .env when ready
# Database Configuration (SQLite for easy setup)
DATABASE_URL=sqlite:///./customer_support.db

# Gmail API Configuration (You'll need to set these up)
GMAIL_CLIENT_ID=your_gmail_client_id_here
GMAIL_CLIENT_SECRET=your_gmail_client_secret_here
GMAIL_REDIRECT_URI=http://localhost:8000/auth/callback

# OpenAI Configuration (You'll need to set this up)
OPENAI_API_KEY=your_openai_api_key_here

# Application Configuration
SECRET_KEY=your-secret-key-change-this-in-production
DEBUG=True

# Customer Support Email Agent

An AI-powered customer support email agent that automatically processes incoming emails, categorizes them, and provides intelligent responses using RAG (Retrieval-Augmented Generation) technology.

## Features

###  AI-Powered Email Processing
- **Automatic Email Categorization**: Uses OpenAI GPT to categorize emails into Questions, Refunds, or Other
- **RAG System**: Retrieval-Augmented Generation for intelligent question answering
- **Smart Refund Processing**: Automated refund request handling with order validation
- **Importance Assessment**: Automatically assesses email importance levels

###  Gmail Integration
- **OAuth2 Authentication**: Secure Gmail account connection
- **Multiple Account Support**: Connect and manage multiple Gmail accounts
- **Real-time Processing**: Continuously monitors for new emails
- **Automated Responses**: Sends intelligent responses based on email category

###  Database Management
- **PostgreSQL Integration**: Robust data storage and management
- **Order Tracking**: Complete order management system
- **Refund Requests**: Detailed refund request tracking
- **Knowledge Base**: Expandable Q&A knowledge base

###  Email Categories

#### 1. Questions
- Uses RAG system to find relevant answers from knowledge base
- If no suitable answer found, saves as unhandled with high importance
- Sends automated responses for common questions

#### 2. Refunds
- Validates order IDs against database
- Handles missing order ID scenarios
- Tracks repeat invalid order ID requests
- Processes valid refunds automatically

#### 3. Other/Non-sense Emails
- Saves to unhandled emails table
- Assesses importance level (low, medium, high)
- Categorizes for manual review

## Tech Stack

- **Backend**: Python, FastAPI
- **Database**: PostgreSQL
- **AI/ML**: OpenAI GPT-3.5-turbo, ChromaDB
- **Email**: Gmail API
- **Frontend**: HTML, Bootstrap, JavaScript
- **Authentication**: OAuth2

## 🎯 **Numeo.AI Task Submission**

This project implements a complete **Customer Support Email Agent** as requested in the Numeo.AI task requirements:

✅ **Gmail Account Connection** - OAuth2 integration for secure account management  
✅ **Email Categorization** - AI-powered classification into Questions, Refunds, and Other  
✅ **RAG System** - Retrieval-Augmented Generation for intelligent question answering  
✅ **Refund Processing** - Automated order validation and refund request handling  
✅ **Database Integration** - Complete PostgreSQL schema for all requirements  
✅ **Real-time Processing** - Continuous email monitoring and automated responses  

**Live Demo**: The application is fully functional and ready for testing.

## 🚀 **Quick Start (5 minutes)**

```bash
# 1. Clone and install
git clone <your-repo-url>
cd customer-support-agent
pip install -r requirements.txt

# 2. Set up environment
cp .env.example .env
# Edit .env with your API keys

# 3. Run the application
python main.py

# 4. Open browser
# Go to: http://localhost:8000
```

## Installation

### Prerequisites

1. **Python 3.8+**
2. **SQLite** (included with Python) or **PostgreSQL 12+**
3. **Gmail API Credentials**
4. **OpenAI API Key**

### Setup Instructions

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd customer-support-agent
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up PostgreSQL database**
   ```sql
   CREATE DATABASE customer_support;
   CREATE USER support_user WITH PASSWORD 'your_password';
   GRANT ALL PRIVILEGES ON DATABASE customer_support TO support_user;
   ```

4. **Configure environment variables**
   Create a `.env` file in the root directory:
   ```env
   # Database Configuration
   DATABASE_URL=postgresql://support_user:your_password@localhost:5432/customer_support

   # Gmail API Configuration
   GMAIL_CLIENT_ID=your_gmail_client_id
   GMAIL_CLIENT_SECRET=your_gmail_client_secret
   GMAIL_REDIRECT_URI=http://localhost:8000/auth/callback

   # OpenAI Configuration
   OPENAI_API_KEY=your_openai_api_key

   # Application Configuration
   SECRET_KEY=your_secret_key_here
   DEBUG=True
   ```

5. **Set up Gmail API**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project or select existing one
   - Enable Gmail API
   - Create OAuth2 credentials
   - Add `http://localhost:8000/auth/callback` to authorized redirect URIs

6. **Initialize the database**
   ```bash
   python -c "from database import create_tables; create_tables()"
   ```

7. **Run the application**
   ```bash
   python main.py
   ```

8. **Access the application**
   Open your browser and go to `http://localhost:8000`

## Usage

### 1. Connect Gmail Account
- Click "Connect Gmail Account" button
- Complete OAuth2 authentication
- Account will be automatically monitored for emails

### 2. Add Knowledge Base Content
- Use the "Add Knowledge" form to expand the Q&A database
- Categorize entries for better organization
- System will use this information to answer customer questions

### 3. Create Test Orders
- Use the "Create Test Order" form to add sample orders
- These orders can be used for testing refund requests
- Orders are stored in PostgreSQL for validation

### 4. Monitor System
- Dashboard shows real-time statistics
- View connected Gmail accounts
- Monitor email processing status

## API Endpoints

### Authentication
- `GET /auth/gmail` - Initiate Gmail OAuth flow
- `GET /auth/callback` - Handle OAuth callback

### Account Management
- `GET /api/accounts` - Get connected Gmail accounts
- `DELETE /api/accounts/{id}` - Disconnect Gmail account

### Statistics
- `GET /api/stats` - Get system statistics

### Knowledge Base
- `POST /api/knowledge` - Add new knowledge entry

### Orders
- `GET /api/orders` - Get all orders
- `POST /api/orders` - Create new order

## Database Schema

### Orders Table
```sql
CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    order_id VARCHAR(100) UNIQUE NOT NULL,
    customer_email VARCHAR(255) NOT NULL,
    amount FLOAT NOT NULL,
    status VARCHAR(50) DEFAULT 'active',
    refund_requested BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Unhandled Emails Table
```sql
CREATE TABLE unhandled_emails (
    id SERIAL PRIMARY KEY,
    email_id VARCHAR(255) UNIQUE NOT NULL,
    sender_email VARCHAR(255) NOT NULL,
    subject VARCHAR(500) NOT NULL,
    content TEXT NOT NULL,
    importance_level VARCHAR(20) DEFAULT 'medium',
    category VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Refund Requests Table
```sql
CREATE TABLE refund_requests (
    id SERIAL PRIMARY KEY,
    email_id VARCHAR(255) NOT NULL,
    sender_email VARCHAR(255) NOT NULL,
    order_id VARCHAR(100),
    status VARCHAR(50) DEFAULT 'pending',
    attempts INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Email Processing Flow

1. **Email Reception**: System continuously monitors connected Gmail accounts
2. **Categorization**: AI categorizes emails into Questions, Refunds, or Other
3. **Processing**:
   - **Questions**: RAG system searches knowledge base and provides answers
   - **Refunds**: Validates order IDs and processes refund requests
   - **Other**: Saves to unhandled emails with importance assessment
4. **Response**: Sends appropriate automated responses
5. **Tracking**: Updates database with processing results

## Configuration

### Email Processing Settings
- **Check Interval**: 30 seconds (configurable in `main.py`)
- **Max Emails per Check**: 5 emails per account
- **Confidence Threshold**: 0.7 for automated responses

### AI Settings
- **Model**: GPT-3.5-turbo
- **Temperature**: 0.1 for consistent responses
- **Max Tokens**: 300 for responses, 500 for categorization

## Troubleshooting

### Common Issues

1. **Gmail API Errors**
   - Verify OAuth2 credentials
   - Check redirect URI configuration
   - Ensure Gmail API is enabled

2. **Database Connection Issues**
   - Verify PostgreSQL is running
   - Check database credentials
   - Ensure database exists

3. **OpenAI API Errors**
   - Verify API key is valid
   - Check API quota and billing
   - Ensure internet connectivity

### Logs
- Application logs are written to console
- Use `DEBUG=True` for detailed logging
- Check database for processing history

## Security Considerations

- **OAuth2**: Secure Gmail authentication
- **Environment Variables**: Sensitive data stored in `.env`
- **Database**: PostgreSQL with proper user permissions
- **API Keys**: Never commit API keys to version control

## Performance

- **Concurrent Processing**: Handles multiple Gmail accounts
- **Efficient Queries**: Optimized database queries
- **Caching**: ChromaDB for fast knowledge retrieval
- **Rate Limiting**: Respects Gmail API limits

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue in the repository
- Check the troubleshooting section
- Review the API documentation

---

**Note**: This is a demonstration project for a job application. In production, additional security measures, error handling, and monitoring would be implemented.

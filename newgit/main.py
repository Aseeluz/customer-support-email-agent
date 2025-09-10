import asyncio
import logging
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from typing import List, Dict
import uvicorn
from datetime import datetime

from database import get_db, create_tables, GmailAccount, Order, UnhandledEmail, RefundRequest
from gmail_service import GmailService
from email_categorizer import EmailCategorizer
from rag_system import RAGSystem
from refund_processor import RefundProcessor
from config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="Customer Support Email Agent", version="1.0.0")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize services
gmail_service = GmailService()
email_categorizer = EmailCategorizer()
rag_system = RAGSystem()
refund_processor = RefundProcessor()

# Global variables for email processing
email_processing_active = False
processing_task = None

@app.on_event("startup")
async def startup_event():
    """Initialize database and start email processing"""
    create_tables()
    logger.info("Database tables created")
    
    # Start email processing in background
    global processing_task
    processing_task = asyncio.create_task(process_emails_continuously())

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    global processing_task
    if processing_task:
        processing_task.cancel()
        try:
            await processing_task
        except asyncio.CancelledError:
            pass

# API Routes
@app.get("/")
async def root(request: Request):
    """Main dashboard"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/auth/gmail")
async def gmail_auth():
    """Initiate Gmail OAuth flow"""
    try:
        auth_url = gmail_service.get_authorization_url()
        return RedirectResponse(url=auth_url)
    except Exception as e:
        logger.error(f"Error initiating Gmail auth: {e}")
        raise HTTPException(status_code=500, detail="Failed to initiate Gmail authentication")

@app.get("/auth/callback")
async def gmail_callback(code: str, db: Session = Depends(get_db)):
    """Handle Gmail OAuth callback"""
    try:
        # Exchange code for token
        token_data = gmail_service.exchange_code_for_token(code)
        
        # Get user info from Gmail
        gmail_service.build_service(token_data)
        profile = gmail_service.service.users().getProfile(userId='me').execute()
        user_email = profile['emailAddress']
        
        # Save account to database
        existing_account = db.query(GmailAccount).filter(GmailAccount.email == user_email).first()
        
        if existing_account:
            # Update existing account
            existing_account.access_token = token_data['token']
            existing_account.refresh_token = token_data.get('refresh_token')
            existing_account.is_active = True
        else:
            # Create new account
            new_account = GmailAccount(
                email=user_email,
                access_token=token_data['token'],
                refresh_token=token_data.get('refresh_token')
            )
            db.add(new_account)
        
        db.commit()
        
        return RedirectResponse(url="/?success=true")
        
    except Exception as e:
        logger.error(f"Error in Gmail callback: {e}")
        return RedirectResponse(url="/?error=true")

@app.get("/api/accounts")
async def get_accounts(db: Session = Depends(get_db)):
    """Get all connected Gmail accounts"""
    accounts = db.query(GmailAccount).filter(GmailAccount.is_active == True).all()
    return [{"id": acc.id, "email": acc.email, "created_at": acc.created_at} for acc in accounts]

@app.delete("/api/accounts/{account_id}")
async def disconnect_account(account_id: int, db: Session = Depends(get_db)):
    """Disconnect a Gmail account"""
    account = db.query(GmailAccount).filter(GmailAccount.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    
    account.is_active = False
    db.commit()
    
    return {"message": "Account disconnected successfully"}

@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get system statistics"""
    try:
        # Email stats
        total_emails = db.query(UnhandledEmail).count()
        high_priority_emails = db.query(UnhandledEmail).filter(UnhandledEmail.importance_level == "high").count()
        
        # Refund stats
        refund_stats = refund_processor.get_refund_stats()
        
        # Knowledge base stats
        kb_stats = rag_system.get_knowledge_stats()
        
        # Order stats
        total_orders = db.query(Order).count()
        refund_requests = db.query(Order).filter(Order.refund_requested == True).count()
        
        return {
            "emails": {
                "total": total_emails,
                "high_priority": high_priority_emails
            },
            "refunds": refund_stats,
            "knowledge_base": kb_stats,
            "orders": {
                "total": total_orders,
                "refund_requests": refund_requests
            }
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get statistics")

@app.post("/api/knowledge")
async def add_knowledge(request: Request):
    """Add new knowledge to the system"""
    try:
        form_data = await request.form()
        question = form_data.get("question")
        answer = form_data.get("answer")
        category = form_data.get("category", "general")
        
        rag_system.add_knowledge(question, answer, category)
        return {"message": "Knowledge added successfully"}
    except Exception as e:
        logger.error(f"Error adding knowledge: {e}")
        raise HTTPException(status_code=500, detail="Failed to add knowledge")

@app.post("/api/orders")
async def create_order(request: Request, db: Session = Depends(get_db)):
    """Create a new order (for testing)"""
    try:
        form_data = await request.form()
        order_id = form_data.get("order_id")
        customer_email = form_data.get("customer_email")
        amount = float(form_data.get("amount"))
        
        # Check if order already exists
        existing_order = db.query(Order).filter(Order.order_id == order_id).first()
        if existing_order:
            return {"message": f"Order {order_id} already exists", "order_id": order_id, "exists": True}
        
        order = Order(
            order_id=order_id,
            customer_email=customer_email,
            amount=amount
        )
        db.add(order)
        db.commit()
        return {"message": "Order created successfully", "order_id": order_id}
    except Exception as e:
        logger.error(f"Error creating order: {e}")
        raise HTTPException(status_code=500, detail="Failed to create order")

@app.get("/api/orders")
async def get_orders(db: Session = Depends(get_db)):
    """Get all orders"""
    orders = db.query(Order).all()
    return [{
        "id": order.id,
        "order_id": order.order_id,
        "customer_email": order.customer_email,
        "amount": order.amount,
        "status": order.status,
        "refund_requested": order.refund_requested,
        "created_at": order.created_at
    } for order in orders]

# Email Processing Functions
async def process_emails_continuously():
    """Continuously process emails from all connected accounts"""
    global email_processing_active
    email_processing_active = True
    
    while email_processing_active:
        try:
            await process_emails()
            await asyncio.sleep(30)  # Check every 30 seconds
        except Exception as e:
            logger.error(f"Error in email processing loop: {e}")
            await asyncio.sleep(60)  # Wait longer on error

async def process_emails():
    """Process emails from all connected Gmail accounts"""
    db = next(get_db())
    try:
        active_accounts = db.query(GmailAccount).filter(GmailAccount.is_active == True).all()
        
        for account in active_accounts:
            try:
                # Build Gmail service for this account
                credentials = {
                    'token': account.access_token,
                    'refresh_token': account.refresh_token,
                    'token_uri': 'https://oauth2.googleapis.com/token',
                    'client_id': Config.GMAIL_CLIENT_ID,
                    'client_secret': Config.GMAIL_CLIENT_SECRET,
                    'scopes': gmail_service.SCOPES
                }
                
                gmail_service.build_service(credentials)
                
                # Get unread emails
                emails = gmail_service.get_unread_emails(max_results=5)
                
                for email in emails:
                    await process_single_email(email, account.email, db)
                    
            except Exception as e:
                logger.error(f"Error processing emails for account {account.email}: {e}")
                continue
                
    except Exception as e:
        logger.error(f"Error in process_emails: {e}")
    finally:
        db.close()

async def process_single_email(email_data: Dict, account_email: str, db: Session):
    """Process a single email"""
    try:
        # Categorize email
        categorization = email_categorizer.categorize_email(
            email_data['subject'],
            email_data['content'],
            email_data['sender']
        )
        
        category = categorization['category']
        confidence = categorization['confidence']
        
        logger.info(f"Processing email: {category} (confidence: {confidence})")
        
        if category == "question":
            await handle_question_email(email_data, categorization, db)
        elif category == "refund":
            await handle_refund_email(email_data, db)
        else:
            await handle_other_email(email_data, categorization, db)
        
        # Mark email as read
        gmail_service.mark_as_read(email_data['id'])
        
    except Exception as e:
        logger.error(f"Error processing single email: {e}")

async def handle_question_email(email_data: Dict, categorization: Dict, db: Session):
    """Handle question emails using RAG system"""
    try:
        question = f"{email_data['subject']} {email_data['content']}"
        
        # Try to answer using RAG system
        answer_result = rag_system.answer_question(question)
        
        if answer_result['answer'] and answer_result['confidence'] > 0.7:
            # Send automated response
            response_message = f"""
            Thank you for your question. Here's the information you requested:
            
            {answer_result['answer']}
            
            If you need further assistance, please don't hesitate to contact us.
            
            Best regards,
            Customer Service Team
            """
            
            gmail_service.send_email(
                to=email_data['sender'],
                subject=f"Re: {email_data['subject']}",
                body=response_message,
                reply_to_message_id=email_data['id']
            )
            
            logger.info(f"Sent automated response for question: {email_data['id']}")
        else:
            # Save as unhandled with high importance
            unhandled_email = UnhandledEmail(
                email_id=email_data['id'],
                sender_email=email_data['sender'],
                subject=email_data['subject'],
                content=email_data['content'],
                importance_level="high",
                category="question"
            )
            db.add(unhandled_email)
            db.commit()
            
            logger.info(f"Saved unhandled question: {email_data['id']}")
            
    except Exception as e:
        logger.error(f"Error handling question email: {e}")

async def handle_refund_email(email_data: Dict, db: Session):
    """Handle refund emails"""
    try:
        result = refund_processor.process_refund_request(email_data, gmail_service)
        
        if result.get('send_response'):
            gmail_service.send_email(
                to=email_data['sender'],
                subject=f"Re: {email_data['subject']}",
                body=result['message'],
                reply_to_message_id=email_data['id']
            )
            
            logger.info(f"Sent refund response: {result['status']}")
            
    except Exception as e:
        logger.error(f"Error handling refund email: {e}")

async def handle_other_email(email_data: Dict, categorization: Dict, db: Session):
    """Handle other/nonsense emails"""
    try:
        importance = email_categorizer.assess_importance(
            categorization['category'],
            email_data['content'],
            email_data['sender']
        )
        
        unhandled_email = UnhandledEmail(
            email_id=email_data['id'],
            sender_email=email_data['sender'],
            subject=email_data['subject'],
            content=email_data['content'],
            importance_level=importance,
            category=categorization['category']
        )
        db.add(unhandled_email)
        db.commit()
        
        logger.info(f"Saved unhandled email: {email_data['id']} - {importance}")
        
    except Exception as e:
        logger.error(f"Error handling other email: {e}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)

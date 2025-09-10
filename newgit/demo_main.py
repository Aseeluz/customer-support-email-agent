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
import json

from database import get_db, create_tables, GmailAccount, Order, UnhandledEmail, RefundRequest
from demo_config import DemoConfig

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="Customer Support Email Agent - Demo", version="1.0.0")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Demo data
demo_emails = [
    {
        "id": "demo_1",
        "subject": "Question about shipping",
        "sender": "customer@example.com",
        "content": "Hi, I want to know how long shipping takes to New York?",
        "category": "question",
        "importance": "medium"
    },
    {
        "id": "demo_2", 
        "subject": "Refund request for order #12345",
        "sender": "customer2@example.com",
        "content": "I would like to request a refund for my order #12345. The item was damaged.",
        "category": "refund",
        "importance": "high"
    },
    {
        "id": "demo_3",
        "subject": "Thank you for great service",
        "sender": "happy@example.com", 
        "content": "Just wanted to say thank you for the excellent customer service!",
        "category": "other",
        "importance": "low"
    }
]

demo_orders = [
    {"order_id": "12345", "customer_email": "customer2@example.com", "amount": 99.99, "status": "active"},
    {"order_id": "67890", "customer_email": "customer3@example.com", "amount": 149.99, "status": "active"},
    {"order_id": "11111", "customer_email": "customer4@example.com", "amount": 79.99, "status": "active"}
]

@app.on_event("startup")
async def startup_event():
    """Initialize database"""
    create_tables()
    logger.info("Database tables created")
    
    # Add demo orders
    db = next(get_db())
    try:
        for order_data in demo_orders:
            existing = db.query(Order).filter(Order.order_id == order_data["order_id"]).first()
            if not existing:
                order = Order(
                    order_id=order_data["order_id"],
                    customer_email=order_data["customer_email"],
                    amount=order_data["amount"],
                    status=order_data["status"]
                )
                db.add(order)
        db.commit()
        logger.info("Demo orders added")
    except Exception as e:
        logger.error(f"Error adding demo orders: {e}")
        db.rollback()
    finally:
        db.close()

# API Routes
@app.get("/")
async def root(request: Request):
    """Main dashboard"""
    return templates.TemplateResponse("demo_index.html", {"request": request})

@app.get("/auth/gmail")
async def gmail_auth():
    """Demo Gmail auth - shows setup instructions"""
    return RedirectResponse(url="/?demo_auth=true")

@app.get("/api/accounts")
async def get_accounts(db: Session = Depends(get_db)):
    """Get demo accounts"""
    return [
        {
            "id": 1,
            "email": "demo@example.com",
            "created_at": datetime.utcnow().isoformat(),
            "demo": True
        }
    ]

@app.delete("/api/accounts/{account_id}")
async def disconnect_account(account_id: int, db: Session = Depends(get_db)):
    """Demo account disconnection"""
    return {"message": "Demo account disconnected successfully"}

@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get demo statistics"""
    try:
        # Get real stats from database
        total_emails = db.query(UnhandledEmail).count()
        high_priority_emails = db.query(UnhandledEmail).filter(UnhandledEmail.importance_level == "high").count()
        total_orders = db.query(Order).count()
        refund_requests = db.query(Order).filter(Order.refund_requested == True).count()
        
        return {
            "emails": {
                "total": total_emails + len(demo_emails),
                "high_priority": high_priority_emails + 1
            },
            "refunds": {
                "total_requests": 2,
                "processed": 1,
                "pending": 1,
                "invalid": 0
            },
            "knowledge_base": {
                "total_items": 8
            },
            "orders": {
                "total": total_orders,
                "refund_requests": refund_requests
            }
        }
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return {
            "emails": {"total": 3, "high_priority": 1},
            "refunds": {"total_requests": 2, "processed": 1, "pending": 1, "invalid": 0},
            "knowledge_base": {"total_items": 8},
            "orders": {"total": 3, "refund_requests": 0}
        }

@app.post("/api/knowledge")
async def add_knowledge(question: str, answer: str, category: str = "general"):
    """Add knowledge (demo mode)"""
    return {"message": f"Demo: Knowledge added - Q: {question[:50]}... A: {answer[:50]}..."}

@app.post("/api/orders")
async def create_order(order_id: str, customer_email: str, amount: float, db: Session = Depends(get_db)):
    """Create a new order"""
    try:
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

@app.get("/api/demo/emails")
async def get_demo_emails():
    """Get demo emails for testing"""
    return demo_emails

@app.post("/api/demo/process-email")
async def process_demo_email(email_id: str):
    """Process a demo email"""
    email = next((e for e in demo_emails if e["id"] == email_id), None)
    if not email:
        raise HTTPException(status_code=404, detail="Email not found")
    
    # Simulate processing
    if email["category"] == "question":
        response = "Thank you for your question! Based on our knowledge base, shipping to New York typically takes 3-5 business days for standard shipping."
    elif email["category"] == "refund":
        response = "Thank you for your refund request. We've processed your refund for order #12345. You should receive your refund within 3-5 business days."
    else:
        response = "Thank you for your message. We appreciate your feedback!"
    
    return {
        "email_id": email_id,
        "category": email["category"],
        "response": response,
        "processed": True
    }

if __name__ == "__main__":
    print("🚀 Starting Customer Support Email Agent - Demo Mode")
    print("=" * 60)
    print("📧 This is a DEMO version that works without external APIs")
    print("🔧 To use with real Gmail/OpenAI, set up the APIs and use main.py")
    print("🌐 Access the application at: http://localhost:8000")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)

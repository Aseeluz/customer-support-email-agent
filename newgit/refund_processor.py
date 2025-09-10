import logging
from typing import Dict, Optional, Tuple
from sqlalchemy.orm import Session
from database import Order, RefundRequest, get_db
from datetime import datetime
import re

logger = logging.getLogger(__name__)

class RefundProcessor:
    def __init__(self):
        pass
    
    def process_refund_request(self, email_data: Dict, gmail_service) -> Dict:
        """
        Process a refund request email
        Returns dict with response message and status
        """
        try:
            content = email_data.get('content', '')
            sender = email_data.get('sender', '')
            email_id = email_data.get('id', '')
            
            # Extract order ID from email content
            order_id = self._extract_order_id(content)
            
            if not order_id:
                return self._handle_missing_order_id(email_data, gmail_service)
            
            # Check if order exists
            order = self._find_order(order_id)
            
            if not order:
                return self._handle_invalid_order_id(email_data, order_id, gmail_service)
            
            # Process valid refund request
            return self._process_valid_refund(email_data, order, gmail_service)
            
        except Exception as e:
            logger.error(f"Error processing refund request: {e}")
            return {
                "status": "error",
                "message": "An error occurred while processing your refund request. Please contact customer service.",
                "send_response": True
            }
    
    def _extract_order_id(self, content: str) -> Optional[str]:
        """Extract order ID from email content"""
        # Common order ID patterns
        patterns = [
            r'order[:\s#]*([A-Z0-9\-]{6,})',
            r'order\s*id[:\s#]*([A-Z0-9\-]{6,})',
            r'#([A-Z0-9\-]{6,})',
            r'refund[:\s#]*([A-Z0-9\-]{6,})',
            r'refund\s*order[:\s#]*([A-Z0-9\-]{6,})',
            r'order\s*number[:\s#]*([A-Z0-9\-]{6,})'
        ]
        
        content_lower = content.lower()
        
        for pattern in patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            if matches:
                return matches[0].upper()
        
        return None
    
    def _find_order(self, order_id: str) -> Optional[Order]:
        """Find order in database"""
        db = next(get_db())
        try:
            order = db.query(Order).filter(Order.order_id == order_id).first()
            return order
        except Exception as e:
            logger.error(f"Error finding order: {e}")
            return None
        finally:
            db.close()
    
    def _handle_missing_order_id(self, email_data: Dict, gmail_service) -> Dict:
        """Handle refund request without order ID"""
        sender = email_data.get('sender', '')
        email_id = email_data.get('id', '')
        
        # Create refund request record
        self._create_refund_request(email_data, None, "pending")
        
        response_message = """
        Thank you for your refund request. To process your refund, I need your order ID.
        
        Please reply to this email with your order number. You can find it in:
        - Your order confirmation email
        - Your account order history
        - The receipt or invoice
        
        Once I have your order ID, I'll be able to process your refund within 3 business days.
        
        Best regards,
        Customer Service Team
        """
        
        return {
            "status": "awaiting_order_id",
            "message": response_message,
            "send_response": True,
            "action": "request_order_id"
        }
    
    def _handle_invalid_order_id(self, email_data: Dict, order_id: str, gmail_service) -> Dict:
        """Handle refund request with invalid order ID"""
        sender = email_data.get('sender', '')
        email_id = email_data.get('id', '')
        
        # Check if this is a repeat request for the same invalid ID
        existing_request = self._find_refund_request_by_email_and_order(email_id, order_id)
        
        if existing_request:
            # This is a repeat request for the same invalid ID
            existing_request.attempts += 1
            self._update_refund_request(existing_request)
            
            response_message = f"""
            I'm sorry, but the order ID "{order_id}" you provided is not valid in our system.
            
            Please double-check your order number and reply with the correct one. You can find it in:
            - Your order confirmation email
            - Your account order history
            - The receipt or invoice
            
            If you're having trouble finding your order ID, please contact our customer service team directly.
            
            Best regards,
            Customer Service Team
            """
            
            return {
                "status": "invalid_order_repeat",
                "message": response_message,
                "send_response": True,
                "action": "request_correct_order_id"
            }
        else:
            # First time with this invalid ID
            self._create_refund_request(email_data, order_id, "invalid_order")
            
            response_message = f"""
            I'm sorry, but the order ID "{order_id}" you provided is not valid in our system.
            
            Please double-check your order number and reply with the correct one. You can find it in:
            - Your order confirmation email
            - Your account order history
            - The receipt or invoice
            
            Best regards,
            Customer Service Team
            """
            
            return {
                "status": "invalid_order_first",
                "message": response_message,
                "send_response": True,
                "action": "request_correct_order_id"
            }
    
    def _process_valid_refund(self, email_data: Dict, order: Order, gmail_service) -> Dict:
        """Process valid refund request"""
        sender = email_data.get('sender', '')
        email_id = email_data.get('id', '')
        
        # Check if refund already requested for this order
        if order.refund_requested:
            response_message = f"""
            Thank you for your message regarding order {order.order_id}.
            
            A refund request for this order has already been processed. You should receive your refund within 3-5 business days.
            
            If you have any questions or concerns, please don't hesitate to contact us.
            
            Best regards,
            Customer Service Team
            """
            
            return {
                "status": "already_processed",
                "message": response_message,
                "send_response": True,
                "action": "confirm_existing_refund"
            }
        
        # Process the refund
        order.refund_requested = True
        order.updated_at = datetime.utcnow()
        
        # Create refund request record
        self._create_refund_request(email_data, order.order_id, "processed")
        
        # Update order in database
        self._update_order(order)
        
        response_message = f"""
        Thank you for your refund request for order {order.order_id}.
        
        Your refund has been approved and will be processed within 3 business days. You will receive a confirmation email once the refund is complete.
        
        Refund Amount: ${order.amount:.2f}
        Refund Method: Original payment method
        
        If you have any questions, please don't hesitate to contact us.
        
        Best regards,
        Customer Service Team
        """
        
        return {
            "status": "processed",
            "message": response_message,
            "send_response": True,
            "action": "confirm_refund",
            "order_id": order.order_id,
            "refund_amount": order.amount
        }
    
    def _create_refund_request(self, email_data: Dict, order_id: Optional[str], status: str):
        """Create refund request record"""
        db = next(get_db())
        try:
            refund_request = RefundRequest(
                email_id=email_data.get('id', ''),
                sender_email=email_data.get('sender', ''),
                order_id=order_id,
                status=status
            )
            db.add(refund_request)
            db.commit()
            logger.info(f"Created refund request: {order_id} - {status}")
        except Exception as e:
            logger.error(f"Error creating refund request: {e}")
            db.rollback()
        finally:
            db.close()
    
    def _update_refund_request(self, refund_request: RefundRequest):
        """Update refund request record"""
        db = next(get_db())
        try:
            refund_request.updated_at = datetime.utcnow()
            db.commit()
        except Exception as e:
            logger.error(f"Error updating refund request: {e}")
            db.rollback()
        finally:
            db.close()
    
    def _update_order(self, order: Order):
        """Update order record"""
        db = next(get_db())
        try:
            db.merge(order)
            db.commit()
        except Exception as e:
            logger.error(f"Error updating order: {e}")
            db.rollback()
        finally:
            db.close()
    
    def _find_refund_request_by_email_and_order(self, email_id: str, order_id: str) -> Optional[RefundRequest]:
        """Find existing refund request by email and order ID"""
        db = next(get_db())
        try:
            refund_request = db.query(RefundRequest).filter(
                RefundRequest.email_id == email_id,
                RefundRequest.order_id == order_id
            ).first()
            return refund_request
        except Exception as e:
            logger.error(f"Error finding refund request: {e}")
            return None
        finally:
            db.close()
    
    def get_refund_stats(self) -> Dict:
        """Get refund processing statistics"""
        db = next(get_db())
        try:
            total_requests = db.query(RefundRequest).count()
            processed_requests = db.query(RefundRequest).filter(RefundRequest.status == "processed").count()
            pending_requests = db.query(RefundRequest).filter(RefundRequest.status == "pending").count()
            invalid_requests = db.query(RefundRequest).filter(RefundRequest.status == "invalid_order").count()
            
            return {
                "total_requests": total_requests,
                "processed": processed_requests,
                "pending": pending_requests,
                "invalid": invalid_requests
            }
        except Exception as e:
            logger.error(f"Error getting refund stats: {e}")
            return {}
        finally:
            db.close()

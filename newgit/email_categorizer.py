import logging
from typing import Dict, List, Tuple
import openai
from config import Config

logger = logging.getLogger(__name__)

class EmailCategorizer:
    def __init__(self):
        openai.api_key = Config.OPENAI_API_KEY
        self.client = openai.OpenAI(api_key=Config.OPENAI_API_KEY)
    
    def categorize_email(self, subject: str, content: str, sender: str) -> Dict:
        """
        Categorize email into Question, Refund, or Other
        Returns dict with category, confidence, and extracted data
        """
        try:
            prompt = f"""
            Analyze the following email and categorize it into one of these categories:
            1. "question" - Customer asking a question that needs an answer
            2. "refund" - Customer requesting a refund or return
            3. "other" - Everything else (complaints, spam, general inquiries, etc.)

            Email Subject: {subject}
            Email Content: {content}
            Sender: {sender}

            Respond with a JSON object containing:
            {{
                "category": "question|refund|other",
                "confidence": 0.0-1.0,
                "reasoning": "brief explanation",
                "extracted_data": {{
                    "order_id": "extracted order ID if any",
                    "urgency": "low|medium|high",
                    "keywords": ["list", "of", "relevant", "keywords"]
                }}
            }}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an expert email categorization system. Always respond with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=500
            )
            
            result = response.choices[0].message.content.strip()
            
            # Parse JSON response
            import json
            try:
                category_data = json.loads(result)
                return category_data
            except json.JSONDecodeError:
                logger.error(f"Failed to parse JSON response: {result}")
                return self._fallback_categorization(subject, content)
                
        except Exception as e:
            logger.error(f"Error in email categorization: {e}")
            return self._fallback_categorization(subject, content)
    
    def _fallback_categorization(self, subject: str, content: str) -> Dict:
        """Fallback categorization using keyword matching"""
        content_lower = content.lower()
        subject_lower = subject.lower()
        combined_text = f"{subject_lower} {content_lower}"
        
        # Refund keywords
        refund_keywords = ['refund', 'return', 'money back', 'cancel order', 'reimburse']
        refund_score = sum(1 for keyword in refund_keywords if keyword in combined_text)
        
        # Question keywords
        question_keywords = ['how', 'what', 'when', 'where', 'why', 'question', 'help', 'support']
        question_score = sum(1 for keyword in question_keywords if keyword in combined_text)
        
        # Determine category
        if refund_score > 0:
            category = "refund"
            confidence = min(0.8, refund_score * 0.2)
        elif question_score > 0:
            category = "question"
            confidence = min(0.7, question_score * 0.15)
        else:
            category = "other"
            confidence = 0.5
        
        return {
            "category": category,
            "confidence": confidence,
            "reasoning": "Fallback keyword-based categorization",
            "extracted_data": {
                "order_id": None,
                "urgency": "medium",
                "keywords": []
            }
        }
    
    def assess_importance(self, category: str, content: str, sender: str) -> str:
        """Assess importance level of email"""
        content_lower = content.lower()
        
        # High importance indicators
        high_importance_keywords = [
            'urgent', 'asap', 'immediately', 'critical', 'emergency',
            'complaint', 'angry', 'frustrated', 'disappointed'
        ]
        
        # Low importance indicators
        low_importance_keywords = [
            'spam', 'promotion', 'newsletter', 'marketing', 'advertisement'
        ]
        
        # Check for high importance
        if any(keyword in content_lower for keyword in high_importance_keywords):
            return "high"
        
        # Check for low importance
        if any(keyword in content_lower for keyword in low_importance_keywords):
            return "low"
        
        # Category-based importance
        if category == "refund":
            return "high"
        elif category == "question":
            return "medium"
        else:
            return "low"
    
    def extract_order_id_from_content(self, content: str) -> str:
        """Extract order ID from email content"""
        import re
        
        # Common order ID patterns
        patterns = [
            r'order[:\s#]*([A-Z0-9\-]{6,})',
            r'order\s*id[:\s#]*([A-Z0-9\-]{6,})',
            r'#([A-Z0-9\-]{6,})',
            r'refund[:\s#]*([A-Z0-9\-]{6,})',
            r'refund\s*order[:\s#]*([A-Z0-9\-]{6,})'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                return matches[0].upper()
        
        return None

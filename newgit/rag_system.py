import logging
import openai
from typing import List, Dict, Optional
from sqlalchemy.orm import Session
from database import KnowledgeBase, get_db
from config import Config
import chromadb
import uuid

logger = logging.getLogger(__name__)

class RAGSystem:
    def __init__(self):
        self.client = openai.OpenAI(api_key=Config.OPENAI_API_KEY)
        self.chroma_client = chromadb.PersistentClient(path="./chroma_db")
        self.collection = self._get_or_create_collection()
        self._initialize_knowledge_base()
    
    def _get_or_create_collection(self):
        """Get or create ChromaDB collection for knowledge base"""
        try:
            collection = self.chroma_client.get_collection("customer_support_kb")
        except:
            collection = self.chroma_client.create_collection(
                name="customer_support_kb",
                metadata={"description": "Customer support knowledge base"}
            )
        return collection
    
    def _initialize_knowledge_base(self):
        """Initialize knowledge base with sample data"""
        # Check if collection is empty
        if self.collection.count() == 0:
            self._add_sample_knowledge()
    
    def _add_sample_knowledge(self):
        """Add sample knowledge base entries"""
        sample_qa = [
            {
                "question": "What is your return policy?",
                "answer": "We offer a 30-day return policy for all items. Items must be in original condition with tags attached. Please contact us to initiate a return.",
                "category": "returns"
            },
            {
                "question": "How long does shipping take?",
                "answer": "Standard shipping takes 3-5 business days. Express shipping takes 1-2 business days. International shipping takes 7-14 business days.",
                "category": "shipping"
            },
            {
                "question": "How can I track my order?",
                "answer": "You can track your order using the tracking number sent to your email. You can also log into your account and check the order status.",
                "category": "tracking"
            },
            {
                "question": "What payment methods do you accept?",
                "answer": "We accept all major credit cards (Visa, MasterCard, American Express), PayPal, and Apple Pay.",
                "category": "payment"
            },
            {
                "question": "How do I change my password?",
                "answer": "Go to your account settings and click on 'Change Password'. Enter your current password and new password twice to confirm.",
                "category": "account"
            },
            {
                "question": "What is your customer service hours?",
                "answer": "Our customer service is available Monday through Friday, 9 AM to 6 PM EST. We respond to emails within 24 hours.",
                "category": "support"
            },
            {
                "question": "Do you offer international shipping?",
                "answer": "Yes, we ship to most countries worldwide. International shipping costs and delivery times vary by destination.",
                "category": "shipping"
            },
            {
                "question": "How do I cancel my order?",
                "answer": "You can cancel your order within 1 hour of placing it by contacting customer service. After that, you'll need to request a return.",
                "category": "orders"
            }
        ]
        
        for qa in sample_qa:
            self.add_knowledge(qa["question"], qa["answer"], qa["category"])
    
    def add_knowledge(self, question: str, answer: str, category: str = "general"):
        """Add new knowledge to the system"""
        try:
            # Add to ChromaDB
            doc_id = str(uuid.uuid4())
            self.collection.add(
                documents=[f"Q: {question}\nA: {answer}"],
                metadatas=[{"category": category, "question": question, "answer": answer}],
                ids=[doc_id]
            )
            
            # Add to PostgreSQL
            db = next(get_db())
            try:
                kb_entry = KnowledgeBase(
                    question=question,
                    answer=answer,
                    category=category
                )
                db.add(kb_entry)
                db.commit()
                logger.info(f"Added knowledge: {question}")
            except Exception as e:
                logger.error(f"Error adding to PostgreSQL: {e}")
                db.rollback()
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error adding knowledge: {e}")
    
    def search_knowledge(self, query: str, n_results: int = 3) -> List[Dict]:
        """Search knowledge base for relevant information"""
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results
            )
            
            knowledge_items = []
            if results['documents'] and results['documents'][0]:
                for i, doc in enumerate(results['documents'][0]):
                    metadata = results['metadatas'][0][i]
                    distance = results['distances'][0][i] if results['distances'] else 0
                    
                    knowledge_items.append({
                        'question': metadata.get('question', ''),
                        'answer': metadata.get('answer', ''),
                        'category': metadata.get('category', ''),
                        'relevance_score': 1 - distance,  # Convert distance to relevance score
                        'document': doc
                    })
            
            return knowledge_items
            
        except Exception as e:
            logger.error(f"Error searching knowledge base: {e}")
            return []
    
    def answer_question(self, question: str, context: str = "") -> Dict:
        """Answer a question using RAG approach"""
        try:
            # Search for relevant knowledge
            relevant_knowledge = self.search_knowledge(question, n_results=3)
            
            if not relevant_knowledge:
                return {
                    "answer": None,
                    "confidence": 0.0,
                    "source": "no_knowledge_found",
                    "suggested_actions": ["Contact customer service for assistance"]
                }
            
            # Check if we have high-confidence matches
            high_confidence_matches = [k for k in relevant_knowledge if k['relevance_score'] > 0.8]
            
            if high_confidence_matches:
                best_match = high_confidence_matches[0]
                return {
                    "answer": best_match['answer'],
                    "confidence": best_match['relevance_score'],
                    "source": "knowledge_base",
                    "category": best_match['category'],
                    "suggested_actions": []
                }
            
            # Use LLM to generate answer from retrieved context
            context_text = "\n\n".join([
                f"Q: {k['question']}\nA: {k['answer']}" 
                for k in relevant_knowledge
            ])
            
            prompt = f"""
            Based on the following knowledge base information, answer the customer's question.
            If the information is not sufficient or relevant, respond with "I don't have enough information to answer this question accurately."
            
            Knowledge Base Context:
            {context_text}
            
            Customer Question: {question}
            
            Additional Context: {context}
            
            Provide a helpful, accurate answer based on the available information.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a helpful customer service representative. Provide accurate, helpful answers based on the given information."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=300
            )
            
            answer = response.choices[0].message.content.strip()
            
            # Calculate confidence based on relevance scores
            avg_relevance = sum(k['relevance_score'] for k in relevant_knowledge) / len(relevant_knowledge)
            confidence = min(0.9, avg_relevance * 1.2)  # Boost confidence slightly for LLM-generated answers
            
            return {
                "answer": answer,
                "confidence": confidence,
                "source": "llm_generated",
                "knowledge_used": [k['question'] for k in relevant_knowledge],
                "suggested_actions": []
            }
            
        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return {
                "answer": None,
                "confidence": 0.0,
                "source": "error",
                "suggested_actions": ["Contact customer service for assistance"]
            }
    
    def can_answer_question(self, question: str, confidence_threshold: float = 0.7) -> bool:
        """Check if the system can answer a question with sufficient confidence"""
        result = self.answer_question(question)
        return result["confidence"] >= confidence_threshold
    
    def get_knowledge_stats(self) -> Dict:
        """Get statistics about the knowledge base"""
        try:
            total_items = self.collection.count()
            
            # Get category distribution
            all_items = self.collection.get()
            categories = {}
            if all_items['metadatas']:
                for metadata in all_items['metadatas']:
                    category = metadata.get('category', 'unknown')
                    categories[category] = categories.get(category, 0) + 1
            
            return {
                "total_items": total_items,
                "categories": categories
            }
            
        except Exception as e:
            logger.error(f"Error getting knowledge stats: {e}")
            return {"total_items": 0, "categories": {}}

import base64
import json
import logging
from typing import List, Dict, Optional
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import re
from config import Config

logger = logging.getLogger(__name__)

class GmailService:
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly', 
              'https://www.googleapis.com/auth/gmail.send']
    
    def __init__(self):
        self.service = None
        
    def get_authorization_url(self) -> str:
        """Get the authorization URL for OAuth flow"""
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": Config.GMAIL_CLIENT_ID,
                    "client_secret": Config.GMAIL_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [Config.GMAIL_REDIRECT_URI]
                }
            },
            scopes=self.SCOPES
        )
        flow.redirect_uri = Config.GMAIL_REDIRECT_URI
        
        authorization_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true'
        )
        return authorization_url
    
    def exchange_code_for_token(self, code: str) -> Dict:
        """Exchange authorization code for access token"""
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": Config.GMAIL_CLIENT_ID,
                    "client_secret": Config.GMAIL_CLIENT_SECRET,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [Config.GMAIL_REDIRECT_URI]
                }
            },
            scopes=self.SCOPES
        )
        flow.redirect_uri = Config.GMAIL_REDIRECT_URI
        
        flow.fetch_token(code=code)
        credentials = flow.credentials
        
        return {
            'token': credentials.token,
            'refresh_token': credentials.refresh_token,
            'token_uri': credentials.token_uri,
            'client_id': credentials.client_id,
            'client_secret': credentials.client_secret,
            'scopes': credentials.scopes
        }
    
    def build_service(self, credentials_dict: Dict):
        """Build Gmail service with credentials"""
        credentials = Credentials.from_authorized_user_info(credentials_dict, self.SCOPES)
        
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            
        self.service = build('gmail', 'v1', credentials=credentials)
        return self.service
    
    def get_unread_emails(self, max_results: int = 10) -> List[Dict]:
        """Get unread emails from Gmail"""
        try:
            if not self.service:
                raise Exception("Gmail service not initialized")
                
            # Get list of unread messages
            results = self.service.users().messages().list(
                userId='me', 
                labelIds=['UNREAD'],
                maxResults=max_results
            ).execute()
            
            messages = results.get('messages', [])
            emails = []
            
            for message in messages:
                msg = self.service.users().messages().get(
                    userId='me', 
                    id=message['id']
                ).execute()
                
                email_data = self._parse_email(msg)
                emails.append(email_data)
                
            return emails
            
        except HttpError as error:
            logger.error(f"Gmail API error: {error}")
            return []
    
    def _parse_email(self, msg: Dict) -> Dict:
        """Parse Gmail message into structured format"""
        headers = msg['payload'].get('headers', [])
        
        # Extract headers
        email_data = {
            'id': msg['id'],
            'thread_id': msg['threadId'],
            'subject': '',
            'sender': '',
            'recipient': '',
            'date': '',
            'content': '',
            'content_type': 'text/plain'
        }
        
        for header in headers:
            name = header['name'].lower()
            if name == 'subject':
                email_data['subject'] = header['value']
            elif name == 'from':
                email_data['sender'] = header['value']
            elif name == 'to':
                email_data['recipient'] = header['value']
            elif name == 'date':
                email_data['date'] = header['value']
        
        # Extract content
        email_data.update(self._extract_content(msg['payload']))
        
        return email_data
    
    def _extract_content(self, payload: Dict) -> Dict:
        """Extract email content from payload"""
        content = ''
        content_type = 'text/plain'
        
        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    data = part['body'].get('data')
                    if data:
                        content = base64.urlsafe_b64decode(data).decode('utf-8')
                        content_type = 'text/plain'
                        break
                elif part['mimeType'] == 'text/html':
                    data = part['body'].get('data')
                    if data:
                        content = base64.urlsafe_b64decode(data).decode('utf-8')
                        content_type = 'text/html'
        else:
            if payload['mimeType'] in ['text/plain', 'text/html']:
                data = payload['body'].get('data')
                if data:
                    content = base64.urlsafe_b64decode(data).decode('utf-8')
                    content_type = payload['mimeType']
        
        return {'content': content, 'content_type': content_type}
    
    def send_email(self, to: str, subject: str, body: str, reply_to_message_id: str = None) -> bool:
        """Send email via Gmail API"""
        try:
            if not self.service:
                raise Exception("Gmail service not initialized")
            
            message = MIMEText(body)
            message['to'] = to
            message['subject'] = subject
            
            if reply_to_message_id:
                message['In-Reply-To'] = reply_to_message_id
                message['References'] = reply_to_message_id
            
            raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
            
            send_message = self.service.users().messages().send(
                userId='me',
                body={'raw': raw_message}
            ).execute()
            
            logger.info(f"Email sent successfully: {send_message['id']}")
            return True
            
        except HttpError as error:
            logger.error(f"Error sending email: {error}")
            return False
    
    def mark_as_read(self, message_id: str) -> bool:
        """Mark email as read"""
        try:
            if not self.service:
                raise Exception("Gmail service not initialized")
                
            self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['UNREAD']}
            ).execute()
            
            return True
            
        except HttpError as error:
            logger.error(f"Error marking email as read: {error}")
            return False
    
    def extract_order_id(self, content: str) -> Optional[str]:
        """Extract order ID from email content"""
        # Common order ID patterns
        patterns = [
            r'order[:\s#]*([A-Z0-9\-]{6,})',
            r'order\s*id[:\s#]*([A-Z0-9\-]{6,})',
            r'#([A-Z0-9\-]{6,})',
            r'refund[:\s#]*([A-Z0-9\-]{6,})',
            r'refund\s*order[:\s#]*([A-Z0-9\-]{6,})'
        ]
        
        content_lower = content.lower()
        
        for pattern in patterns:
            matches = re.findall(pattern, content_lower, re.IGNORECASE)
            if matches:
                return matches[0].upper()
        
        return None

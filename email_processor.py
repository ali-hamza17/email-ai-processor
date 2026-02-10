import os
import json
import base64
from datetime import datetime
from email.mime.text import MIMEText
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from openai import OpenAI

# Load environment variables from .env file
load_dotenv()

# These are the permissions we need from Google
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/spreadsheets'
]


class EmailAIProcessor:
    def __init__(self):
        print("🔐 Authenticating...")
        self.creds = self.authenticate()
        self.gmail_service = build('gmail', 'v1', credentials=self.creds)
        self.sheets_service = build('sheets', 'v4', credentials=self.creds)
        self.openai_client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        self.spreadsheet_id = os.getenv('SPREADSHEET_ID')
        print("✅ Ready!\n")

    def authenticate(self):
        """Authenticate with Google APIs"""
        creds = None

        # Check if we already have a saved token from a previous login
        if os.path.exists('token.json'):
            creds = Credentials.from_authorized_user_file('token.json', SCOPES)

        # If no valid credentials, ask user to log in
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    'credentials.json', SCOPES)
                creds = flow.run_local_server(port=0)

            # Save credentials so we don't need to log in every time
            with open('token.json', 'w') as token:
                token.write(creds.to_json())

        return creds

    def get_unread_emails(self, max_results=10):
        """Fetch unread emails from inbox"""
        print("🔍 Checking for unread emails...")
        results = self.gmail_service.users().messages().list(
            userId='me',
            labelIds=['INBOX', 'UNREAD'],
            maxResults=max_results
        ).execute()

        messages = results.get('messages', [])
        print(f"Found {len(messages)} unread email(s).\n")
        return messages

    def get_email_details(self, msg_id):
        """Get full details of a single email"""
        message = self.gmail_service.users().messages().get(
            userId='me',
            id=msg_id,
            format='full'
        ).execute()

        headers = message['payload']['headers']

        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
        from_email = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
        date = next((h['value'] for h in headers if h['name'] == 'Date'), '')
        body = self.get_email_body(message['payload'])

        return {
            'id': msg_id,
            'subject': subject,
            'from': from_email,
            'date': date,
            'body': body
        }

    def get_email_body(self, payload):
        """Extract plain text body from email payload"""
        body = ""

        if 'parts' in payload:
            for part in payload['parts']:
                if part['mimeType'] == 'text/plain':
                    if 'data' in part['body']:
                        body = base64.urlsafe_b64decode(
                            part['body']['data']).decode('utf-8')
                        break
        elif 'body' in payload and 'data' in payload['body']:
            body = base64.urlsafe_b64decode(
                payload['body']['data']).decode('utf-8')

        return body

    def analyze_email_with_ai(self, email_data):
        """Send email to OpenAI for analysis"""
        print(f"   🤖 Analyzing with AI...")

        prompt = f"""Analyze this email and return ONLY a JSON object with these fields:
{{
  "from_name": "sender full name, or Unknown if not clear",
  "inquiry_type": "one of: Sales, Support, Partnership, Job Application, Other",
  "urgency": "one of: Low, Medium, High",
  "summary": "2 sentence summary of what this email is about"
}}

Email:
From: {email_data['from']}
Subject: {email_data['subject']}
Body: {email_data['body'][:1000]}
"""

        response = self.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            response_format={"type": "json_object"}
        )

        analysis = json.loads(response.choices[0].message.content)
        return analysis

    def log_to_sheets(self, email_data, analysis):
        """Log processed email to Google Sheets"""
        print(f"   📊 Logging to Google Sheets...")

        values = [[
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            email_data['from'],
            analysis.get('from_name', 'Unknown'),
            email_data['subject'],
            analysis.get('inquiry_type', 'Other'),
            analysis.get('urgency', 'Low'),
            analysis.get('summary', 'No summary')
        ]]

        self.sheets_service.spreadsheets().values().append(
            spreadsheetId=self.spreadsheet_id,
            range='Sheet1!A:G',
            valueInputOption='RAW',
            body={'values': values}
        ).execute()

        print(f"   ✅ Logged!")

    def mark_as_read(self, msg_id):
        """Mark email as read so we don't process it again"""
        self.gmail_service.users().messages().modify(
            userId='me',
            id=msg_id,
            body={'removeLabelIds': ['UNREAD']}
        ).execute()

    def process_emails(self):
        """Main function — ties everything together"""
        messages = self.get_unread_emails()

        if not messages:
            print("No unread emails to process.")
            return

        for msg in messages:
            email_data = self.get_email_details(msg['id'])
            print(f"📧 Processing: {email_data['subject']}")

            analysis = self.analyze_email_with_ai(email_data)
            print(f"   Type: {analysis.get('inquiry_type')}")
            print(f"   Urgency: {analysis.get('urgency')}")

            self.log_to_sheets(email_data, analysis)
            self.mark_as_read(msg['id'])
            print()

        print("✅ All emails processed!")


# Entry point
if __name__ == "__main__":
    processor = EmailAIProcessor()
    processor.process_emails()
# AI Email Processor

Automatically processes Gmail inbox using OpenAI GPT-4o-mini. 
Categorizes emails, detects urgency, summarizes content and logs everything to Google Sheets.

## Features
- Fetches unread emails from Gmail
- AI-powered categorization (Sales, Support, Partnership, Job Application)
- Urgency detection (Low, Medium, High)
- 2-sentence AI summary of each email
- Auto-logs results to Google Sheets
- Marks processed emails as read

## Tech Stack
- Python 3.11
- OpenAI API (GPT-4o-mini)
- Google Gmail API
- Google Sheets API

## Setup
1. Clone the repo
2. Install dependencies: `pip install -r requirements.txt`
3. Add `credentials.json` from Google Cloud Console
4. Create `.env` file with `OPENAI_API_KEY` and `SPREADSHEET_ID`
5. Run: `python email_processor.py`

## Output
Each processed email is logged with:
- Date processed
- Sender name and email
- Subject
- Category
- Urgency level
- AI-generated summary
```
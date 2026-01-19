# AI-Powered Hospital Receptionist

A minimal AI-powered hospital receptionist system that understands patient queries, routes them to the correct ward, collects required patient details, and sends data via webhook.

## Features

- Natural language patient query processing
- Automatic ward classification (General, Emergency, Mental Health)
- Patient information collection (Name, Age, Query)
- Supabase database integration
- Webhook notifications when data is complete
- Simple React chat interface

## Tech Stack

- **Frontend**: React + Vite
- **Backend**: Python + FastAPI
- **AI Workflow**: LangGraph
- **Database**: Supabase (PostgreSQL)

## Setup

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file in the backend directory:
```env
SUPABASE_URL=your_supabase_url
SUPABASE_KEY=your_supabase_key
WEBHOOK_URL=your_webhook_url
```

5. Set up Supabase table:
   - Run the SQL in `backend/supabase_setup.sql` in your Supabase SQL editor, or manually create the table:
```sql
CREATE TABLE patients (
  id SERIAL PRIMARY KEY,
  patient_name VARCHAR(255) NOT NULL,
  patient_age INTEGER NOT NULL,
  patient_query TEXT NOT NULL,
  ward VARCHAR(50) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);
```

6. Run the backend:
```bash
python main.py
```

The API will be available at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Run the development server:
```bash
npm run dev
```

The frontend will be available at `http://localhost:5173`

## API Endpoints

### POST /chat

Send a patient query and receive an AI response.

**Request:**
```json
{
  "message": "I need to see a doctor"
}
```

**Response:**
```json
{
  "response": "Thank you for contacting the General Ward...",
  "ward": "general_ward"
}
```

## Webhook Payload

When all patient information is collected, the system sends a POST request to the configured webhook URL:

```json
{
  "patient_name": "John Doe",
  "patient_age": 35,
  "patient_query": "I need to see a doctor",
  "ward": "general"
}
```

## Ward Classification

- **Emergency Ward**: Keywords like "emergency", "urgent", "accident", "injury", "bleeding", "chest pain", etc.
- **Mental Health Ward**: Keywords like "mental", "depression", "anxiety", "stress", "therapy", etc.
- **General Ward**: All other queries

## Project Structure

```
.
├── backend/
│   ├── main.py              # FastAPI application with LangGraph
│   ├── requirements.txt     # Python dependencies
│   ├── env.example          # Environment variables template
│   └── supabase_setup.sql   # SQL script for Supabase table setup
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Main React component
│   │   ├── App.css          # Styles
│   │   ├── main.jsx         # React entry point
│   │   └── index.css        # Global styles
│   ├── index.html           # HTML template
│   ├── vite.config.js       # Vite configuration
│   └── package.json         # Node dependencies
└── README.md
```

## Notes

- The system uses in-memory session storage. For production, use Redis or a proper session management system.
- Webhook URL is optional - if not configured, the system will print the payload to console.
- Supabase integration is optional - if not configured, database operations will be skipped.

# Stock AI Agent

FastAPI + LangChain + Ollama stock analysis backend.

## Requirements
- Python 3.12
- PostgreSQL 
- Redis
- Ollama running locally

## Installation

1. Copy `.env.example` to `.env` and fill in your values.
2. Install dependencies:
```bash
pip install -r requirements.txt
```
3. Run the app:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

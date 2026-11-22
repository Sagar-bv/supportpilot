# SupportPilot

Multi-tenant AI Customer Support Platform powered by RAG and AI Agents.

## Backend Setup

### 1. Navigate to the API directory

```powershell
cd apps/api
```

### 2. Create and activate virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Install spaCy English model

```powershell
python -m spacy download en_core_web_sm
```

This model is required by the local Presidio PII detection service.

### 5. Configure environment variables

Configure `apps/api/.env` using `.env.example` as a reference.

### 6. Start the backend

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Frontend Setup

Open another terminal:

```powershell
cd apps/web
npm install
npm run dev
```
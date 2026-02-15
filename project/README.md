# 🍽️ PlateIQ — AI-Powered Post-Consumer Food Waste Analysis

An AI agent that analyzes plate waste in dining halls, cross-references with weather/events/campus context, and provides conversational insights for dining managers.

**TreeHacks 2026**

---

## Architecture

```
Phone/Webcam                    Vercel (Frontend)
    │                               ▲
    │ photo upload                  │ renders responses
    ▼                               │
Google Cloud Run (Backend)  ────────┘
    │
    ├── Claude Vision API  → identifies food items
    ├── XGBoost Model      → predicts waste %
    ├── Open-Meteo API     → weather context
    ├── Claude Agent API   → causal reasoning
    └── BigQuery           → stores + queries data
```

## Repo Structure

```
plateiq/
├── frontend/           → React app (Vercel)
│   ├── src/
│   │   ├── App.jsx
│   │   └── components/
│   ├── package.json
│   ├── vite.config.js
│   └── vercel.json
│
├── backend/            → FastAPI server (Cloud Run)
│   ├── app.py          → API endpoints
│   ├── agent.py        → Claude agent + tools
│   ├── predictor.py    → XGBoost prediction interface
│   ├── vision.py       → Claude Vision plate analysis
│   ├── train_model.py  → Model training script
│   ├── model_output/   → Trained model artifacts
│   ├── data/           → CSV data files
│   ├── requirements.txt
│   └── Dockerfile
│
├── .gitignore
└── README.md
```

## Setup Guide

### Prerequisites

- Python 3.11+
- Node.js 18+
- Google Cloud account (free trial works)
- Anthropic API key
- GitHub account

### Step 1: Clone and Install

```bash
git clone https://github.com/YOUR_TEAM/plateiq.git
cd plateiq

# Backend
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

### Step 2: Environment Variables

Create `backend/.env`:
```
ANTHROPIC_API_KEY=sk-ant-xxxxx
GOOGLE_CLOUD_PROJECT=plateiq-treehacks
BIGQUERY_DATASET=plateiq
```

Create `frontend/.env`:
```
VITE_API_URL=http://localhost:8000
```

### Step 3: Train the Model (one time)

```bash
cd backend
python train_model.py
# Creates model_output/waste_predictor.json
```

### Step 4: Run Locally

```bash
# Terminal 1: Backend
cd backend
uvicorn app:app --reload --port 8000

# Terminal 2: Frontend
cd frontend
npm run dev
# Opens at http://localhost:5173
```

### Step 5: Deploy Backend to Google Cloud Run

See DEPLOY.md for detailed steps.

```bash
cd backend
gcloud run deploy plateiq-backend \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars="ANTHROPIC_API_KEY=sk-ant-xxxxx"
```

### Step 6: Deploy Frontend to Vercel

1. Push repo to GitHub
2. Go to vercel.com → New Project → Import your repo
3. Set Root Directory to `frontend`
4. Add env var: `VITE_API_URL=https://plateiq-backend-xxxxx.run.app`
5. Deploy

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/plates/upload` | Upload plate photo → vision analysis → store |
| POST | `/api/chat` | Send message to agent → streamed response |
| GET  | `/api/dashboard/summary` | Waste summary stats |
| GET  | `/api/dashboard/trends` | Waste trend data for charts |
| POST | `/api/predict` | Run waste prediction for a menu |

## Team

Built at TreeHacks 2026.

# PlateIQ Deployment Guide

Step-by-step instructions for getting PlateIQ running locally and deployed.

---

## PHASE 1: Local Development (first 30 minutes)

### 1.1 Create the GitHub repo

```bash
# On GitHub: Create new repo "plateiq" (private)
# Then locally:
git clone https://github.com/YOUR_TEAM/plateiq.git
cd plateiq
# Copy all the scaffold files into this directory
```

### 1.2 Set up the backend

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate          # Mac/Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Create your .env file
cp .env.example .env
# Edit .env and add your real ANTHROPIC_API_KEY
```

### 1.3 Add your data files

Copy these into `backend/data/`:
- `waste_logs.csv`     (3,910 rows — synthetic waste data)
- `daily_context.csv`  (99 rows — weather + events)
- `menu_schedule.csv`  (1,355 rows — what was served when)

### 1.4 Train the model

```bash
cd backend
python train_model.py
# This creates backend/model_output/ with:
#   waste_predictor.json     (the XGBoost model)
#   label_encoders.joblib    (categorical encoders)
#   model_metadata.json      (feature names + metrics)
```

### 1.5 Run the backend

```bash
cd backend
uvicorn app:app --reload --port 8000

# Test it works:
# Open http://localhost:8000 → should see {"status":"ok"}
# Open http://localhost:8000/api/dashboard/summary → should see waste stats
```

### 1.6 Set up the frontend

```bash
# New terminal
cd frontend
npm install

# Create .env
echo "VITE_API_URL=http://localhost:8000" > .env

npm run dev
# Opens at http://localhost:5173
```

### 1.7 Test the full loop

1. Open http://localhost:5173
2. Go to Dashboard tab → should see waste stats and charts
3. Go to Chat tab → type "What are the highest waste items?" → should get agent response
4. Go to Upload tab → upload any food photo → should get vision analysis

**If all three work, your local stack is complete.**

---

## PHASE 2: Deploy Backend to Google Cloud Run

### 2.1 Install Google Cloud CLI

```bash
# Mac
brew install google-cloud-sdk

# Or download from https://cloud.google.com/sdk/docs/install
```

### 2.2 Set up Google Cloud project

```bash
# Login
gcloud auth login

# Create project (or use existing one)
gcloud projects create plateiq-treehacks --name="PlateIQ"
gcloud config set project plateiq-treehacks

# Enable required APIs
gcloud services enable run.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable bigquery.googleapis.com

# Set default region
gcloud config set run/region us-central1
```

### 2.3 Deploy to Cloud Run

```bash
cd backend

# This single command builds the Docker container and deploys it:
gcloud run deploy plateiq-backend \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --set-env-vars="ANTHROPIC_API_KEY=sk-ant-xxxxx"

# It will:
# 1. Build your Dockerfile in Google Cloud Build
# 2. Push the container image to Google Container Registry
# 3. Deploy it to Cloud Run
# 4. Give you a URL like: https://plateiq-backend-abc123-uc.a.run.app
```

**SAVE THAT URL** — you need it for the frontend.

### 2.4 Test the deployed backend

```bash
# Replace with your actual URL
curl https://plateiq-backend-abc123-uc.a.run.app/
# → {"status":"ok","service":"PlateIQ API","version":"1.0.0"}

curl https://plateiq-backend-abc123-uc.a.run.app/api/dashboard/summary
# → waste stats JSON
```

---

## PHASE 3: Deploy Frontend to Vercel

### 3.1 Push to GitHub first

```bash
cd plateiq    # repo root
git add -A
git commit -m "initial scaffold"
git push origin main
```

### 3.2 Connect to Vercel

1. Go to https://vercel.com → Sign in with GitHub
2. Click **"Add New Project"**
3. Import your `plateiq` repo
4. **IMPORTANT SETTINGS:**
   - **Root Directory:** `frontend`
   - **Framework Preset:** Vite
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
5. **Environment Variables** — click "Add":
   - `VITE_API_URL` = `https://plateiq-backend-abc123-uc.a.run.app`
     (your Cloud Run URL from Phase 2)
6. Click **Deploy**

Vercel will give you a URL like `https://plateiq-xxx.vercel.app`

### 3.3 Test the deployed app

Open your Vercel URL. Try:
- Dashboard tab → loads stats from Cloud Run → which reads CSVs
- Chat tab → sends message to Cloud Run → which calls Claude API → returns response
- Upload tab → sends photo to Cloud Run → which calls Claude Vision → returns analysis

---

## PHASE 4: Optional — BigQuery Setup (for Google Cloud prize track)

### 4.1 Create BigQuery dataset

```bash
bq mk --dataset plateiq-treehacks:plateiq
```

### 4.2 Load CSV data into BigQuery

```bash
cd backend/data

bq load --autodetect --source_format=CSV \
  plateiq.waste_logs waste_logs.csv

bq load --autodetect --source_format=CSV \
  plateiq.daily_context daily_context.csv

bq load --autodetect --source_format=CSV \
  plateiq.menu_schedule menu_schedule.csv
```

### 4.3 Verify

```bash
bq query "SELECT COUNT(*) FROM plateiq.waste_logs"
# → 3910
```

Then swap the pandas CSV reads in `agent.py` for BigQuery queries
using `google.cloud.bigquery.Client()`. This is a straightforward
but optional enhancement for the Google Cloud prize track.

---

## Architecture Summary (after deployment)

```
User's browser
    │
    ▼
┌──────────────────────────┐
│  Vercel (frontend)       │  ← plateiq-xxx.vercel.app
│  React + Tailwind        │
│  Static JS, no server    │
│  Auto-deploys on push    │
└──────────┬───────────────┘
           │ fetch() calls
           ▼
┌──────────────────────────┐
│  Cloud Run (backend)     │  ← plateiq-backend-xxx.run.app
│  FastAPI + Python        │
│  Contains:               │
│   ├─ XGBoost model       │  (1.3MB, loaded in memory)
│   ├─ CSV data files      │  (or BigQuery in production)
│   ├─ Agent logic         │  (tool definitions + routing)
│   └─ Vision module       │  (prompt template + parsing)
│  Auto-scales 0→N         │
│  No GPU needed           │
└──────────┬───────────────┘
           │ API calls
           ▼
┌──────────────────────────┐
│  External APIs           │
│  ├─ Anthropic (Claude)   │  Vision + Agent reasoning
│  ├─ Open-Meteo           │  Weather data (free)
│  └─ BigQuery (optional)  │  Analytical queries
└──────────────────────────┘
```

**Cost:** Effectively $0 during hackathon
- Cloud Run: Free tier covers 2M requests/month
- Vercel: Free tier for hobby projects
- BigQuery: First 1TB query free/month
- Anthropic: Only cost — ~$0.01-0.05 per interaction
- Open-Meteo: Free, no API key needed

---

## Quick Reference: Redeploying After Changes

```bash
# After editing backend code:
cd backend
gcloud run deploy plateiq-backend --source . --region us-central1

# After editing frontend code:
git add -A && git commit -m "update" && git push
# Vercel auto-deploys on push — no manual step needed
```

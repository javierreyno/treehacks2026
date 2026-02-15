# PlateIQ Deployment Guide

Complete guide to deploying your PlateIQ application with:
- **Backend**: Google Cloud Run (FastAPI + ML models)
- **Frontend**: Vercel (React + Vite)
- **RPi Integration**: Camera module sending images to backend

## 📋 Prerequisites

### Accounts Needed
- [ ] Google Cloud account with billing enabled
- [ ] Vercel account (free tier is fine)
- [ ] Anthropic API account (Claude API key)

### Tools to Install
```bash
# Google Cloud CLI
# Install from: https://cloud.google.com/sdk/docs/install
gcloud --version

# Verify Docker (should already be installed)
docker --version

# Vercel CLI (optional, for CLI deployment)
npm install -g vercel
```

## 🚀 Deployment Order

Deploy in this order to ensure proper configuration:

1. **Backend first** → Get backend URL
2. **Frontend second** → Use backend URL in config
3. **Update backend CORS** → Allow frontend URL
4. **Configure RPi** → Point to production backend

---

## 1️⃣ Deploy Backend to Google Cloud Run

### Step 1: Setup Google Cloud

```bash
# Login to Google Cloud
gcloud auth login

# Set your project (or create new one)
gcloud config set project YOUR_PROJECT_ID

# Enable required APIs
gcloud services enable cloudbuild.googleapis.com run.googleapis.com
```

### Step 2: Deploy Backend

```bash
cd backend

# Run the deployment script
chmod +x deploy.sh
./deploy.sh
```

This will:
- Build Docker container
- Push to Google Container Registry
- Deploy to Cloud Run
- Output your backend URL (save this!)

### Step 3: Set Environment Variables

Go to [Cloud Run Console](https://console.cloud.google.com/run):
1. Click on `plateiq-backend` service
2. Click "Edit & Deploy New Revision"
3. Add these environment variables:

```
ANTHROPIC_API_KEY=sk-ant-api03-xxxxxxxxxxxxx
GOOGLE_CLOUD_PROJECT=your-project-id
BIGQUERY_DATASET=plateiq
FRONTEND_URL=*
```

(We'll update `FRONTEND_URL` after deploying frontend)

4. Click "Deploy"

### ✅ Test Backend

```bash
# Replace with your actual URL
BACKEND_URL="https://plateiq-backend-xxx.run.app"

# Test health endpoint
curl $BACKEND_URL/health

# Expected: {"healthy": true}
```

**Save your backend URL!** You'll need it for the frontend.

📖 **Detailed guide**: See [`backend/DEPLOY.md`](backend/DEPLOY.md)

---

## 2️⃣ Deploy Frontend to Vercel

### Option A: Via Vercel Dashboard (Recommended)

#### Step 1: Push to GitHub

```bash
# From project root
git add .
git commit -m "Setup deployment configs"
git push origin main
```

#### Step 2: Import to Vercel

1. Go to https://vercel.com/new
2. Import your GitHub repository
3. Configure:
   - **Root Directory**: `frontend`
   - **Framework Preset**: Vite
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`

#### Step 3: Add Environment Variable

In Vercel project settings → Environment Variables:
```
VITE_API_URL=https://plateiq-backend-xxx.run.app
```
Replace with your actual Cloud Run backend URL from Step 1.

#### Step 4: Deploy

Click "Deploy" and wait for build to complete!

### Option B: Via CLI

```bash
cd frontend

# Login to Vercel
vercel login

# Deploy to production
vercel --prod

# Set environment variable
vercel env add VITE_API_URL production
# Enter your backend URL when prompted
```

### ✅ Test Frontend

Visit your Vercel URL (e.g., `https://plateiq.vercel.app`)
- You should see the PlateIQ interface
- Try uploading a test plate image

**Save your Vercel URL!** You'll need it for CORS config.

📖 **Detailed guide**: See [`frontend/DEPLOY.md`](frontend/DEPLOY.md)

---

## 3️⃣ Update Backend CORS

Now that you have your frontend URL, update backend to allow it:

### Go back to Cloud Run Console:
1. Open `plateiq-backend` service
2. Click "Edit & Deploy New Revision"
3. Update `FRONTEND_URL` to your Vercel URL:
   ```
   FRONTEND_URL=https://plateiq.vercel.app
   ```
   Or for multiple environments:
   ```
   FRONTEND_URL=https://plateiq.vercel.app,https://plateiq-preview.vercel.app
   ```
4. Click "Deploy"

### ✅ Test Integration

1. Open your frontend URL
2. Go to "Upload Plate" section
3. Upload a test image
4. Verify results appear correctly

---

## 4️⃣ Configure Raspberry Pi

### Update RPi Script

On your Raspberry Pi, update the API endpoint:

```python
# rpi_camera.py (or whatever your script is called)

import requests
import time
from picamera2 import Picamera2  # or your camera library

# UPDATE THIS URL
BACKEND_URL = "https://plateiq-backend-xxx.run.app/api/plates/upload"

def capture_and_upload():
    # Initialize camera
    camera = Picamera2()
    camera.start()
    time.sleep(2)  # Warm up

    # Capture image
    camera.capture_file("plate.jpg")
    camera.stop()

    # Upload to backend
    with open("plate.jpg", "rb") as f:
        files = {"file": ("plate.jpg", f, "image/jpeg")}
        data = {
            "meal_period": "lunch",  # or auto-detect based on time
            "quarter": "Winter",
            "week_in_quarter": 5
        }

        response = requests.post(BACKEND_URL, files=files, data=data)

        if response.status_code == 200:
            result = response.json()
            print(f"✅ Upload successful!")
            print(f"   Items detected: {len(result['items'])}")
            print(f"   Waste estimate: {result['summary']['estimated_waste_g']}g")
        else:
            print(f"❌ Upload failed: {response.status_code}")
            print(response.text)

if __name__ == "__main__":
    capture_and_upload()
```

### Test RPi Upload

```bash
# On Raspberry Pi
python rpi_camera.py
```

You should see successful upload confirmation!

---

## 📊 Architecture Overview

```
┌─────────────────┐
│  Raspberry Pi   │
│   (Camera)      │
└────────┬────────┘
         │ HTTP POST /api/plates/upload
         │
         ▼
┌─────────────────────────────┐
│   Google Cloud Run          │
│   ┌─────────────────────┐   │
│   │  FastAPI Backend    │   │
│   │  - Vision Analysis  │   │
│   │  - ML Predictions   │   │
│   │  - Data Storage     │   │
│   └─────────────────────┘   │
└──────────┬──────────────────┘
           │ CORS-enabled API
           │
           ▼
┌─────────────────────────────┐
│        Vercel               │
│   ┌─────────────────────┐   │
│   │  React Frontend     │   │
│   │  - Dashboard        │   │
│   │  - Analytics        │   │
│   │  - Visualizations   │   │
│   └─────────────────────┘   │
└─────────────────────────────┘
```

---

## 🔒 Security Checklist

- [ ] Anthropic API key stored as secret (not in code)
- [ ] CORS configured to specific domains (not `*` in production)
- [ ] Cloud Run set to require authentication (optional, for sensitive data)
- [ ] API rate limiting configured (if needed)
- [ ] Environment variables never committed to git

### Secure API Key Storage (Recommended)

Instead of environment variables, use Google Secret Manager:

```bash
# Create secret
echo -n "sk-ant-api03-xxx" | gcloud secrets create anthropic-api-key --data-file=-

# Update Cloud Run to use secret
gcloud run services update plateiq-backend \
  --region us-central1 \
  --set-secrets="ANTHROPIC_API_KEY=anthropic-api-key:latest"
```

---

## 📈 Monitoring & Maintenance

### View Logs

**Backend logs:**
```bash
gcloud run services logs read plateiq-backend --region us-central1 --limit 100
```

**Frontend logs:**
- Go to Vercel Dashboard → Your Project → Logs

### Monitor Costs

**Google Cloud:**
- Dashboard: https://console.cloud.google.com/billing
- Set up budget alerts

**Vercel:**
- Free tier: 100GB bandwidth/month
- Monitor: Vercel Dashboard → Usage

**Anthropic API:**
- Dashboard: https://console.anthropic.com/usage
- Set usage limits

### Set Up Alerts

```bash
# Example: Alert on high error rate
gcloud alpha monitoring policies create \
  --notification-channels=YOUR_CHANNEL_ID \
  --display-name="PlateIQ Backend Errors"
```

---

## 🔄 Continuous Deployment (Optional)

### Backend: Cloud Build Trigger

1. Go to [Cloud Build Triggers](https://console.cloud.google.com/cloud-build/triggers)
2. Connect your GitHub repository
3. Create trigger:
   - Event: Push to `main`
   - Included files: `backend/**`
   - Config: `backend/cloudbuild.yaml`

### Frontend: Automatic via Vercel

Already configured! Every push to `main` auto-deploys.

---

## 🧪 Testing Checklist

- [ ] Backend health check responds: `curl $BACKEND_URL/health`
- [ ] Frontend loads without errors
- [ ] Image upload from frontend works
- [ ] Dashboard shows data correctly
- [ ] RPi can upload images successfully
- [ ] CORS allows frontend to call backend
- [ ] Environment variables are set correctly

---

## 🐛 Common Issues & Solutions

### CORS Errors
**Problem**: Frontend can't call backend API
**Solution**:
1. Check `FRONTEND_URL` in Cloud Run env vars
2. Include protocol: `https://yourapp.vercel.app`
3. For multiple URLs: `https://app1.com,https://app2.com`

### 502 Bad Gateway
**Problem**: Cloud Run container crashes
**Solution**:
1. Check logs: `gcloud run services logs read plateiq-backend`
2. Common causes: Missing env vars, port mismatch, dependency issues
3. Test locally: `docker build -t test . && docker run -p 8080:8080 test`

### RPi Connection Timeout
**Problem**: RPi can't reach backend
**Solution**:
1. Verify URL is correct (include `https://`)
2. Test from RPi: `curl https://your-backend.run.app/health`
3. Check RPi internet connection
4. Verify Cloud Run service is running

### Build Failures
**Problem**: Deployment fails during build
**Solution**:
1. Check build logs in Cloud Build or Vercel
2. Test locally: `npm run build` (frontend) or `docker build .` (backend)
3. Verify all dependencies in `package.json`/`requirements.txt`

---

## 💰 Cost Estimates

### Expected Monthly Costs (Low Usage)

**Google Cloud Run:**
- First 2M requests/month: **FREE**
- Typical usage: **$0-5/month**

**Vercel:**
- Hobby plan: **FREE**
- 100GB bandwidth included

**Anthropic API:**
- Depends on usage
- Claude 3.5 Sonnet: ~$3 per 1M input tokens
- Estimate: **$10-50/month** (varies with image uploads)

**Total**: ~$10-60/month for low-moderate usage

### Cost Optimization Tips
1. Use Cloud Run min-instances=0 (scale to zero when idle)
2. Optimize image sizes before uploading
3. Cache prediction results
4. Set API rate limits

---

## 📚 Additional Resources

- [Google Cloud Run Docs](https://cloud.google.com/run/docs)
- [Vercel Docs](https://vercel.com/docs)
- [FastAPI Deployment](https://fastapi.tiangolo.com/deployment/)
- [Anthropic API Docs](https://docs.anthropic.com/)

---

## 🆘 Need Help?

1. Check detailed deployment guides:
   - Backend: [`backend/DEPLOY.md`](backend/DEPLOY.md)
   - Frontend: [`frontend/DEPLOY.md`](frontend/DEPLOY.md)

2. Check logs:
   - Backend: Cloud Run Console → Logs
   - Frontend: Vercel Dashboard → Logs

3. Common issues: See "Common Issues & Solutions" above

---

## ✅ Deployment Complete!

Your PlateIQ system is now live! 🎉

**URLs to save:**
- Backend API: `https://your-backend.run.app`
- Frontend App: `https://your-app.vercel.app`
- Cloud Console: `https://console.cloud.google.com/run`
- Vercel Dashboard: `https://vercel.com/dashboard`

**Next steps:**
1. Test the full workflow (RPi → Backend → Frontend)
2. Set up monitoring and alerts
3. Configure custom domains (optional)
4. Enable continuous deployment (optional)

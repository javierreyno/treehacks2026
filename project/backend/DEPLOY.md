# Backend Deployment Guide - Google Cloud Run

## Prerequisites
- Google Cloud account with billing enabled
- gcloud CLI installed: https://cloud.google.com/sdk/docs/install
- Docker installed (for local testing)

## Quick Start

### 1. Install and Setup gcloud CLI

```bash
# Install gcloud (if not already installed)
# Follow: https://cloud.google.com/sdk/docs/install

# Login to Google Cloud
gcloud auth login

# Set your project
gcloud config set project YOUR_PROJECT_ID

# Enable required APIs
gcloud services enable cloudbuild.googleapis.com run.googleapis.com
```

### 2. Deploy Backend

```bash
cd backend

# Make deploy script executable (if not already)
chmod +x deploy.sh

# Run deployment
./deploy.sh
```

The script will:
1. Build Docker image
2. Push to Google Container Registry
3. Deploy to Cloud Run
4. Output your backend URL

## Manual Deployment (Alternative)

If you prefer manual control:

```bash
cd backend

# Build and submit to Cloud Build
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/plateiq-backend

# Deploy to Cloud Run
gcloud run deploy plateiq-backend \
  --image gcr.io/YOUR_PROJECT_ID/plateiq-backend \
  --region us-central1 \
  --platform managed \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --timeout 300 \
  --max-instances 10
```

## Setting Environment Variables

### Via Cloud Console (Recommended for secrets)

1. Go to [Cloud Run Console](https://console.cloud.google.com/run)
2. Click on `plateiq-backend` service
3. Click "Edit & Deploy New Revision"
4. Scroll to "Variables & Secrets"
5. Add these variables:

```
ANTHROPIC_API_KEY=sk-ant-api03-xxxxxxxxxxxxx
GOOGLE_CLOUD_PROJECT=your-project-id
BIGQUERY_DATASET=plateiq
FRONTEND_URL=https://your-app.vercel.app
```

6. Click "Deploy"

### Via CLI

```bash
gcloud run services update plateiq-backend \
  --region us-central1 \
  --set-env-vars "ANTHROPIC_API_KEY=sk-ant-...,GOOGLE_CLOUD_PROJECT=your-project-id,FRONTEND_URL=https://your-app.vercel.app"
```

⚠️ **Security Note**: For sensitive values like API keys, use Secret Manager instead:

```bash
# Create secret
echo -n "sk-ant-api03-xxx" | gcloud secrets create anthropic-api-key --data-file=-

# Grant Cloud Run access
gcloud secrets add-iam-policy-binding anthropic-api-key \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/secretmanager.secretAccessor"

# Update Cloud Run to use secret
gcloud run services update plateiq-backend \
  --region us-central1 \
  --set-secrets="ANTHROPIC_API_KEY=anthropic-api-key:latest"
```

## Environment Variables Reference

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `ANTHROPIC_API_KEY` | ✅ Yes | Claude API key | `sk-ant-api03-xxx` |
| `GOOGLE_CLOUD_PROJECT` | ✅ Yes | GCP Project ID | `plateiq-treehacks` |
| `FRONTEND_URL` | ✅ Yes | Allowed CORS origins | `https://app.vercel.app` |
| `BIGQUERY_DATASET` | ⚠️ Optional | BigQuery dataset name | `plateiq` |
| `PORT` | ⚠️ Auto | Port (set by Cloud Run) | `8080` |

## Testing Your Deployment

### 1. Check health endpoint
```bash
curl https://your-backend-url.run.app/health
```

Expected response:
```json
{"healthy": true}
```

### 2. Test upload endpoint (from RPi or local)
```bash
curl -X POST https://your-backend-url.run.app/api/plates/upload \
  -F "file=@test_plate.jpg" \
  -F "meal_period=lunch"
```

## Monitoring & Logs

### View logs
```bash
gcloud run services logs read plateiq-backend --region us-central1
```

### View in Console
- Logs: https://console.cloud.google.com/run → Select service → Logs
- Metrics: Same page → Metrics tab

### Set up Alerts (Optional)
```bash
# Alert for high error rate
gcloud alpha monitoring policies create \
  --notification-channels=YOUR_CHANNEL_ID \
  --display-name="PlateIQ Error Rate" \
  --condition-threshold-value=5 \
  --condition-threshold-duration=300s
```

## Cost Optimization

Cloud Run pricing:
- **First 2 million requests/month**: FREE
- **CPU**: $0.00002400/vCPU-second
- **Memory**: $0.00000250/GiB-second
- **Requests**: $0.40/million requests

Tips to reduce costs:
1. Set `--min-instances=0` (cold starts OK)
2. Use `--cpu-throttling` for background tasks
3. Optimize container image size
4. Set appropriate `--max-instances` limit

## Continuous Deployment (CI/CD)

### Option 1: Cloud Build Trigger

1. Connect repository to Cloud Build
2. Go to [Cloud Build Triggers](https://console.cloud.google.com/cloud-build/triggers)
3. Create trigger:
   - **Event**: Push to branch
   - **Branch**: `^main$`
   - **Build configuration**: Cloud Build configuration file
   - **Location**: `backend/cloudbuild.yaml`

Now every push to `main` auto-deploys!

### Option 2: GitHub Actions

Create `.github/workflows/deploy-backend.yml`:
```yaml
name: Deploy Backend
on:
  push:
    branches: [main]
    paths: ['backend/**']

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: google-github-actions/setup-gcloud@v1
        with:
          service_account_key: ${{ secrets.GCP_SA_KEY }}
      - run: cd backend && ./deploy.sh
```

## Troubleshooting

### Build fails
```bash
# Check Cloud Build logs
gcloud builds list --limit 5
gcloud builds log BUILD_ID
```

### Container crashes
```bash
# Check logs
gcloud run services logs read plateiq-backend --limit 50

# Common issues:
# - Missing environment variables
# - Port mismatch (must use $PORT)
# - Missing dependencies in requirements.txt
```

### Permission errors
```bash
# Grant Cloud Run permission to access other services
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role="roles/bigquery.dataEditor"
```

### CORS errors
- Verify `FRONTEND_URL` includes your Vercel domain
- Use comma-separated list for multiple origins
- Include protocol (`https://`)

## Updating Deployment

```bash
# After making code changes
cd backend
./deploy.sh

# Or just rebuild and deploy
gcloud run deploy plateiq-backend \
  --source . \
  --region us-central1
```

## Rollback

```bash
# List revisions
gcloud run revisions list --service plateiq-backend --region us-central1

# Rollback to previous revision
gcloud run services update-traffic plateiq-backend \
  --region us-central1 \
  --to-revisions REVISION_NAME=100
```

## Custom Domain (Optional)

```bash
# Map custom domain
gcloud run domain-mappings create \
  --service plateiq-backend \
  --domain api.yourdomain.com \
  --region us-central1

# Follow DNS instructions provided
```

## Cleanup

```bash
# Delete service
gcloud run services delete plateiq-backend --region us-central1

# Delete Docker images
gcloud container images delete gcr.io/YOUR_PROJECT_ID/plateiq-backend
```

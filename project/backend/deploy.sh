#!/bin/bash

# PlateIQ Backend - Google Cloud Run Deployment Script
# This script deploys the FastAPI backend to Google Cloud Run

set -e  # Exit on error

echo "🚀 Deploying PlateIQ Backend to Google Cloud Run..."

# Configuration
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-pare-treehacks}"
SERVICE_NAME="plateiq-backend"
REGION="us-central1"  # Change to your preferred region
IMAGE_NAME="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo "❌ Error: gcloud CLI is not installed"
    echo "Install it from: https://cloud.google.com/sdk/docs/install"
    exit 1
fi

# Check if logged in
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    echo "❌ Error: Not logged in to gcloud"
    echo "Run: gcloud auth login"
    exit 1
fi

# Set project
echo "📋 Setting project to: ${PROJECT_ID}"
gcloud config set project ${PROJECT_ID}

# Enable required APIs
echo "🔧 Enabling required APIs..."
gcloud services enable cloudbuild.googleapis.com run.googleapis.com

# Build and push Docker image
echo "🐳 Building Docker image..."
gcloud builds submit --tag ${IMAGE_NAME}

# Deploy to Cloud Run
echo "☁️  Deploying to Cloud Run..."
gcloud run deploy ${SERVICE_NAME} \
  --image ${IMAGE_NAME} \
  --region ${REGION} \
  --platform managed \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --timeout 300 \
  --max-instances 10 \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=${PROJECT_ID}" \
  --quiet

# Get the service URL
SERVICE_URL=$(gcloud run services describe ${SERVICE_NAME} --region ${REGION} --format 'value(status.url)')

echo ""
echo "✅ Deployment complete!"
echo "🌐 Backend URL: ${SERVICE_URL}"
echo ""
echo "⚠️  IMPORTANT: Set these environment variables in Cloud Run Console:"
echo "   - ANTHROPIC_API_KEY: Your Anthropic API key"
echo "   - FRONTEND_URL: Your Vercel frontend URL (for CORS)"
echo "   - BIGQUERY_DATASET: ${BIGQUERY_DATASET:-plateiq}"
echo ""
echo "🔗 Cloud Run Console: https://console.cloud.google.com/run/detail/${REGION}/${SERVICE_NAME}/revisions?project=${PROJECT_ID}"
echo ""
echo "📝 Next steps:"
echo "   1. Set environment variables in Cloud Run Console"
echo "   2. Update frontend VITE_API_URL to: ${SERVICE_URL}"
echo "   3. Deploy frontend to Vercel"

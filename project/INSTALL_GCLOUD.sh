#!/bin/bash
# Google Cloud SDK Installation Script for Ubuntu/Debian
# Run this script to install gcloud CLI

set -e

echo "🔧 Installing Google Cloud SDK..."

# Add Google Cloud package repository
echo "📦 Adding Google Cloud repository..."
curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg

echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list

# Update and install
echo "📥 Installing gcloud CLI..."
sudo apt-get update
sudo apt-get install -y google-cloud-cli

# Verify installation
echo ""
echo "✅ Installation complete!"
gcloud version

echo ""
echo "🚀 Next steps:"
echo "   1. Run: gcloud auth login"
echo "   2. Run: cd backend && ./deploy.sh"

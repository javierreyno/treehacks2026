# Frontend Deployment Guide - Vercel

## Prerequisites
- Vercel account (free): https://vercel.com/signup
- Vercel CLI (optional): `npm i -g vercel`

## Option 1: Deploy via Vercel Dashboard (Recommended)

### Step 1: Push to GitHub
```bash
# From project root
git add .
git commit -m "Prepare for deployment"
git push origin main
```

### Step 2: Import Project in Vercel
1. Go to https://vercel.com/new
2. Import your GitHub repository
3. Vercel will auto-detect Vite configuration
4. Configure project:
   - **Framework Preset**: Vite
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`

### Step 3: Set Environment Variables
In Vercel project settings → Environment Variables, add:
```
VITE_API_URL=https://your-backend-url.run.app
```
⚠️ Replace with your actual Cloud Run backend URL

### Step 4: Deploy
Click "Deploy" - Vercel will build and deploy automatically!

## Option 2: Deploy via CLI

```bash
cd frontend

# Install Vercel CLI if not already installed
npm i -g vercel

# Login to Vercel
vercel login

# Deploy (first time - follow prompts)
vercel

# Or deploy to production directly
vercel --prod
```

### Set environment variable via CLI:
```bash
vercel env add VITE_API_URL production
# Enter: https://your-backend-url.run.app
```

## After Deployment

1. **Get your Vercel URL** (e.g., `https://plateiq.vercel.app`)
2. **Update Backend CORS**: Add your Vercel URL to backend `FRONTEND_URL` environment variable
3. **Test the integration**: Upload a plate image and verify it works!

## Automatic Deployments

Once connected to GitHub:
- **Every push to `main`** → Production deployment
- **Every pull request** → Preview deployment
- You get unique URLs for each deployment

## Troubleshooting

### API calls failing?
- Check `VITE_API_URL` is set correctly in Vercel
- Verify backend CORS allows your Vercel domain
- Check browser console for errors

### Build failing?
- Verify all dependencies are in `package.json`
- Check build logs in Vercel dashboard
- Test build locally: `npm run build`

## Custom Domain (Optional)

1. Go to Vercel project → Settings → Domains
2. Add your custom domain
3. Update DNS records as instructed
4. SSL is automatic!

## Environment Variables Reference

| Variable | Description | Example |
|----------|-------------|---------|
| `VITE_API_URL` | Backend API base URL | `https://plateiq-backend-xyz.run.app` |

## Useful Commands

```bash
# List deployments
vercel ls

# View logs
vercel logs

# Remove deployment
vercel remove [deployment-url]

# Link local project to Vercel
vercel link
```

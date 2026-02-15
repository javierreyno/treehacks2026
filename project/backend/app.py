"""PlateIQ Backend v3 — FastAPI with exact food list."""

import os
from dotenv import load_dotenv
load_dotenv()

import json, base64
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from vision import analyze_plate_image
from predictor import WastePredictor
from agent import PlateIQAgent
from weather import get_current_weather, is_exam_week

# ═══════════════════════════════════════════════════════════════════
# TIER-BASED COST CONFIGURATION
# ═══════════════════════════════════════════════════════════════════
# Costs are per portion (150g serving) and include ingredients + prep

ITEM_COSTS = {
    # Proteins (highest cost - meat/fish)
    "fish": 5.50,
    "grilled_chicken": 3.50,
    "fried_chicken": 3.00,
    "ground_beef": 3.25,
    "tofu": 2.00,
    "plant_based_protein": 2.50,
    "beans": 0.75,
    "lentils": 0.60,

    # Entrees (prepared items)
    "pizza": 2.50,
    "burgers": 3.00,
    "mac_and_cheese": 1.75,
    "chicken_tenders": 2.75,
    "french_fries": 1.00,

    # Carbs (bulk starches)
    "white_rice": 0.40,
    "brown_rice": 0.50,
    "fried_rice": 1.25,
    "pasta": 0.75,
    "quinoa": 1.50,
    "mashed_potatoes": 0.80,
    "roasted_potatoes": 0.90,
    "noodles": 0.85,

    # Vegetables (produce + prep)
    "broccoli": 1.20,
    "carrots": 0.60,
    "green_beans": 1.00,
    "spinach": 1.40,
    "mixed_vegetables": 1.10,
    "roasted_vegetables": 1.30,
    "salad_greens": 1.25,
    "brussels_sprouts": 1.80,

    # Salad bar (raw produce)
    "lettuce": 0.50,
    "tomatoes": 0.75,
    "cucumbers": 0.70,
    "salad_mix": 1.00,

    # Desserts (baked goods)
    "cookies": 0.50,
    "cake": 1.50,
    "ice_cream": 1.25,
    "brownies": 0.75,
}

# Fallback costs by category if item not found
CATEGORY_FALLBACK_COSTS = {
    "proteins": 3.00,
    "entrees": 2.25,
    "carbs": 0.85,
    "vegetables": 1.10,
    "salad_bar": 0.80,
    "desserts": 1.00,
}

def get_item_cost(item_name: str, category: str = "unknown") -> float:
    """Get cost per portion for an item, with category fallback."""
    return ITEM_COSTS.get(item_name, CATEGORY_FALLBACK_COSTS.get(category, 2.00))

app = FastAPI(title="PlateIQ API", version="3.0.0")
allowed_origins = os.environ.get("FRONTEND_URL", "*").split(",")
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

predictor = WastePredictor(model_dir="./model_output")
agent = PlateIQAgent()

# Store recent uploads so the frontend can poll for RPi results
recent_uploads = []


class ChatRequest(BaseModel):
    message: str
    conversation_history: list = []

class PredictRequest(BaseModel):
    items: list[dict]
    temp_f: float
    is_raining: bool = False
    day_of_week: str
    quarter: str = "Winter"
    week_in_quarter: int = 5
    is_exam_week: bool = False


@app.get("/")
async def root():
    return {"status": "ok", "service": "PlateIQ", "version": "3.0"}

@app.get("/health")
async def health():
    return {"healthy": True}


@app.post("/api/plates/upload")
async def upload_plate(
    file: UploadFile = File(...),
    meal_period: str = None,
    quarter: str = "Winter",
    week_in_quarter: int = 5,
    # Optional manual overrides for weather context
    temp_f: float = None,
    is_raining: bool = None
):
    """
    Upload a plate image for waste analysis.
    Meal period is auto-detected based on time if not provided.
    Weather context (temp_f, is_raining) is auto-detected if not provided.
    """
    contents = await file.read()
    b64 = base64.b64encode(contents).decode("utf-8")
    vision = await analyze_plate_image(b64, file.content_type or "image/jpeg")

    # DEBUG: Log vision results
    print("\n=== VISION ANALYSIS DEBUG ===")
    print(f"Items detected: {len(vision['items'])}")
    for item in vision["items"]:
        print(f"  - {item.get('item')}: {item.get('pct_remaining')}% remaining, {item.get('est_weight_g')}g estimated")
    print(f"Raw response: {vision.get('raw_response', 'N/A')[:200]}...")
    print("============================\n")

    # Get current context (weather, traffic, etc.)
    today = datetime.now()
    day_of_week = today.strftime("%A")

    # Auto-detect meal period based on time if not provided
    if meal_period is None:
        hour = today.hour
        if hour < 11:
            meal_period = "breakfast"
        elif hour >= 11 and hour < 14:
            meal_period = "lunch"
        elif hour >= 17:
            meal_period = "dinner"
        else:
            meal_period = "lunch"  # Default for afternoon (2-5pm)

    # Fetch weather if not manually provided
    if temp_f is None or is_raining is None:
        weather = await get_current_weather()
        temp_f = temp_f or weather["temp_f"]
        is_raining = is_raining if is_raining is not None else weather["is_raining"]

    # Auto-detect exam week
    exam_week = is_exam_week(week_in_quarter, quarter)

    # Build context for predictions
    context = {
        "temp_f": temp_f,
        "is_raining": is_raining,
        "day_of_week": day_of_week,
        "is_exam_week": exam_week
    }

    enriched = []
    for item in vision["items"]:
        # Use food category as station (since we removed station parameter)
        station = item.get("category", "unknown")

        pred = predictor.predict(
            item=item["item"],
            station=station,
            meal_period=meal_period,
            temp_f=temp_f,
            day_of_week=day_of_week,
            quarter=quarter,
            week_in_quarter=week_in_quarter
        )
        # Determine risk from ACTUAL observed waste, not model prediction
        actual_pct = item.get("pct_remaining", 0) / 100
        risk = "high" if actual_pct > 0.40 else "medium" if actual_pct > 0.25 else "low"

        enriched.append({
            **item,
            "predicted_typical_waste": pred["predicted_waste_pct_display"],
            "risk_level": risk
        })

    waste_g = sum(i.get("est_weight_g", 0) * i.get("pct_remaining", 0) / 100 for i in vision["items"])

    # Save uploaded data to CSV for dashboard with full context
    _save_plate_to_csv(
        vision["items"], enriched, meal_period, quarter, week_in_quarter,
        temp_f, is_raining, exam_week
    )

    result = {
        "plate_id": f"plate_{today.strftime('%Y%m%d_%H%M%S')}",
        "timestamp": today.isoformat(),
        "items": enriched,
        "context": context,  # Return context so frontend can display it
        "summary": {
            "total_items": len(enriched),
            "estimated_waste_g": round(waste_g, 1),
            "high_risk": [i["item"] for i in enriched if i["risk_level"] == "high"]
        }
    }
    # Include vision error if present so clients can debug
    if "error" in vision:
        result["vision_error"] = vision["error"]

    # Store for frontend polling (keep last 20)
    recent_uploads.append(result)
    if len(recent_uploads) > 20:
        recent_uploads.pop(0)

    return result


@app.get("/api/plates/recent")
async def get_recent_uploads(since: str = None):
    """Return uploads newer than `since` timestamp (ISO format) for frontend polling."""
    if not since:
        return {"uploads": recent_uploads[-5:]}
    return {"uploads": [u for u in recent_uploads if u["timestamp"] > since]}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    return await agent.chat(req.message, req.conversation_history)

@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    async def gen():
        async for chunk in agent.chat_stream(req.message, req.conversation_history):
            yield f"data: {json.dumps(chunk)}\n\n"
        yield "data: [DONE]\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream")


@app.post("/api/predict")
async def predict(req: PredictRequest):
    ctx = {"day_of_week": req.day_of_week, "temp_f": req.temp_f,
           "is_raining": req.is_raining, "quarter": req.quarter,
           "week_in_quarter": req.week_in_quarter, "is_exam_week": req.is_exam_week}
    results = predictor.predict_menu(req.items, ctx)
    return {"predictions": results, "context": ctx}


@app.get("/api/dashboard/summary")
async def summary():
    import pandas as pd
    df = pd.read_csv("./data/waste_logs.csv")

    # Handle empty dataset
    if len(df) == 0:
        return {
            "total_records": 0, "total_items": 0,
            "avg_waste_pct": 0, "total_waste_kg": 0, "total_cost_usd": 0,
            "avg_scan_count": 0, "top_waste_items": {}, "waste_by_category": {},
            "waste_by_meal": {}, "waste_by_quarter": {}, "waste_by_week": {}
        }

    return {
        "total_records": len(df), "total_items": int(df["item"].nunique()),
        "avg_waste_pct": round(float(df["waste_pct"].mean()), 3),
        "total_waste_kg": round(float(df["waste_kg"].sum()), 1),
        "total_cost_usd": round(float(df["cost_usd"].sum()), 2),
        "avg_scan_count": round(float(df["scan_count"].mean()), 0) if "scan_count" in df.columns else 0,
        "top_waste_items": df.groupby("item")["waste_pct"].mean().sort_values(ascending=False).head(8).round(3).to_dict(),
        "waste_by_category": df.groupby("food_category")["waste_pct"].mean().sort_values(ascending=False).round(3).to_dict(),
        "waste_by_meal": df.groupby("meal_period")["waste_pct"].mean().round(3).to_dict(),
        "waste_by_quarter": df.groupby("quarter")["waste_pct"].mean().round(3).to_dict(),
        "waste_by_week": df.groupby("week_in_quarter")["waste_pct"].mean().round(3).to_dict(),
    }

@app.get("/api/dashboard/trends")
async def trends():
    import pandas as pd
    df = pd.read_csv("./data/waste_logs.csv")

    # Handle empty dataset
    if len(df) == 0:
        return {"daily_trends": []}

    # Dynamically include scan_count if it exists in the data
    agg_dict = {"waste_pct":"mean","waste_kg":"sum","cost_usd":"sum",
                "temp_f":"first","is_raining":"first",
                "quarter":"first","week_in_quarter":"first"}
    if "scan_count" in df.columns:
        agg_dict["scan_count"] = "first"

    daily = df.groupby("date").agg(agg_dict).round(3).reset_index()
    return {"daily_trends": daily.to_dict(orient="records")}

def _save_plate_to_csv(vision_items, enriched_items, meal_period, quarter, week_in_quarter,
                        temp_f, is_raining, is_exam_week_flag):
    """Append uploaded plate data to waste_logs.csv for dashboard updates with full context."""
    import pandas as pd

    csv_path = "./data/waste_logs.csv"
    today = datetime.now()

    # Read existing CSV to append new data
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        print(f"[CSV] ERROR reading {csv_path}: {e}")
        return

    # Use constant defaults for hard-to-measure features
    scan_count = 700
    num_items_on_menu = len(set(item.get("item") for item in vision_items))
    num_stations_open = 3

    new_rows = []
    for vision_item, enriched_item in zip(vision_items, enriched_items):
        # Extract data from uploaded plate
        item_name = vision_item.get("item", "unknown")
        pct_remaining = vision_item.get("pct_remaining", 0) / 100  # Convert to decimal
        est_weight_g = vision_item.get("est_weight_g", 100)
        # Use food category as both station and food_category (station removed as separate param)
        food_cat = enriched_item.get("category", "unknown")
        item_station = food_cat  # Station is now derived from food category

        # Estimate portions (assume 150g per portion)
        portions_served = max(1, round(est_weight_g / 150))
        portions_wasted = portions_served * pct_remaining
        waste_kg = (est_weight_g * pct_remaining) / 1000

        # Get item-specific cost per portion (tier-based)
        cost_per_portion = get_item_cost(item_name, food_cat)
        cost_usd = portions_wasted * cost_per_portion

        # Create new row matching CSV structure
        new_row = {
            "date": today.strftime("%Y-%m-%d"),
            "quarter": quarter,
            "week_in_quarter": week_in_quarter,
            "is_exam_week": is_exam_week_flag,  # Auto-detected
            "day_of_week": today.strftime("%A"),
            "meal_period": meal_period,
            "station": item_station,
            "item": item_name,
            "food_category": food_cat,
            "temp_f": temp_f,  # Real weather data
            "is_raining": is_raining,  # Real weather data
            "scan_count": scan_count,  # Constant default
            "num_items_on_menu": num_items_on_menu,  # Counted from upload
            "num_stations_open": num_stations_open,  # Constant default
            "portions_served": portions_served,
            "portions_wasted": round(portions_wasted, 2),
            "waste_pct": round(pct_remaining, 3),
            "waste_kg": round(waste_kg, 2),
            "cost_usd": round(cost_usd, 2)
        }
        new_rows.append(new_row)

    if new_rows:
        # Append new rows to CSV
        new_df = pd.DataFrame(new_rows)
        df = pd.concat([df, new_df], ignore_index=True)
        df.to_csv(csv_path, index=False)


@app.get("/api/dashboard/correlations")
async def correlations():
    """Find key trends and correlations in the data."""
    import pandas as pd
    df = pd.read_csv("./data/waste_logs.csv")

    # Handle empty dataset
    if len(df) == 0:
        return {"insights": [], "message": "No data yet. Upload plates to see insights!"}

    insights = []

    # 1. Weather impact on food categories
    rain_impact = df.groupby(['is_raining', 'food_category'])['waste_pct'].mean().unstack()
    for cat in rain_impact.columns:
        if True in rain_impact.index and False in rain_impact.index:
            rainy = rain_impact.loc[True, cat] if True in rain_impact.index else 0
            sunny = rain_impact.loc[False, cat] if False in rain_impact.index else 0
            diff = rainy - sunny
            if abs(diff) > 0.03:  # 3% threshold
                direction = "higher" if diff > 0 else "lower"
                insights.append({
                    "type": "weather",
                    "title": f"{cat.title()} waste {direction} on rainy days",
                    "description": f"{abs(diff)*100:.1f}% {'more' if diff > 0 else 'less'} waste when raining",
                    "metric": f"{rainy*100:.1f}% (rainy) vs {sunny*100:.1f}% (sunny)",
                    "impact": abs(diff)
                })

    # 2. Temperature impact on specific items
    temp_bins = pd.cut(df['temp_f'], bins=[40, 60, 70, 100], labels=['cold', 'mild', 'warm'])
    for item in ['broccoli', 'white_rice', 'salad_greens', 'grilled_chicken']:
        item_data = df[df['item'] == item].copy()
        if len(item_data) > 0:
            item_data['temp_bin'] = pd.cut(item_data['temp_f'], bins=[40, 60, 70, 100], labels=['cold', 'mild', 'warm'])
            temp_waste = item_data.groupby('temp_bin', observed=True)['waste_pct'].mean()
            if len(temp_waste) >= 2:
                max_temp = temp_waste.idxmax()
                min_temp = temp_waste.idxmin()
                diff = temp_waste.max() - temp_waste.min()
                if diff > 0.05:  # 5% threshold
                    insights.append({
                        "type": "temperature",
                        "title": f"{item.replace('_', ' ').title()} waste peaks in {max_temp} weather",
                        "description": f"{diff*100:.1f}% more waste in {max_temp} vs {min_temp} conditions",
                        "metric": f"{temp_waste.max()*100:.1f}% ({max_temp}) vs {temp_waste.min()*100:.1f}% ({min_temp})",
                        "impact": diff
                    })

    # 3. Day of week patterns (need at least 2 different days)
    dow_waste = df.groupby('day_of_week')['waste_pct'].mean().sort_values()
    if len(dow_waste) >= 2:
        best_day = dow_waste.idxmin()
        worst_day = dow_waste.idxmax()
        insights.append({
            "type": "timing",
            "title": f"{worst_day}s have highest waste",
            "description": f"{(dow_waste[worst_day] - dow_waste[best_day])*100:.1f}% more than {best_day}s",
            "metric": f"{dow_waste[worst_day]*100:.1f}% vs {dow_waste[best_day]*100:.1f}%",
            "impact": dow_waste[worst_day] - dow_waste[best_day]
        })

    # 4. Exam week impact
    exam_impact = df.groupby('is_exam_week')['waste_pct'].mean()
    if True in exam_impact.index and False in exam_impact.index:
        diff = exam_impact[True] - exam_impact[False]
        direction = "higher" if diff > 0 else "lower"
        insights.append({
            "type": "academic",
            "title": f"Exam week waste {direction}",
            "description": f"{abs(diff)*100:.1f}% {'more' if diff > 0 else 'less'} waste during exams",
            "metric": f"{exam_impact[True]*100:.1f}% (exams) vs {exam_impact[False]*100:.1f}% (normal)",
            "impact": abs(diff)
        })

    # 5. High-traffic correlation (need enough data for quartiles)
    if len(df) >= 4:
        high_traffic = df[df['scan_count'] > df['scan_count'].quantile(0.75)]
        low_traffic = df[df['scan_count'] < df['scan_count'].quantile(0.25)]
        if len(high_traffic) > 0 and len(low_traffic) > 0:
            high_waste = high_traffic['waste_pct'].mean()
            low_waste = low_traffic['waste_pct'].mean()
            diff = high_waste - low_waste
            direction = "higher" if diff > 0 else "lower"
            insights.append({
                "type": "volume",
                "title": f"High-traffic meals have {direction} waste",
                "description": f"{abs(diff)*100:.1f}% {'more' if diff > 0 else 'less'} waste when busy",
                "metric": f"{high_waste*100:.1f}% (busy) vs {low_waste*100:.1f}% (slow)",
                "impact": abs(diff)
            })

    # Sort by impact and return top insights
    insights.sort(key=lambda x: x['impact'], reverse=True)
    return {"insights": insights[:8]}


@app.get("/api/dashboard/weekly-suggestions")
async def weekly_suggestions():
    """Generate food adjustment suggestions for each day of the upcoming week."""
    import pandas as pd
    from datetime import timedelta

    df = pd.read_csv("./data/waste_logs.csv")
    if len(df) == 0:
        return {"days": [], "message": "No data yet. Upload plates to see suggestions!"}

    days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    today = datetime.now()

    # Compute per-item, per-day average waste from historical data
    item_day_waste = df.groupby(["day_of_week", "item", "food_category"])["waste_pct"].agg(
        ["mean", "count"]
    ).reset_index()
    item_day_waste.columns = ["day_of_week", "item", "food_category", "avg_waste", "sample_count"]

    # Overall item averages for comparison
    item_avg = df.groupby("item")["waste_pct"].mean().to_dict()

    # Build suggestions for each day of the week
    weekly = []
    for offset in range(7):
        day_date = today + timedelta(days=offset)
        day_name = days_order[day_date.weekday()]

        day_data = item_day_waste[item_day_waste["day_of_week"] == day_name].copy()
        suggestions = []

        if len(day_data) == 0:
            weekly.append({
                "day": day_name,
                "date": day_date.strftime("%b %d"),
                "is_today": offset == 0,
                "suggestions": [{"text": "Not enough data for this day", "type": "info", "impact": "low"}],
            })
            continue

        # Strategy 1: Items that waste MORE on this day vs their overall average
        for _, row in day_data.iterrows():
            item = row["item"]
            day_waste = row["avg_waste"]
            overall = item_avg.get(item, 0)
            diff = day_waste - overall

            if diff > 0.02 and day_waste > 0.28 and row["sample_count"] >= 2:
                item_display = item.replace("_", " ").title()
                suggestions.append({
                    "text": f"Reduce {item_display} portions",
                    "detail": f"{day_waste*100:.0f}% wasted vs {overall*100:.0f}% avg",
                    "type": "reduce",
                    "impact": "high" if diff > 0.05 else "medium",
                    "category": row["food_category"],
                    "_sort_score": diff,
                })

        # Strategy 2: Items that waste LESS on this day — good to promote
        for _, row in day_data.iterrows():
            item = row["item"]
            day_waste = row["avg_waste"]
            overall = item_avg.get(item, 0)
            diff = overall - day_waste

            if diff > 0.02 and day_waste < 0.24 and row["sample_count"] >= 2:
                item_display = item.replace("_", " ").title()
                suggestions.append({
                    "text": f"Feature {item_display}",
                    "detail": f"Only {day_waste*100:.0f}% wasted ({diff*100:.0f}% below avg)",
                    "type": "increase",
                    "impact": "medium",
                    "category": row["food_category"],
                    "_sort_score": diff,
                })

        # Strategy 3: If no relative suggestions found, use absolute waste levels
        if not suggestions:
            # Highest waste items on this day (reduce)
            high_waste = day_data[day_data["avg_waste"] > 0.35].nlargest(2, "avg_waste")
            for _, row in high_waste.iterrows():
                item_display = row["item"].replace("_", " ").title()
                suggestions.append({
                    "text": f"Reduce {item_display} portions",
                    "detail": f"{row['avg_waste']*100:.0f}% avg waste on {day_name}s",
                    "type": "reduce",
                    "impact": "high" if row["avg_waste"] > 0.40 else "medium",
                    "category": row["food_category"],
                    "_sort_score": row["avg_waste"],
                })
            # Lowest waste items (promote)
            low_waste = day_data[day_data["avg_waste"] < 0.18].nsmallest(1, "avg_waste")
            for _, row in low_waste.iterrows():
                item_display = row["item"].replace("_", " ").title()
                suggestions.append({
                    "text": f"Feature {item_display}",
                    "detail": f"Only {row['avg_waste']*100:.0f}% waste — popular choice",
                    "type": "increase",
                    "impact": "medium",
                    "category": row["food_category"],
                    "_sort_score": 0.5 - row["avg_waste"],
                })

        # Sort: reductions first, then increases, by impact score
        type_order = {"reduce": 0, "increase": 1, "info": 2}
        suggestions.sort(key=lambda s: (type_order.get(s["type"], 2), -s.get("_sort_score", 0)))

        # Clean up internal sort key and limit to 3
        for s in suggestions:
            s.pop("_sort_score", None)
        suggestions = suggestions[:3]

        if not suggestions:
            suggestions = [{"text": "Menu looks good as-is", "type": "info", "impact": "low"}]

        weekly.append({
            "day": day_name,
            "date": day_date.strftime("%b %d"),
            "is_today": offset == 0,
            "suggestions": suggestions,
        })

    return {"days": weekly}


@app.post("/api/data/clear")
async def clear_data():
    """Reset data to minimal dataset."""
    import shutil

    csv_path = "./data/waste_logs.csv"
    minimal_dataset_path = "./data/minimal_dataset.csv"

    try:
        # Restore from minimal dataset
        shutil.copy2(minimal_dataset_path, csv_path)

        return {"status": "success", "message": "Data reset to minimal dataset"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reset data: {str(e)}")


@app.post("/api/data/restore")
async def restore_data():
    """Restore data from backup."""
    import shutil
    import os

    csv_path = "./data/waste_logs.csv"
    backup_path = "./data/waste_logs_backup.csv"

    try:
        # Check if backup exists
        if not os.path.exists(backup_path):
            raise HTTPException(status_code=404, detail="No backup found")

        # Restore from backup
        shutil.copy2(backup_path, csv_path)

        return {"status": "success", "message": "Data restored from backup"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to restore data: {str(e)}")


@app.get("/api/costs")
async def get_costs():
    """Get all item costs and category fallbacks."""
    return {
        "item_costs": ITEM_COSTS,
        "category_fallbacks": CATEGORY_FALLBACK_COSTS,
        "info": "Costs are per portion (150g serving) including ingredients + prep"
    }


@app.get("/api/costs/summary")
async def get_cost_summary():
    """Get cost summary grouped by category with stats."""
    import pandas as pd

    # Convert to DataFrame for analysis
    items_list = [
        {"item": item, "cost": cost, "category": category}
        for category, items_in_cat in {
            "proteins": ["fish", "grilled_chicken", "fried_chicken", "ground_beef", "tofu", "plant_based_protein", "beans", "lentils"],
            "entrees": ["pizza", "burgers", "mac_and_cheese", "chicken_tenders", "french_fries"],
            "carbs": ["white_rice", "brown_rice", "fried_rice", "pasta", "quinoa", "mashed_potatoes", "roasted_potatoes", "noodles"],
            "vegetables": ["broccoli", "carrots", "green_beans", "spinach", "mixed_vegetables", "roasted_vegetables", "salad_greens", "brussels_sprouts"],
            "salad_bar": ["lettuce", "tomatoes", "cucumbers", "salad_mix"],
            "desserts": ["cookies", "cake", "ice_cream", "brownies"],
        }.items()
        for item in items_in_cat
        if item in ITEM_COSTS
        for cost in [ITEM_COSTS[item]]
    ]

    df = pd.DataFrame(items_list)

    summary = df.groupby("category").agg({
        "cost": ["min", "max", "mean", "count"]
    }).round(2)

    summary.columns = ["min_cost", "max_cost", "avg_cost", "item_count"]

    return {
        "by_category": summary.to_dict(orient="index"),
        "overall_stats": {
            "total_items": len(ITEM_COSTS),
            "min_cost": float(df["cost"].min()),
            "max_cost": float(df["cost"].max()),
            "avg_cost": round(float(df["cost"].mean()), 2),
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))

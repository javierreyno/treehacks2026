"""PlateIQ Backend v3 — FastAPI with exact food list."""

import os, json, base64
from datetime import datetime
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv
from vision import analyze_plate_image
from predictor import WastePredictor
from agent import PlateIQAgent

load_dotenv()
app = FastAPI(title="PlateIQ API", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

predictor = WastePredictor(model_dir="./model_output")
agent = PlateIQAgent()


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
    scan_count: int = 700


@app.get("/")
async def root():
    return {"status": "ok", "service": "PlateIQ", "version": "3.0"}

@app.get("/health")
async def health():
    return {"healthy": True}


@app.post("/api/plates/upload")
async def upload_plate(file: UploadFile = File(...), meal_period: str = "lunch",
                       station: str = "unknown", quarter: str = "Winter",
                       week_in_quarter: int = 5):
    contents = await file.read()
    b64 = base64.b64encode(contents).decode("utf-8")
    vision = await analyze_plate_image(b64, file.content_type or "image/jpeg")

    enriched = []
    for item in vision["items"]:
        pred = predictor.predict(item=item["item"], station=item.get("category", station),
            meal_period=meal_period, temp_f=65, day_of_week=datetime.now().strftime("%A"),
            quarter=quarter, week_in_quarter=week_in_quarter)
        enriched.append({**item, "predicted_typical_waste": pred["predicted_waste_pct_display"],
                         "risk_level": pred["risk_level"]})

    waste_g = sum(i.get("est_weight_g", 0) * i.get("pct_remaining", 0) / 100 for i in vision["items"])
    return {"plate_id": f"plate_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "timestamp": datetime.now().isoformat(), "items": enriched,
            "summary": {"total_items": len(enriched), "estimated_waste_g": round(waste_g, 1),
                        "high_risk": [i["item"] for i in enriched if i["risk_level"] == "high"]}}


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
           "week_in_quarter": req.week_in_quarter, "is_exam_week": req.is_exam_week,
           "scan_count": req.scan_count,
           "num_stations_open": len(set(i.get("station","") for i in req.items)),
           "num_items_on_menu": len(req.items)}
    results = predictor.predict_menu(req.items, ctx)
    return {"predictions": results, "context": ctx}


@app.get("/api/dashboard/summary")
async def summary():
    import pandas as pd
    df = pd.read_csv("./data/waste_logs.csv")
    return {
        "total_records": len(df), "total_items": int(df["item"].nunique()),
        "avg_waste_pct": round(float(df["waste_pct"].mean()), 3),
        "total_waste_kg": round(float(df["waste_kg"].sum()), 1),
        "total_cost_usd": round(float(df["cost_usd"].sum()), 2),
        "avg_scan_count": round(float(df["scan_count"].mean()), 0),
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
    daily = df.groupby("date").agg({"waste_pct":"mean","waste_kg":"sum","cost_usd":"sum",
        "scan_count":"first","temp_f":"first","is_raining":"first",
        "quarter":"first","week_in_quarter":"first"}).round(3).reset_index()
    return {"daily_trends": daily.to_dict(orient="records")}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=True)

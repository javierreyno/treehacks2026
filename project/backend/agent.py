"""PlateIQ Agent v3 — exact food list, quarter system, scan normalization."""

import os, json
import pandas as pd, numpy as np
import anthropic
from predictor import WastePredictor

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
predictor = WastePredictor(model_dir="./model_output")
waste_df = pd.read_csv("./data/waste_logs.csv")
context_df = pd.read_csv("./data/daily_context.csv")
menu_df = pd.read_csv("./data/menu_schedule.csv")

SYSTEM_PROMPT = """You are PlateIQ, an AI dining waste analyst for a university on the quarter system.

You have tools to query waste data, context, menus, correlations, and a predictive model.
ALWAYS use them — never guess numbers.

The data tracks these food items across 6 station categories:
- Vegetables: broccoli, carrots, green_beans, spinach, mixed_vegetables, roasted_vegetables, salad_greens, brussels_sprouts
- Carbs: pasta, white_rice, brown_rice, fried_rice, quinoa, mashed_potatoes, roasted_potatoes, noodles, pancakes, waffles
- Proteins: grilled_chicken, fried_chicken, tofu, ground_beef, fish, plant_based_protein, beans, lentils, steak, eggs, sausage
- Entrees: pizza, burgers, french_fries, chicken_tenders, mac_and_cheese
- Salad bar: lettuce, tomatoes, cucumbers, salad_mix
- Desserts: cookies, cake, ice_cream, brownies, muffin
- Fruits: apples, bananas, berries

Model input factors:
- Weather: temperature (°F) and rain
- Day of week
- Quarter (Fall/Winter/Spring) and week (1-10, week 10 = exams)
- Menu items offered + number of stations
- Scan-in count (diners that meal — use to normalize comparisons)

Key patterns: vegetables waste most (~37%); entrees/desserts waste least (~15%);
warm days → less rice waste, more salad eaten; rain → comfort food popular;
exam week → grab-and-go items (pizza, burgers, chicken_tenders) waste less;
early quarter weeks 1-2 → exploration → higher waste.

Always normalize by scan count, give specific numbers, end with actionable recommendations."""

TOOLS = [
    {"name": "query_waste_data",
     "description": "Query historical waste data with filters. Can group by item, station, meal_period, quarter, week_in_quarter, day_of_week, food_category, date.",
     "input_schema": {"type": "object", "properties": {
         "item": {"type": "string"}, "station": {"type": "string"},
         "meal_period": {"type": "string"}, "quarter": {"type": "string"},
         "week_in_quarter": {"type": "integer"}, "is_exam_week": {"type": "boolean"},
         "food_category": {"type": "string"}, "date_from": {"type": "string"},
         "date_to": {"type": "string"}, "group_by": {"type": "string"}}}},
    {"name": "get_daily_context",
     "description": "Get weather, scan counts, event context for dates.",
     "input_schema": {"type": "object", "properties": {
         "date": {"type": "string"}, "date_from": {"type": "string"},
         "date_to": {"type": "string"}, "quarter": {"type": "string"}}}},
    {"name": "get_menu",
     "description": "Get menu for a date — stations open and items served.",
     "input_schema": {"type": "object", "properties": {
         "date": {"type": "string"}, "meal_period": {"type": "string"}},
         "required": ["date"]}},
    {"name": "get_correlation",
     "description": "Correlate waste with a factor: temperature, rain, day_of_week, meal_period, quarter, week_in_quarter, exam_week, scan_count, food_category.",
     "input_schema": {"type": "object", "properties": {
         "item": {"type": "string"}, "factor": {"type": "string"}},
         "required": ["item", "factor"]}},
    {"name": "predict_waste",
     "description": "ML model prediction for a specific item + conditions.",
     "input_schema": {"type": "object", "properties": {
         "item": {"type": "string"}, "station": {"type": "string"},
         "meal_period": {"type": "string"}, "day_of_week": {"type": "string"},
         "temp_f": {"type": "number"}, "is_raining": {"type": "boolean"},
         "quarter": {"type": "string"}, "week_in_quarter": {"type": "integer"},
         "is_exam_week": {"type": "boolean"}, "scan_count": {"type": "integer"}},
         "required": ["item", "station", "meal_period", "temp_f"]}},
]


def execute_tool(name, inp):
    try:
        if name == "query_waste_data": return _query(**inp)
        elif name == "get_daily_context": return _context(**inp)
        elif name == "get_menu": return _menu(**inp)
        elif name == "get_correlation": return _corr(**inp)
        elif name == "predict_waste": return _pred(**inp)
        return json.dumps({"error": f"Unknown tool: {name}"})
    except Exception as e:
        return json.dumps({"error": str(e)})


def _query(item=None, station=None, meal_period=None, quarter=None,
           week_in_quarter=None, is_exam_week=None, food_category=None,
           date_from=None, date_to=None, group_by=None):
    df = waste_df.copy()
    if item: df = df[df["item"] == item]
    if station: df = df[df["station"] == station]
    if meal_period: df = df[df["meal_period"] == meal_period]
    if quarter: df = df[df["quarter"] == quarter]
    if week_in_quarter is not None: df = df[df["week_in_quarter"] == week_in_quarter]
    if is_exam_week is not None: df = df[df["is_exam_week"] == is_exam_week]
    if food_category: df = df[df["food_category"] == food_category]
    if date_from: df = df[df["date"] >= date_from]
    if date_to: df = df[df["date"] <= date_to]
    if len(df) == 0: return json.dumps({"count": 0})

    if group_by and group_by in df.columns:
        g = df.groupby(group_by).agg({"waste_pct": ["mean","std","count"],
            "waste_kg": "sum", "cost_usd": "sum", "scan_count": "mean"}).round(3)
        g.columns = ["avg_waste_pct","std","count","total_kg","total_cost","avg_scans"]
        return g.sort_values("avg_waste_pct", ascending=False).reset_index().head(20).to_json(orient="records")
    return json.dumps({"count": len(df), "avg_waste_pct": round(float(df["waste_pct"].mean()),3),
        "total_kg": round(float(df["waste_kg"].sum()),1),
        "total_cost": round(float(df["cost_usd"].sum()),2),
        "avg_scan_count": round(float(df["scan_count"].mean()),0)})


def _context(date=None, date_from=None, date_to=None, quarter=None):
    df = context_df.copy()
    if date: df = df[df["date"] == date]
    if date_from: df = df[df["date"] >= date_from]
    if date_to: df = df[df["date"] <= date_to]
    if quarter: df = df[df["quarter"] == quarter]
    return df.head(30).to_json(orient="records")


def _menu(date, meal_period=None):
    df = menu_df[menu_df["date"] == date].copy()
    if meal_period: df = df[df["meal_period"] == meal_period]
    return df.to_json(orient="records")


def _corr(item, factor):
    df = waste_df[waste_df["item"] == item].copy()
    if factor == "temperature":
        df["bin"] = pd.cut(df["temp_f"], bins=[40,52,60,68,77,100],
                           labels=["<52","52-60","60-68","68-77","77+"])
        r = df.groupby("bin", observed=True)["waste_pct"].agg(["mean","count"]).round(3)
    elif factor == "rain":
        r = df.groupby("is_raining")["waste_pct"].agg(["mean","count"]).round(3)
    elif factor == "food_category":
        r = waste_df.groupby("food_category")["waste_pct"].agg(["mean","count"]).round(3)
    elif factor in ["day_of_week","meal_period","quarter","week_in_quarter"]:
        r = df.groupby(factor)["waste_pct"].agg(["mean","count"]).round(3)
    elif factor == "exam_week":
        r = df.groupby("is_exam_week")["waste_pct"].agg(["mean","count"]).round(3)
    elif factor == "scan_count":
        df["bin"] = pd.cut(df["scan_count"], bins=[0,300,500,700,900,1200],
                           labels=["<300","300-500","500-700","700-900","900+"])
        r = df.groupby("bin", observed=True)["waste_pct"].agg(["mean","count"]).round(3)
    else:
        return json.dumps({"error": f"Unknown factor: {factor}"})
    return r.reset_index().to_json(orient="records")


def _pred(item, station, meal_period, temp_f, day_of_week="Monday",
          is_raining=False, quarter="Winter", week_in_quarter=5,
          is_exam_week=False, scan_count=700):
    return json.dumps(predictor.predict(
        item=item, station=station, meal_period=meal_period, temp_f=temp_f,
        day_of_week=day_of_week, is_raining=is_raining, quarter=quarter,
        week_in_quarter=week_in_quarter, is_exam_week=is_exam_week, scan_count=scan_count))


class PlateIQAgent:
    def __init__(self):
        self.model = "claude-sonnet-4-5-20250929"

    async def chat(self, message, history=[]):
        msgs = [{"role": h["role"], "content": h["content"]} for h in history]
        msgs.append({"role": "user", "content": message})

        for _ in range(10):
            resp = client.messages.create(model=self.model, max_tokens=4096,
                system=SYSTEM_PROMPT, tools=TOOLS, messages=msgs)
            if resp.stop_reason == "tool_use":
                results = []
                for b in resp.content:
                    if b.type == "tool_use":
                        results.append({"type": "tool_result", "tool_use_id": b.id,
                                        "content": execute_tool(b.name, b.input)})
                msgs.append({"role": "assistant", "content": resp.content})
                msgs.append({"role": "user", "content": results})
            else:
                text = "".join(b.text for b in resp.content if hasattr(b, "text"))
                tools = [b.name for m in msgs if m["role"]=="assistant" and isinstance(m["content"], list)
                         for b in m["content"] if hasattr(b, "type") and b.type=="tool_use"]
                return {"response": text, "tools_used": tools}
        return {"response": "Hit limit — try a simpler question.", "tools_used": []}

    async def chat_stream(self, message, history=[]):
        result = await self.chat(message, history)
        yield {"type": "text", "content": result["response"]}
        yield {"type": "tools", "content": result["tools_used"]}

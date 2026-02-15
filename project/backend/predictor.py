"""
PlateIQ Waste Predictor v3
Uses exact food list: vegetables, carbs, proteins, entrees, salad_bar, desserts.
"""

import json, os
import numpy as np
import pandas as pd
import xgboost as xgb
import joblib


class WastePredictor:
    def __init__(self, model_dir="./model_output"):
        self.model = xgb.XGBRegressor()
        self.model.load_model(f"{model_dir}/waste_predictor.json")
        self.label_encoders = joblib.load(f"{model_dir}/label_encoders.joblib")
        with open(f"{model_dir}/model_metadata.json") as f:
            meta = json.load(f)
        self.feature_names = meta["feature_names"]

    def _enc(self, col, val):
        le = self.label_encoders[col]
        return le.transform([val])[0] if val in le.classes_ else 0

    def predict(self, item, station, meal_period, temp_f, day_of_week="Monday",
                is_raining=False, quarter="Winter", week_in_quarter=5,
                is_exam_week=False, food_category="", portions_served=100):

        temp_f = float(temp_f)
        # Use constant defaults for features that are hard to measure from photos
        scan_count = 700  # Average dining hall traffic
        num_items_on_menu = 15  # Typical menu size
        num_stations_open = 3  # Typical station count

        f = {
            "item": self._enc("item", item),
            "station": self._enc("station", station),
            "meal_period": self._enc("meal_period", meal_period),
            "day_of_week": self._enc("day_of_week", day_of_week),
            "quarter": self._enc("quarter", quarter),
            "food_category": self._enc("food_category", food_category or station),
            "temp_f": temp_f, "temp_f_sq": temp_f**2,
            "is_warm": int(temp_f > 72), "is_cold": int(temp_f < 55),
            "is_raining": int(is_raining),
            "is_friday": int(day_of_week == "Friday"),
            "is_weekend": int(day_of_week in ["Saturday", "Sunday"]),
            "is_monday": int(day_of_week == "Monday"),
            "week_in_quarter": int(week_in_quarter),
            "is_exam_week": int(is_exam_week),
            "is_early_quarter": int(week_in_quarter <= 2),
            "is_late_quarter": int(week_in_quarter >= 8),
            "num_items_on_menu": num_items_on_menu,
            "num_stations_open": num_stations_open,
            "scan_count": float(scan_count),
            "scan_count_log": float(np.log1p(scan_count)),
            "portions_served": float(portions_served),
            "portions_per_scan": float(portions_served) / float(scan_count),
            "item_avg_waste": 0.27, "station_avg_waste": 0.27, "meal_avg_waste": 0.27,
        }
        row = pd.DataFrame([f])[self.feature_names]
        pred = float(np.clip(self.model.predict(row)[0], 0, 1))
        risk = "high" if pred > 0.40 else "medium" if pred > 0.25 else "low"
        return {
            "predicted_waste_pct": round(pred, 3),
            "predicted_waste_pct_display": f"{pred*100:.1f}%",
            "confidence_band": [round(max(0, pred-.05), 3), round(min(1, pred+.05), 3)],
            "risk_level": risk,
            "input_summary": f"{item} at {station} ({meal_period}, {day_of_week}, {temp_f}°F, {quarter} wk{week_in_quarter})",
        }

    def predict_menu(self, menu_items, shared_context):
        results = [self.predict(**{**shared_context, **mi}) for mi in menu_items]
        results.sort(key=lambda x: -x["predicted_waste_pct"])
        return results

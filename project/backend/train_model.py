"""PlateIQ Model Training v3 — exact food list."""

import pandas as pd, numpy as np, xgboost as xgb, joblib, json, os
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import LabelEncoder


def load_data(d="./data"):
    df = pd.read_csv(f"{d}/waste_logs.csv")
    print(f"Loaded {len(df):,} rows | {df['item'].nunique()} items | {df['quarter'].unique().tolist()}")
    return df


def engineer_features(df):
    features = pd.DataFrame()
    le_dict = {}
    for col in ["item", "station", "meal_period", "day_of_week", "quarter", "food_category"]:
        le = LabelEncoder()
        features[col] = le.fit_transform(df[col].astype(str))
        le_dict[col] = le

    features["temp_f"] = df["temp_f"].astype(float)
    features["temp_f_sq"] = features["temp_f"] ** 2
    features["is_warm"] = (df["temp_f"] > 72).astype(int)
    features["is_cold"] = (df["temp_f"] < 55).astype(int)
    features["is_raining"] = df["is_raining"].astype(int)
    features["is_friday"] = (df["day_of_week"] == "Friday").astype(int)
    features["is_weekend"] = df["day_of_week"].isin(["Saturday", "Sunday"]).astype(int)
    features["is_monday"] = (df["day_of_week"] == "Monday").astype(int)
    features["week_in_quarter"] = df["week_in_quarter"].astype(int)
    features["is_exam_week"] = df["is_exam_week"].astype(int)
    features["is_early_quarter"] = (df["week_in_quarter"] <= 2).astype(int)
    features["is_late_quarter"] = (df["week_in_quarter"] >= 8).astype(int)
    # Keep these in model for historical data, but predictor will use constant defaults
    features["num_items_on_menu"] = df["num_items_on_menu"].astype(int)
    features["num_stations_open"] = df["num_stations_open"].astype(int)
    features["scan_count"] = df["scan_count"].astype(float)
    features["scan_count_log"] = np.log1p(df["scan_count"])
    features["portions_served"] = df["portions_served"].astype(float)
    features["portions_per_scan"] = df["portions_served"] / df["scan_count"].clip(lower=1)
    features["item_avg_waste"] = df["item"].map(df.groupby("item")["waste_pct"].mean())
    features["station_avg_waste"] = df["station"].map(df.groupby("station")["waste_pct"].mean())
    features["meal_avg_waste"] = df["meal_period"].map(df.groupby("meal_period")["waste_pct"].mean())

    return features, df["waste_pct"].astype(float), le_dict, features.columns.tolist()


def train(features, target, df):
    # Use 80/20 split instead of quarter-based (in case not all quarters have data)
    from sklearn.model_selection import train_test_split
    Xtr, Xte, ytr, yte = train_test_split(features, target, test_size=0.2, random_state=42)
    print(f"Train: {len(Xtr):,} | Test: {len(Xte):,}")

    m = xgb.XGBRegressor(n_estimators=100, max_depth=5, learning_rate=0.1,
        subsample=0.8, colsample_bytree=0.8, reg_alpha=0.1, reg_lambda=1.0,
        min_child_weight=5, random_state=42, n_jobs=2)
    m.fit(Xtr, ytr, eval_set=[(Xte, yte)], verbose=False)

    yp = np.clip(m.predict(Xte), 0, 1)
    mae = mean_absolute_error(yte, yp)
    rmse = np.sqrt(mean_squared_error(yte, yp))
    r2 = r2_score(yte, yp)
    print(f"MAE={mae:.4f} ({mae*100:.1f}pp) | RMSE={rmse:.4f} | R²={r2:.4f}")

    imp = sorted(zip(features.columns, m.feature_importances_), key=lambda x:-x[1])
    print("\nTop features:")
    for n, i in imp[:12]:
        print(f"  {n:25s} {i:.4f} {'█'*int(i*80)}")

    return m, {"mae": float(mae), "rmse": float(rmse), "r2": float(r2),
               "feature_importances": {n: float(i) for n, i in imp}}


def save(model, le, fn, metrics, d="./model_output"):
    os.makedirs(d, exist_ok=True)
    model.save_model(f"{d}/waste_predictor.json")
    joblib.dump(le, f"{d}/label_encoders.joblib")
    with open(f"{d}/model_metadata.json", "w") as f:
        json.dump({"feature_names": fn, "metrics": metrics, "version": "3.0",
                    "model_type": "XGBRegressor", "target": "waste_pct"}, f, indent=2)
    print(f"Saved to {d}/")


if __name__ == "__main__":
    import shutil
    for f in ["waste_logs.csv", "daily_context.csv", "menu_schedule.csv"]:
        if os.path.exists(f):
            os.makedirs("./data", exist_ok=True)
            shutil.move(f, f"./data/{f}")

    print("🍽️  PlateIQ Model v3\n" + "="*50)
    df = load_data()
    feat, tgt, le, fn = engineer_features(df)
    model, metrics = train(feat, tgt, df)
    save(model, le, fn, metrics)

    from predictor import WastePredictor
    p = WastePredictor()
    print(f"\n{'='*50}\n🔮 PREDICTIONS\n{'='*50}")
    for label, kw in [
        ("Broccoli dinner exam", dict(item="broccoli", station="vegetables", meal_period="dinner",
            temp_f=65, quarter="Winter", week_in_quarter=10, is_exam_week=True)),
        ("Pizza exam (grab-go)", dict(item="pizza", station="entrees", meal_period="lunch",
            temp_f=60, quarter="Winter", week_in_quarter=10, is_exam_week=True)),
        ("Ice cream warm day", dict(item="ice_cream", station="desserts", meal_period="dinner",
            temp_f=76, quarter="Spring", week_in_quarter=6)),
        ("Salad cold rain", dict(item="salad_mix", station="salad_bar", meal_period="lunch",
            temp_f=48, is_raining=True, quarter="Winter", week_in_quarter=5)),
        ("Mac&cheese rainy", dict(item="mac_and_cheese", station="entrees", meal_period="dinner",
            temp_f=50, is_raining=True, quarter="Winter", week_in_quarter=5)),
    ]:
        r = p.predict(**kw)
        e = "🔴" if r["risk_level"]=="high" else "🟡" if r["risk_level"]=="medium" else "🟢"
        print(f"  {e} {label}: {r['predicted_waste_pct_display']} [{r['risk_level']}]")
    print("\n✅ Done.")

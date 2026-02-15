"""
PlateIQ Data Generator v3
Uses exact food list specified by the team.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random

random.seed(42)
np.random.seed(42)

# ─────────────────────────────────────────────
# EXACT FOOD LIST (organized by station/category)
# ─────────────────────────────────────────────

STATIONS = {
    "vegetables": [
        "broccoli", "carrots", "green_beans", "spinach",
        "mixed_vegetables", "roasted_vegetables", "salad_greens", "brussels_sprouts",
    ],
    "carbs": [
        "pasta", "white_rice", "brown_rice", "fried_rice",
        "quinoa", "mashed_potatoes", "roasted_potatoes", "noodles",
    ],
    "proteins": [
        "grilled_chicken", "fried_chicken", "tofu", "ground_beef",
        "fish", "plant_based_protein", "beans", "lentils",
    ],
    "entrees": [
        "pizza", "burgers", "french_fries", "chicken_tenders", "mac_and_cheese",
    ],
    "salad_bar": [
        "lettuce", "tomatoes", "cucumbers", "salad_mix",
    ],
    "desserts": [
        "cookies", "cake", "ice_cream", "brownies",
    ],
}

FOOD_CATEGORY = {}
for cat, items in STATIONS.items():
    for item in items:
        FOOD_CATEGORY[item] = cat

ALL_ITEMS = [item for items in STATIONS.values() for item in items]

# Which stations are open per meal
MEAL_STATION_POOL = {
    "breakfast": ["carbs", "proteins", "entrees"],
    "lunch":     ["vegetables", "carbs", "proteins", "entrees", "salad_bar", "desserts"],
    "dinner":    ["vegetables", "carbs", "proteins", "entrees", "salad_bar", "desserts"],
}

# Base waste rates — the core signal the model should learn
BASE_WASTE = {
    # Vegetables — generally higher waste
    "broccoli": 0.35, "carrots": 0.22, "green_beans": 0.30,
    "spinach": 0.33, "mixed_vegetables": 0.28, "roasted_vegetables": 0.18,
    "salad_greens": 0.25, "brussels_sprouts": 0.40,
    # Carbs — moderate waste, rice tends high
    "pasta": 0.18, "white_rice": 0.36, "brown_rice": 0.38,
    "fried_rice": 0.20, "quinoa": 0.32, "mashed_potatoes": 0.22,
    "roasted_potatoes": 0.15, "noodles": 0.20,
    # Proteins — lower waste (people eat what they take)
    "grilled_chicken": 0.12, "fried_chicken": 0.10, "tofu": 0.28,
    "ground_beef": 0.14, "fish": 0.22, "plant_based_protein": 0.30,
    "beans": 0.24, "lentils": 0.26,
    # Entrees — popular, low waste
    "pizza": 0.08, "burgers": 0.10, "french_fries": 0.16,
    "chicken_tenders": 0.09, "mac_and_cheese": 0.14,
    # Salad bar — varies
    "lettuce": 0.30, "tomatoes": 0.20, "cucumbers": 0.18, "salad_mix": 0.26,
    # Desserts — low waste (people want dessert)
    "cookies": 0.06, "cake": 0.12, "ice_cream": 0.08, "brownies": 0.07,
}

PORTION_WEIGHT_KG = {
    "broccoli": 0.12, "carrots": 0.10, "green_beans": 0.10,
    "spinach": 0.08, "mixed_vegetables": 0.12, "roasted_vegetables": 0.15,
    "salad_greens": 0.08, "brussels_sprouts": 0.12,
    "pasta": 0.25, "white_rice": 0.22, "brown_rice": 0.22,
    "fried_rice": 0.25, "quinoa": 0.18, "mashed_potatoes": 0.20,
    "roasted_potatoes": 0.18, "noodles": 0.25,
    "grilled_chicken": 0.18, "fried_chicken": 0.20, "tofu": 0.15,
    "ground_beef": 0.18, "fish": 0.16, "plant_based_protein": 0.15,
    "beans": 0.15, "lentils": 0.15,
    "pizza": 0.20, "burgers": 0.22, "french_fries": 0.15,
    "chicken_tenders": 0.18, "mac_and_cheese": 0.22,
    "lettuce": 0.06, "tomatoes": 0.08, "cucumbers": 0.06, "salad_mix": 0.10,
    "cookies": 0.05, "cake": 0.10, "ice_cream": 0.12, "brownies": 0.08,
}

COST_PER_KG = 8.50

# Quarter calendar
QUARTERS = [
    {"name": "Fall",   "start": "2024-09-23", "end": "2024-12-06"},
    {"name": "Winter", "start": "2025-01-06", "end": "2025-03-14"},
    {"name": "Spring", "start": "2025-03-31", "end": "2025-06-06"},
]


def generate_weather(date):
    month = date.month
    temp_ranges = {
        1: (45, 60), 2: (48, 63), 3: (50, 66), 4: (52, 70),
        5: (55, 75), 6: (58, 80), 7: (60, 82), 8: (60, 80),
        9: (58, 82), 10: (55, 75), 11: (48, 65), 12: (44, 58),
    }
    low, high = temp_ranges[month]
    temp_f = round(np.random.uniform(low, high), 1)
    rain_prob = {1:.35, 2:.30, 3:.25, 4:.15, 5:.08, 6:.02,
                 7:.01, 8:.01, 9:.03, 10:.10, 11:.25, 12:.35}
    is_raining = random.random() < rain_prob[month]
    return temp_f, is_raining


def generate_scan_count(meal, dow, week, is_raining, quarter):
    base = {"breakfast": 350, "lunch": 800, "dinner": 700}[meal]
    if dow in ["Saturday", "Sunday"]: base *= 0.65
    elif dow == "Friday": base *= 0.85
    if week == 1: base *= 1.10
    elif week == 10: base *= 0.80
    elif week >= 8: base *= 0.90
    if is_raining: base *= 1.12
    if quarter == "Fall": base *= 1.05
    return max(50, int(base * np.random.uniform(0.88, 1.12)))


def generate_menu(meal):
    pools = MEAL_STATION_POOL[meal]
    if meal == "breakfast":
        open_stations = pools
    else:
        n_close = random.choices([0, 1, 2], weights=[0.5, 0.35, 0.15])[0]
        open_stations = random.sample(pools, max(3, len(pools) - n_close))
    
    menu = {}
    for station in open_stations:
        items = STATIONS[station]
        n = random.randint(max(2, len(items) - 3), len(items))
        menu[station] = random.sample(items, n)
    return menu


def calculate_waste(item, station, meal, dow, week, quarter, temp_f, is_raining, scan_count, menu):
    base = BASE_WASTE.get(item, 0.20)
    mod = 0.0
    cat = FOOD_CATEGORY.get(item, "")

    # TEMPERATURE
    if temp_f > 72:
        if cat == "carbs" and item in ["white_rice", "brown_rice", "mashed_potatoes", "noodles", "pasta"]:
            mod += 0.07
        if cat == "vegetables" or cat == "salad_bar":
            mod -= 0.05  # people eat more greens when warm
        if item == "ice_cream":
            mod -= 0.04  # ice cream more popular when warm
    elif temp_f < 55:
        if item in ["mashed_potatoes", "mac_and_cheese", "noodles"]:
            mod -= 0.05  # comfort carbs less wasted when cold
        if cat == "salad_bar" or item in ["salad_greens", "salad_mix"]:
            mod += 0.08  # cold salad less appealing in cold weather
        if cat == "desserts":
            mod += 0.03  # less dessert appetite in cold

    # RAIN
    if is_raining:
        if item in ["mac_and_cheese", "mashed_potatoes", "grilled_chicken", "pasta"]:
            mod -= 0.04  # comfort food on rainy days
        if cat == "salad_bar" or item in ["salad_greens", "salad_mix", "ice_cream"]:
            mod += 0.05
        mod += 0.015  # slight overall increase (rushed eating)

    # DAY OF WEEK
    if dow == "Friday" and meal == "dinner":
        mod += 0.06  # people leave campus
    if dow == "Monday" and meal == "lunch":
        mod -= 0.03
    if dow in ["Saturday", "Sunday"]:
        mod -= 0.02

    # WEEK IN QUARTER
    if week <= 2:
        mod += 0.05  # early exploration
    elif week == 10:
        if item in ["pizza", "burgers", "chicken_tenders", "french_fries", "cookies", "brownies"]:
            mod -= 0.05  # grab-and-go during exams
        else:
            mod += 0.04  # sit-down food wasted more during exams
    elif week >= 8:
        mod -= 0.02

    # QUARTER
    if quarter == "Fall":
        mod += 0.03  # freshmen
    elif quarter == "Winter":
        if item in ["mashed_potatoes", "mac_and_cheese", "pasta"]:
            mod -= 0.03
    elif quarter == "Spring":
        if cat == "vegetables" or cat == "salad_bar":
            mod -= 0.04  # health kick in spring

    # MEAL PERIOD
    if meal == "dinner":
        mod += 0.03  # larger portions
        if item in ["broccoli", "green_beans", "brussels_sprouts", "spinach"]:
            mod += 0.08  # steamed veggies at dinner = mushy = high waste
        elif meal == "lunch" and cat == "vegetables":
            mod -= 0.05  # roasted/fresh at lunch = better
    elif meal == "breakfast":
        mod -= 0.02

    # MENU VARIETY
    total_items = sum(len(v) for v in menu.values())
    if total_items > 18:
        mod += 0.03

    # STATION COMPETITION
    open_s = set(menu.keys())
    if station == "proteins" and "entrees" in open_s:
        mod += 0.03  # people pick entrees over plain proteins
    if station == "carbs" and "entrees" in open_s:
        mod += 0.02  # mac_and_cheese in entrees competes with carbs

    # SCAN COUNT
    if scan_count > 850:
        mod += 0.02  # crowded → rushed → more waste

    noise = np.random.normal(0, 0.03)
    return round(np.clip(base + mod + noise, 0.02, 0.85), 3)


def generate_dataset():
    waste_logs = []
    daily_context = []
    menu_schedule = []

    for q in QUARTERS:
        q_name = q["name"]
        start = datetime.strptime(q["start"], "%Y-%m-%d")
        end = datetime.strptime(q["end"], "%Y-%m-%d")
        current = start

        while current <= end:
            date_str = current.strftime("%Y-%m-%d")
            dow = current.strftime("%A")
            week = min(10, (current - start).days // 7 + 1)
            is_exam = (week == 10)
            temp_f, is_raining = generate_weather(current)

            for meal in ["breakfast", "lunch", "dinner"]:
                menu = generate_menu(meal)
                scan = generate_scan_count(meal, dow, week, is_raining, q_name)

                for station, items in menu.items():
                    menu_schedule.append({
                        "date": date_str, "meal_period": meal,
                        "station": station, "items_served": "|".join(items),
                    })
                    for item in items:
                        wpct = calculate_waste(item, station, meal, dow, week,
                                               q_name, temp_f, is_raining, scan, menu)
                        ratio = scan / 700
                        served = int(np.random.uniform(40, 120) * ratio)
                        wasted = round(served * wpct, 1)
                        wkg = round(wasted * PORTION_WEIGHT_KG.get(item, 0.15), 2)

                        waste_logs.append({
                            "date": date_str, "quarter": q_name,
                            "week_in_quarter": week, "is_exam_week": is_exam,
                            "day_of_week": dow, "meal_period": meal,
                            "station": station, "item": item,
                            "food_category": FOOD_CATEGORY[item],
                            "temp_f": temp_f, "is_raining": is_raining,
                            "scan_count": scan,
                            "num_items_on_menu": sum(len(v) for v in menu.values()),
                            "num_stations_open": len(menu),
                            "portions_served": served,
                            "portions_wasted": wasted,
                            "waste_pct": wpct,
                            "waste_kg": wkg,
                            "cost_usd": round(wkg * COST_PER_KG, 2),
                        })

                daily_context.append({
                    "date": date_str, "meal_period": meal,
                    "quarter": q_name, "week_in_quarter": week,
                    "is_exam_week": is_exam, "day_of_week": dow,
                    "temp_f": temp_f, "is_raining": is_raining,
                    "scan_count": scan,
                    "num_stations_open": len(menu),
                    "num_items_on_menu": sum(len(v) for v in menu.values()),
                })

            current += timedelta(days=1)

    pd.DataFrame(waste_logs).to_csv("waste_logs.csv", index=False)
    pd.DataFrame(daily_context).to_csv("daily_context.csv", index=False)
    pd.DataFrame(menu_schedule).to_csv("menu_schedule.csv", index=False)

    df = pd.DataFrame(waste_logs)
    print(f"waste_logs.csv:     {len(df):,} rows")
    print(f"daily_context.csv:  {len(daily_context):,} rows")
    print(f"menu_schedule.csv:  {len(menu_schedule):,} rows")
    print(f"Items: {df['item'].nunique()} | Days: {df['date'].nunique()}")
    print(f"Avg waste: {df['waste_pct'].mean():.1%} | Total: {df['waste_kg'].sum():,.0f} kg | ${df['cost_usd'].sum():,.0f}")

    # Pattern checks
    print(f"\n── Patterns ──")
    warm = df[df["temp_f"] > 72]; cool = df[df["temp_f"] < 55]
    for i in ["white_rice", "salad_mix", "ice_cream"]:
        w = warm[warm["item"]==i]["waste_pct"].mean()
        c = cool[cool["item"]==i]["waste_pct"].mean()
        if not (np.isnan(w) or np.isnan(c)):
            print(f"  {i}: warm={w:.1%} cool={c:.1%} Δ={w-c:+.1%}")

    exam = df[df["is_exam_week"]]; norm = df[~df["is_exam_week"]]
    for i in ["pizza", "broccoli"]:
        e = exam[exam["item"]==i]["waste_pct"].mean()
        n = norm[norm["item"]==i]["waste_pct"].mean()
        if not (np.isnan(e) or np.isnan(n)):
            print(f"  {i}: exam={e:.1%} normal={n:.1%} Δ={e-n:+.1%}")

    rain = df[df["is_raining"]]; dry = df[~df["is_raining"]]
    for i in ["mac_and_cheese", "salad_mix"]:
        r = rain[rain["item"]==i]["waste_pct"].mean()
        d = dry[dry["item"]==i]["waste_pct"].mean()
        if not (np.isnan(r) or np.isnan(d)):
            print(f"  {i}: rain={r:.1%} dry={d:.1%} Δ={r-d:+.1%}")

    by_cat = df.groupby("food_category")["waste_pct"].mean().sort_values(ascending=False).round(3)
    print(f"\nBy category: {by_cat.to_dict()}")


if __name__ == "__main__":
    print("🍽️  PlateIQ Data Generator v3\n" + "="*50)
    generate_dataset()
    print("\n✅ Done.")

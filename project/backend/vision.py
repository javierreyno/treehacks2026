"""
PlateIQ Vision — Claude Vision plate analysis.
Constrained to exact food list.
"""

import os, json
import anthropic

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

VALID_ITEMS = [
    "broccoli", "carrots", "green_beans", "spinach", "mixed_vegetables",
    "roasted_vegetables", "salad_greens", "brussels_sprouts",
    "pasta", "white_rice", "brown_rice", "fried_rice", "quinoa",
    "mashed_potatoes", "roasted_potatoes", "noodles",
    "grilled_chicken", "fried_chicken", "tofu", "ground_beef",
    "fish", "plant_based_protein", "beans", "lentils",
    "pizza", "burgers", "french_fries", "chicken_tenders", "mac_and_cheese",
    "lettuce", "tomatoes", "cucumbers", "salad_mix",
    "cookies", "cake", "ice_cream", "brownies",
]

FOOD_CATEGORIES = {
    "vegetables": ["broccoli", "carrots", "green_beans", "spinach", "mixed_vegetables",
                   "roasted_vegetables", "salad_greens", "brussels_sprouts"],
    "carbs": ["pasta", "white_rice", "brown_rice", "fried_rice", "quinoa",
              "mashed_potatoes", "roasted_potatoes", "noodles"],
    "proteins": ["grilled_chicken", "fried_chicken", "tofu", "ground_beef",
                 "fish", "plant_based_protein", "beans", "lentils"],
    "entrees": ["pizza", "burgers", "french_fries", "chicken_tenders", "mac_and_cheese"],
    "salad_bar": ["lettuce", "tomatoes", "cucumbers", "salad_mix"],
    "desserts": ["cookies", "cake", "ice_cream", "brownies"],
}

ITEM_TO_CATEGORY = {}
for cat, items in FOOD_CATEGORIES.items():
    for item in items:
        ITEM_TO_CATEGORY[item] = cat

VISION_PROMPT = f"""Analyze this plate of food waste from a university dining hall.
The plate is a standard 10-inch round plate.

You MUST identify foods using ONLY these exact names:

VEGETABLES: broccoli, carrots, green_beans, spinach, mixed_vegetables, roasted_vegetables, salad_greens, brussels_sprouts
CARBS: pasta, white_rice, brown_rice, fried_rice, quinoa, mashed_potatoes, roasted_potatoes, noodles
PROTEINS: grilled_chicken, fried_chicken, tofu, ground_beef, fish, plant_based_protein, beans, lentils
ENTREES: pizza, burgers, french_fries, chicken_tenders, mac_and_cheese
SALAD BAR: lettuce, tomatoes, cucumbers, salad_mix
DESSERTS: cookies, cake, ice_cream, brownies

For each food item on the plate:
1. Match it to the closest item from the list above
2. Estimate percentage of the original portion remaining (0-100)
3. Estimate remaining weight in grams using the plate as reference

Return ONLY valid JSON array, no markdown:
[{{"item": "white_rice", "pct_remaining": 55, "category": "carbs", "est_weight_g": 120}}]

If the plate is empty, return: []"""


async def analyze_plate_image(image_b64: str, media_type: str = "image/jpeg") -> dict:
    try:
        response = client.messages.create(
            model="claude-sonnet-4-5-20250514",
            max_tokens=1024,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
                {"type": "text", "text": VISION_PROMPT},
            ]}],
        )
        raw = response.content[0].text.strip()
        clean = raw.replace("```json", "").replace("```", "").strip()
        items = json.loads(clean)

        # Validate items against our list
        validated = []
        for item in items:
            name = item.get("item", "")
            if name in VALID_ITEMS:
                item["category"] = ITEM_TO_CATEGORY.get(name, "unknown")
                validated.append(item)
            # If not in list, try to fuzzy match (basic)
            else:
                for valid in VALID_ITEMS:
                    if valid in name or name in valid:
                        item["item"] = valid
                        item["category"] = ITEM_TO_CATEGORY.get(valid, "unknown")
                        validated.append(item)
                        break

        return {"items": validated, "raw_response": raw}

    except json.JSONDecodeError:
        return {"items": [], "raw_response": raw, "error": "JSON parse failed"}
    except Exception as e:
        return {"items": [], "raw_response": "", "error": str(e)}

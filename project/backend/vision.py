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
    "mashed_potatoes", "roasted_potatoes", "noodles", "pancakes", "waffles",
    "grilled_chicken", "fried_chicken", "tofu", "ground_beef",
    "fish", "plant_based_protein", "beans", "lentils", "steak", "eggs", "sausage",
    "pizza", "burgers", "french_fries", "chicken_tenders", "mac_and_cheese",
    "lettuce", "tomatoes", "cucumbers", "salad_mix",
    "cookies", "cake", "ice_cream", "brownies", "muffin",
    "apples", "bananas", "berries",
]

FOOD_CATEGORIES = {
    "vegetables": ["broccoli", "carrots", "green_beans", "spinach", "mixed_vegetables",
                   "roasted_vegetables", "salad_greens", "brussels_sprouts"],
    "carbs": ["pasta", "white_rice", "brown_rice", "fried_rice", "quinoa",
              "mashed_potatoes", "roasted_potatoes", "noodles", "pancakes", "waffles"],
    "proteins": ["grilled_chicken", "fried_chicken", "tofu", "ground_beef",
                 "fish", "plant_based_protein", "beans", "lentils", "steak", "eggs", "sausage"],
    "entrees": ["pizza", "burgers", "french_fries", "chicken_tenders", "mac_and_cheese"],
    "salad_bar": ["lettuce", "tomatoes", "cucumbers", "salad_mix"],
    "desserts": ["cookies", "cake", "ice_cream", "brownies", "muffin"],
    "fruits": ["apples", "bananas", "berries"],
}

ITEM_TO_CATEGORY = {}
for cat, items in FOOD_CATEGORIES.items():
    for item in items:
        ITEM_TO_CATEGORY[item] = cat

VISION_PROMPT = f"""Analyze this plate of LEFTOVER food waste from a university dining hall.
The plate is a standard 10-inch round plate (25cm diameter).

IMPORTANT: Look carefully at what food is LEFT ON THE PLATE (the waste). This is what we're measuring.

You MUST identify foods using ONLY these exact names:

VEGETABLES: broccoli, carrots, green_beans, spinach, mixed_vegetables, roasted_vegetables, salad_greens, brussels_sprouts
CARBS: pasta, white_rice, brown_rice, fried_rice, quinoa, mashed_potatoes, roasted_potatoes, noodles, pancakes, waffles
PROTEINS: grilled_chicken, fried_chicken, tofu, ground_beef, fish, plant_based_protein, beans, lentils, steak, eggs, sausage
ENTREES: pizza, burgers, french_fries, chicken_tenders, mac_and_cheese
SALAD BAR: lettuce, tomatoes, cucumbers, salad_mix
DESSERTS: cookies, cake, ice_cream, brownies, muffin
FRUITS: apples, bananas, berries

For EACH VISIBLE FOOD ITEM on the plate:
1. Match it to the closest item from the list above
2. Estimate what PERCENTAGE of a typical dining hall serving is LEFT on the plate (0-100%)
   - 0% = completely eaten/empty (don't include in results)
   - 25% = about 1/4 of a normal serving left
   - 50% = about half a serving left
   - 75% = most of the serving left
   - 100% = completely untouched full serving
3. Estimate the WEIGHT of what's LEFT in grams using the plate as reference
   - Reference: typical serving sizes are 100-200g for proteins, 150-200g for carbs, 100-150g for vegetables

CRITICAL: If you see food on the plate, it should have pct_remaining > 0. Only use 0% for items completely consumed.
Examples:
- Half-eaten steak (50g left): {{"item": "steak", "pct_remaining": 40, "category": "proteins", "est_weight_g": 50}}
- Mostly eaten eggs (20g left): {{"item": "eggs", "pct_remaining": 25, "category": "proteins", "est_weight_g": 20}}
- Quarter portion of rice (40g left): {{"item": "white_rice", "pct_remaining": 25, "category": "carbs", "est_weight_g": 40}}

Return ONLY valid JSON array of items WITH FOOD REMAINING, no markdown:
[{{"item": "white_rice", "pct_remaining": 55, "category": "carbs", "est_weight_g": 120}}]

If the plate is completely empty (no food visible), return: []"""


async def analyze_plate_image(image_b64: str, media_type: str = "image/jpeg") -> dict:
    try:
        response = client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=2048,  # Increased for more detailed responses
            temperature=0.3,  # Lower temperature for more consistent detection
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
                {"type": "text", "text": VISION_PROMPT},
            ]}],
        )
        raw = response.content[0].text.strip()

        # Log raw response for debugging
        print(f"\n[VISION] Raw API response: {raw[:500]}...")

        # Extract JSON from response - handle both pure JSON and markdown-wrapped JSON
        clean = raw
        # Remove markdown code fences if present
        if "```json" in clean:
            # Extract content between ```json and ```
            start = clean.find("```json") + 7
            end = clean.find("```", start)
            if end != -1:
                clean = clean[start:end].strip()
        elif "```" in clean:
            # Handle generic code fences
            start = clean.find("```") + 3
            end = clean.find("```", start)
            if end != -1:
                clean = clean[start:end].strip()

        # If there's still text before the JSON array, extract just the array
        if not clean.startswith("["):
            # Find the first [ and last ]
            start = clean.find("[")
            end = clean.rfind("]")
            if start != -1 and end != -1:
                clean = clean[start:end+1].strip()

        print(f"[VISION] Cleaned JSON for parsing: {clean[:200]}...")
        items = json.loads(clean)

        # Log parsed items before validation
        print(f"[VISION] Parsed {len(items)} items before validation")
        for item in items:
            print(f"  - {item.get('item')}: {item.get('pct_remaining')}% remaining, {item.get('est_weight_g')}g")

        # Validate items against our list
        validated = []
        for item in items:
            name = item.get("item", "")
            pct = item.get("pct_remaining", 0)

            # Skip items with 0% remaining (completely eaten)
            if pct == 0:
                print(f"[VISION] Skipping {name} - 0% remaining (fully consumed)")
                continue

            if name in VALID_ITEMS:
                item["category"] = ITEM_TO_CATEGORY.get(name, "unknown")
                validated.append(item)
                print(f"[VISION] ✓ Validated: {name} ({pct}% remaining)")
            # If not in list, try to fuzzy match (basic)
            else:
                matched = False
                for valid in VALID_ITEMS:
                    if valid in name or name in valid:
                        print(f"[VISION] Fuzzy matched '{name}' -> '{valid}'")
                        item["item"] = valid
                        item["category"] = ITEM_TO_CATEGORY.get(valid, "unknown")
                        validated.append(item)
                        matched = True
                        break
                if not matched:
                    print(f"[VISION] ⚠ Could not match '{name}' to valid items - SKIPPED")

        print(f"[VISION] Final validated items: {len(validated)}")
        return {"items": validated, "raw_response": raw}

    except json.JSONDecodeError:
        print(f"[VISION] ERROR: JSON parse failed. Raw: {raw[:300]}")
        return {"items": [], "raw_response": raw, "error": "JSON parse failed"}
    except Exception as e:
        print(f"[VISION] ERROR: {type(e).__name__}: {e}")
        return {"items": [], "raw_response": "", "error": str(e)}

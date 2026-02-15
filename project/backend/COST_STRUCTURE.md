# Food Waste Cost Structure

## Overview
This document outlines the tier-based cost system used to calculate the monetary value of food waste. All costs are **per portion** (150g serving) and include ingredients + preparation costs.

## Cost Breakdown by Category

### 🥩 Proteins (Highest Cost)
Premium items with significant ingredient and prep costs.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Fish | $5.50 | Fresh/frozen seafood |
| Grilled Chicken | $3.50 | Whole chicken, grilled |
| Ground Beef | $3.25 | Bulk ground beef |
| Fried Chicken | $3.00 | Breaded + frying costs |
| Plant-Based Protein | $2.50 | Beyond/Impossible alternatives |
| Tofu | $2.00 | Bulk tofu blocks |
| Beans | $0.75 | Canned/dried beans |
| Lentils | $0.60 | Dried lentils, bulk |

**Category Average:** $3.00/portion

---

### 🍕 Entrees (Prepared Items)
Composite dishes with multiple ingredients and assembly.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Burgers | $3.00 | Patty + bun + fixings |
| Chicken Tenders | $2.75 | Breaded chicken strips |
| Pizza | $2.50 | Dough + toppings + baking |
| Mac and Cheese | $1.75 | Pasta + cheese sauce |
| French Fries | $1.00 | Frozen/fresh potatoes + frying |

**Category Average:** $2.25/portion

---

### 🍚 Carbs (Bulk Starches)
Lower-cost staples served in large quantities.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Quinoa | $1.50 | Premium grain |
| Fried Rice | $1.25 | Rice + vegetables + oil |
| Roasted Potatoes | $0.90 | Fresh potatoes + roasting |
| Noodles | $0.85 | Various noodle types |
| Mashed Potatoes | $0.80 | Potatoes + dairy + prep |
| Pasta | $0.75 | Bulk dried pasta |
| Brown Rice | $0.50 | Whole grain rice |
| White Rice | $0.40 | Bulk white rice |

**Category Average:** $0.85/portion

---

### 🥦 Vegetables (Produce + Prep)
Fresh/frozen produce with cleaning and cooking costs.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Brussels Sprouts | $1.80 | Specialty vegetable |
| Spinach | $1.40 | Fresh/frozen leafy greens |
| Roasted Vegetables | $1.30 | Mixed vegetables + roasting |
| Salad Greens | $1.25 | Pre-washed greens |
| Broccoli | $1.20 | Fresh/frozen crowns |
| Mixed Vegetables | $1.10 | Frozen vegetable medley |
| Green Beans | $1.00 | Fresh/frozen beans |
| Carrots | $0.60 | Bulk whole/baby carrots |

**Category Average:** $1.10/portion

---

### 🥗 Salad Bar (Raw Produce)
Fresh produce with minimal prep.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Tomatoes | $0.75 | Fresh tomatoes, sliced |
| Cucumbers | $0.70 | Fresh cucumbers |
| Salad Mix | $1.00 | Pre-mixed greens |
| Lettuce | $0.50 | Iceberg/romaine heads |

**Category Average:** $0.80/portion

---

### 🍰 Desserts (Baked Goods)
Prepared sweets and frozen treats.

| Item | Cost/Portion | Notes |
|------|--------------|-------|
| Cake | $1.50 | Baked cakes, sliced |
| Ice Cream | $1.25 | Frozen dessert |
| Brownies | $0.75 | Baked brownies |
| Cookies | $0.50 | Baked cookies |

**Category Average:** $1.00/portion

---

## Fallback Costs
If an item isn't in the specific cost list, the system uses category averages:

```python
CATEGORY_FALLBACK_COSTS = {
    "proteins": $3.00,
    "entrees": $2.25,
    "carbs": $0.85,
    "vegetables": $1.10,
    "salad_bar": $0.80,
    "desserts": $1.00,
}
```

Default fallback for unknown categories: **$2.00**

---

## Cost Sources & Methodology

These costs are based on:
1. **Industry benchmarks** - USDA Food Cost Database & restaurant industry reports
2. **Wholesale pricing** - Sysco, US Foods, Restaurant Depot pricing
3. **University dining estimates** - Typical 30-35% food cost margin on $12-15 meal plans
4. **Bulk purchasing** - Costs reflect institutional-scale purchasing power

### Cost Includes:
- ✅ Raw ingredient costs
- ✅ Basic preparation labor allocation
- ✅ Energy/utilities for cooking
- ❌ Does NOT include overhead (facilities, equipment depreciation)

---

## Customization

To update costs for your specific institution:

### Option 1: Edit `app.py` directly
Modify the `ITEM_COSTS` dictionary (lines 20-65)

### Option 2: Use API endpoint
```bash
GET /api/costs
GET /api/costs/summary
```

### Option 3: Request quotes from your food service provider
Most vendors can provide per-portion costs for their products.

---

## Financial Impact Calculation

When a plate is uploaded:

1. **Estimate portions served**: `est_weight_g / 150g`
2. **Calculate portions wasted**: `portions_served × pct_remaining`
3. **Get item-specific cost**: `get_item_cost(item_name, category)`
4. **Calculate waste cost**: `portions_wasted × cost_per_portion`

### Example:
- Item: Grilled Chicken
- Weight remaining: 225g
- Portions: 225g / 150g = 1.5 portions
- % Remaining: 60% wasted
- Portions wasted: 1.5 × 0.60 = 0.9 portions
- Cost per portion: $3.50
- **Waste cost: 0.9 × $3.50 = $3.15**

---

## Data Accuracy Notes

⚠️ **Current Implementation Uses Estimates For:**
- `portions_served` - Calculated from photo weight, not actual serving size
- `scan_count` - Fixed at 700, not real dining hall traffic
- `num_stations_open` - Fixed at 3

For more accurate financial tracking, consider integrating:
- POS/inventory system for actual portion sizes
- ID card scan data for real traffic counts
- Menu planning system for station configuration

---

*Last Updated: 2026-02-14*
*Version: 1.0*

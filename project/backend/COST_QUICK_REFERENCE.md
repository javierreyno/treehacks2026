# Cost System Quick Reference

## ✅ What's Been Implemented

The system now uses **item-specific costs** instead of a flat $2.00 per portion.

### Cost Ranges by Category:
- 🥩 **Proteins**: $0.60 - $5.50 (avg: $3.00)
- 🍕 **Entrees**: $1.00 - $3.00 (avg: $2.25)
- 🍚 **Carbs**: $0.40 - $1.50 (avg: $0.85)
- 🥦 **Vegetables**: $0.60 - $1.80 (avg: $1.10)
- 🥗 **Salad Bar**: $0.50 - $1.00 (avg: $0.80)
- 🍰 **Desserts**: $0.50 - $1.50 (avg: $1.00)

**Total items configured**: 37 food items

---

## 🔧 How It Works

### Automatic Cost Assignment
When you upload a plate photo:

1. Vision AI identifies food items (e.g., "grilled_chicken")
2. System looks up cost in `ITEM_COSTS` dictionary
3. If not found, uses category fallback (e.g., "proteins" → $3.00)
4. Calculates waste cost: `portions_wasted × item_cost`

### Example Calculation:
```
Photo shows: 300g grilled chicken, 40% remaining
- Portions served: 300g / 150g = 2 portions
- Portions wasted: 2 × 0.40 = 0.8 portions
- Cost per portion: $3.50 (grilled_chicken)
- Waste cost: 0.8 × $3.50 = $2.80
```

---

## 📊 API Endpoints

### View All Costs
```bash
GET http://localhost:8000/api/costs
```

Returns:
```json
{
  "item_costs": {
    "grilled_chicken": 3.50,
    "white_rice": 0.40,
    ...
  },
  "category_fallbacks": {
    "proteins": 3.00,
    "carbs": 0.85,
    ...
  }
}
```

### View Cost Summary
```bash
GET http://localhost:8000/api/costs/summary
```

Returns statistics by category (min/max/avg costs).

---

## 🛠️ Customizing Costs

### Option 1: Edit `app.py` directly
Lines 20-65 contain the `ITEM_COSTS` dictionary:

```python
ITEM_COSTS = {
    "grilled_chicken": 3.50,  # ← Change this value
    "white_rice": 0.40,
    # ... add more items ...
}
```

### Option 2: Add New Items
If your dining hall serves items not in the list:

```python
ITEM_COSTS = {
    # ... existing items ...
    "sushi": 4.50,  # ← Add new item
    "bubble_tea": 3.00,
}
```

### Option 3: Update Category Fallbacks
For unknown items, adjust category defaults (lines 68-75):

```python
CATEGORY_FALLBACK_COSTS = {
    "proteins": 3.50,  # ← Increase if your proteins cost more
    "carbs": 1.00,     # ← Adjust based on your supplier
}
```

---

## 📈 Impact on Dashboard

The dashboard now shows **more accurate financial waste**:

- **Before**: Everything cost $2.00/portion
- **After**: Fish waste shows $5.50/portion, rice shows $0.40/portion

This gives you:
- ✅ More accurate total waste cost (`Total Cost: $XXX`)
- ✅ Better prioritization (focus on high-cost waste items)
- ✅ More realistic ROI calculations for waste reduction

---

## 🔍 Verification

Test the system:
```bash
cd backend
python test_costs.py
```

Expected output:
```
✓ Cost system loaded successfully

Total items configured: 37
Cost range: $0.40 - $5.50

Examples:
  Grilled Chicken: $3.50
  White Rice: $0.40
  Broccoli: $1.20
  ...
```

---

## 📝 Next Steps (Optional Improvements)

1. **Get actual costs from your dining services**
   - Request a cost sheet from your food supplier
   - Update `ITEM_COSTS` with real values

2. **Track cost savings over time**
   - Compare waste costs before/after interventions
   - Calculate ROI of menu changes

3. **Add cost trends to dashboard**
   - Show cost per day/week
   - Highlight most expensive waste items

4. **Create cost alerts**
   - Notify when daily waste cost exceeds threshold
   - Flag unusually expensive waste patterns

---

*For detailed cost breakdown, see `COST_STRUCTURE.md`*

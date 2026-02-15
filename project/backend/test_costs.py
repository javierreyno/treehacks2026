#!/usr/bin/env python3
"""Quick test of the cost system."""

from app import get_item_cost, ITEM_COSTS, CATEGORY_FALLBACK_COSTS

print("✓ Cost system loaded successfully\n")
print(f"Total items configured: {len(ITEM_COSTS)}")
print(f"Cost range: ${min(ITEM_COSTS.values()):.2f} - ${max(ITEM_COSTS.values()):.2f}\n")

print("Examples:")
print(f"  Grilled Chicken: ${get_item_cost('grilled_chicken', 'proteins'):.2f}")
print(f"  White Rice: ${get_item_cost('white_rice', 'carbs'):.2f}")
print(f"  Broccoli: ${get_item_cost('broccoli', 'vegetables'):.2f}")
print(f"  Pizza: ${get_item_cost('pizza', 'entrees'):.2f}")
print(f"  Ice Cream: ${get_item_cost('ice_cream', 'desserts'):.2f}")

print("\nFallback test (unknown item):")
print(f"  Unknown protein: ${get_item_cost('mystery_meat', 'proteins'):.2f}")
print(f"  Unknown carb: ${get_item_cost('mystery_grain', 'carbs'):.2f}")

print("\nCategory averages:")
for category, cost in sorted(CATEGORY_FALLBACK_COSTS.items()):
    print(f"  {category}: ${cost:.2f}")

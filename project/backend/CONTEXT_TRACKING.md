# Photo Upload Context Tracking

## Problem Solved
Previously, photo uploads only captured date-based trends. Now we capture **full context** for better predictions!

## Automatic Features (No User Input Required)

### ✅ Auto-Detected from System & APIs
1. **Date & Day of Week** - Automatically captured from system time
2. **Weather (temp_f, is_raining)** - Auto-fetched from wttr.in (free, no API key!)
3. **Exam Week Detection** - Auto-determined from week_in_quarter (weeks 10-11 = finals)

### 📊 Model Parameters with Constant Defaults
These features remain in the model (trained on historical data) but use **constant default values** for predictions since they're difficult to measure from photos:

1. **scan_count** - Defaults to 700 (average dining hall traffic)
2. **num_items_on_menu** - Defaults to 15 (typical menu size)
3. **num_stations_open** - Defaults to 3 (typical station count)

**Why keep them?** These features have low importance (scan_count: 1.4%, num_items/stations: 3.4% combined), so using constants has minimal impact on accuracy. Keeping them lets us train on historical data that included these measurements.

## Optional Manual Overrides

When uploading photos via `/api/plates/upload`, you can optionally provide:

```python
POST /api/plates/upload
{
  "file": <image>,
  "meal_period": "lunch",       # Required
  "quarter": "Winter",           # Required
  "week_in_quarter": 5,          # Required

  # Optional weather overrides (auto-detected if not provided):
  "temp_f": 72.5,                # Override weather temp
  "is_raining": true             # Override weather condition
}
```

## Configuration

To change your location for weather (default is Stanford, CA):

Edit `backend/weather.py`:
```python
DEFAULT_LOCATION = "YourCity,State"  # e.g., "Boston,MA" or "94305" (zip code)
```

## How It Works

When you upload a photo:
1. Vision API identifies food items + waste amounts
2. System auto-fetches current weather from wttr.in
3. Exam week is auto-determined from week_in_quarter
4. Traffic is intelligently estimated based on meal/day/week patterns
5. All context is saved to waste_logs.csv
6. Dashboard can now show weather, exam week, and traffic trends!

## Response Format

The API now returns the captured context:

```json
{
  "plate_id": "plate_20260214_120000",
  "timestamp": "2026-02-14T12:00:00",
  "items": [...],
  "context": {
    "temp_f": 68.5,
    "is_raining": false,
    "day_of_week": "Friday",
    "is_exam_week": false,
    "scan_count": 920
  },
  "summary": {...}
}
```

## Result

Your model now learns from **ALL features**, not just date patterns! You should see trends like:
- Salads wasted more in cold weather
- Higher waste on rainy days
- Lower traffic during exam week
- Weekend vs weekday patterns
- etc.

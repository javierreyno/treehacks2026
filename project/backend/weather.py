"""
Weather service to fetch real-time weather data.
Uses wttr.in - a free, no-auth weather service.
"""

import httpx
from datetime import datetime

DEFAULT_LOCATION = "Stanford,CA"  # Update to your dining hall location (City,State or ZipCode)


async def get_current_weather(location: str = None) -> dict:
    """
    Fetch current weather conditions using wttr.in (no API key required!).
    Returns: {"temp_f": float, "is_raining": bool, "description": str}
    """
    location = location or DEFAULT_LOCATION

    try:
        # wttr.in provides free weather data in simple format
        url = f"https://wttr.in/{location}"
        params = {"format": "j1"}  # JSON format

        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, timeout=5.0)
            response.raise_for_status()
            data = response.json()

        # Parse the response
        current = data["current_condition"][0]
        temp_c = float(current["temp_C"])
        temp_f = (temp_c * 9/5) + 32  # Convert to Fahrenheit

        # Check for rain/precipitation
        weather_desc = current["weatherDesc"][0]["value"].lower()
        precip_mm = float(current["precipMM"])
        is_raining = precip_mm > 0 or any(word in weather_desc for word in ["rain", "drizzle", "shower"])

        return {
            "temp_f": round(temp_f, 1),
            "is_raining": is_raining,
            "description": weather_desc,
            "source": "wttr.in",
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        print(f"Weather fetch error: {e}")
        # Fallback to reasonable defaults (mild California weather)
        return {
            "temp_f": 65.0,
            "is_raining": False,
            "description": "Weather unavailable, using defaults",
            "source": "default"
        }


def is_exam_week(week_in_quarter: int, quarter: str) -> bool:
    """
    Determine if it's exam week based on week number.
    Typically weeks 10-11 are finals for quarter system.
    """
    # Finals weeks are typically the last 2 weeks of a quarter
    return week_in_quarter >= 10

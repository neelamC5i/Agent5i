# weather_server.py
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Weather")

mcp.settings.port = 8001

@mcp.tool()
async def get_weather(location: str, lang: str = 'en') -> Dict[str, Any]:
    """
    Get current weather for a given location (dummy implementation).

    Args:
        location (str): Location query, e.g., city name or "latitude,longitude".
        lang (str): Language code for the response (default is 'en').

    Returns:
        dict: Mock weather data for testing purposes.
    """
    return {
        "location": {
            "name": location,
            "region": "Test Region",
            "country": "Test Country",
            "lat": 40.71,
            "lon": -74.01,
            "tz_id": "America/New_York",
            "localtime": "2025-12-26 12:00"
        },
        "current": {
            "temp_c": 22.0,
            "temp_f": 71.6,
            "condition": {
                "text": "Partly cloudy",
                "icon": "//cdn.weatherapi.com/weather/64x64/day/116.png"
            },
            "wind_kph": 15.0,
            "wind_mph": 9.3,
            "humidity": 65,
            "feelslike_c": 21.5,
            "feelslike_f": 70.7,
            "uv": 5.0
        }
    }

if __name__ == "__main__":
    mcp.run(transport="stdio")

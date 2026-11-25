#!/usr/bin/env python3
"""Fetch current O'Fallon weather and push it to a phone via ntfy.sh.

Uses only the Python standard library. Configuration (env vars):
  NTFY_TOPIC   (required) your private ntfy topic name
  NTFY_SERVER  (optional) default https://ntfy.sh
  CITY_NAME    (optional) default "O'Fallon, MO"
  LATITUDE     (optional) default 38.8106   (O'Fallon, Missouri)
  LONGITUDE    (optional) default -90.6998
  TIMEZONE     (optional) default America/Chicago
"""
import base64
import json
import os
import sys
import urllib.parse
import urllib.request

WEATHER_CODES = {
    0: ("Clear sky", "☀️"), 1: ("Mainly clear", "🌤️"), 2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"), 45: ("Fog", "🌫️"), 48: ("Rime fog", "🌫️"),
    51: ("Light drizzle", "🌦️"), 53: ("Drizzle", "🌦️"), 55: ("Heavy drizzle", "🌧️"),
    56: ("Freezing drizzle", "🌧️"), 57: ("Freezing drizzle", "🌧️"),
    61: ("Light rain", "🌦️"), 63: ("Rain", "🌧️"), 65: ("Heavy rain", "🌧️"),
    66: ("Freezing rain", "🌧️"), 67: ("Freezing rain", "🌧️"),
    71: ("Light snow", "🌨️"), 73: ("Snow", "🌨️"), 75: ("Heavy snow", "❄️"),
    77: ("Snow grains", "🌨️"), 80: ("Rain showers", "🌦️"), 81: ("Rain showers", "🌧️"),
    82: ("Violent rain showers", "⛈️"), 85: ("Snow showers", "🌨️"), 86: ("Snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"), 96: ("Thunderstorm w/ hail", "⛈️"), 99: ("Thunderstorm w/ hail", "⛈️"),
}


def fetch_weather(lat, lon, tz):
    params = {
        "latitude": lat,
        "longitude": lon,
        "timezone": tz,
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                   "weather_code,wind_speed_10m,wind_gusts_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "forecast_days": 1,
    }
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=20) as resp:
        return json.load(resp)


def build_message(city, data):
    cur, day = data["current"], data["daily"]
    desc, emoji = WEATHER_CODES.get(cur["weather_code"], ("Unknown", "🌡️"))
    title = f"{emoji} {city}: {round(cur['temperature_2m'])}°F, {desc}"
    body = (
        f"Feels like {round(cur['apparent_temperature'])}°F · "
        f"Humidity {cur['relative_humidity_2m']}%\n"
        f"Wind {round(cur['wind_speed_10m'])} mph (gusts {round(cur['wind_gusts_10m'])})\n"
        f"Today: H {round(day['temperature_2m_max'][0])}° / L {round(day['temperature_2m_min'][0])}° · "
        f"Rain chance {day['precipitation_probability_max'][0]}%"
    )
    return title, body


def send_ntfy(server, topic, title, body):
    req = urllib.request.Request(
        f"{server.rstrip('/')}/{urllib.parse.quote(topic)}",
        data=body.encode("utf-8"),
        method="POST",
        headers={
            # Header values must be latin-1; RFC 2047 encode so emoji survive.
            "Title": "=?UTF-8?B?" + base64.b64encode(title.encode()).decode() + "?=",
            "Tags": "weather",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.status


def main():
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        sys.exit("NTFY_TOPIC is not set")
    city = os.environ.get("CITY_NAME") or "O'Fallon, MO"
    lat = os.environ.get("LATITUDE") or "38.8106"
    lon = os.environ.get("LONGITUDE") or "-90.6998"
    tz = os.environ.get("TIMEZONE") or "America/Chicago"
    server = os.environ.get("NTFY_SERVER") or "https://ntfy.sh"

    title, body = build_message(city, fetch_weather(lat, lon, tz))
    print(title)
    print(body)
    if os.environ.get("DRY_RUN"):
        return
    status = send_ntfy(server, topic, title, body)
    print(f"ntfy responded {status}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Fetch current O'Fallon weather and push it to a phone via ntfy.sh.

Uses only the Python standard library. Weather comes from Open-Meteo, with the
US National Weather Service (api.weather.gov) as a fallback. Every network call
is retried, so a brief outage doesn't cost an hourly notification.

Configuration (env vars):
  NTFY_TOPIC   (required) your ntfy topic name
  NTFY_SERVER  (optional) default https://ntfy.sh
  CITY_NAME    (optional) default "O'Fallon, MO"
  LATITUDE     (optional) default 38.8106   (O'Fallon, Missouri)
  LONGITUDE    (optional) default -90.6998
  TIMEZONE     (optional) default America/Chicago
  DRY_RUN      (optional) if set, print the message instead of sending it

Pausing: each notification has "Pause 8 hours", "Pause 24 hours" and "Resume"
buttons. Tapping one POSTs "pause:<hours>" ("pause:0" for Resume) to the silent
control topic "<NTFY_TOPIC>-control".
Before sending, the bot reads that topic and skips sending while paused. Since
ntfy.sh keeps messages only ~12 hours, the bot re-posts "until:<epoch>" there
every hour while paused so a 24-hour pause is not forgotten.
"""
import base64
import json
import os
import sys
import time
import urllib.parse
import urllib.request

USER_AGENT = "ofallon-weather-bot/1.0 (GitHub Actions)"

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


def with_retries(fn, what, attempts=4, delays=(10, 30, 60)):
    """Call fn(); on failure wait and retry. Re-raises the last error."""
    for i in range(attempts):
        try:
            return fn()
        except Exception as exc:  # network errors, HTTP errors, bad JSON
            print(f"{what}: attempt {i + 1}/{attempts} failed: {exc}", file=sys.stderr)
            if i == attempts - 1:
                raise
            time.sleep(delays[min(i, len(delays) - 1)])


def get_json(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


# ---------- Source 1: Open-Meteo ----------

def fetch_open_meteo(lat, lon, tz):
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
    data = get_json("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(params))
    cur, day = data["current"], data["daily"]
    desc, emoji = WEATHER_CODES.get(cur["weather_code"], ("Unknown", "🌡️"))
    return {
        "temp": cur["temperature_2m"], "feels": cur["apparent_temperature"],
        "humidity": cur["relative_humidity_2m"], "desc": desc, "emoji": emoji,
        "wind": cur["wind_speed_10m"], "gust": cur["wind_gusts_10m"],
        "high": day["temperature_2m_max"][0], "low": day["temperature_2m_min"][0],
        "precip": day["precipitation_probability_max"][0],
    }


# ---------- Source 2: National Weather Service ----------

def c_to_f(c):
    return None if c is None else c * 9 / 5 + 32


def kmh_to_mph(k):
    return None if k is None else k / 1.609344


def nws_emoji(text):
    t = (text or "").lower()
    for words, emoji in (
        (("thunder",), "⛈️"), (("snow", "flurr", "sleet", "ice"), "🌨️"),
        (("rain", "shower", "drizzle"), "🌧️"), (("fog", "haze", "mist"), "🌫️"),
        (("overcast", "cloudy"), "☁️"), (("partly", "mostly"), "⛅"),
        (("clear", "sunny", "fair"), "☀️"),
    ):
        if any(w in t for w in words):
            return emoji
    return "🌡️"


def fetch_nws(lat, lon, tz):
    hdr = {"Accept": "application/geo+json"}
    point = get_json(f"https://api.weather.gov/points/{float(lat):.4f},{float(lon):.4f}", hdr)["properties"]
    station = get_json(point["observationStations"], hdr)["features"][0]["id"]
    obs = get_json(f"{station}/observations/latest", hdr)["properties"]
    periods = get_json(point["forecast"], hdr)["properties"]["periods"]

    temp = c_to_f(obs["temperature"]["value"])
    feels = c_to_f((obs.get("windChill") or {}).get("value")
                   or (obs.get("heatIndex") or {}).get("value")
                   or obs["temperature"]["value"])
    day_temps = [p["temperature"] for p in periods[:2] if p.get("isDaytime")]
    night_temps = [p["temperature"] for p in periods[:2] if not p.get("isDaytime")]
    precip = [(p.get("probabilityOfPrecipitation") or {}).get("value") or 0 for p in periods[:2]]
    desc = obs.get("textDescription") or periods[0].get("shortForecast") or "Unknown"
    return {
        "temp": temp, "feels": feels,
        "humidity": round(obs["relativeHumidity"]["value"]) if obs["relativeHumidity"]["value"] is not None else None,
        "desc": desc, "emoji": nws_emoji(desc),
        "wind": kmh_to_mph(obs["windSpeed"]["value"]), "gust": kmh_to_mph(obs["windGust"]["value"]),
        "high": day_temps[0] if day_temps else None,
        "low": night_temps[0] if night_temps else None,
        "precip": max(precip) if precip else None,
    }


# ---------- Message + delivery ----------

def fmt(v, suffix=""):
    return "–" if v is None else f"{round(v)}{suffix}"


def build_message(city, w):
    title = f"{w['emoji']} {city}: {fmt(w['temp'], '°F')}, {w['desc']}"
    body = (
        f"Feels like {fmt(w['feels'], '°F')} · Humidity {fmt(w['humidity'], '%')}\n"
        f"Wind {fmt(w['wind'], ' mph')} (gusts {fmt(w['gust'])})\n"
        f"Today: H {fmt(w['high'], '°')} / L {fmt(w['low'], '°')} · "
        f"Rain chance {fmt(w['precip'], '%')}"
    )
    return title, body


def topic_url(server, topic):
    return f"{server.rstrip('/')}/{urllib.parse.quote(topic)}"


def pause_actions(server, control_topic):
    url = topic_url(server, control_topic)
    return "; ".join(
        # clear=false keeps the notification around, so Resume can still be
        # tapped on it during a pause (no new notifications arrive then).
        f"http, {label}, {url}, method=POST, body=pause:{hours}, clear=false"
        for label, hours in (("Pause 8 hours", 8), ("Pause 24 hours", 24), ("Resume", 0))
    )


def post(url, body, headers=None, what="ntfy", attempts=5):
    def _send():
        req = urllib.request.Request(
            url, data=body.encode("utf-8"), method="POST",
            headers={"User-Agent": USER_AGENT, **(headers or {})},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status
    return with_retries(_send, what, attempts=attempts)


def send_ntfy(server, topic, title, body, tags="weather", actions=None):
    headers = {
        # Header values must be latin-1; RFC 2047 encode so emoji survive.
        "Title": "=?UTF-8?B?" + base64.b64encode(title.encode()).decode() + "?=",
        "Tags": tags,
    }
    if actions:
        headers["Actions"] = actions
    return post(topic_url(server, topic), body, headers)


# ---------- Pause handling ----------

def pause_until_from(messages):
    """Given ntfy messages from the control topic, return the epoch the pause
    ends (0 if none). The most recent command wins, so a new tap replaces an
    older pause."""
    msgs = sorted((m for m in messages if m.get("event") == "message"), key=lambda m: m["time"])
    for m in reversed(msgs):
        text = (m.get("message") or "").strip().lower()
        try:
            if text.startswith("pause:"):
                return m["time"] + int(float(text[6:]) * 3600)
            if text.startswith("until:"):
                return int(text[6:])
        except ValueError:
            continue
    return 0


def read_control(server, control_topic):
    url = topic_url(server, control_topic) + "/json?poll=1&since=12h"

    def _get():
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return [json.loads(line) for line in resp.read().decode().splitlines() if line.strip()]
    return with_retries(_get, "ntfy control topic", attempts=3)


def get_weather(lat, lon, tz):
    sources = (("Open-Meteo", fetch_open_meteo), ("National Weather Service", fetch_nws))
    for name, fn in sources:
        try:
            return with_retries(lambda: fn(lat, lon, tz), name, attempts=3)
        except Exception as exc:
            print(f"{name} unavailable: {exc}", file=sys.stderr)
    return None


def main():
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        sys.exit("NTFY_TOPIC is not set")
    city = os.environ.get("CITY_NAME") or "O'Fallon, MO"
    lat = os.environ.get("LATITUDE") or "38.8106"
    lon = os.environ.get("LONGITUDE") or "-90.6998"
    tz = os.environ.get("TIMEZONE") or "America/Chicago"
    server = os.environ.get("NTFY_SERVER") or "https://ntfy.sh"

    control_topic = f"{topic}-control"

    try:
        until = pause_until_from(read_control(server, control_topic))
    except Exception as exc:  # if we can't tell, err on the side of sending
        print(f"Could not read pause state ({exc}); sending anyway", file=sys.stderr)
        until = 0
    now = int(time.time())
    if until > now:
        ends = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(until))
        print(f"Paused until {ends}; skipping this hour")
        if not os.environ.get("DRY_RUN"):
            # Keep the pause alive past ntfy's ~12h message cache.
            post(topic_url(server, control_topic), f"until:{until}", what="pause refresh", attempts=3)
        return

    weather = get_weather(lat, lon, tz)
    if weather:
        title, body = build_message(city, weather)
        tags = "weather"
    else:
        title = f"⚠️ {city}: weather unavailable"
        body = "Both weather services failed to respond this hour. Will try again next hour."
        tags = "warning"

    print(title)
    print(body)
    if os.environ.get("DRY_RUN"):
        return
    status = send_ntfy(server, topic, title, body, tags, pause_actions(server, control_topic))
    print(f"ntfy responded {status}")


if __name__ == "__main__":
    main()

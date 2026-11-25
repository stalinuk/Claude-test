# O'Fallon Hourly Weather Bot

A GitHub Actions bot that sends the current O'Fallon weather to your iPhone every hour as a push notification, using the free [ntfy](https://ntfy.sh) app. Weather data comes from [Open-Meteo](https://open-meteo.com), which needs no API key.

Example notification:

> **⛅ O'Fallon, MO: 41°F, Partly cloudy**
> Feels like 37°F · Humidity 72%
> Wind 10 mph (gusts 18)
> Today: H 47° / L 34° · Rain chance 15%

## Setup (about 5 minutes)

1. **On your iPhone**, install **ntfy** from the App Store. Open it, tap **+**, and subscribe to a topic with a hard-to-guess name such as `ofallon-wx-k39dq7`. Topics are public to anyone who knows the name, so make yours unique. Allow notifications when asked.
2. The workflow is preset to the topic `Arul-OFallon-Claude-weather-test`, so subscribe to exactly that name in step 1. To use a different topic without editing code, add a repository secret named `NTFY_TOPIC` (**Settings → Secrets and variables → Actions**); it overrides the preset.
3. Merge this branch into the default branch, because scheduled workflows only run from there.
4. Test it: **Actions → Hourly O'Fallon Weather → Run workflow**. A notification should arrive within a few seconds.

After that it runs every hour automatically. GitHub can delay scheduled runs by a few minutes when it's busy.

## Optional: O'Fallon, Illinois or another city

The default is **O'Fallon, Missouri**. To change it, add these under **Settings → Secrets and variables → Actions → Variables**:

| Variable    | O'Fallon, IL     |
|-------------|------------------|
| `CITY_NAME` | `O'Fallon, IL`   |
| `LATITUDE`  | `38.5923`        |
| `LONGITUDE` | `-89.9112`       |

## Notes
- GitHub turns off scheduled workflows after 60 days with no repository activity. If notifications stop, re-enable the workflow on the Actions tab.
- To pause the bot, use **Actions → Hourly O'Fallon Weather → ⋯ → Disable workflow**.

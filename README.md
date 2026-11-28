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

After that it sends at the top of every hour automatically. GitHub's own scheduler often skips runs, so the workflow doesn't rely on it: one long-running job sends every hour and starts a fresh copy of itself before GitHub's 6-hour job limit. An hourly schedule acts as a watchdog that restarts the loop if it ever stops. Public repos get free Actions minutes, so this costs nothing.

## Pausing notifications

Every notification has three buttons: **Pause 8 hours**, **Pause 24 hours** and **Resume**. To see them, long-press (or expand) the notification on your iPhone, or open it in the ntfy app. A pause stops notifications for that long, and they then resume automatically. Tapping another button replaces the current pause.

To end a pause early, tap **Resume** on the last notification you received. Notifications stay in Notification Center and in the ntfy app after a tap, so it's still there. Like the pause buttons, Resume takes effect at the next hourly check.

How it works: the button posts `pause:8`, `pause:24` or `pause:0` (Resume) to a second, silent ntfy topic, `<your topic>-control`. Don't subscribe to it. The bot checks it before each hourly send. While paused, the bot re-posts the pause end time there every hour, because ntfy.sh only keeps messages for about 12 hours.

## Optional: O'Fallon, Illinois or another city

The default is **O'Fallon, Missouri**. To change it, add these under **Settings → Secrets and variables → Actions → Variables**:

| Variable    | O'Fallon, IL     |
|-------------|------------------|
| `CITY_NAME` | `O'Fallon, IL`   |
| `LATITUDE`  | `38.5923`        |
| `LONGITUDE` | `-89.9112`       |

## Notes
- If notifications ever stop, open the Actions tab and click **Run workflow** to restart the loop.
- To stop the bot, use **Actions → Hourly O'Fallon Weather → ⋯ → Disable workflow**, then cancel the run that's in progress.

# Sports Calendar

Self-updating Apple Calendar feeds. A GitHub Action rebuilds them twice a day from ESPN's public schedule data (Jolpica as an F1 backup) and Wikipedia (cycling). All times are stored in UTC, so Apple Calendar shows them in your local time zone automatically.

| Calendar | What's in it | Subscribe URL |
|---|---|---|
| F1 | Every session: practice, sprint qualifying, sprint, qualifying, race | `https://raw.githubusercontent.com/schneij/sports-calendar/main/docs/f1.ics` |
| Man Utd | Every fixture in every competition, plus recent results with scores | `https://raw.githubusercontent.com/schneij/sports-calendar/main/docs/man-utd.ics` |
| Cycling | Men's UCI WorldTour. One-day races and stage races as all-day events, Grand Tours stage by stage once routes are published. 🏆 = Grand Tour or Monument | `https://raw.githubusercontent.com/schneij/sports-calendar/main/docs/cycling.ics` |
| Big Games | Premier League Big Six head-to-heads, Champions League knockouts, USMNT and England | `https://raw.githubusercontent.com/schneij/sports-calendar/main/docs/big-games.ics` |

## Subscribe on iPhone

1. Copy one of the URLs above.
2. Settings → Apps → Calendar → Calendar Accounts → Add Account → Other → **Add Subscribed Calendar**.
3. Paste the URL, tap Next, then Save.
4. Repeat for each calendar.

## Subscribe on Mac

Calendar → File → **New Calendar Subscription…** → paste the URL → set Auto-refresh to **Every hour** → choose **iCloud** as the location so it syncs to your iPhone and iPad too.

Subscribing on the Mac and choosing iCloud is the better route. iCloud then refreshes the feed for every device, and you only have to subscribe once.

## Notes

- **Match times shown as all-day "(time TBC)"** are fixtures whose kickoff hasn't been set yet (Premier League TV picks are announced a few weeks ahead). They switch to a timed event automatically once ESPN publishes the time.
- **Champions League knockouts** appear after each draw (playoff draw in late January, Round of 16 draw in late February).
- **Big Games** leaves out United matches, which are already in the Man Utd calendar. Edit `BIG_SIX` in `src/build.py` to change which clubs count.
- **Cycling** start times are rarely published before race week, so stages are all-day events. A stage race shows as one block until its stage list appears on Wikipedia, then switches to stage by stage automatically.
- Events are marked "free", so they don't show you as busy.
- To force a refresh, go to Actions → Refresh calendars → Run workflow.

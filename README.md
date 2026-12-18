# ACC Reality Check: Early-Season ACC Basketball Pipeline
> **DS 2002 Capstone Project** · Clairine Lou, Malia Solomon, and Anika Shah · December 2026

Our notebook is an end-to-end data pipeline and analysis of the 2026–27 college basketball season (ESPN games through December 15, 2026, and Torvik ratings through December 16, 2026), focused on the 18 ACC teams. We pull ratings from Bart Torvik and game data from ESPN, reconcile the two sources, load everything into a SQLite database, answer six questions with SQL, and publish the results through our own API.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Repository Contents](#repository-contents)
- [Data Sources](#data-sources)
- [Getting Started](#getting-started)
- [Pipeline Summary](#pipeline-summary)
- [Questions and Findings](#questions-and-findings)
- [The Published API](#the-published-api)
- [Reflection Questions](#reflection-questions)
- [Key Design Decisions](#key-design-decisions)
- [Known Limitations](#known-limitations)
- [Presentation Video](#presentation-video)
- [Slideshow Link](#slideshow-link)
- [Notebook Link](#notebook-link)
- [Our Contribution](#our-contribution)
- [Team and Contributions](#team-and-contributions)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Project Overview

**Goal:** Check how the ACC's records match its underlying ratings. Records only tell part of the story, so we combine Torvik's adjusted ratings with ESPN's game and box score data to ask whether the conference's results are backed up by how its teams actually play.

**What the notebook does:**

1. Extracts 15 dated Torvik rating snapshots and ESPN scoreboard and game summary JSON, loading the ESPN JSON we saved in our GitHub repo when it is available (and calling ESPN otherwise) and saving every raw response to disk.
2. Builds a team-name crosswalk between ESPN and Torvik, with assertions that all 18 ACC teams match.
3. Transforms the raw data into `games`, `team_games`, and `player_games` tables, including estimated possessions.
4. Loads six tables into SQLite with primary keys so a rerun cannot duplicate rows.
5. Answers six questions with SQL (window functions included), charts, and written answers.
6. Logs every data-changing decision in a decision log.
7. Calls our published API and draws a chart from the JSON it returns.
8. Answers five written reflection questions.

**Key numbers from our run:**

| Item | Value |
|---|---|
| Torvik snapshots | 15 (Nov 18 to Dec 16, 2026) |
| Latest snapshot used for current ratings | Dec 16, 2026 |
| ESPN scoreboard dates | Nov 1, 2026 through Dec 15, 2026 (45 dates) |
| Completed games | 210 |
| Team-game rows | 420 (2 per game) |
| Player-game rows | 4,564 |
| ACC teams | 18 |

---

## Repository Contents

| File / folder | Description |
|---|---|
| `ACC_Reality_Check.ipynb` | Our main notebook with the full pipeline, questions, and reflections |
| `README.md` | This file |
| `data/` | Torvik rating snapshots (`2027_team_results11.18.csv` through `2027_team_results12.16.csv`) |
| `api/main.py` | The FastAPI application deployed on PythonAnywhere. It opens `acc.db`, defines the five routes (`/teams`, `/teams/{team}`, `/games`, `/matchup`, `/leaders`), runs the SQL behind each one, and returns the results as JSON. It also returns the 404 error for an unknown team and the 400 error for an unsupported statistic |
| `api/requirements.txt` | The Python packages the API needs (such as FastAPI and an ASGI server like Uvicorn), so the API's environment can be rebuilt with a single `pip install -r requirements.txt` |
| `raw/` | Saved raw ESPN JSON files (`scoreboard_YYYYMMDD.json` and `summary_{game_id}.json`). They are stored in our GitHub repository, and the notebook downloads them into a local `raw/` folder when it runs |
| `api/acc.db` | Final SQLite database created by the notebook and used by our published API |

> **Note on caching:** every raw ESPN response is saved to `raw/`. For each scoreboard date and game, the notebook first checks for a local copy, then looks for the same file in our GitHub repository's `raw/` folder, and only calls ESPN if neither has it. This means a rerun doesn't call ESPN again for dates and games we already have.

---

## Data Sources

| Source | Where it comes from | Description |
|---|---|---|
| Torvik team ratings | `https://barttorvik.com/2027_team_results.csv`, saved as dated snapshots in our GitHub repo: `https://raw.githubusercontent.com/clairinelou/ACC-Reality-Check/main/data/` | Adjusted offense, adjusted defense, Barthag, strength of schedule, and tempo for every Division I team |
| ESPN scoreboard | `https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard` | Games by date (one request per date, `groups=2`, `limit=200`) |
| ESPN game summary | `https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary` | Team and player box scores (one request per finished game) |
| Saved ESPN JSON | `https://raw.githubusercontent.com/clairinelou/ACC-Reality-Check/main/raw/` | Our saved copies of the ESPN scoreboard and game summary responses, checked first so ESPN is only called for files that are missing |

**Torvik snapshot dates:** Nov 18, Nov 24, Nov 28, Nov 30, Dec 2, Dec 5, Dec 7, Dec 8, Dec 10, Dec 11, Dec 12, Dec 13, Dec 14, Dec 15, and Dec 16, 2026.

**Final ESPN data pull:** December 16, 2026, covering games from November 1 through December 15, 2026.

---

## Getting Started

### Requirements

- Python 3.9+
- Internet connection (Torvik snapshots and saved ESPN JSON are read from GitHub, and ESPN is called only for data that isn't already saved)

**Python packages:**

```
pandas
requests
plotly
```

`sqlite3`, `json`, `time`, `pathlib`, `datetime`, `zoneinfo`, and `io` are part of the standard library. The notebook uses `display()`, so run it in Jupyter or Google Colab.

### Running the notebook

1. Open `ACC_Reality_Check.ipynb` in Jupyter or Colab.
2. Choose **Run all** (Colab: **Runtime → Run all**).

> **Run order matters.** Later cells reuse objects created earlier (for example `ratings_df`, `scoreboards`, `game_summaries`, `games_df`, `team_games_df`, `player_games_df`, and the open database connection). Run the notebook from top to bottom.

> **Fixed data cutoff.** The notebook pulls ESPN games from Nov 1 through Dec 15, 2026 and uses Torvik snapshots through Dec 16, 2026. These dates are fixed in the code to maintain consistency across our analysis, database, and published API. To include later games, change `end_date` and add the new snapshots to `TORVIK_SNAPSHOTS`.

---

## Pipeline Summary

### 1. Extract

Reads all 15 Torvik snapshots from GitHub and stacks them into `all_ratings_df` with a `snapshot_date` column. The newest snapshot becomes `ratings_df` for current ratings. ESPN scoreboards and game summaries are loaded one date or game at a time: a `load_github_json()` helper first uses a local copy in `raw/`, or downloads the saved file from our GitHub repository if it exists there. Only when neither has the file does the notebook call ESPN with a `get_json()` helper that sends a User-Agent header, retries up to three times with a growing delay, and pauses 0.3 seconds between requests. Every raw response is saved to `raw/` and read back from disk on a rerun.

### 2. Transform

| Step | What it does |
|---|---|
| **Team crosswalk** | Maps 167 of the 168 ESPN team names to Torvik names. 135 matched automatically on ESPN's short school name, 32 more were fixed by hand in `name_corrections` (for example `Miami Hurricanes` to `Miami FL`, `UConn Huskies` to `Connecticut`), and 1 team was left unmatched: Adams State, which isn't Division I and isn't rated by Torvik |
| **`games`** | One row per completed game, with the UTC start time converted to an Eastern game date. 210 rows |
| **`team_games`** | One row per team per game, with points for and against, margin, location (home, away, or neutral), shooting stats, and estimated possessions (`FGA − OREB + TO + 0.475 × FTA`, averaged across both teams in the game). 420 rows |
| **`player_games`** | One row per player per game, with minutes, points, rebounds, assists, steals, blocks, and turnovers. 4,564 rows; 1,938 player-game entries marked as did not play were skipped |

**Checks built into this step:**

- Every ACC team is matched, no two ESPN teams map to the same Torvik team, and every mapped name exists in Torvik (assertions).
- Every game has exactly two team rows and there are no duplicate team-game rows (assertions).
- Players' points are compared with each team's score in every game. This found one discrepancy: Western Carolina, game `401909730`, where the team scored 63 and players add up to 61. We kept the ESPN values and did not edit them.

### 3. Load into SQLite

Six tables are created in `acc.db` with primary keys, and rows are written with `INSERT OR REPLACE`, so running the load twice leaves the counts unchanged. The notebook proves this by loading twice and asserting that the row counts match.

| Table | Primary key | Rows |
|---|---|---|
| `teams` | `team_id` | 168 |
| `team_crosswalk` | `(source, source_name)` | 335 |
| `ratings` | `(torvik_name, snapshot_date)` | 5,475 |
| `games` | `game_id` | 210 |
| `team_games` | `(game_id, team_id)` | 420 |
| `player_games` | `(game_id, player_id)` | 4,564 |

The `ratings` table keeps **every** snapshot, not just the latest, so Q6 can use the rating that was available before each game.

### 4. Decision log

All data-changing decisions are combined in a single `full_decision_log` table with the step number, file, issue, decision, rows affected, and reason. Each piece of the log must have the same five columns (`File`, `Issue`, `Decision`, `Rows affected`, `Reason`) or an assert stops the notebook. The combined log has 16 steps covering teams, ratings, games, team games, player games, and the Q6 snapshot rule.

---

## Questions and Findings

Each question has a SQL query run against `acc.db`, a chart where one is asked for (Q5 and Q6 don't have charts), and a written answer. Numbers below are from our run with ESPN games through Dec 15, 2026 and the Dec 16, 2026 Torvik snapshot.

### Q1: Record versus rating

Does an ACC team's winning percentage match its Torvik adjusted efficiency margin (adjusted offense minus adjusted defense)?

The query combines home and away results with `UNION ALL`, counts wins and losses per team, and joins the result to the newest Torvik snapshot. The chart is a scatter of efficiency margin against win percentage, with Virginia and Pittsburgh highlighted (both 11-1, but with very different efficiency margins).

- Virginia is tied for the best record in our ESPN data (11-1, 91.7%) and has an adjusted efficiency margin of 27.28.
- Pittsburgh also has an 11-1 record (91.7%), but its efficiency margin is only 13.96.
- Duke has the next-highest margin (27.20) with a 9-2 record (81.8%).
- Pittsburgh and Boston College had stronger records relative to their efficiency margins, while Louisville and Miami showed the opposite pattern.
- **Record check:** we compared our ESPN-derived records with Torvik's from the Dec 16 snapshot. All 18 ACC teams matched on both game count and win-loss record (0 discrepancies).

### Q2: Strength of the opponents so far

Whose schedule has been the toughest? We average the Torvik Barthag of every opponent a team has played and compare that ranking with Torvik's own strength-of-schedule rating.

Games against opponents with no Torvik rating (non-Division I) are kept, and their missing Barthag values are left out of the average. The query reports `rated_opponents` and `unrated_opponents` for each team, and an assert checks that they add up to the games played. The chart is a horizontal bar chart of each team's average opponent Barthag, with Louisville highlighted.

- Our raw average ranks **Louisville** first (average opponent Barthag 0.7270), followed by North Carolina (0.6601) and Duke (0.6059). Torvik's strength of schedule ranks the same top seven teams in the same order. Syracuse has the weakest schedule (0.4221).
- The measures differ in the middle: Stanford ranks 8th in our calculation but 11th for Torvik, and Virginia Tech ranks 12th in ours but 9th for Torvik. Reflection 4 discusses this.
- California is the only ACC team with an unrated opponent (Adams State), so its average uses 11 of its 12 games.

### Q3: Close games and recent form

Who wins the close ones, and who is trending up or down? A close game is one decided by 5 points or fewer. A window function (`AVG(margin) OVER (PARTITION BY team ... ROWS BETWEEN 4 PRECEDING AND CURRENT ROW)`) calculates each team's rolling 5-game average margin and its number of close games in the last 5. A second query summarizes each team's close-game record.

- The line chart shows the rolling 5-game margin for Boston College, Duke, North Carolina, and California.
- SMU is 3-0 in close games in the current table, ahead of California, Duke, and Georgia Tech (each 1-0).
- An assert checks that every ACC team is included and that close wins plus close losses equal close games played.
- Duke shows an upward trend, North Carolina has a decline, and California stays steady in its performance. 

### Q4: Pace and points per possession

How fast does each team play, and how efficient is it? From the box scores we calculate each team's average pace (estimated possessions per game), offensive efficiency (points scored per 100 possessions), defensive efficiency (points allowed per 100 possessions), and net efficiency. These raw numbers are compared with Torvik's adjusted tempo and efficiency, which account for opponent strength.

- N.C. State has the highest raw offensive efficiency (124.39 points per 100 possessions), followed by Florida State (122.87), Virginia (122.63), Notre Dame (121.10), and Miami FL (120.93).
- The chart is a scatter of offensive against defensive efficiency, split into four quadrants by the ACC averages. The vertical axis is reversed so that a better defense is higher on the chart.
- Raw numbers depend on who a team has played, so the difference between raw and Torvik's adjusted net efficiency shows schedule effects. Louisville, which faced the toughest schedule in Q2, has the biggest negative gap (raw net efficiency 10.90 versus adjusted 23.55, a difference of −12.65), meaning its raw numbers understate it. Wake Forest (+8.64) and Syracuse (+8.34) have the biggest positive gaps, meaning their raw numbers look better than their opponent-adjusted ones.

### Q5: Who carries each team

How much does each team depend on its top player? We find each team's leading scorer and his share of the team's points, then extend the same measure to rebounds, steals, and blocks.

- **Scoring:** N.C. State depends most on its leading scorer. Paul McNeil Jr. has 24.4% of the team's points (243 of 996), followed by Florida State's Sebastian Rancik (23.8%), North Carolina's Terrence Brown (23.7%), and Pittsburgh's Baye Ndongo (23.3%), so the top four teams are within 1.1 percentage points of each other. Syracuse is the most balanced, with Sadiq White Jr. leading at 14.0%.
- **Across all four statistics:** Boston College has the highest average share (30.3%), followed by Notre Dame (28.8%), then Pittsburgh and N.C. State (28.0% each). California has the lowest (18.7%). Boston College's leading scorer has only 17.5% of its points, so its concentration comes from rebounds, steals, and blocks, which other players lead.
- **One player in several categories:** no leading scorer leads his team in all four. Three lead in three: Pittsburgh's Baye Ndongo and Duke's Patrick Ngongba II (points, rebounds, and blocks), and Miami FL's Shelton Henderson (points, rebounds, and steals).
- Team points use `points_for` from `team_games` rather than the sum of player points, because of the Western Carolina discrepancy.
- Team rebounds, steals, and blocks aren't stored, so those team totals are the sum of the players' totals.
- A check confirms that no ACC team has a tie for its top scorer (0 teams with a gap of 0 between the top two). The gap between the top two scorers is largest at Florida State (Rancik is 103 points ahead of Kam Taylor) and smallest at Notre Dame (6 points).
- Shares are measured against the team's points from all of its games, so a player who missed games has a lower share. Boston College's Money Williams played only 9 of its 12 games, so his shares may be understated.
- The four shares are averaged to measure overall statistical concentration, and we count how many of the four categories the leading scorer also leads to examine whether a team depends on one player across multiple statistics (different players can lead different statistical categories). Ties in steals and blocks are broken alphabetically.

### Q6: Does the rating predict the winner?

If you pick the team with the higher Barthag, how often are you right? To avoid using information from after the game, each game uses the **latest Torvik snapshot taken strictly before its game date** (a same-day snapshot could already include the result). Only games after the first snapshot (Nov 18) are tested, and games where the two teams have identical Barthag are excluded.

| Result | Value |
|---|---|
| Eligible games | 122 |
| Games tested | 122 |
| Games excluded | 0 |
| Favorite won | 92 |
| **Favorite win rate** | **75.4%** |

The win rate by snapshot ranges from 60% to 100%. The biggest group of games (Nov 18 snapshot) is at 72.4% (21 of 29), the Nov 24 snapshot is at 65.4% (17 of 26), and several snapshots cover only a handful of games.

- The higher-rated team won about three out of four games, so Barthag is a useful predictor but not a guarantee: the favorite lost 30 of 122.
- The 100% snapshots cover only 1 to 6 games each, so they don't show that the ratings became more accurate over time.
- We didn't save a snapshot every day, so some ratings were a few days old by game time (games from Nov 19 through Nov 24 all used the Nov 18 snapshot). Our data also only includes games with ACC teams, so this result can't describe all of college basketball.

---

## The Published API

Our API was built with FastAPI, reads from the SQLite database, returns JSON, and is deployed on PythonAnywhere.

- **Live address:** https://louclairine.pythonanywhere.com
- **Documentation:** https://louclairine.pythonanywhere.com/docs

| Route | Description |
|---|---|
| `/teams` | Summaries for all 18 ACC teams |
| `/teams/{team}` | One team's summary and its five most recent games |
| `/games?date=YYYY-MM-DD` | Games played on a given date |
| `/matchup?a=duke&b=virginia` | Compares two ACC teams and names the favorite by Barthag |
| `/leaders?stat=points` | Ranks ACC players by per-game average for a chosen statistic |

The notebook tests all five routes plus two error cases and asserts that each returns the expected status code:

| Test | Expected status |
|---|---|
| `/teams`, `/teams/duke`, `/games?date=2026-11-14`, `/matchup?a=duke&b=virginia`, `/leaders?stat=points` | 200 |
| `/teams/nowhere` (unknown team) | 404 |
| `/leaders?stat=dunks` (unsupported stat) | 400 |

Chart 4 (ACC efficiency margins) is drawn from the JSON returned by `/teams`, not from the local database. The notebook also confirms that `/teams` returns all 18 ACC teams and reports the Dec 16, 2026 snapshot date.

### Running the API locally

The deployed version above needs no setup. To run your own copy:

1. The final acc.db is already included in the api/ folder. If you rebuild the database by running the notebook, copy the newly generated acc.db into the api/ folder.
2. Open a terminal in the project repository.
3. Run the following commands:

```bash
cd api
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will then be available at `http://127.0.0.1:8000`, and the interactive documentation at `http://127.0.0.1:8000/docs`. Try `http://127.0.0.1:8000/teams` to confirm it is working. Press `Ctrl+C` in the terminal to stop the server.

---

## Reflection Questions

The notebook ends with five written reflections. Short versions:

1. **The crosswalk.** ESPN and Torvik name teams differently, so we built a crosswalk with automatic matching plus hand-checked corrections. Three ACC schools needed a manual fix (Florida State, Miami, and NC State). If an ACC school had gone unmatched, its `torvik_name` would be null, `is_acc` would be 0, and it would silently disappear from every ACC question. Our assertion that exactly 18 ACC teams are flagged stops the notebook before that happens.
2. **A pipeline decision.** We kept games against unrated opponents (such as Adams State) in the database and left their missing Barthag out of the average instead of giving them a 0. A 0 would assume they are the worst possible opponent and drag down a team's schedule strength. The cost is that the average only reflects the opponents that have ratings, so we report the number of unrated opponents for each team.
3. **Trust.** If the pipeline ran every morning, the first thing to break would be new non-ACC teams that ESPN and Torvik name differently. The crosswalk assertions help prevent incorrect team matches, while the comparison of player points and team scores helps identify potential scoring discrepancies that require further investigation.
4. **Our numbers and Torvik's.** Our raw average opponent Barthag and Torvik's strength of schedule agreed on the top seven teams, but differed in the middle: Stanford ranked 8th in ours and 11th for Torvik, and Virginia Tech ranked 12th in ours and 9th for Torvik. We trusted Torvik's rating because it provides a more comprehensive measure of schedule difficulty, while ours is based on a simple average of opponent Barthag.
5. **Teamwork.** We each took two questions and charts, helped each other with feedback and debugging, and all worked on the extract and transform sections and the reflections. With another week, we would test the whole pipeline together earlier and add more validation checks so that new data causes fewer manual fixes.

---

## Key Design Decisions

- **Save raw data, then read from the saved copy.** Our saved ESPN JSON lives in our GitHub repository and is used before ESPN is called, so reruns don't call ESPN again for data we already have.
- **Idempotent loads.** Primary keys plus `INSERT OR REPLACE` mean a rerun can't duplicate rows, and the notebook proves it by loading twice.
- **Keep every rating snapshot.** Q6 needs the rating that existed before each game, not just the latest.
- **No data leakage.** Q6 uses a strictly earlier snapshot, never a same-day one.
- **Eastern game dates.** ESPN start times are in UTC, so a late game can fall on the next UTC day. We convert to Eastern time before assigning dates.
- **Flag, don't edit.** The Western Carolina scoring discrepancy is reported but not corrected.
- **Unrated opponents are kept, not zeroed.** They stay in the game counts and are left out of the Barthag average.
- **Assertions guard the pipeline.** Team matching, two rows per game, no duplicate keys, 18 ACC teams in each question, and unchanged reload counts are all asserted.

---

## Known Limitations

- **Partial season:** the data covers early-season games only (from Nov 1, 2026) and conference play has barely begun, so most opponents are non-conference.
- **Small samples:** teams have played 10 to 13 games, and some close-game and snapshot-level results rest on only a few games.
- **Unrated opponents:** Adams State is not in Torvik's Division I ratings, so average opponent Barthag only covers rated opponents.
- **Estimated possessions:** possessions come from a box score formula (`FGA − OREB + TO + 0.475 × FTA`), not an official count.
- **Placeholder stats:** blank or `--` player stats are converted to zero, which assumes they mean zero instead of unknown. Our run found 0 such cases.
- **Scoring discrepancy:** one team-game (Western Carolina) has player points that don't add up to the team score (61 vs. 63).
- **Torvik timing:** the Torvik snapshot for a date may not yet include games played that day. In this run all 18 ACC records matched Torvik's, but this timing gap could cause small mismatches on other dates.
- **Team totals for non-scoring stats:** team rebounds, steals, and blocks are sums of player stats, since ESPN's team totals aren't stored.
- **Missed games in Q5:** a player's share is measured against the team's full-season totals, so players who missed games (such as Boston College's Money Williams, 9 of 12 games) may be understated.
- **Snapshot gaps:** we didn't save a Torvik snapshot every day, so some ratings used in Q6 were a few days old by the time of the game.
- **ACC games only:** our game data only includes games with ACC teams, so Q6 can't describe all of college basketball.
- **Fixed cutoff:** the ESPN pull stops at Dec 15, 2026 and the Torvik snapshots stop at Dec 16, 2026, so results describe the season only up to those dates.

---

## Presentation Video

https://drive.google.com/file/d/1PsXVN1_71tQwn08ZugXySeryojFy5m5o/view?usp=sharing_video 

## Slideshow Link 
https://docs.google.com/presentation/d/1lYSvbEfQdTIuC0ewsKjCA5F95AK8rHyePc0E9AkUx1c/edit?usp=sharing 

## Notebook Link

https://colab.research.google.com/drive/1V3L3naitXItMCKkxf3RGQcq0sajKMCP6?usp=sharing 

Our notebook uses interactive Plotly visualizations, which may not render in GitHub's notebook preview. Please open the notebook in Google Colab to view the interactive charts and full analysis.

---

## Our Contribution

Using the provided starter notebook, we built our own data pipeline, from raw data collection to a live API:

- **Data collection:** we pulled 15 dated Torvik rating snapshots and saved them in our own GitHub repo, and we collected ESPN scoreboard and box score data for every completed game, caching each raw response and saving the raw JSON in our GitHub repo so reruns are reproducible.
- **Reconciling two sources:** we built the ESPN-to-Torvik team crosswalk, including 32 hand-checked name corrections, and validated it with assertions.
- **Our own metrics:** we estimated possessions from box scores, calculated raw pace and efficiency, built close-game and rolling-margin measures, and created a leading-scorer dependence measure across points, rebounds, steals, and blocks.
- **Database design:** we designed a six-table SQLite schema with primary keys and idempotent loads, and proved that loading twice does not create duplicates.
- **Data quality:** we compared our ESPN records with Torvik's (no mismatches in the final run), documented the Western Carolina scoring discrepancy, and recorded every data-changing decision in a decision log.
- **Analysis:** we answered six questions with SQL (including window functions), charts, and written answers, and designed Q6 to avoid data leakage by using only ratings from before each game.
- **Publishing:** we built and deployed our own FastAPI app on PythonAnywhere, tested its routes and error cases from the notebook, and drew a chart from the JSON it returns.

---

## Team and Contributions

Each team member contributed equally. We divided the questions and charts, reviewed each other's code and results, and worked together on the extract and transform sections, the reflections, and the presentation video.

| Name | Role / contributions |
|---|---|
| Clairine Lou | Data extraction and transformation, team-name crosswalk and manual corrections, SQLite database creation and validation, Q1 and Q2 SQL queries, written answers and visualizations, decision log, FastAPI development, PythonAnywhere deployment and API testing, reflection questions, and presentation preparation and recording.|
| Malia Solomon | Torvik snapshot collection and GitHub uploads, data extraction and transformation, debugging, Q5 and Q6 SQL queries and written answers, reflection questions, and presentation preparation and recording. |
| Anika Shah |Questions 3 and 4 visualizations and analysis write up, decision log, chart visualization following API load, reflection questions 3 and 4, slides, presentation preparation and recording, and editing video together|

---

## License

This project was created as coursework for DS 2002 and is not licensed for reuse or redistribution.

---

## Acknowledgments

- Ratings: [Bart Torvik](https://barttorvik.com/)
- Game data: ESPN college basketball API
- Course: DS 2002, Professor Williamson, University of Virginia

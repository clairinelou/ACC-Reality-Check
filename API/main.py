
from fastapi import FastAPI, HTTPException
import sqlite3
import os

app = FastAPI(title="ACC Reality Check API")

DB_PATH = os.path.join(os.path.dirname(__file__), "acc.db")


# Helper function to execute SQL queries
def run_query(query, params=()):
    conn = sqlite3.connect(
        f"file:{DB_PATH}?mode=ro",
        uri=True
    )
    conn.row_factory = sqlite3.Row

    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


# SQL query for team summaries
TEAM_QUERY = """
WITH latest_ratings AS (
    SELECT *
    FROM ratings
    WHERE snapshot_date = (
        SELECT MAX(snapshot_date)
        FROM ratings
    )
),
opponents AS (
    SELECT
        home_team_id AS team_id,
        away_team_id AS opponent_id,
        home_score AS points_for,
        away_score AS points_against
    FROM games

    UNION ALL

    SELECT
        away_team_id AS team_id,
        home_team_id AS opponent_id,
        away_score AS points_for,
        home_score AS points_against
    FROM games
)
SELECT
    t.team_id,
    t.torvik_name AS team,
    COUNT(o.opponent_id) AS games_played,

    SUM(CASE WHEN o.points_for > o.points_against
        THEN 1 ELSE 0 END) AS wins,

    SUM(CASE WHEN o.points_for < o.points_against
        THEN 1 ELSE 0 END) AS losses,

    ROUND(
        100.0 * SUM(
            CASE WHEN o.points_for > o.points_against
            THEN 1 ELSE 0 END
        ) / NULLIF(COUNT(o.opponent_id), 0), 2
    ) AS win_pct,

    ROUND(r.adjoe - r.adjde, 2) AS efficiency_margin,
    r.adjoe,
    r.adjde,
    r.barthag,
    r.sos,
    r.snapshot_date,

    ROUND(AVG(opp_rating.barthag), 4)
        AS avg_opponent_barthag,

    COUNT(o.opponent_id) - COUNT(opp_rating.barthag)
        AS unrated_opponents

FROM teams t

LEFT JOIN opponents o
    ON t.team_id = o.team_id

LEFT JOIN teams opp
    ON o.opponent_id = opp.team_id

LEFT JOIN latest_ratings opp_rating
    ON opp.torvik_name = opp_rating.torvik_name

LEFT JOIN latest_ratings r
    ON t.torvik_name = r.torvik_name

WHERE t.is_acc = 1

GROUP BY t.team_id, t.torvik_name

ORDER BY win_pct DESC, efficiency_margin DESC
"""


# Helper function to assign descriptive labels
def add_label(team):
    team["record"] = f"{team['wins']}-{team['losses']}"

    schedule = team["avg_opponent_barthag"]
    margin = team["efficiency_margin"]

    if team["games_played"] == 0:
        label = "No games played"

    elif team["losses"] == 0 and schedule is not None and schedule < 0.5:
        label = "Unbeaten with weaker schedule"

    elif team["losses"] == 0:
        label = "Unbeaten"

    elif team["win_pct"] >= 75 and margin is not None and margin >= 20:
        label = "Strong record and efficiency"

    elif schedule is not None and schedule >= 0.7:
        label = "Challenging schedule"

    else:
        label = "Mixed performance"

    team["label"] = label

    return team


# Helper function to find an ACC team
def find_team(team):
    rows = run_query("""
        SELECT team_id, torvik_name
        FROM teams
        WHERE is_acc = 1
        AND (
            LOWER(torvik_name) = LOWER(?)
            OR LOWER(espn_name) = LOWER(?)
            OR team_id = ?
        )
    """, (team, team, team))

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown ACC team: {team}"
        )

    return rows[0]


# Route 1: All ACC teams
@app.get("/teams")
def get_teams():
    teams = run_query(TEAM_QUERY)

    return [add_label(team) for team in teams]


# Route 2: Individual team summary and last five games
@app.get("/teams/{team}")
def get_team(team: str):

    selected_team = find_team(team)
    team_id = selected_team["team_id"]

    summary = next(
        row for row in get_teams()
        if row["team_id"] == team_id
    )

    recent_games = run_query("""
        SELECT
            tg.game_date,
            CASE
                WHEN g.home_team_id = tg.team_id
                THEN g.away_team
                ELSE g.home_team
            END AS opponent,
            tg.location,
            tg.points_for,
            tg.points_against,
            tg.margin
        FROM team_games tg
        JOIN games g
            ON tg.game_id = g.game_id
        WHERE tg.team_id = ?
        ORDER BY g.start_time_utc DESC, tg.game_id DESC
        LIMIT 5
    """, (team_id,))

    return {
        "summary": summary,
        "last_five_games": recent_games
    }


# Route 3: Games on a selected Eastern date
@app.get("/games")
def get_games(date: str):

    return run_query("""
        SELECT
            game_id,
            game_date,
            home_team,
            away_team,
            home_score,
            away_score,
            neutral_site
        FROM games
        WHERE game_date = ?
        ORDER BY start_time_utc
    """, (date,))


# Route 4: Compare two ACC teams
@app.get("/matchup")
def get_matchup(a: str, b: str):

    team_a = find_team(a)
    team_b = find_team(b)

    def get_rating(team_name):
        rows = run_query("""
            SELECT
                torvik_name AS team,
                snapshot_date,
                barthag,
                adjoe,
                adjde,
                ROUND(adjoe - adjde, 2)
                    AS efficiency_margin
            FROM ratings
            WHERE torvik_name = ?
            AND snapshot_date = (
                SELECT MAX(snapshot_date)
                FROM ratings
            )
        """, (team_name,))

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=f"No rating available for {team_name}"
            )

        return rows[0]

    rating_a = get_rating(team_a["torvik_name"])
    rating_b = get_rating(team_b["torvik_name"])

    if rating_a["barthag"] > rating_b["barthag"]:
        favorite = rating_a["team"]

    elif rating_b["barthag"] > rating_a["barthag"]:
        favorite = rating_b["team"]

    else:
        favorite = "Tie"

    efficiency_gap = round(
        abs(
            rating_a["efficiency_margin"]
            - rating_b["efficiency_margin"]
        ), 2
    )

    return {
        "team_a": rating_a,
        "team_b": rating_b,
        "favorite": favorite,
        "efficiency_margin_gap": efficiency_gap
    }


# Route 5: ACC player leaders
@app.get("/leaders")
def get_leaders(stat: str):

    allowed_stats = {
        "points",
        "rebounds",
        "assists",
        "steals",
        "blocks"
    }

    stat = stat.lower()

    if stat not in allowed_stats:
        raise HTTPException(
            status_code=400,
            detail="Choose points, rebounds, assists, steals, or blocks."
        )

    query = f"""
        SELECT
            p.player_id,
            p.player_name,
            t.torvik_name AS team,
            COUNT(*) AS games_played,
            SUM(p.{stat}) AS total,
            ROUND(AVG(p.{stat}), 2) AS per_game
        FROM player_games p
        JOIN teams t
            ON p.team_id = t.team_id
        WHERE t.is_acc = 1
        GROUP BY p.player_id, p.player_name, t.team_id
        ORDER BY AVG(p.{stat}) DESC, p.player_name
    """

    return run_query(query)

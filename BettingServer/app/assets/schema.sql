-- Initialize the database.
-- Drop any existing data and create empty tables.

DROP VIEW IF EXISTS bet_total;
DROP VIEW IF EXISTS match_bet_evaluation;
DROP VIEW IF EXISTS tournament_bet_evaluation;
DROP VIEW IF EXISTS group_bet_evaluation;

DROP TABLE IF EXISTS push_notification;
DROP TABLE IF EXISTS comment;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS match_bet;
DROP TABLE IF EXISTS tournament_bet;
DROP TABLE IF EXISTS team_bet;
DROP TABLE IF EXISTS group_bet;
DROP TABLE IF EXISTS team_translation;
DROP TABLE IF EXISTS match;
DROP TABLE IF EXISTS team;
DROP TABLE IF EXISTS bet_user;

-- Table containing user data
CREATE TABLE bet_user (
  username TEXT UNIQUE NOT NULL PRIMARY KEY,
  password TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  reminder INTEGER NOT NULL,  -- 0: no reminder, 1: on days when there is a match on which betting did not happen, 2: every match day
  summary INTEGER NOT NULL,   -- 0: no summary, 1: summary at end of day
  timezone TEXT NOT NULL,
  email_hash TEXT NOT NULL, 
  language TEXT NOT NULL,
  admin BOOLEAN
);

-- Table containing team details 
CREATE TABLE team (
  name TEXT NOT NULL PRIMARY KEY,
  group_id CHAR,
  position INTEGER,
  top1 FLOAT,
  top2 FLOAT,
  top4 FLOAT,
  top8 FLOAT,
  top16 FLOAT
);

-- Table containing match data
CREATE TABLE match (
  id INTEGER NOT NULL PRIMARY KEY,
  datetime TEXT NOT NULL,
  round TEXT,
  team1 TEXT,
  team2 TEXT,
  goal1 INTEGER,
  goal2 INTEGER,
  odd1 REAL,
  oddX REAL,
  odd2 REAL,
  max_bet INTEGER,
  goal_diff INTEGER GENERATED ALWAYS AS (goal1 - goal2) VIRTUAL,
  outcome INTEGER GENERATED ALWAYS AS (SIGN(goal1 - goal2)) VIRTUAL,  -- 1: team1 won, 0: draw, -1: team2 won, NULL: no result yet
  winning_odd REAL GENERATED ALWAYS AS (CASE SIGN(goal1 - goal2) WHEN 1 THEN odd1 WHEN 0 THEN oddX WHEN -1 THEN odd2 END) VIRTUAL,
  FOREIGN KEY(team1) REFERENCES team(name),
  FOREIGN KEY(team2) REFERENCES team(name)
);

-- Table containing team name translations
CREATE TABLE team_translation (
  id INTEGER PRIMARY KEY,
  name TEXT,
  language TEXT,
  translation TEXT
);

-- Table holding a player's bet on a specific group
CREATE TABLE group_bet (
  id INTEGER PRIMARY KEY,
  group_id CHAR NOT NULL,
  username TEXT,
  bet INTEGER,
  FOREIGN KEY(username) REFERENCES bet_user(username),
  UNIQUE(username, group_id)
);

-- Table used by group bet, contains player's tip for the result of a team
CREATE TABLE team_bet (
  id INTEGER PRIMARY KEY,
  username TEXT,
  position INTEGER,
  team TEXT,
  FOREIGN KEY(username) REFERENCES bet_user(username),
  FOREIGN KEY(team) REFERENCES team(name),
  UNIQUE(username, team)
);

-- Table containing the tournament bet per player
CREATE TABLE tournament_bet (
  id INTEGER PRIMARY KEY,
  username TEXT,
  team TEXT NOT NULL,
  bet INTEGER NOT NULL,
  result INTEGER NOT NULL,
  success INTEGER, -- NULL = undetermined, 0 = failure, 1 = success
  UNIQUE(username),
  FOREIGN KEY(username) REFERENCES bet_user(username),
  FOREIGN KEY(team) REFERENCES team(name)
);

-- Table containing a player's bet on a match
CREATE TABLE match_bet (
  id INTEGER PRIMARY KEY,
  username TEXT,
  match_id INTEGER NOT NULL,
  goal1 INTEGER,
  goal2 INTEGER,
  bet INTEGER,
  goal_diff INTEGER GENERATED ALWAYS AS (goal1 - goal2) VIRTUAL,
  outcome INTEGER GENERATED ALWAYS AS (SIGN(goal1 - goal2)) VIRTUAL,
  FOREIGN KEY(username) REFERENCES bet_user(username),
  FOREIGN KEY(match_id) REFERENCES match(id),
  UNIQUE(username, match_id)
);

-- Messages which can be written on the default page by the admin
CREATE TABLE messages (
  id INTEGER PRIMARY KEY,
  message TEXT
);

-- Creating default 5 messages
INSERT INTO messages (id, message) VALUES (0, '');
INSERT INTO messages (id, message) VALUES (1, '');
INSERT INTO messages (id, message) VALUES (2, '');
INSERT INTO messages (id, message) VALUES (3, '');
INSERT INTO messages (id, message) VALUES (4, '');

-- Table holding discussion comments
CREATE TABLE comment (
  id INTEGER PRIMARY KEY,
  username TEXT,
  datetime TEXT NOT NULL,
  content TEXT,
  FOREIGN KEY(username) REFERENCES bet_user(username)
);

-- Table holding the push notification endpoint datas
CREATE TABLE push_notification (
  id INTEGER PRIMARY KEY,
  username TEXT,
  client_data TEXT UNIQUE,
  FOREIGN KEY(username) REFERENCES bet_user(username)
);

-- The views below contain a row for every user, even if the user did not place the given bet
-- Values depending on the configuration (bonus, group multipliers) or on the language are added by score_calculator.py

-- Sum of the group bets and the tournament bet per player
CREATE VIEW bet_total AS
SELECT bet_user.username, COALESCE(SUM(group_bet.bet), 0) + COALESCE(tournament_bet.bet, 0) AS total_bet
FROM bet_user
LEFT JOIN group_bet ON group_bet.username = bet_user.username
LEFT JOIN tournament_bet ON tournament_bet.username = bet_user.username
GROUP BY bet_user.username;

-- Every match evaluated for every player
CREATE VIEW match_bet_evaluation AS
SELECT match.id, bet_user.username, match.datetime, match.max_bet, match.team1, match.team2,
  match.outcome AS match_outcome, match_bet.outcome AS bet_outcome,
  match_bet.goal1, match_bet.goal2, COALESCE(match_bet.bet, 0) AS bet,
  match.outcome = match_bet.outcome AS success,  -- NULL: no result or no bet
  -- a missing odd counts as 1, so the stake of a successful bet is given back
  CASE WHEN match.outcome = match_bet.outcome THEN COALESCE(match.winning_odd, 1) ELSE 0 END AS multiplier,
  COALESCE(match.goal1 = match_bet.goal1 AND match.goal2 = match_bet.goal2, 0) AS is_bullseye,
  COALESCE(match.goal_diff = match_bet.goal_diff AND match.outcome != 0, 0) AS is_difference  -- also 1 for a bullseye, except for draws
FROM match
CROSS JOIN bet_user
LEFT JOIN match_bet ON match_bet.match_id = match.id AND match_bet.username = bet_user.username;

-- Tournament bet evaluated for every player
CREATE VIEW tournament_bet_evaluation AS
SELECT *,
  CASE success WHEN 1 THEN bet * multiplier ELSE 0 END AS prize,
  bet * multiplier AS expected_prize
FROM (
  SELECT tournament_bet.id, bet_user.username, tournament_bet.team, tournament_bet.result, tournament_bet.success, COALESCE(tournament_bet.bet, 0) AS bet,
    CASE tournament_bet.result WHEN 0 THEN team.top1 WHEN 1 THEN team.top2 WHEN 2 THEN team.top4 WHEN 3 THEN team.top8 WHEN 4 THEN team.top16 END AS multiplier
  FROM bet_user
  LEFT JOIN tournament_bet ON tournament_bet.username = bet_user.username
  LEFT JOIN team ON team.name = tournament_bet.team
);

-- Every group position evaluated for every player: the actual team (name) and the player's tip (bet_name)
CREATE VIEW group_bet_evaluation AS
SELECT bet_user.username, team.group_id, team.position, team.name, COALESCE(tip.team, team.name) AS bet_name,
  team.name = tip.team AS hit,
  SUM(team.name = tip.team) OVER (PARTITION BY bet_user.username, team.group_id) AS hit_number,
  COALESCE(group_bet.bet, 0) AS bet
FROM bet_user
CROSS JOIN team
LEFT JOIN (
  SELECT team_bet.username, team_bet.position, team_bet.team, team.group_id
  FROM team_bet
  INNER JOIN team ON team.name = team_bet.team
) AS tip ON tip.username = bet_user.username AND tip.group_id = team.group_id AND tip.position = team.position
LEFT JOIN group_bet ON group_bet.username = bet_user.username AND group_bet.group_id = team.group_id;

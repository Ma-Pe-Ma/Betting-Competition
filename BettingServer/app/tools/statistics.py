from sqlalchemy import text
from flask import current_app

from app.tools.db_handler import get_db
from app.tools import score_calculator

match_stats = '''
    SELECT matches.id, datetime, tr1.translation AS team1, tr2.translation AS team2,
        bet_count, diff_by, normalized_diff_by, total_bet, normalized_total_bet, credit_ratio, hit_count, hit_ratio,
        diff_by == MAX(diff_by) OVER () AS max_flag,
        diff_by == MIN(diff_by) OVER () AS min_flag,
        normalized_diff_by == MAX(normalized_diff_by) OVER () AS normalized_max_flag,
        normalized_diff_by == MIN(normalized_diff_by) OVER () AS normalized_min_flag,
        total_bet == MAX(total_bet) OVER () AS total_max_flag,
        total_bet == MIN(total_bet) OVER () AS total_min_flag,
        normalized_total_bet == MAX(normalized_total_bet) OVER () AS normalized_total_max_flag,
        normalized_total_bet == MIN(normalized_total_bet) OVER () AS normalized_total_min_flag,
        credit_ratio == MAX(credit_ratio) OVER () AS credit_ratio_max_flag,
        credit_ratio == MIN(credit_ratio) OVER () AS credit_ratio_min_flag,
        hit_count == MAX(hit_count) OVER () AS max_hit_count_flag,
        hit_count == MIN(hit_count) OVER () AS min_hit_count_flag,
        hit_ratio == MAX(hit_ratio) OVER () AS max_hit_ratio_flag,
        hit_ratio == MIN(hit_ratio) OVER () AS min_hit_ratio_flag
    FROM (SELECT *,
            SUM(diff) AS diff_by,
            SUM(diff) * :default_max_bet_per_match / max_bet AS normalized_diff_by,
            SUM(bet) AS total_bet,
            SUM(bet) * :default_max_bet_per_match / max_bet AS normalized_total_bet,
            COUNT(bet_outcome) AS bet_count,
            SUM(success) AS hit_count,
            100 * CAST(SUM(success) AS FLOAT) / COUNT(bet_outcome) AS hit_ratio,
            CAST(100 * SUM(diff) AS FLOAT) / SUM(bet) AS credit_ratio
        FROM results
        GROUP BY {group}
    ) AS matches
    LEFT JOIN team_translation AS tr1 ON tr1.name = team1 AND tr1.language = :l
    LEFT JOIN team_translation AS tr2 ON tr2.name = team2 AND tr2.language = :l'''

streak_stats = '''SELECT *,
	MAX(win_streak_length) AS max_win_streak_length,
	MAX(loose_streak_length) AS max_loose_streak_length,
	MAX(bonus_streak_length) AS max_bonus_streak_length
FROM (
	SELECT *,
		COUNT(win_streak_no) OVER (PARTITION BY username, win_streak_no) AS win_streak_length,
		COUNT(loose_streak_no) OVER (PARTITION BY username, loose_streak_no) AS loose_streak_length,
		COUNT(bonus_streak_no) OVER (PARTITION BY username, bonus_streak_no) AS bonus_streak_length
	FROM (
		SELECT *,
			CASE WHEN success THEN SUM(new_streak == 1) OVER (PARTITION BY username ORDER BY datetime, id) ELSE NULL END AS win_streak_no,
			CASE WHEN NOT success THEN SUM(new_streak == 2) OVER (PARTITION BY username ORDER BY datetime, id) ELSE NULL END AS loose_streak_no,
			CASE WHEN bonus = :bullseye THEN SUM(bonus_streak == 1) OVER (PARTITION BY username ORDER BY datetime, id) ELSE NULL END AS bonus_streak_no,
			(100 * CAST(hit_count as float) / bet_count) AS success_ratio,
            (100 * CAST(bullseye_count as float) / bet_count) AS bullseye_ratio
		FROM (SELECT *,
				CASE WHEN COALESCE(LAG(COALESCE(results.success, 0)) OVER (PARTITION BY username ORDER BY datetime, id) != COALESCE(results.success, 0), 1)
					THEN CASE WHEN results.success THEN 1 ELSE 2 END
					ELSE 0 
				END AS new_streak,
				CASE WHEN LAG(results.bonus) OVER (PARTITION BY username ORDER BY datetime, id) != results.bonus AND results.bonus = :bullseye
						THEN 1
						ELSE 0
				END AS bonus_streak,
				SUM(results.bonus == :bullseye) OVER (PARTITION BY username) AS bullseye_count,
				SUM(COALESCE(results.success, 0)) OVER (PARTITION BY username) AS hit_count,
				COUNT(results.bet_outcome) OVER (PARTITION BY username) AS bet_count
			FROM results
		)
	)
	ORDER BY username, id
)
GROUP BY username
ORDER BY UPPER(username)
'''

def get_statistics(language):
    hit_map = current_app.config['BONUS_MULTIPLIERS']
    bet_values = current_app.config['BET_VALUES']

    parameters = {'bullseye' : hit_map['bullseye'], 'difference' : hit_map['difference'], 'default_max_bet_per_match' : bet_values['default_max_bet_per_match'], 'l' : language}

    streak_query = 'WITH results AS (' + score_calculator.match_evaluation_query_string + '), streaks AS (' + streak_stats + ')' + '''
        SELECT username, bullseye_count, hit_count, bet_count, success_ratio, bullseye_ratio, max_win_streak_length, max_loose_streak_length, max_bonus_streak_length,
        max_win_streak_length = (SELECT MAX(max_win_streak_length) FROM streaks) AS max_win_streak_global,
        max_loose_streak_length = (SELECT MAX(max_loose_streak_length) FROM streaks) AS max_loose_streak_global,
        max_bonus_streak_length = (SELECT MAX(max_bonus_streak_length) FROM streaks) AS max_bonus_streak_global,
        bullseye_count = (SELECT MAX(bullseye_count) FROM streaks) AS bullseye_count_global,
        hit_count = (SELECT MAX(hit_count) FROM streaks) AS hit_count_global,
        success_ratio = (SELECT MAX(success_ratio) FROM streaks) AS success_ratio_global,
        bullseye_ratio = (SELECT MAX(bullseye_ratio) FROM streaks) AS bullseye_ratio_global,
        (SELECT SUM(bet_count) FROM (SELECT streaks.bet_count FROM streaks GROUP BY username)) AS total_bet_count,
        (SELECT SUM(hit_count) FROM (SELECT streaks.hit_count FROM streaks GROUP BY username)) AS total_hit_count,
        (SELECT SUM(bullseye_count) FROM (SELECT streaks.bullseye_count FROM streaks GROUP BY username)) AS total_bullseye_count	
    FROM streaks;
    '''

    streak_query = text(streak_query)
    streak_result = get_db().session.execute(streak_query, parameters)

    match_query = 'WITH results AS (' + score_calculator.match_evaluation_query_string + ')' + match_stats.format(group='id') 
    match_query = text(match_query)
    match_result = get_db().session.execute(match_query, parameters)

    return {'players' : [streak._asdict() for streak in streak_result.fetchall()], 'matches' : [match._asdict() for match in match_result.fetchall()]}

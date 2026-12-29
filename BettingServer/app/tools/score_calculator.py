from app.tools.db_handler import get_db
from flask import current_app
from flask import session

from sqlalchemy import text

daily_point_parameters = {}

def init_calculator(app):
    global daily_point_parameters
    daily_point_parameters = app.config['DEADLINE_TIMES'].copy()
    daily_point_parameters.update(app.config['GROUP_BET_HIT_MAP'])
    daily_point_parameters.update(app.config['BONUS_MULTIPLIERS'])
    daily_point_parameters.update(app.config['BET_VALUES'])
    daily_point_parameters.update({'starting_bet_amount' : app.config['BET_VALUES']['starting_bet_amount']})
    daily_point_parameters.update({'s' : app.config['IDENT_URL']})

def get_daily_point_parameters():
    return daily_point_parameters.copy()

# the evaluation of the bets is done by the views of schema.sql, only the values depending on the configuration are added here
match_evaluation_query_string = '''SELECT *, (multiplier + bonus - 1) * bet AS diff 
                                FROM (
                                    SELECT *, CASE WHEN is_bullseye THEN :bullseye WHEN is_difference THEN :difference ELSE 0 END AS bonus 
                                    FROM match_bet_evaluation
                                )'''

group_evaluation_query_string = '''SELECT *, multiplier * bet AS prize, (multiplier - 1) * bet AS credit_diff 
                                FROM (
                                    SELECT *, CASE hit_number WHEN 1 THEN :h1 WHEN 2 THEN :h2 WHEN 4 THEN :h4 ELSE 0 END AS multiplier 
                                    FROM group_bet_evaluation
                                )'''

# lists every credit change of the users, then sums them up day by day
def get_daily_points_by_current_time_query(users : str) -> str:
    return '''WITH
        match_prize AS (''' + match_evaluation_query_string + '''),
        group_bonus AS (SELECT username, SUM(prize) AS prize FROM (SELECT DISTINCT username, group_id, prize FROM (''' + group_evaluation_query_string + ''')) GROUP BY username),
        credit_changes AS (
            -- starting credit
            SELECT username, date(:register, '-2 days') AS date, :starting_bet_amount AS diff
            FROM bet_user
            UNION ALL
            -- group + tournament bet credits
            SELECT username, date(:register, '-1 days'), -total_bet
            FROM bet_total
            UNION ALL
            -- match results
            SELECT username, date(datetime), diff
            FROM match_prize
            WHERE unixepoch(datetime) < unixepoch(:now)
            UNION ALL
            -- group stage bonus
            SELECT bet_user.username, date(:group_evaluation), COALESCE(group_bonus.prize, 0)
            FROM bet_user
            LEFT JOIN group_bonus ON group_bonus.username = bet_user.username
            WHERE unixepoch(:group_evaluation) < unixepoch(:now)
            UNION ALL
            -- tournament bonus
            SELECT username, date(:tournament_end, '+1 days'), COALESCE(prize, 0)
            FROM tournament_bet_evaluation
            WHERE unixepoch(date(:tournament_end, '+1 days')) < unixepoch(:now)
        ),
        daily_changes AS (
            SELECT username, date, SUM(diff) AS diff
            FROM credit_changes
            WHERE username IN (''' + users + ''')
            GROUP BY username, date
        )

    SELECT username, date, diff, SUM(diff) OVER (PARTITION BY username ORDER BY date) AS point
    FROM daily_changes
    ORDER BY username, date'''

# this method returns the sum of group bets and the tournament bet of a user
def get_group_and_tournament_bet_amount(username : str) -> int:
    result = get_db().session.execute(text('SELECT total_bet FROM bet_total WHERE username = :u'), {'u' : username})

    result_object = result.fetchone()
    return result_object.total_bet if result_object is not None else 0

# get's user's tournament bet, or create default if it does not exist
def get_tournament_bet_dict_for_user(username : str, language = None) -> dict:
    query_string = text('''SELECT evaluation.*, tr.translation AS local_name 
                        FROM tournament_bet_evaluation AS evaluation 
                        LEFT JOIN team_translation AS tr ON tr.name = evaluation.team AND tr.language = :l 
                        WHERE evaluation.username = :u''')
    return get_db().session.execute(query_string, {'u' : username, 'l' : language or session['language']}).fetchone()._asdict()

# get group object which contains both the results and both the user bets (used in every 3 contexts)
def get_group_bet_dict_for_user(username : str, language = None):
    query_string = text('''SELECT evaluation.*, tr1.translation AS name_tr, tr2.translation AS bet_name_tr 
                        FROM (''' + group_evaluation_query_string + ''') AS evaluation 
                        LEFT JOIN team_translation AS tr1 ON tr1.name = evaluation.name AND tr1.language = :l 
                        LEFT JOIN team_translation AS tr2 ON tr2.name = evaluation.bet_name AND tr2.language = :l 
                        WHERE evaluation.username = :u 
                        ORDER BY evaluation.group_id, evaluation.position''')

    hit_map = current_app.config['GROUP_BET_HIT_MAP']

    result = get_db().session.execute(query_string, {'u' : username, 'l' : language or session['language'], 'h1' : hit_map['h1'], 'h2' : hit_map['h2'], 'h4' : hit_map['h4']})
    team_rows = result.fetchall()

    groups = []
    for team_row in team_rows:
        current_group = None
        
        for gr in groups:
            if gr['id'] == team_row.group_id:
                current_group = gr
                break

        if current_group is None:
            current_group = {'id': team_row.group_id, 'hit_number' : team_row.hit_number, 'bet' : team_row.bet, 'prize' : team_row.prize, 'credit_diff' : team_row.credit_diff, 'teams' : [], 'multiplier' : team_row.multiplier}
            groups.append(current_group)
        
        team_dict = team_row._asdict()
        del team_dict['hit_number']
        del team_dict['bet']
        del team_dict['prize']
        del team_dict['multiplier']
        del team_dict['credit_diff']
        del team_dict['group_id']
        del team_dict['username']        

        current_group['teams'].append(team_dict)

    return groups

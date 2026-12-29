import os

from flask import Flask
from flask import g
from flask import request
from flask import session, has_request_context

import json
import logging

from app.tools import db_handler
from app.tools import scheduler_handler
from app.tools import time_handler
from app.tools import cache_handler
from app.notification import notification_handler
from app.config import Default

from flask_cors import CORS
from flask_babel import Babel, gettext
from pathlib import Path

def create_app(instance_path = None):
    app = Flask(__name__, instance_relative_config=True) if instance_path is None else Flask(__name__, instance_relative_config=True, instance_path=instance_path)

    # load configuration from file
    app.config.from_object(Default())
    app.config.from_file('configuration.json', load=json.load, silent=True)
    app.config['CACHE_DIR'] = os.path.join(app.instance_path, 'cache')

    CORS(app, origins=app.config['FRONTEND_ADDRESS'], supports_credentials=True)

    app.config.update(
        SESSION_COOKIE_SAMESITE='None',
        SESSION_COOKIE_SECURE=True  
    )

    # ensure the instance folder exists
    try:
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        Path(os.path.join(app.instance_path, app.config['UPLOAD_FOLDER'])).mkdir(parents=True, exist_ok=True)
    except OSError:
        app.logger.info('Error while creating app directories.')

    # configure logging
    info_handler = logging.FileHandler(os.path.join(app.instance_path, 'logfile_info.log'))
    info_handler.setLevel(logging.INFO)
    info_handler.setFormatter(logging.Formatter('[%(levelname)s][%(asctime)s] %(message)s - (%(module)s/%(filename)s)'))

    app.logger.setLevel(logging.DEBUG)
    app.logger.addHandler(info_handler)

    app.logger.info('Server startup.')

    # setup various tools
    db_handler.init_db(app)
    cache_handler.init_cache(app)
    time_handler.init_time_handler(app)

    # the jobs can be called directly from requests too, so they need the app even if the scheduler is not started here
    scheduler_handler.scheduler.app = app

    if os.environ.get("RUN_SCHEDULER", "").lower() in ("1", "true"):
        scheduler_handler.init_scheduler(app)

    notification_handler.init_notifier(app)

    def get_locale():
        # if a user is signed in, use the locale from the user settings
        if has_request_context():
            if session is not None and session.get('language') is not None:
                return session['language']
            
        user = getattr(g, 'user', None)
        if user is not None:
            return user['language']
        return (lambda keys : request.accept_languages.best_match(keys) or list(keys)[0])([language['key'] for language in app.config['SUPPORTED_LANGUAGES']])

    babel = Babel(app, locale_selector=get_locale)

    # apply the blueprints to the app
    from app import auth
    from app import group_bet
    from app import home_page
    from app import results
    from app import standings
    from app import admin    
    from app import match_bet
    from app import chat

    app.register_blueprint(auth.bp)
    app.register_blueprint(group_bet.bp)
    app.register_blueprint(home_page.bp)
    app.register_blueprint(results.bp)
    app.register_blueprint(standings.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(match_bet.bp)
    app.register_blueprint(chat.bp)

    from app.tools.score_calculator import init_calculator
    init_calculator(app)

    if app.config['DIRECT_MESSAGING'] == 2:
        from app.notification import push_methods
        app.register_blueprint(push_methods.bp)

    if cache_handler.cache.get('comment_nr') is None:
        cache_handler.cache.set('comment_nr', {}, timeout=0)

    @app.errorhandler(403)
    def forbidden(e):
        return gettext('Access denied'), 403

    @app.errorhandler(404)
    def not_found(e):
        return gettext('The page cannot be found!'), 404

    @app.errorhandler(500)
    def internal_error(e):
        return gettext('Something went wrong on our side, please contact us!'), 500

    return app

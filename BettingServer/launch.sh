#!/bin/sh

echo "Initialize db with flask if it does not exist."
python -m flask --app 'app:create_app(instance_path="/BettingInstance/")' init-db

# only this process may run the scheduler: enabling it in the gunicorn workers would run every job once per worker
echo "Starting scheduler process."
RUN_SCHEDULER=true python -c 'import threading; from app import create_app; app = create_app(instance_path="/BettingInstance/"); threading.Event().wait()' &

echo "Starting gunicorn server."
python -m gunicorn -w 3 --max-requests 1000 --worker-class gevent --name=betting_competition --bind unix:/BettingInstance/gunicorn.socket 'app:create_app(instance_path="/BettingInstance/")'

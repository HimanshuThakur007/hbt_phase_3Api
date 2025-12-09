# from flask import Flask
# from flask_sqlalchemy import SQLAlchemy
# from flask_cors import CORS
# from config import Config
# from flask_apscheduler import APScheduler

# db = SQLAlchemy()
# scheduler = APScheduler()

# def fetch_ftp_data_job():
#     # The scheduler is initialized with the app, so we can access it here.
#     app = scheduler.app
#     with app.app_context():
#         print("Running scheduled task: fetch_ftp_data")
#         # The view function needs a request context to access `request`.
#         with app.test_request_context('/api/fetch-ftp-data', method='POST', json={'created_by': 'scheduler'}):
#             try:
#                 from .routes.ftp_data import fetch_ftp_data
#                 response, status_code = fetch_ftp_data()
#                 if status_code >= 400:
#                     print(f"Scheduled task fetch_ftp_data failed with status {status_code}. Response: {response.get_data(as_text=True)}")
#                 else:
#                     print(f"Scheduled task fetch_ftp_data completed with status {status_code}.")
#             except Exception as e:
#                 print(f"An error occurred in scheduled task fetch_ftp_data: {e}")


# def create_app():
#     app = Flask(__name__)
#     app.config.from_object(Config)

#     # Enable CORS
#     CORS(app)

#     db.init_app(app)

#     # register blueprints
#     from .routes.items import items_bp
#     from .routes.hbt_master_data import hbt_master_data_bp
#     from .routes.branch import branch_bp
#     from .routes.scheme_type import scheme_type_bp
#     from .routes.scheme_group import scheme_group_bp
#     from .routes.scheme import scheme_bp
#     from .routes.ftp_data import ftp_bp


#     app.register_blueprint(items_bp, url_prefix="/api")
#     app.register_blueprint(hbt_master_data_bp, url_prefix="/api")
#     app.register_blueprint(branch_bp, url_prefix="/api")
#     app.register_blueprint(scheme_type_bp, url_prefix="/api")
#     app.register_blueprint(scheme_group_bp, url_prefix="/api")
#     app.register_blueprint(scheme_bp, url_prefix="/api")
#     app.register_blueprint(ftp_bp, url_prefix="/api")


#     # create tables if not exist
#     with app.app_context():
#         db.create_all()

#     # Initialize scheduler
#     scheduler.init_app(app)
#     scheduler.start()

#     # Add job to scheduler
#     if not scheduler.get_job('fetch_ftp_data_job'):
#         # Runs every day at 3:30 AM
#         # scheduler.add_job(id='fetch_ftp_data_job', func=fetch_ftp_data_job, trigger='cron', hour=3, minute=30)
#         scheduler.add_job(id='fetch_ftp_data_job', func=fetch_ftp_data_job, trigger='cron', hour=17, minute=17)

#     return app


from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from config import Config
from flask_apscheduler import APScheduler
from datetime import datetime, timezone, timedelta

db = SQLAlchemy()
scheduler = APScheduler()

# ---------- Helpers ----------


def _now_ist():
    """Return current datetime in IST timezone."""
    return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)

# ---------- Scheduled Jobs ----------


def fetch_ftp_data_job():
    """Scheduled job to fetch FTP data."""
    app = scheduler.app
    with app.app_context():
        print(
            f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] Running scheduled task: fetch_ftp_data")
        with app.test_request_context(
            '/api/fetch-ftp-data', method='POST', json={'created_by': 'scheduler'}
        ):
            try:
                from .routes.ftp_data import fetch_ftp_data
                response, status_code = fetch_ftp_data()
                if status_code >= 400:
                    print(
                        f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] fetch_ftp_data failed with status {status_code}. Response: {response.get_data(as_text=True)}")
                else:
                    print(
                        f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] fetch_ftp_data completed successfully with status {status_code}.")
            except Exception as e:
                print(
                    f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] Error in fetch_ftp_data_job: {e}")


def sync_hbt_master_data_job():
    """Scheduled job to sync HBT master data for all branches."""
    app = scheduler.app
    with app.app_context():
        print(
            f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] Running scheduled task: sync_hbt_master_data")
        with app.test_request_context('/api/sync-hbt-master-data', method='POST', json={}):
            try:
                from .routes.hbt_master_data import sync_hbt_master_data
                response, status_code = sync_hbt_master_data()
                if status_code >= 400:
                    print(f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] sync_hbt_master_data failed with status {status_code}. Response: {response.get_data(as_text=True)}")
                else:
                    print(
                        f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] sync_hbt_master_data completed successfully with status {status_code}.")
            except Exception as e:
                print(
                    f"[{_now_ist().strftime('%d-%m-%Y %H:%M:%S')}] Error in sync_hbt_master_data_job: {e}")

# ---------- Create App ----------


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Enable CORS
    CORS(app)

    # Initialize DB
    db.init_app(app)

    # Register blueprints
    from .routes.items import items_bp
    from .routes.hbt_master_data import hbt_master_data_bp
    from .routes.branch import branch_bp
    from .routes.scheme_type import scheme_type_bp
    from .routes.scheme_group import scheme_group_bp
    from .routes.scheme import scheme_bp
    from .routes.ftp_data import ftp_bp
    from .routes.hbt_schemes_data import hbt_schemes_data_bp

    app.register_blueprint(items_bp, url_prefix="/api")
    app.register_blueprint(hbt_master_data_bp, url_prefix="/api")
    app.register_blueprint(branch_bp, url_prefix="/api")
    app.register_blueprint(scheme_type_bp, url_prefix="/api")
    app.register_blueprint(scheme_group_bp, url_prefix="/api")
    app.register_blueprint(scheme_bp, url_prefix="/api")
    app.register_blueprint(ftp_bp, url_prefix="/api")
    app.register_blueprint(hbt_schemes_data_bp, url_prefix="/api")

    # Create tables if not exist
    with app.app_context():
        db.create_all()

    # Initialize scheduler
    scheduler.init_app(app)
    scheduler.start()

    # ---------- Add Jobs ----------
    # FTP fetch at 17:17 IST
    if not scheduler.get_job('fetch_ftp_data_job'):
        scheduler.add_job(
            id='fetch_ftp_data_job',
            func=fetch_ftp_data_job,
            trigger='cron',
            hour=9,
            minute=50
        )

    # HBT master data sync at 09:30 IST
    if not scheduler.get_job('sync_hbt_master_data_job'):
        scheduler.add_job(
            id='sync_hbt_master_data_job',
            func=sync_hbt_master_data_job,
            trigger='cron',
            hour=9,
            minute=27
        )

    return app

import os

from dotenv import load_dotenv
from flask import Flask


# came from ChatGPT: optional test settings and a missing-secret check.
def create_app(test_config=None):
    """Create and configure the HungryHoyas Flask application."""
    load_dotenv()

    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if test_config is not None:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError(
            "Set SECRET_KEY in .env before starting the app."
        )

    
    from web_app.routes.home_routes import home_routes
    from web_app.routes.profile_routes import profile_routes
    from web_app.routes.today_routes import today_routes


    app.register_blueprint(home_routes)
    app.register_blueprint(profile_routes)
    app.register_blueprint(today_routes)

    return app

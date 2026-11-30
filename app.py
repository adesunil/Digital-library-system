import os
from flask import Flask, render_template, session
from flask_login import current_user

from config import Config
from extensions import csrf, db, login_manager
from models import User
from routes import register_blueprints
from seed import seed_database
from translations import TRANSLATIONS, get_translation


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_globals():
        lang = session.get("lang")
        if not lang and current_user.is_authenticated:
            lang = current_user.preferred_language
        if lang not in app.config["SUPPORTED_LANGUAGES"]:
            lang = "en"

        def t(key: str) -> str:
            return get_translation(lang, key)

        return {
            "current_lang": lang,
            "t": t,
            "translations_json": TRANSLATIONS.get(lang, TRANSLATIONS["en"]),
        }

    register_blueprints(app)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    with app.app_context():
        db.create_all()
        seed_database()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)

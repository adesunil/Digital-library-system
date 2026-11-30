from routes.main import main_bp
from routes.auth import auth_bp
from routes.books import books_bp
from routes.donations import donations_bp
from routes.borrowing import borrowing_bp
from routes.exchange import exchange_bp
from routes.dashboard import dashboard_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(donations_bp)
    app.register_blueprint(borrowing_bp)
    app.register_blueprint(exchange_bp)
    app.register_blueprint(dashboard_bp)

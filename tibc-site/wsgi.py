"""WSGI entry point for production servers (gunicorn, Passenger, mod_wsgi)."""
from app import app

application = app

if __name__ == '__main__':
    app.run()

"""
WSGI entry point for Gunicorn.
This file is referenced by the `web.config` file.
"""
from app import create_app

app = create_app()

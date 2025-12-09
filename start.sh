#!/bin/sh

# This script is used to start the Gunicorn server for the Flask application.
# It's a common entry point for production deployments.

echo "Starting Gunicorn..."

# The --bind option specifies the address and port to listen on.
# wsgi:app tells Gunicorn to look for an 'app' object in the 'wsgi.py' file.
exec gunicorn --bind 0.0.0.0:5000 wsgi:app

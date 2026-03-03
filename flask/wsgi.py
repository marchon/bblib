#!/usr/bin/env python3
"""
WSGI entry point for production deployment.

Usage with gunicorn:
    cd flask
    gunicorn --bind 127.0.0.1:5000 --certfile=../certs/server.crt --keyfile=../certs/server.key wsgi:app

Or with nginx reverse proxy (recommended):
    gunicorn --bind 127.0.0.1:5000 wsgi:app
"""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

if __name__ == '__main__':
    app.run()

from functools import wraps
from flask import current_app
from datetime import datetime, timedelta

def cache_for(timeout=300):
    """
    Function decorator that caches the result for specified seconds
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            cache_key = f"{f.__name__}_{str(args)}_{str(kwargs)}_{datetime.now().strftime('%Y-%m-%d')}"
            response = current_app.cache.get(cache_key)
            if response is not None:
                return response
            response = f(*args, **kwargs)
            current_app.cache.set(cache_key, response, timeout=timeout)
            return response
        return decorated_function
    return decorator

def init_cache(app):
    """Initialize caching for the app"""
    from flask_caching import Cache
    cache_config = {
        'CACHE_TYPE': 'simple',  # Use Redis in production
        'CACHE_DEFAULT_TIMEOUT': 300
    }
    app.config.update(cache_config)
    cache = Cache(app)
    app.cache = cache
    return cache
# services/bias_middleware.py
from functools import wraps
from flask import jsonify
from bias_aware_backend.app.services.bias_loader import get_bias_for_source


def apply_bias(source_name):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            response = f(*args, **kwargs)

            # If handler returned (data, status_code)
            if isinstance(response, tuple):
                data, status = response
            else:
                data, status = response, 200

            # If error response or not a list, return as is
            if not isinstance(data, list):
                return jsonify(data), status

            bias_info = get_bias_for_source(source_name)

            # Add bias_info to every article in the list
            for article in data:
                article["bias_info"] = bias_info

            return jsonify(data), status
        return wrapped
    return decorator

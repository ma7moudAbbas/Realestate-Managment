# -*- coding: utf-8 -*-

import functools
import logging
import math
from datetime import date, datetime

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

_logger = logging.getLogger(__name__)

MANAGER_GROUP = "real_estate.group_property_manager"


class ApiError(Exception):
    """Client-facing API error translated to a JSON response."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def authenticate_api_request():
    """Authenticate a bearer header using an Odoo API key and update the request user."""
    authorization = request.httprequest.headers.get("Authorization", "")
    if not authorization.startswith("Bearer "):
        return None

    api_key = authorization[7:].strip()
    if not api_key:
        return None

    uid = request.env["res.users.apikeys"].sudo()._check_credentials(
        scope="rpc",
        key=api_key,
    )
    if uid:
        request.update_env(user=uid)
    return uid


def _error(message, status):
    return request.make_json_response(
        {"status": "error", "message": message},
        status=status,
    )


def success(data, status=200, **extra):
    payload = {"status": "success", "data": data}
    payload.update(extra)
    return request.make_json_response(payload, status=status)


def api_endpoint(manager=False):
    """Authenticate API requests, enforce optional manager role, and map errors."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                uid = authenticate_api_request()
                if not uid:
                    return _error("Unauthorized", 401)
                if manager and not request.env.user.has_group(MANAGER_GROUP):
                    return _error("Forbidden", 403)
                return func(*args, **kwargs)
            except ApiError as error:
                return _error(error.message, error.status)
            except AccessError:
                return _error("You do not have access to this resource", 403)
            except (ValidationError, UserError) as error:
                return _error(str(error), 400)
            except Exception:
                _logger.exception(
                    "Unhandled error in API endpoint %s", func.__name__
                )
                return _error("Internal server error", 500)

        return wrapper

    return decorator


def json_body():
    data = request.httprequest.get_json(silent=True)
    if data is None:
        raw = request.httprequest.get_data(cache=True)
        if raw and raw.strip():
            raise ApiError("Request body must be valid JSON", 400)
        return {}
    if not isinstance(data, dict):
        raise ApiError("Request body must be a JSON object", 400)
    return data


def _query_int(raw_value, field_name, default):
    if raw_value is None or raw_value == "":
        return default
    try:
        return int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ApiError(f"'{field_name}' must be an integer", 400) from exc


def parse_pagination(default_limit=20, max_limit=100):
    args = request.httprequest.args
    limit = _query_int(args.get("limit"), "limit", default_limit)
    offset = _query_int(args.get("offset"), "offset", 0)
    if limit < 1:
        raise ApiError("'limit' must be at least 1", 400)
    if offset < 0:
        raise ApiError("'offset' must be 0 or greater", 400)
    return min(limit, max_limit), offset


def reject_unknown_fields(data, allowed_fields):
    unknown = sorted(set(data) - set(allowed_fields))
    if unknown:
        raise ApiError("Unknown field(s): %s" % ", ".join(unknown), 400)


def parse_text(value, field_name, required=False):
    if value is None:
        if required:
            raise ApiError(f"'{field_name}' is required", 400)
        return False
    if not isinstance(value, str):
        raise ApiError(f"'{field_name}' must be a string", 400)
    value = value.strip()
    if required and not value:
        raise ApiError(f"'{field_name}' must not be empty", 400)
    return value


def parse_email(value, field_name, required=True):
    email = parse_text(value, field_name, required=required)
    if email and "@" not in email:
        raise ApiError(f"'{field_name}' must be a valid email address", 400)
    return email


def parse_int(value, field_name, required=False, minimum=None):
    if value is None or value == "":
        if required:
            raise ApiError(f"'{field_name}' is required", 400)
        return None
    if isinstance(value, bool):
        raise ApiError(f"'{field_name}' must be an integer", 400)
    if isinstance(value, float):
        if not value.is_integer():
            raise ApiError(f"'{field_name}' must be an integer", 400)
        value = int(value)
    try:
        value = int(value)
    except (TypeError, ValueError) as exc:
        raise ApiError(f"'{field_name}' must be an integer", 400) from exc
    if minimum is not None and value < minimum:
        raise ApiError(f"'{field_name}' must be at least {minimum}", 400)
    return value


def parse_float(value, field_name, required=False, minimum=None):
    if value is None or value == "":
        if required:
            raise ApiError(f"'{field_name}' is required", 400)
        return None
    if isinstance(value, bool):
        raise ApiError(f"'{field_name}' must be a number", 400)
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ApiError(f"'{field_name}' must be a number", 400) from exc
    if not math.isfinite(result):
        raise ApiError(f"'{field_name}' must be a finite number", 400)
    if minimum is not None and result < minimum:
        raise ApiError(f"'{field_name}' must be at least {minimum}", 400)
    return result


def parse_choice(value, field_name, allowed, required=True):
    if value is None or value == "":
        if required:
            raise ApiError(f"'{field_name}' is required", 400)
        return False
    if value not in allowed:
        raise ApiError(
            f"'{field_name}' must be one of: {', '.join(allowed)}", 400
        )
    return value


def parse_date(value, field_name, required=True):
    if value is None or value == "":
        if required:
            raise ApiError(f"'{field_name}' is required", 400)
        return False
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ApiError(
            f"'{field_name}' must be a date string (YYYY-MM-DD)", 400
        )
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ApiError(
            f"'{field_name}' must be a date string (YYYY-MM-DD)", 400
        ) from exc

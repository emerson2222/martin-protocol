import hashlib
import time
from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction
from django.http import JsonResponse

from config.utils import client_ip


def _add(key, amount, limit=None):
    """Update shared counters atomically across Django/Vercel instances."""
    if connection.vendor != "postgresql":
        if not settings.LOCAL_SQLITE:
            raise RuntimeError("Rate-limit counters require PostgreSQL outside local SQLite prototypes.")
        count = cache.get(key, 0)
        if limit is not None and count + amount > limit:
            return False
        cache.set(key, max(count + amount, 0), 3700)
        return True
    lock_id = int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "big", signed=True)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])
        count = cache.get(key, 0) + amount
        if limit is not None and count > limit:
            return False
        cache.set(key, max(count, 0), 3700)
        return True


def _too_many():
    return JsonResponse({"ok": False, "errors": {
        "__all__": ["Too many requests. Please try again later or contact us directly."]}}, status=429)


def rate_limit(scope):
    """Per visitor IP, per clock hour: accepted submissions and bounded attempts."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method != "POST":
                return view(request, *args, **kwargs)
            ip = hashlib.sha256(client_ip(request).encode()).hexdigest()[:24]
            base = f"rl:{scope}:{ip}:{int(time.time() // 3600)}"
            if not _add(base + ":try", 1, settings.FORM_RATE_LIMIT * 5):
                return _too_many()
            if not _add(base + ":ok", 1, settings.FORM_RATE_LIMIT):
                return _too_many()
            response = view(request, *args, **kwargs)
            if response.status_code != 201:
                _add(base + ":ok", -1)  # not accepted: give the slot back
            return response
        return wrapper
    return decorator

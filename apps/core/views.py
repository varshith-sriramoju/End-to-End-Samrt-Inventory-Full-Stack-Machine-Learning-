from django.http import JsonResponse
from django.core.cache import cache
from django.db import connections
from django.db.utils import OperationalError


def healthz(request):
    """Basic health endpoint returning DB and cache status.

    Returns 200 when both database and cache checks succeed, otherwise 503.
    """
    db_ok = True
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute("SELECT 1")
    except OperationalError:
        db_ok = False

    cache_key = "healthz_test"
    cache_ok = True
    try:
        cache.set(cache_key, "ok", 5)
        cache_ok = cache.get(cache_key) == "ok"
    except Exception:
        cache_ok = False

    status = 200 if db_ok and cache_ok else 503
    return JsonResponse({
        "status": "ok" if status == 200 else "degraded",
        "database": db_ok,
        "cache": cache_ok
    }, status=status)

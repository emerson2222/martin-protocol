from django.conf import settings


def client_ip(request):
    """Only trust X-Forwarded-For for proxies we control; clients can forge it."""
    hops = settings.TRUSTED_PROXY_COUNT
    if hops:
        chain = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
        if len(chain) >= hops:
            return chain[-hops]
    return request.META.get("REMOTE_ADDR", "")

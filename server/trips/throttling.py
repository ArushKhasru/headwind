from django.conf import settings
from rest_framework.request import Request
from rest_framework.throttling import ScopedRateThrottle


class ClientIPScopedRateThrottle(ScopedRateThrottle):
    """Per-view rate limits counted by the caller's real address.

    DRF's default identity is the X-Forwarded-For header, which a caller can fill with
    any value to dodge the limit. On Render, Cloudflare sets CF-Connecting-IP on every
    request and overwrites whatever the caller sent, so that header is the caller there.
    Anywhere else (local runs, tests) the socket address is the caller.
    """

    def get_ident(self, request: Request) -> str:
        if settings.TRUST_CF_CONNECTING_IP:
            client_ip = request.META.get("HTTP_CF_CONNECTING_IP", "").strip()
            if client_ip:
                return client_ip
        return request.META.get("REMOTE_ADDR", "")

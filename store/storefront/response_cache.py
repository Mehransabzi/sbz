import hashlib
import re

from django.core.cache import cache
from django.http import HttpResponseNotModified
from django.utils.cache import patch_vary_headers
from django.utils.http import parse_etags

from .cache import catalog_cache_version


PUBLIC_PATHS = {"/", "/catalog/", "/catalog/suggestions/", "/api/catalog/products/"}
GUEST_COOKIES = {"sabzi-progressive", "csrftoken"}


class GuestResponseCache:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info
        if request.method != "GET" or (path not in PUBLIC_PATHS and not re.fullmatch(r"/products/[0-9]+/", path)):
            return self.get_response(request)
        guest = not (set(request.COOKIES) - GUEST_COOKIES) and not request.headers.get("Authorization")
        if not guest or len(request.get_full_path()) > 1200:
            return self.get_response(request)
        variation = (
            request.scheme, request.get_host(), request.get_full_path(),
            request.COOKIES.get("sabzi-progressive"), request.headers.get("X-Catalog-Content"),
            request.headers.get("Accept"), catalog_cache_version(),
        )
        key = "guest-response:v1:" + hashlib.sha256(repr(variation).encode()).hexdigest()
        try:
            response = cache.get(key)
        except OSError:
            response = None
        if response is None:
            response = self.get_response(request)
            if (response.status_code != 200 or response.streaming or response.cookies
                    or request.user.is_authenticated or request.META.get("CSRF_COOKIE_NEEDS_UPDATE")):
                return response
            response["Cache-Control"] = "private, max-age=15, stale-while-revalidate=30"
            response["ETag"] = '"' + hashlib.sha256(response.content).hexdigest() + '"'
            patch_vary_headers(response, ["Cookie", "X-Catalog-Content", "Accept"])
            try:
                cache.set(key, response, 15)
            except OSError:
                pass
        matches = parse_etags(request.headers.get("If-None-Match", ""))
        if "*" in matches or response["ETag"] in {tag.removeprefix("W/") for tag in matches}:
            return HttpResponseNotModified(headers={
                name: response[name] for name in ("ETag", "Cache-Control", "Vary")
            })
        return response

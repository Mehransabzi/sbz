from django.conf import settings


class StorefrontNotFoundMiddleware:
    """Use the storefront 404 locally while retaining API/admin debug responses."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (settings.DEBUG and response.status_code == 404
                and not request.path.startswith(("/api/", "/admin/", "/static/", "/media/"))):
            from .views import page_not_found
            return page_not_found(request)
        return response

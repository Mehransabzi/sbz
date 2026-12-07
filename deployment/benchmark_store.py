"""Run with manage.py shell -c "exec(open('deployment/benchmark_store.py').read())"."""
from statistics import median
from time import perf_counter

from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse

from store.catalog.models import Product


with override_settings(
    ALLOWED_HOSTS=["testserver"],
    SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "benchmark"}},
):
    guest = Client(raise_request_exception=False)
    staff = Client(raise_request_exception=False)
    manager = get_user_model().objects.filter(is_staff=True, is_active=True).first()
    if manager:
        staff.force_login(manager)
    product = Product.objects.filter(is_active=True, is_visible=True).first()
    cases = [
        ("home", guest, reverse("storefront:home"), {}),
        ("catalog", guest, reverse("storefront:catalog"), {}),
        ("search-brake-pad", guest, reverse("storefront:catalog"), {"q": "\u0644\u0646\u062a \u062a\u0631\u0645\u0632"}),
        ("suggestions", guest, reverse("storefront:catalog-suggestions"), {"q": "\u0644\u0646\u062a"}),
    ]
    if product:
        cases.append(("product", guest, reverse("storefront:product-detail", args=[product.pk]), {}))
    if manager:
        cases.extend((name, staff, reverse("controlpanel:" + name), {}) for name in ("dashboard", "orders", "sync-report"))
    for name, client, path, query in cases:
        samples = []
        for attempt in range(11):
            start = perf_counter()
            response = client.get(path, query)
            samples.append((perf_counter() - start) * 1000)
        print(f"{name:20} {response.status_code} first={samples[0]:7.2f} ms median={median(samples[1:]):7.2f} ms {len(response.content)} bytes")

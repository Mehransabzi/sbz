from dataclasses import dataclass

import requests
from django.conf import settings


class ChortkeError(Exception):
    pass


@dataclass
class ChortkeClient:
    base_url: str | None = None
    access_token: str | None = None
    products_endpoint: str | None = None

    def __post_init__(self):
        from store.controlpanel.models import SiteConfiguration
        config = SiteConfiguration.current()
        self.base_url = (self.base_url or config.chortke_base_url or settings.CHORTKE_API_BASE_URL).rstrip("/")
        self.products_endpoint = self.products_endpoint or config.chortke_products_endpoint
        if self.access_token is None:
            self.access_token = config.get_chortke_api_key() or settings.CHORTKE_ACCESS_TOKEN
        if not self.access_token:
            raise ChortkeError("توکن چرتکه را در بخش تنظیمات چرتکه ثبت کنید.")

    def _post(self, path, *, body):
        try:
            response = requests.post(
                f"{self.base_url}{path}",
                json=body,
                headers={"Authorization": f"Bearer {self.access_token}"},
                timeout=(8, 35),
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise ChortkeError("ارتباط با API چرتکه برقرار نشد؛ آدرس سرویس و اتصال سرور را بررسی کنید.") from exc
        if not 200 <= response.status_code < 300:
            raise ChortkeError(f"API چرتکه پاسخ موفق نداد (HTTP {response.status_code})؛ توکن، آدرس پایه و مسیر API را بررسی کنید.")
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ChortkeError("پاسخ API چرتکه باید یک شیء JSON شامل products باشد.")
            return data
        except ValueError as exc:
            raise ChortkeError("پاسخ API چرتکه JSON معتبر نبود.") from exc

    def get_products(self):
        """Read every product page from Chortke's Bearer-authenticated API."""
        page_size = settings.CHORTKE_PAGE_SIZE
        products = []
        for page in range(1, 10000):
            response = self._post(
                self.products_endpoint,
                body={"limit": page_size, "page": page, "isProduct": 1},
            )
            records = response.get("products")
            if not isinstance(records, list):
                raise ChortkeError("فهرست products در پاسخ مسیر تنظیم‌شده چرتکه پیدا نشد.")
            products.extend(records)
            paginate = response.get("paginate") or {}
            if not paginate.get("hasNextPage", len(records) == page_size):
                return products
        raise ChortkeError("دریافت کالاها از حد صفحه‌های مجاز عبور کرد.")

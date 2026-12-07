from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from store.catalog.models import Product


class ProgressiveCatalogTests(TestCase):
    def setUp(self):
        cache.clear()
        self.product = Product.objects.create(chortke_code="PROGRESSIVE", name="قطعه آزمایشی")
        self.url = reverse("storefront:catalog")

    def test_regular_request_retains_server_rendered_products(self):
        response = self.client.get(self.url)
        self.assertContains(response, self.product.name)
        self.assertNotContains(response, "data-catalog-deferred")

    def test_shell_skips_product_search(self):
        self.client.cookies["sabzi-progressive"] = "1"
        with patch("store.storefront.views._catalog_context") as context:
            response = self.client.get(self.url, {"q": "لنت", "page": "2"})
        context.assert_not_called()
        self.assertContains(response, "data-catalog-deferred")
        self.assertNotContains(response, self.product.name)

    def test_content_request_and_direct_fallback_return_products(self):
        self.client.cookies["sabzi-progressive"] = "1"
        for parameters, headers in [({}, {"HTTP_X_CATALOG_CONTENT": "1"}), ({"load": "full"}, {})]:
            with self.subTest(parameters=parameters, headers=headers):
                response = self.client.get(self.url, parameters, **headers)
                self.assertContains(response, self.product.name)
                self.assertNotContains(response, "data-catalog-deferred")

    def test_deferred_content_preserves_filters_and_hides_private_products(self):
        Product.objects.create(chortke_code="HIDDEN-PROGRESSIVE", name="کالای پنهان", is_visible=False)
        self.client.cookies["sabzi-progressive"] = "1"
        response = self.client.get(self.url, {"product": self.product.pk}, HTTP_X_CATALOG_CONTENT="1")
        self.assertContains(response, self.product.name)
        self.assertNotContains(response, "کالای پنهان")
        self.assertIn("X-Catalog-Content", response["Vary"])

from django.test import TestCase
from django.core.cache import cache
from django.urls import reverse
from store.accounts.models import User
from store.catalog.models import Product
from store.controlpanel.models import SiteConfiguration
from store.orders.models import Order, OrderItem


class CustomerInterfaceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username="09120000000", first_name="مشتری", last_name="نمونه", phone="09120000000", address="نشانی نمونه", is_approved=True, debt=123000)
        self.product = Product.objects.create(chortke_code="C1", name="لنت نمونه", sale_price=250000, image_url="/media/product-images/g-test/sample.webp")

    def test_current_cart_metadata_requires_approval(self):
        url = reverse("cart-products")
        self.assertEqual(self.client.get(url, {"code": "C1"}).status_code, 403)
        self.client.force_login(self.user)
        self.user.is_approved = False
        self.user.save()
        self.assertEqual(self.client.get(url, {"code": "C1"}).status_code, 403)

    def test_cart_metadata_images_prices_and_hidden_products(self):
        hidden = Product.objects.create(chortke_code="C2", name="پنهان", is_visible=False)
        self.client.force_login(self.user)
        response = self.client.get(reverse("cart-products"), {"code": ["C1", hidden.chortke_code]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'private, no-store')
        self.assertEqual(len(response.json()['products']), 1)
        self.assertEqual(response.json()['products'][0]['image'], self.product.image_url)
        self.assertEqual(response.json()['products'][0]['price'], '250000.00')

    def test_metadata_limit(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("cart-products"), {"code": [str(i) for i in range(101)]}).status_code, 400)

    def test_profile_order_privacy_and_table_markup(self):
        own = Order.objects.create(user=self.user, order_number="OWN-01", customer_name="نمونه", phone=self.user.phone, total=250000)
        other = User.objects.create_user(username="09129999999")
        Order.objects.create(user=other, order_number="PRIVATE-OTHER", customer_name="دیگر", phone=other.username, total=1)
        OrderItem.objects.create(order=own, product=self.product, chortke_code="C1", product_name=self.product.name, quantity=1, unit_price=250000, line_total=250000)
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:profile"))
        self.assertContains(response, 'data-view-switch="orders"')
        self.assertContains(response, self.user.address)
        self.assertContains(response, 'OWN-01')
        self.assertNotContains(response, 'PRIVATE-OTHER')
        self.assertEqual(self.client.get(reverse("accounts:profile-order", args=['OWN-01'])).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:profile-order", args=['PRIVATE-OTHER'])).status_code, 404)

    def test_catalog_and_checkout_templates(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("storefront:catalog"))
        self.assertContains(response, 'data-view-switch="catalog"')
        self.assertContains(response, 'catalog-table')
        self.assertContains(response, 'data-image="'+self.product.image_url+'"')
        response = self.client.get(reverse("storefront:checkout"))
        self.assertContains(response, 'checkout-item-count')
        self.assertContains(response, 'cart-refresh-state')

    def test_catalog_price_fragment_is_separated_by_approval(self):
        guest_client = self.client
        guest = guest_client.get(reverse("storefront:catalog"))
        self.assertNotContains(guest, "۲۵۰٬۰۰۰")

        guest_client.force_login(self.user)
        approved = guest_client.get(reverse("storefront:catalog"))
        self.assertContains(approved, "۲۵۰٬۰۰۰")

        self.user.is_approved = False
        self.user.save(update_fields=["is_approved"])
        pending = guest_client.get(reverse("storefront:catalog"))
        self.assertNotContains(pending, "۲۵۰٬۰۰۰")


class CatalogSuggestionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("storefront:catalog-suggestions")
        self.filter = Product.objects.create(
            chortke_code="4523", name="فیلتر روغن", sale_price=145000, category="مصرفی",
        )
        Product.objects.create(chortke_code="204", name="کیت تسمه", category="موتور")
        Product.objects.create(chortke_code="205", name="فیلتر پنهان", is_visible=False)
        Product.objects.create(chortke_code="206", name="فیلتر قدیمی", is_active=False)

    def test_persian_prefix_code_and_typo_find_the_same_visible_product(self):
        for query, expected_kind in [
            ("ف", "matches"), ("فيل", "matches"), ("۴۵۲۳", "matches"), ("فیتر", "nearby"),
        ]:
            with self.subTest(query=query):
                response = self.client.get(self.url, {"q": query})
                payload = response.json()
                self.assertEqual(payload["kind"], expected_kind)
                self.assertEqual([item["name"] for item in payload["suggestions"]], [self.filter.name])
                self.assertEqual(payload["suggestions"][0]["url"], reverse("storefront:product-detail", args=[self.filter.pk]))
        response = self.client.get(self.url, {"q": "نایابنایاب", "category": "موتور"}).json()
        self.assertEqual(response["kind"], "alternatives")
        self.assertEqual(response["suggestions"][0]["name"], "کیت تسمه")

    def test_prices_respect_access_and_are_never_shared_cached(self):
        query = {"q": "فیلتر"}
        guest = self.client.get(self.url, query)
        self.assertIn("private", guest["Cache-Control"])
        self.assertIn("stale-while-revalidate", guest["Cache-Control"])
        conditional = self.client.get(self.url, query, HTTP_IF_NONE_MATCH=guest["ETag"])
        self.assertEqual(conditional.status_code, 304)
        self.assertIsNone(guest.json()["suggestions"][0]["price"])
        user = User.objects.create_user(username="suggestion-customer", is_approved=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get(self.url, query).json()["suggestions"][0]["price"], "145000.00")
        SiteConfiguration.objects.update_or_create(pk=1, defaults={"hide_prices": True})
        hidden = self.client.get(self.url, query).json()["suggestions"][0]
        self.assertIsNone(hidden["price"])
        self.assertEqual(hidden["price_label"], "تماس بگیرید")

    def test_catalog_renders_suggestions_and_mobile_table_labels(self):
        response = self.client.get(reverse("storefront:catalog"))
        self.assertContains(response, 'data-catalog-suggestions="' + self.url + '"')
        self.assertContains(response, 'class="table-mobile-label"')
        self.assertContains(response, 'class="table-quantity"')


class NotFoundPageTests(TestCase):
    def test_unknown_url_returns_custom_404(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertContains(response, "این نشانی در فروشگاه موجود نیست", status_code=404)
        self.assertContains(response, reverse("storefront:catalog"), status_code=404)

    def test_missing_product_uses_the_same_page(self):
        response = self.client.get(reverse("storefront:product-detail", args=[999999]))
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "این نشانی در فروشگاه موجود نیست", status_code=404)

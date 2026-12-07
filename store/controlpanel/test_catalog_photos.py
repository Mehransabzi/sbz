from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from store.catalog.models import Product


class CatalogPhotoTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.manager = get_user_model().objects.create_user(username="photo-manager", is_staff=True)
        self.product = Product.objects.create(chortke_code="PHOTO-TEST", name="محصول آزمایشی", image_url="/media/chortke.webp")
        self.url = reverse("controlpanel:product-image", args=[self.product.pk])

    def photo(self):
        content = BytesIO()
        Image.new("RGB", (48, 32), "green").save(content, format="JPEG")
        return SimpleUploadedFile("camera.jpg", content.getvalue(), content_type="image/jpeg")

    def test_manager_upload_returns_json_and_becomes_display_image(self):
        self.client.force_login(self.manager)
        response = self.client.post(self.url, {"image": self.photo()}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertTrue(self.product.custom_image.name.endswith(".webp"))
        self.assertEqual(response.json()["image_url"], self.product.display_image_url)
        self.assertNotEqual(self.product.display_image_url, self.product.image_url)

    def test_invalid_file_returns_validation_error(self):
        self.client.force_login(self.manager)
        response = self.client.post(self.url, {"image": SimpleUploadedFile("invalid.jpg", b"invalid")}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["ok"])

    def test_customer_cannot_upload_and_csrf_is_required(self):
        customer = get_user_model().objects.create_user(username="photo-customer")
        self.client.force_login(customer)
        self.assertNotEqual(self.client.post(self.url, {"image": self.photo()}, HTTP_ACCEPT="application/json").status_code, 200)
        self.product.refresh_from_db()
        self.assertFalse(self.product.custom_image)
        secure_client = Client(enforce_csrf_checks=True)
        secure_client.force_login(self.manager)
        self.assertEqual(secure_client.post(self.url, {"image": self.photo()}, HTTP_ACCEPT="application/json").status_code, 403)

    def test_catalog_controls_are_staff_only(self):
        url = reverse("storefront:catalog")
        self.assertNotContains(self.client.get(url), "data-catalog-photo=")
        self.client.force_login(self.manager)
        response = self.client.get(url)
        self.assertContains(response, "data-catalog-photo=")
        self.assertContains(response, 'data-camera-start')
        self.assertContains(response, 'data-camera-video autoplay playsinline muted')
        self.assertContains(response, 'data-camera-capture')
        self.assertNotContains(response, 'capture="environment"')

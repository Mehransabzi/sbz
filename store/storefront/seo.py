"""Public discovery URLs are generated from the current catalog snapshot."""
from urllib.parse import urlencode, urljoin
from xml.etree import ElementTree as ET

from django.conf import settings
from django.http import HttpResponse
from django.templatetags.static import static
from django.urls import reverse
from django.utils.encoding import iri_to_uri
from django.views.decorators.http import require_safe

from store.catalog.models import Product


def absolute_url(path):
    return settings.SITE_ORIGIN.rstrip("/") + iri_to_uri(path)


def absolute_resource_url(value):
    return urljoin(settings.SITE_ORIGIN.rstrip("/") + "/", str(value or ""))


def default_social_image():
    return absolute_resource_url(static("storefront/media/brand-logo.png"))


def product_social_image(product):
    image = (
        product.display_image_url
        if product.has_product_image
        else static("storefront/media/brand-logo.png")
    )
    return absolute_resource_url(image)


def product_meta_description(product):
    application = " ".join((product.display_description or "").split())
    if not application:
        application = "برای بررسی کاربرد و سازگاری این قطعه با خودرو، با فروشگاه تماس بگیرید."
    text = (
        f"{product.name}، از دستهٔ {product.category_label}. "
        f"کاربرد: {application} کد کالا: {product.chortke_code}."
    )
    if len(text) > 160:
        text = text[:157].rsplit(" ", 1)[0].rstrip("،. ") + "…"
    return text


def category_meta_description(category):
    return (
        f"مشاهدهٔ کالاهای دستهٔ {category} در کاتالوگ لوازم یدکی سبزی؛ "
        "فهرست به‌روز محصولات و اطلاعات هر کالا."
    )


def product_structured_data(product):
    return {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": product.name,
        "image": [product_social_image(product)],
        "category": product.category_label,
        "sku": product.chortke_code,
    }


def store_structured_data(shop):
    address = {
        "@type": "PostalAddress",
        "addressLocality": "شوشتر",
        "addressCountry": "IR",
    }
    if shop.contact_address:
        address["streetAddress"] = shop.contact_address
    return {
        "@context": "https://schema.org",
        "@type": "Store",
        "name": shop.shop_name or "لوازم یدکی سبزی",
        "url": absolute_url("/"),
        "image": [default_social_image()],
        "telephone": ["+989339228807", "+989161142771"],
        "address": address,
        "openingHoursSpecification": [
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": [
                    "https://schema.org/Saturday",
                    "https://schema.org/Sunday",
                    "https://schema.org/Monday",
                    "https://schema.org/Tuesday",
                    "https://schema.org/Wednesday",
                ],
                "opens": "09:00",
                "closes": "21:00",
            },
            {
                "@type": "OpeningHoursSpecification",
                "dayOfWeek": "https://schema.org/Thursday",
                "opens": "09:00",
                "closes": "13:00",
            },
        ],
    }


def canonical(request):
    path = request.path
    if path == reverse("storefront:catalog"):
        # Keep distinct catalog/category pages while dropping tracking parameters.
        params = {key: request.GET[key] for key in ("category", "q", "sort", "page") if request.GET.get(key)}
        if params.get("page") == "1":
            params.pop("page")
        if params:
            path += "?" + urlencode(params)
    return {
        "canonical_url": absolute_url(path),
        "default_meta_description": (
            "پخش عمده قطعات خودرو سبزی در شوشتر؛ مشاهده کاتالوگ و ثبت سفارش "
            "برای مشتریان همکار."
        ),
        "default_og_title": "لوازم یدکی سبزی | پخش عمده قطعات خودرو",
        "default_og_image": default_social_image(),
    }


@require_safe
def robots(request):
    private = ("admin", "panel", "accounts", "checkout", "orders", "support", "api", "smart-wholesale-bot")
    lines = ["User-agent: *", "Allow: /"] + [f"Disallow: /{path}/" for path in private]
    lines += ["", "Sitemap: " + absolute_url(reverse("sitemap")), ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_safe
def sitemap(request):
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", namespace)
    root = ET.Element(f"{{{namespace}}}urlset")

    def add(path, modified=None):
        node = ET.SubElement(root, f"{{{namespace}}}url")
        ET.SubElement(node, f"{{{namespace}}}loc").text = absolute_url(path)
        if modified:
            ET.SubElement(node, f"{{{namespace}}}lastmod").text = modified.isoformat()

    add(reverse("storefront:home"))
    add(reverse("storefront:catalog"))
    # Hidden products have no public detail page and must not be advertised.
    products = Product.objects.filter(is_active=True, is_visible=True)
    categories = products.exclude(category="").order_by("category").values_list("category", flat=True).distinct()
    for category in categories:
        add(reverse("storefront:catalog") + "?" + urlencode({"category": category}))
    for product_id, modified in products.order_by("pk").values_list("pk", "synced_at").iterator():
        add(reverse("storefront:product-detail", args=[product_id]), modified)
    # Deliberately no persistent cache: syncs and visibility changes apply immediately.
    return HttpResponse(ET.tostring(root, encoding="utf-8", xml_declaration=True),
                        content_type="application/xml; charset=utf-8",
                        headers={"Cache-Control": "no-cache"})

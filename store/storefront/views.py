import json
import hashlib
from decimal import Decimal

from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_safe, require_POST

from store.accounts.decorators import approved_customer_required
from store.accounts.permissions import can_order, can_view_prices, prices_hidden
from store.catalog.models import Product
from store.catalog.search.engine import search_products
from store.controlpanel.models import SiteConfiguration
from store.integrations.chortke.models import SyncRun
from store.orders.forms import OrderForm
from store.orders.models import Order, OrderItem
from store.orders.purchases import catalog_purchase_quantities
from store.storefront.seo import (
    category_meta_description,
    product_meta_description,
    product_social_image,
    product_structured_data,
    store_structured_data,
)
from .cache import catalog_cache_version
from .catalog_suggestions import suggest_products


def _category_options():
    version = catalog_cache_version()
    cache_key = f"sbz:storefront:categories:v{version}"
    try:
        cached = cache.get(cache_key)
    except Exception:
        cached = None
    if cached is not None:
        return cached
    raw_categories = (
        Product.objects.filter(is_active=True, is_visible=True)
        .exclude(category="")
        .order_by("category")
        .values_list("category", flat=True)
        .distinct()
    )
    result = [(value, value.rsplit(">", 1)[-1].strip()) for value in raw_categories]
    try:
        cache.set(cache_key, result, 300)
    except Exception:
        pass
    return result


def _customer_access_tier(user):
    if can_view_prices(user):
        return "approved"
    return "pending" if user.is_authenticated else "guest"


def _catalog_context(request, *, page_size=24):
    query = request.GET.get("q", "").strip()[:120]
    category = request.GET.get("category", "").strip()
    product_param = request.GET.get("product", "")
    selected_product = int(product_param) if product_param.isascii() and product_param.isdecimal() and len(product_param) <= 18 else None
    sort = request.GET.get("sort", "featured")
    if sort in {"price_asc", "price_desc"} and not can_view_prices(request.user):
        sort = "featured"
    access_tier = _customer_access_tier(request.user)
    version = catalog_cache_version()
    selection = json.dumps([version, access_tier, query, category, sort, page_size, selected_product], ensure_ascii=False, separators=(",", ":"))
    selection_hash = hashlib.sha256(selection.encode("utf-8")).hexdigest()
    cache_key = f"sbz:storefront:catalog-ids:v2:{selection_hash}"
    try:
        product_ids = cache.get(cache_key)
    except Exception:
        product_ids = None
    if product_ids is None:
        products = Product.objects.filter(is_active=True, is_visible=True)
        if selected_product is not None:
            products = products.filter(pk=selected_product)
        else:
            if category:
                products = products.filter(category__iexact=category)
            if query:
                products = search_products(query, queryset=products)
        ordering = {
            "price_asc": ("sale_price", "name"),
            "price_desc": ("-sale_price", "name"),
            "name": ("name",),
        }.get(sort, ("-synced_at", "name"))
        if not query or sort != "featured":
            products = products.order_by(*ordering)
        product_ids = list(products.values_list("pk", flat=True))
        try:
            cache.set(cache_key, product_ids, 120)
        except Exception:
            pass

    paginator = Paginator(product_ids, page_size)
    page_obj = paginator.get_page(request.GET.get("page"))
    page_ids = list(page_obj.object_list)
    products_by_id = Product.objects.in_bulk(page_ids)
    page_obj.object_list = [products_by_id[pk] for pk in page_ids if pk in products_by_id]
    last_sync = SyncRun.objects.first()
    return {
        "products": page_obj.object_list,
        "page_obj": page_obj,
        "query": query,
        "selected_product": selected_product,
        "active_category": category,
        "sort": sort,
        "categories": _category_options(),
        "last_sync": last_sync,
        "catalog_cache_version": version,
        "catalog_cache_key": request.get_full_path(),
        "customer_access_tier": access_tier,
        "meta_description": category_meta_description(category) if category else None,
        "og_title": (
            f"قطعات دستهٔ {category} | لوازم یدکی سبزی"
            if category
            else None
        ),
    }


@require_safe
def home(request):
    site_config = SiteConfiguration.objects.first() or SiteConfiguration()
    response = render(request, "storefront/home.html", {
        "categories": _category_options(),
        "site_config": site_config,
        "catalog_cache_version": catalog_cache_version(),
        "customer_access_tier": _customer_access_tier(request.user),
        "structured_data": store_structured_data(site_config),
    })
    response["Cache-Control"] = "private, no-cache"
    return response


@require_safe
def catalog(request):
    deferred = (
        request.COOKIES.get("sabzi-progressive") == "1"
        and request.headers.get("X-Catalog-Content") != "1"
        and request.GET.get("load") != "full"
    )
    if deferred:
        context = {
            "catalog_deferred": True,
            "selected_product": None,
            "categories": _category_options(),
            "query": request.GET.get("q", "").strip()[:120],
            "active_category": request.GET.get("category", "").strip(),
            "sort": request.GET.get("sort", "featured"),
            "products": [],
        }
    else:
        context = _catalog_context(request)
    quantities = catalog_purchase_quantities(request.user, context["products"])
    for product in context["products"]:
        product.customer_purchase_quantity = quantities.get(product.chortke_code, 0)
    response = render(request, "storefront/catalog.html", context)
    patch_vary_headers(response, ["Cookie", "X-Catalog-Content"])
    response["Cache-Control"] = "private, no-cache"
    return response


@require_safe
def catalog_suggestions(request):
    query = request.GET.get("q", "").strip()[:120]
    category = request.GET.get("category", "").strip()[:160]
    kind, ids = suggest_products(query, category)
    suggestions = []
    if ids:
        hidden = prices_hidden()
        visible_prices = can_order(request.user) and not hidden
        rows = Product.objects.filter(is_active=True, is_visible=True).only("name", "sale_price").in_bulk(ids)
        for pk in ids:
            product = rows.get(pk)
            if product:
                suggestions.append({
                    "id": str(pk),
                    "name": product.name,
                    "url": reverse("storefront:product-detail", args=[pk]),
                    "price": str(product.sale_price) if visible_prices else None,
                    "price_label": "تماس بگیرید" if hidden else ("" if visible_prices else "پس از تأیید حساب"),
                })
    return JsonResponse({"kind": kind, "suggestions": suggestions}, headers={"Cache-Control": "private, no-store"})


@require_safe
def product_detail(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True, is_visible=True)
    return render(request, "storefront/product_detail.html", {
        "product": product,
        "meta_description": product_meta_description(product),
        "og_title": f"{product.name} | لوازم یدکی سبزی",
        "og_type": "product",
        "og_image": product_social_image(product),
        "structured_data": product_structured_data(product),
    })


@approved_customer_required
@require_safe
def checkout(request):
    return render(request, "storefront/checkout.html", {"form": OrderForm()})


@approved_customer_required
@require_POST
def submit_order(request):
    form = OrderForm(request.POST)
    if not form.is_valid():
        return render(request, "storefront/checkout.html", {"form": form}, status=400)

    try:
        submitted_items = json.loads(form.cleaned_data["cart_items"])
    except (TypeError, json.JSONDecodeError):
        return HttpResponseBadRequest("سبد خرید معتبر نیست.")
    if not isinstance(submitted_items, list) or not submitted_items or len(submitted_items) > 50:
        messages.error(request, "سبد خرید خالی یا نامعتبر است.")
        return redirect("storefront:checkout")

    quantities = {}
    for item in submitted_items:
        if not isinstance(item, dict):
            messages.error(request, "اطلاعات سبد خرید معتبر نیست.")
            return redirect("storefront:checkout")
        code = str(item.get("code", "")).strip()[:100]
        quantity = item.get("quantity")
        if not code or type(quantity) is not int or not 1 <= quantity <= 999:
            messages.error(request, "کالا یا تعداد ثبت‌شده معتبر نیست.")
            return redirect("storefront:checkout")
        quantities[code] = quantities.get(code, 0) + quantity
        if quantities[code] > 999:
            messages.error(request, "حداکثر تعداد هر کالا در هر سفارش ۹۹۹ عدد است.")
            return redirect("storefront:checkout")

    with transaction.atomic():
        locked_products = {
            product.chortke_code: product
            for product in Product.objects.select_for_update().filter(
                chortke_code__in=quantities, is_active=True, is_visible=True
            )
        }
        if len(locked_products) != len(quantities):
            messages.error(request, "یک یا چند کالا دیگر در فهرست فروش نیستند. سبد خرید را تازه‌سازی کنید.")
            return redirect("storefront:checkout")
        total = sum(
            (product.sale_price * quantities[code] for code, product in locked_products.items()),
            start=Decimal("0"),
        )
        profile = getattr(request.user, "customer_profile", None)
        order = Order.create_with_short_number(
            user=request.user,
            customer_name=request.user.get_full_name().strip() or request.user.username,
            company_name="",
            phone=profile.phone if profile else request.user.username,
            province="",
            city="",
            address=profile.address if profile else "",
            note=form.cleaned_data["note"],
            total=total,
        )
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=product,
                    chortke_code=code,
                    product_name=product.name,
                    quantity=quantities[code],
                    unit_price=product.sale_price,
                    line_total=product.sale_price * quantities[code],
                )
                for code, product in locked_products.items()
            ]
        )

    return redirect("storefront:order-success", order_number=order.order_number)


@approved_customer_required
@require_safe
def order_success(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, "storefront/order_success.html", {"order": order})


def page_not_found(request, exception=None):
    """Public 404 page: keep visitors inside the storefront instead of a dead end."""
    response = render(request, "storefront/404.html", status=404)
    response["X-Robots-Tag"] = "noindex, follow"
    response["Cache-Control"] = "no-store"
    return response

from datetime import timedelta

from django.db.models import Count, Max, Min, Q, Sum
from django.db.models.functions import Coalesce
from django.utils.timezone import localdate

from store.catalog.models import Product

from .models import Order, OrderItem


PURCHASE_STATUSES = ("confirmed", "shipped")


def purchase_orders(user):
    if not user or not user.is_authenticated:
        return Order.objects.none()
    return Order.objects.filter(user_id=user.pk, status__in=PURCHASE_STATUSES)


def _purchase_items(user):
    return OrderItem.objects.filter(order__in=purchase_orders(user), quantity__gt=0).order_by()


def _by_product(items):
    return items.annotate(code=Coalesce("product__chortke_code", "chortke_code")).values("code")


def catalog_purchase_quantities(user, products):
    if not products or not user.is_authenticated:
        return {}
    items = _purchase_items(user).filter(
        Q(product_id__in=[product.pk for product in products])
        | Q(product_id__isnull=True, chortke_code__in=[product.chortke_code for product in products])
    )
    return {row["code"]: row["quantity"] for row in _by_product(items).annotate(quantity=Sum("quantity"))}


def purchase_summary(user):
    items = _by_product(_purchase_items(user)).annotate(
        name=Coalesce(Max("product__name"), Max("product_name")),
        quantity=Sum("quantity"),
        invoice_count=Count("order_id", distinct=True),
        first_purchase=Min("order__created_at"),
        last_purchase=Max("order__created_at"),
    ).order_by("-quantity", "-invoice_count", "-last_purchase", "code")
    return list(items)


def reorder_candidates(items, limit=4):
    today = localdate()
    candidates = []
    for item in items:
        first = localdate(item["first_purchase"])
        last = localdate(item["last_purchase"])
        if item["invoice_count"] < 2 or last == first:
            continue
        interval_days = max(1, round((last - first).days / (item["invoice_count"] - 1)))
        review_on = last + timedelta(days=interval_days)
        candidates.append((review_on, -item["invoice_count"], item["code"], item["name"], interval_days))
    candidates.sort()
    if not candidates:
        return []
    visible_codes = set(Product.objects.filter(
        chortke_code__in=[row[2] for row in candidates], is_active=True, is_visible=True,
    ).values_list("chortke_code", flat=True))
    return [
        {"name": name, "code": code, "interval_days": interval_days, "review_on": review_on.isoformat(), "due": review_on <= today}
        for review_on, _, code, name, interval_days in candidates if code in visible_codes
    ][:limit]

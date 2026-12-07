from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator
from django.db import transaction
from django.db.models import F

from store.catalog.models import Product

from .models import Order, OrderItem


def _validate_amount(amount):
    total_field = Order._meta.get_field("total")
    try:
        DecimalValidator(total_field.max_digits, total_field.decimal_places)(amount)
    except ValidationError as error:
        raise ValidationError("مبلغ از ظرفیت ثبت سفارش بیشتر است.") from error


@transaction.atomic
def edit_order_item(order, *, action, target, quantity):
    if not Order.objects.filter(pk=order.pk).update(total=F("total")):
        raise ValidationError("سفارش دیگر در دسترس نیست.")

    items = {item.pk: item for item in order.items.all()}
    if action == "add":
        product = Product.objects.filter(pk=target, is_active=True).first()
        if product is None:
            raise ValidationError("کالای انتخاب‌شده دیگر فعال نیست.")
        if any(item.product_id == product.pk or item.chortke_code == product.chortke_code for item in items.values()):
            raise ValidationError("این کالا در سفارش وجود دارد. تعداد را در همان ردیف تغییر دهید.")
        item = OrderItem(
            order_id=order.pk, product=product, chortke_code=product.chortke_code,
            product_name=product.name, unit_price=product.sale_price,
        )
    else:
        item = items.pop(target, None)
        if item is None:
            raise ValidationError("این ردیف در سفارش پیدا نشد.")

    total = sum((other.line_total for other in items.values()), Decimal("0"))
    if action == "remove":
        item.delete()
    else:
        item.quantity = quantity
        item.line_total = item.unit_price * quantity
        _validate_amount(item.line_total)
        total += item.line_total
        item.save()
    _validate_amount(total)
    Order.objects.filter(pk=order.pk).update(total=total)

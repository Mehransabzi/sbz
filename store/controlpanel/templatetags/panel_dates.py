from datetime import date, datetime

from django import template
from django.utils import timezone

from ..calendar import jalali_parts

register = template.Library()


@register.filter
def jalali(value, mode="time"):
    if not isinstance(value, date):
        return "—"
    if isinstance(value, datetime) and timezone.is_aware(value):
        value = timezone.localtime(value)
    year, month, day = jalali_parts(value.date() if isinstance(value, datetime) else value)
    result = f"{year:04}/{month:02}/{day:02}"
    if isinstance(value, datetime) and mode == "time":
        result += f" {value:%H:%M}"
    return result.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

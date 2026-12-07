from django import template
from django.utils.html import json_script
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def json_ld(value):
    # json_script escapes HTML-sensitive characters before changing the MIME type.
    script = json_script(value)
    return mark_safe(
        str(script).replace(
            'type="application/json"',
            'type="application/ld+json"',
            1,
        )
    )

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


class OrderForm(forms.Form):
    cart_items = forms.CharField(max_length=12000, widget=forms.HiddenInput)
    note = forms.CharField(
        max_length=1000,
        required=False,
        label="توضیحات (اختیاری)",
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "اگر نکته‌ای درباره سفارش دارید بنویسید"}),
    )


class OrderItemEditForm(forms.Form):
    action = forms.ChoiceField(choices=[(action, action) for action in ("add", "update", "remove")])
    target = forms.IntegerField(min_value=1, max_value=2**63 - 1)
    quantity = forms.IntegerField(required=False, min_value=1, max_value=999, error_messages={
        "invalid": _("تعداد باید یک عدد صحیح بین ۱ تا ۹۹۹ باشد."),
        "min_value": _("تعداد باید بین ۱ تا ۹۹۹ باشد."),
        "max_value": _("تعداد باید بین ۱ تا ۹۹۹ باشد."),
    })

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("action") in {"add", "update"} and cleaned.get("quantity") is None and "quantity" not in self.errors:
            self.add_error("quantity", ValidationError("تعداد کالا را وارد کنید.", code="required"))
        return cleaned

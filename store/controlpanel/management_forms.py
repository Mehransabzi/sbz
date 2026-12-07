import re

from django import forms
from django.utils import timezone

from .calendar import gregorian_date, jalali_parts, month_bounds
from .models import Employee, EmployeePayment, OrderAdministration

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


class OrderAdministrationForm(forms.ModelForm):
    province = forms.CharField(label="استان", max_length=80, required=False)
    city = forms.CharField(label="شهر", max_length=80, required=False)

    class Meta:
        model = OrderAdministration
        fields = ["payment_method", "payment_status", "shipping_method", "tracking_code", "province", "city"]


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ["name", "phone"]
        widgets = {"phone": forms.TextInput(attrs={"inputmode": "tel", "dir": "ltr"})}

    def clean_phone(self):
        phone = self.cleaned_data["phone"].translate(DIGITS).replace(" ", "")
        if not re.fullmatch(r"(?:09|\+989|00989)[0-9]{9}", phone):
            raise forms.ValidationError("شماره موبایل معتبر وارد کنید.")
        return phone


class JalaliDateField(forms.DateField):
    def prepare_value(self, value):
        if hasattr(value, "year"):
            year, month, day = jalali_parts(value)
            return f"{year:04}/{month:02}/{day:02}"
        return super().prepare_value(value)

    def to_python(self, value):
        if not value:
            return None
        match = re.fullmatch(r"([0-9]{4})[/\-]([0-9]{1,2})[/\-]([0-9]{1,2})", value.strip().translate(DIGITS))
        if match:
            try:
                return gregorian_date(*map(int, match.groups()))
            except ValueError:
                pass
        raise forms.ValidationError("تاریخ شمسی معتبر وارد کنید؛ مانند ۱۴۰۵/۰۹/۱۶.")


class EmployeePaymentForm(forms.ModelForm):
    paid_on = JalaliDateField(label="تاریخ شمسی پرداخت", initial=timezone.localdate,
                             widget=forms.TextInput(attrs={"placeholder": "۱۴۰۵/۰۹/۱۶", "dir": "ltr"}))

    class Meta:
        model = EmployeePayment
        fields = ["employee", "amount", "paid_on", "kind", "note"]


class PaymentFilter(forms.Form):
    employee = forms.ModelChoiceField(label="کارمند", queryset=Employee.objects.all(), required=False)
    month = forms.CharField(label="ماه شمسی", max_length=7, required=False,
                            widget=forms.TextInput(attrs={"placeholder": "۱۴۰۵/۰۹", "dir": "ltr"}))

    def clean_month(self):
        value = self.cleaned_data["month"].translate(DIGITS)
        if not value:
            return None
        match = re.fullmatch(r"([0-9]{4})/([0-9]{1,2})", value)
        if match:
            try:
                return month_bounds(*map(int, match.groups()))
            except ValueError:
                pass
        raise forms.ValidationError("ماه شمسی معتبر وارد کنید؛ مانند ۱۴۰۵/۰۹.")


class BaleSettingsForm(forms.Form):
    token = forms.RegexField(r"^[0-9]+:[A-Za-z0-9_-]+\Z", label="توکن بات", max_length=200, required=False,
                            widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "dir": "ltr"}),
                            help_text="برای نگه داشتن توکن قبلی این قسمت را خالی بگذارید.")
    chat_id = forms.RegexField(r"^-?[0-9]+\Z", label="شناسه چت", max_length=32, required=False,
                              widget=forms.TextInput(attrs={"dir": "ltr"}),
                              help_text="با خالی کردن شناسه چت، ارسال خودکار غیرفعال می‌شود.")

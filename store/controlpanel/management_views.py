from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from .bale import send_message
from .management_forms import BaleSettingsForm, EmployeeForm, EmployeePaymentForm, PaymentFilter
from .models import BaleConfiguration, Employee, EmployeePayment
from .views import page

manager_required = user_passes_test(
    lambda user: user.is_authenticated and user.is_staff and user.is_superuser,
    login_url="accounts:login",
)


@manager_required
@require_http_methods(["GET", "HEAD", "POST"])
def employee_payments(request, payment_id=None):
    payment = get_object_or_404(EmployeePayment, pk=payment_id) if payment_id else None
    posting_employee = request.method == "POST" and request.POST.get("action") == "employee" and payment is None
    posting_payment = request.method == "POST" and request.POST.get("action") == "payment"
    employee_form = EmployeeForm(request.POST if posting_employee else None, prefix="employee")
    payment_form = EmployeePaymentForm(request.POST if posting_payment else None, instance=payment, prefix="payment")
    if posting_employee and employee_form.is_valid():
        employee_form.save()
        messages.success(request, "کارمند اضافه شد.")
        return redirect("controlpanel:employee-payments")
    if posting_payment and payment_form.is_valid():
        payment_form.save()
        messages.success(request, "پرداختی ذخیره شد.")
        return redirect("controlpanel:employee-payments")

    rows = EmployeePayment.objects.select_related("employee")
    filters = PaymentFilter(request.GET)
    if filters.is_valid():
        if filters.cleaned_data["employee"]:
            rows = rows.filter(employee=filters.cleaned_data["employee"])
        if filters.cleaned_data["month"]:
            start, end = filters.cleaned_data["month"]
            rows = rows.filter(paid_on__gte=start, paid_on__lt=end)
    return render(request, "controlpanel/employee_payments.html", {
        "payment": payment, "employee_form": employee_form, "payment_form": payment_form,
        "filters": filters, "page_obj": page(request, rows),
        "employees": Employee.objects.annotate(total_paid=Sum("payments__amount", default=0)),
        "total_paid": EmployeePayment.objects.aggregate(total=Sum("amount", default=0))["total"],
    })


@manager_required
@require_POST
def delete_employee_payment(request, payment_id):
    get_object_or_404(EmployeePayment, pk=payment_id).delete()
    messages.success(request, "پرداختی حذف شد.")
    return redirect("controlpanel:employee-payments")


@sensitive_post_parameters("token")
@manager_required
@require_http_methods(["GET", "HEAD", "POST"])
def bale_settings(request):
    config = BaleConfiguration.objects.filter(pk=1).first() or BaleConfiguration(pk=1)
    form = BaleSettingsForm(request.POST if request.method == "POST" else None, initial={"chat_id": config.chat_id})
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["token"]:
            config.set_token(form.cleaned_data["token"])
        config.chat_id = form.cleaned_data["chat_id"]
        config.save()
        if request.POST.get("action") == "test":
            if send_message(config, "پیام آزمایشی از پنل فروشگاه پخش سبزی"):
                messages.success(request, "پیام آزمایشی ارسال شد.")
            else:
                messages.error(request, "ارسال انجام نشد؛ توکن، شناسه چت و دسترسی بات را بررسی کنید.")
        else:
            messages.success(request, "تنظیمات بله ذخیره شد.")
        return redirect("controlpanel:bale-settings")
    return render(request, "controlpanel/bale_settings.html", {"form": form, "configured": bool(config.token_encrypted)})

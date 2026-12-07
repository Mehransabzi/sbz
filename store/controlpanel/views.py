from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Sum, Max, Value, IntegerField
from django.db.models.functions import Coalesce, Lower, Trim
from django.http import QueryDict
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_http_methods
from django.views.decorators.csrf import csrf_exempt

from django.contrib.auth import get_user_model
from store.catalog.models import Product
from store.catalog.inventory import catalog_counts
from store.catalog.search.indexing import index_status
from store.catalog.search.engine import search_products
from store.integrations.chortke.models import SyncRun
from store.integrations.chortke.services import sync_catalog
from store.orders.forms import OrderItemEditForm
from store.orders.models import Order
from store.orders.services import edit_order_item
from store.ai.models import ChatConversation, CustomerImageUsage
from store.ai.usage import usage_day
from .forms import AnnouncementForm, SiteConfigurationForm, CustomerDebtForm, AISettingsForm, ChortkeSettingsForm
from django.utils import timezone
from .calendar import jalali_parts, month_bounds
from .cursors import cursor_page
from django.core.cache import cache
from .management_forms import OrderAdministrationForm
from .models import Announcement, OrderAdministration, SiteConfiguration

Customer = get_user_model()

staff_required = user_passes_test(lambda user: user.is_authenticated and user.is_staff, login_url="accounts:login")


def page(request, rows):
    return Paginator(rows, 25).get_page(request.GET.get("page"))


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def announcements(request, announcement_id=None):
    announcement = get_object_or_404(Announcement, pk=announcement_id) if announcement_id else None
    form = AnnouncementForm(request.POST if request.method == "POST" else None, instance=announcement)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "اطلاعیه ذخیره شد.")
        return redirect("controlpanel:announcements")
    return render(request, "controlpanel/announcements.html", {
        "form": form, "editing": announcement,
        "page_obj": page(request, Announcement.objects.all()),
    })


@staff_required
@require_POST
def announcement_status(request, announcement_id):
    announcement = get_object_or_404(Announcement, pk=announcement_id)
    status = request.POST.get("active")
    if status in {"0", "1"}:
        announcement.is_active = status == "1"
        announcement.save(update_fields=["is_active", "updated_at"])
        messages.success(request, "وضعیت نمایش اطلاعیه ذخیره شد.")
    else:
        messages.error(request, "وضعیت نمایش اطلاعیه معتبر نیست.")
    return redirect("controlpanel:announcements")


@staff_required
@require_POST
def delete_announcement(request, announcement_id):
    get_object_or_404(Announcement, pk=announcement_id).delete()
    messages.success(request, "اطلاعیه حذف شد.")
    return redirect("controlpanel:announcements")


@staff_required
def dashboard(request):
    today = timezone.localdate()
    snapshot = cache.get_or_set(f"panel-stats:v1:{today}", lambda: dashboard_stats(today), 120)
    return render(request, "controlpanel/dashboard.html", {
        **snapshot, "recent_orders": Order.objects.all()[:8], "sync_runs": SyncRun.objects.all()[:5],
    })


def dashboard_stats(today):
    month_start, month_end = month_bounds(*jalali_parts(today)[:2])
    sales = Q(status__in=["confirmed", "shipped"])

    def midnight(day):
        return timezone.make_aware(datetime.combine(day, time.min))

    totals = Order.objects.aggregate(
        today_sales=Sum("total", filter=sales & Q(created_at__gte=midnight(today),
                                                 created_at__lt=midnight(today + timedelta(days=1))), default=0),
        month_sales=Sum("total", filter=sales & Q(created_at__gte=midnight(month_start),
                                                 created_at__lt=midnight(month_end)), default=0),
        registered_total=Sum("total", default=0),
    )
    return {
        **totals,
        "product_count": Product.objects.filter(is_active=True).count(),
        "customer_count": Customer.objects.filter(is_staff=False).count(),
        "pending_orders": Order.objects.filter(status="pending_confirmation").count(),
    }


def customer_usage_rows():
    return Customer.objects.filter(is_staff=False).annotate(
        image_total=Coalesce(Sum("image_usage__count"), Value(0), output_field=IntegerField()),
        image_today=Coalesce(Sum("image_usage__count", filter=Q(image_usage__day=usage_day())), Value(0), output_field=IntegerField()),
        last_image_at=Max("image_usage__updated_at"),
    ).order_by("-created_at", "-pk")


@staff_required
def image_usage_report(request):
    query = request.GET.get("q", "").strip()[:100]
    sort = request.GET.get("sort", "total")
    rows = customer_usage_rows()
    if query:
        rows = rows.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(phone__icontains=query) | Q(username__icontains=query))
    rows = rows.order_by("-image_today" if sort == "today" else "-image_total", "-created_at")
    totals = CustomerImageUsage.objects.filter(user__is_staff=False).aggregate(total=Sum("count"), today=Sum("count", filter=Q(day=usage_day())))
    return render(request, "controlpanel/image_usage.html", {"page_obj": page(request, rows), "query": query, "sort": sort, "total_uploads": totals["total"] or 0, "today_uploads": totals["today"] or 0, "usage_date": usage_day()})


@staff_required
def customers(request):
    query = request.GET.get("q", "").strip()[:100]
    names = {"first_key": Lower(Trim("first_name")), "last_key": Lower(Trim("last_name"))}
    peers = Customer.objects.filter(is_staff=False).alias(**names).filter(
        first_key=OuterRef("first_key"), last_key=OuterRef("last_key"),
    ).exclude(pk=OuterRef("pk")).exclude(phone=OuterRef("phone")).exclude(first_key="").exclude(last_key="")
    rows = customer_usage_rows().alias(**names).annotate(possible_duplicate=Exists(peers))
    if query:
        rows = rows.filter(Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(username__icontains=query) | Q(phone__icontains=query))
    return render(request, "controlpanel/customers.html", {"page_obj": page(request, rows), "query": query})


@staff_required
def customer_detail(request, profile_id):
    customer = get_object_or_404(Customer, pk=profile_id, is_staff=False)
    orders = Q(user=customer)
    if customer.phone and not Customer.objects.filter(phone=customer.phone).exclude(pk=customer.pk).exists():
        orders |= Q(user__isnull=True, phone=customer.phone)
    return render(request, "controlpanel/customer_detail.html", {
        "customer": customer, "page_obj": page(request, Order.objects.filter(orders).order_by("-created_at", "-pk")),
    })


@staff_required
def products(request):
    query = request.GET.get("q", "").strip()[:120]
    visibility = request.GET.get("visibility", "visible")
    rows = Product.objects.all()
    if visibility == "hidden":
        rows = rows.filter(is_active=True, is_visible=False)
    elif visibility == "visible":
        rows = rows.filter(is_active=True, is_visible=True)
    elif visibility == "inactive":
        rows = rows.filter(is_active=False)
    elif visibility != "all":
        visibility = "visible"
        rows = rows.filter(is_active=True, is_visible=True)
    if query:
        rows = search_products(query, queryset=rows)
    return render(request, "controlpanel/products.html", {"page_obj": page(request, rows), "query": query,
                   "visibility": visibility, "inventory": catalog_counts()})


@staff_required
def orders(request):
    query = request.GET.get("q", "").strip()[:100]
    search_by = request.GET.get("by", "all")
    if search_by not in {"name", "phone", "invoice"}:
        search_by = "all"
    status = request.GET.get("status", "")
    rows = Order.objects.all()
    if query:
        if search_by == "name":
            rows = rows.filter(Q(customer_name__icontains=query) | Q(company_name__icontains=query))
        elif search_by == "phone":
            rows = rows.filter(phone__icontains=query)
        elif search_by == "invoice":
            rows = rows.filter(order_number__icontains=query)
        else:
            rows = rows.filter(
                Q(order_number__icontains=query) | Q(customer_name__icontains=query) |
                Q(company_name__icontains=query) | Q(phone__icontains=query)
            )
    if status in {key for key, _ in Order.STATUS_CHOICES}:
        rows = rows.filter(status=status)
    sort_fields = {"name": ("customer_name", "-created_at"), "phone": ("phone", "-created_at"), "invoice": ("order_number",)}
    ordering = (*sort_fields.get(search_by, ("-created_at",)), "-pk")
    totals = rows.aggregate(total=Sum("total", default=0), count=Count("pk"))
    return render(request, "controlpanel/orders.html", {
        "page_obj": cursor_page(request, rows.annotate(item_count=Count("items")), ordering, 25, [query, search_by, status]),
        "query": query, "search_by": search_by,
        "status_filter": status, "statuses": Order.STATUS_CHOICES,
        "filtered_total": totals["total"], "order_count": totals["count"],
    })


@staff_required
def order_invoice(request, order_id):
    order = get_object_or_404(Order.objects.prefetch_related("items"), pk=order_id)
    from store.accounts.views import _invoice_pdf_response
    return _invoice_pdf_response(order, request, internal=True)


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def order_detail(request, order_id):
    order = get_object_or_404(Order.objects.select_related("administration"), pk=order_id)
    administration = getattr(order, "administration", None)
    editing_administration = request.method == "POST" and request.POST.get("action") == "administration"
    administration_form = OrderAdministrationForm(
        request.POST if editing_administration else None, instance=administration,
        initial={"province": order.province, "city": order.city},
    )
    if editing_administration and administration_form.is_valid():
        with transaction.atomic():
            fields = administration_form.cleaned_data.copy()
            Order.objects.filter(pk=order.pk).update(province=fields.pop("province"), city=fields.pop("city"))
            OrderAdministration.objects.update_or_create(order=order, defaults=fields)
        messages.success(request, "اطلاعات پرداخت و ارسال ذخیره شد.")
        return redirect(reverse("controlpanel:order-detail", args=[order_id]) + "#order-administration")
    if request.method == "POST" and not editing_administration:
        data = request.POST
        if data.get("action") == "remove":
            data = data.copy()
            data.pop("quantity", None)
        form = OrderItemEditForm(data)
        if form.is_valid():
            try:
                edit_order_item(order, **form.cleaned_data)
            except ValidationError as error:
                messages.error(request, error.messages[0])
            else:
                messages.success(request, "اقلام و مبلغ کل سفارش به‌روز شد.")
                return redirect(reverse("controlpanel:order-detail", args=[order_id]) + "#order-items")
        else:
            messages.error(request, next(iter(form.errors.values()))[0])
        return redirect("controlpanel:order-detail", order_id=order_id)

    product_query = request.GET.get("product_q", "").strip()[:100]
    products = None
    if product_query:
        matching = Product.objects.filter(is_active=True).filter(
            Q(name__icontains=product_query) | Q(chortke_code__icontains=product_query) |
            Q(source_code__icontains=product_query) | Q(barcode__icontains=product_query)
        ).order_by("name", "pk")
        products = Paginator(matching, 25).get_page(request.GET.get("product_page"))
    return render(request, "controlpanel/order_detail.html", {
        "order": order,
        "items": order.items.order_by("pk"),
        "statuses": Order.STATUS_CHOICES,
        "product_query": product_query,
        "product_page": products,
        "administration": administration,
        "administration_form": administration_form,
    })


@staff_required
@require_POST
def customer_approval(request, profile_id):
    profile = get_object_or_404(Customer, pk=profile_id, is_staff=False)
    profile.is_approved = request.POST.get("approved") == "1"
    profile.save(update_fields=["is_approved"])
    messages.success(request, "وضعیت دسترسی مشتری ذخیره شد.")
    return redirect("controlpanel:customers")


@staff_required
@require_POST
def order_status(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    status = request.POST.get("status")
    if status in {key for key, _ in Order.STATUS_CHOICES}:
        order.status = status
        order.save(update_fields=["status"])
        messages.success(request, "وضعیت سفارش تغییر کرد.")
    else:
        messages.error(request, "وضعیت انتخاب‌شده معتبر نیست.")
    if request.POST.get("return_to") == "detail":
        return redirect("controlpanel:order-detail", order_id=order.pk)
    query = QueryDict(request.POST.get("return_query", "")).urlencode()
    return redirect(reverse("controlpanel:orders") + (f"?{query}" if query else ""))


@staff_required
@require_POST
def sync(request):
    import subprocess, sys
    from django.conf import settings
    from django.http import JsonResponse
    from django.db import transaction
    from datetime import timedelta
    with transaction.atomic():
        # Serialise panel starts on the singleton configuration row.
        SiteConfiguration.current()
        SiteConfiguration.objects.filter(pk=1).update(updated_at=timezone.now())
        cutoff = timezone.now() - timedelta(minutes=30)
        SyncRun.objects.filter(status="running", started_at__lt=cutoff).update(status="failed", message="کار قبلی متوقف شده است؛ دوباره تلاش کنید.", finished_at=timezone.now())
        run = SyncRun.objects.filter(status="running").first()
        if run is None:
            run = SyncRun.objects.create(status="running", stage="شروع همگام‌سازی")
            def launch_worker(run_id=run.pk):
                try:
                    subprocess.Popen([sys.executable, str(settings.BASE_DIR / "manage.py"), "run_catalog_sync", str(run_id)], cwd=settings.BASE_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
                except Exception:
                    SyncRun.objects.filter(pk=run_id).update(status="failed", message="فرایند همگام‌سازی شروع نشد؛ دسترسی اجرای پایتون را بررسی کنید.", finished_at=timezone.now())
            transaction.on_commit(launch_worker)
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"id": run.pk, "status_url": reverse("controlpanel:sync-status", args=[run.pk])})
    return redirect("controlpanel:sync-report")


@staff_required
def sync_status(request, run_id):
    from django.http import JsonResponse
    run = get_object_or_404(SyncRun, pk=run_id)
    response = JsonResponse({"id": run.pk, "status": run.status, "progress": run.progress, "stage": run.stage, "message": run.message, "image_errors": run.image_errors, "saved_count": run.saved_count,
                             "image_fallbacks": run.image_fallbacks, "catalog_summary": run.catalog_summary, "search_index": run.search_index})
    response["Cache-Control"] = "private, no-cache"
    return response


@staff_required
def sync_report(request):
    return render(request, "controlpanel/sync_report.html", {
        "page_obj": cursor_page(request, SyncRun.objects.all(), ("-started_at", "-pk"), 5, []),
        "inventory": catalog_counts(), "current_search": cache.get_or_set("panel-search-status:v1", index_status, 60),
    })


@staff_required
def site_settings(request):
    config = SiteConfiguration.current()
    form = SiteConfigurationForm(request.POST or None, request.FILES or None, instance=config)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات فروشگاه ذخیره شد.")
        return redirect("controlpanel:site-settings")
    return render(request, "controlpanel/site_settings.html", {"form": form, "site_config": config, "ai_key_configured": bool(config.ai_api_key_encrypted)})


@staff_required
@require_POST
def toggle_product_visibility(request, product_id):
    from store.storefront.cache import bump_catalog_cache_version
    product = get_object_or_404(Product, pk=product_id)
    product.is_visible = not product.is_visible
    product.save(update_fields=["is_visible"])
    bump_catalog_cache_version()
    state = "نمایش داده می‌شود" if product.is_visible else "از سایت پنهان شد"
    messages.success(request, f"{product.name} اکنون {state}.")
    return redirect(request.POST.get("next") or "controlpanel:products")


@staff_required
def customer_debt(request, profile_id):
    profile = get_object_or_404(Customer, pk=profile_id, is_staff=False)
    form = CustomerDebtForm(request.POST if request.method == "POST" else None, initial={"debt": profile.debt})
    if request.method == "POST" and form.is_valid():
        profile.debt = form.cleaned_data["debt"]
        profile.debt_updated_at = timezone.now()
        profile.save(update_fields=["debt", "debt_updated_at"])
        messages.success(request, "مانده بدهی مشتری ذخیره شد.")
        return redirect("controlpanel:customers")
    return render(request, "controlpanel/customer_debt.html", {"form": form, "customer": profile})


@staff_required
def ai_analysis(request):
    conversations = ChatConversation.objects.filter(messages__isnull=False).select_related("user").distinct().order_by("-updated_at")[:100]
    return render(request, "controlpanel/ai_analysis.html", {"site_config": SiteConfiguration.current(), "conversations": conversations, "conversation_context": request.GET.get("conversation", "")})


@staff_required
@require_POST
def clear_ai_cache(request):
    from store.ai.cache import clear_ai_response_caches
    clear_ai_response_caches()
    messages.success(request, "کش پاسخ‌های هوش مصنوعی پاک شد؛ اطلاعات سایت و گفتگوها دست‌نخورده ماندند.")
    return redirect("controlpanel:ai-analysis")


@staff_required
def customer_ai_chats(request):
    rows = ChatConversation.objects.filter(messages__isnull=False).select_related("user").distinct().order_by("-updated_at")
    selected = None
    selected_id = request.GET.get("conversation")
    if selected_id:
        selected = get_object_or_404(ChatConversation.objects.select_related("user"), pk=selected_id)
    page_obj = page(request, rows)
    chat_messages = list(selected.messages.order_by("-created_at", "-pk").values("role", "content", "created_at")[:80]) if selected else []
    chat_messages.reverse()
    return render(request, "controlpanel/ai_customer_chats.html", {"page_obj": page_obj, "selected": selected, "chat_messages": chat_messages})


@staff_required
@require_POST
def delete_customer_ai_chat(request, conversation_id):
    conversation = get_object_or_404(ChatConversation, pk=conversation_id)
    conversation.delete()
    messages.success(request, "گفت‌وگوی مشتری و پیام‌های آن حذف شد.")
    return redirect("controlpanel:ai-customer-chats")


@staff_required
@require_POST
def delete_all_customer_chats(request):
    if request.POST.get("confirmation") == "DELETE":
        count = ChatConversation.objects.count()
        ChatConversation.objects.all().delete()
        from store.ai.cache import clear_ai_response_caches
        clear_ai_response_caches()
        messages.success(request, f"{count} گفتگو و پیام‌هایشان حذف شدند. آمار مصرف تصاویر حفظ شد.")
    return redirect("controlpanel:ai-customer-chats")


@staff_required
def product_description(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    if request.method == "POST":
        if request.POST.get("action") == "generate":
            from .content_services import generate_description
            from django.http import JsonResponse
            try:
                draft = generate_description(product)
                request.session["product-description-sources:"+str(product.pk)] = draft["sources"]
                return JsonResponse(draft)
            except Exception:
                return JsonResponse({"error": "ساخت توضیحات فعلاً انجام نشد. کلید و اتصال سرویس را بررسی کنید."}, status=503)
        text = request.POST.get("description", "").strip()
        if len(text) > 6000:
            messages.error(request, "توضیحات حداکثر ۶۰۰۰ حرف باشد.")
        else:
            product.description_override = text
            product.description_sources = request.session.get("product-description-sources:"+str(product.pk), product.description_sources)
            product.save(update_fields=["description_override", "description_sources", "synced_at"])
            from store.storefront.cache import bump_catalog_cache_version
            bump_catalog_cache_version()
            messages.success(request, "توضیحات ذخیره شد.")
            return redirect("controlpanel:products")
    return render(request, "controlpanel/product_description.html", {"product": product})


@staff_required
def daily_stories(request):
    from .models import DailyStorySelection
    from .content_services import daily_story_products
    return render(request, "controlpanel/daily_stories.html", {"products": daily_story_products(), "shop": SiteConfiguration.current(), "today": timezone.localdate()})


@staff_required
def product_image(request, product_id):
    from django.http import JsonResponse
    from django.db import transaction
    from .forms import ProductImageForm
    from store.storefront.cache import bump_catalog_cache_version

    product = get_object_or_404(Product, pk=product_id)
    form = ProductImageForm(request.POST or None, request.FILES or None)
    wants_json = request.headers.get("Accept") == "application/json"
    if request.method == "POST" and wants_json and not form.is_valid():
        return JsonResponse({"ok": False, "error": str(form.errors.get("image", ["عکس نامعتبر است."])[0])}, status=400)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            product = Product.objects.select_for_update().get(pk=product_id)
            old_name = product.custom_image.name
            storage = product.custom_image.storage
            product.custom_image = form.cleaned_data["image"]
            product.save(update_fields=["custom_image"])
            if old_name and old_name != product.custom_image.name and old_name.startswith("product-images/custom/"):
                transaction.on_commit(lambda name=old_name: storage.delete(name))
            transaction.on_commit(bump_catalog_cache_version)
        if wants_json:
            return JsonResponse({"ok": True, "image_url": product.display_image_url})
        messages.success(request, "عکس با فرمت WebP ذخیره شد و در سایت نمایش داده می‌شود.")
        return redirect("controlpanel:product-image", product_id=product.pk)
    return render(request, "controlpanel/product_image.html", {"product": product, "form": form})


@require_POST
@csrf_exempt
def product_image_api(request, product_id):
    """Token-only multipart API for automated product image uploads."""
    import secrets
    from django.conf import settings
    from django.http import JsonResponse

    configured_token = settings.SBZ_IMAGE_UPLOAD_TOKEN
    authorization = request.headers.get("Authorization", "")
    supplied_token = authorization[7:].strip() if authorization.startswith("Bearer ") else ""
    if not configured_token or not secrets.compare_digest(supplied_token, configured_token):
        return JsonResponse({"ok": False, "error": "توکن دسترسی نامعتبر است.", "message": "توکن دسترسی نامعتبر است."}, status=403)

    product = Product.objects.filter(pk=product_id).first()
    if product is None:
        return JsonResponse({"ok": False, "error": "کالا پیدا نشد.", "message": "کالا پیدا نشد."}, status=404)

    from django.db import transaction
    from .forms import ProductImageForm
    from store.storefront.cache import bump_catalog_cache_version

    if "image" not in request.FILES:
        error = "فایل عکس در فیلد image ارسال نشده است."
        return JsonResponse({"ok": False, "error": error, "message": error}, status=400)
    form = ProductImageForm(files=request.FILES)
    if not form.is_valid():
        error = next(iter(form.errors.get("image", [])), "فایل عکس نامعتبر است.")
        return JsonResponse({"ok": False, "error": str(error), "message": str(error)}, status=400)

    with transaction.atomic():
        product = Product.objects.select_for_update().get(pk=product_id)
        old_name = product.custom_image.name
        storage = product.custom_image.storage
        product.custom_image = form.cleaned_data["image"]
        product.save(update_fields=["custom_image"])
        image_url = product.custom_image.url
        if old_name and old_name != product.custom_image.name and old_name.startswith("product-images/custom/"):
            transaction.on_commit(lambda name=old_name: storage.delete(name))
        transaction.on_commit(bump_catalog_cache_version)

    return JsonResponse({"ok": True, "product_id": product.pk, "image_url": image_url}, status=200)


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def ai_settings(request):
    from django.conf import settings
    from store.ai.client import get_models
    from store.ai.protocol import complete, AIServiceError
    config = SiteConfiguration.current()
    action = request.POST.get("action", "save")
    form = AISettingsForm(request.POST if request.method == "POST" and action == "save" else None, instance=config)
    provider_models = []
    diagnostic = ""
    if request.method == "POST":
        if action == "save" and form.is_valid():
            form.save()
            messages.success(request, "تنظیمات هوش مصنوعی ذخیره شد؛ درخواست‌های جدید از تنظیمات تازه استفاده می‌کنند.")
            return redirect("controlpanel:ai-settings")
        if action in {"check", "models"}:
            try:
                if action == "models":
                    provider_models = get_models(config)
                    diagnostic = f"{len(provider_models)} شناسه مدل از سرویس دریافت شد. مدل دلخواه را در کادر مدل انتخاب و ذخیره کنید."
                else:
                    answer = complete(config, [{"role": "user", "content": "فقط بنویس: اتصال برقرار است"}], timeout=(5, 25))
                    diagnostic = "اتصال و پاسخ مدل موفق بود: " + answer[:160]
            except (AIServiceError, ValueError) as exc:
                messages.error(request, str(exc) if isinstance(exc, AIServiceError) else "پاسخ معتبر از سرویس دریافت نشد.")
    response = render(request, "controlpanel/ai_settings.html", {
        "form": form, "provider_models": provider_models, "diagnostic": diagnostic,
        "main_fields": [form[n] for n in ("ai_base_url", "ai_model", "ai_chat_endpoint", "ai_api_format")],
        "advanced_fields": [form[n] for n in ("ai_system_role", "ai_vision_model", "ai_embedding_endpoint", "ai_research_endpoint", "ai_research_model")],
        "active_base": config.ai_base_url or settings.GAPGPT_API_BASE_URL,
        "key_configured": bool(config.ai_api_key_encrypted), "provider": "ai",
    })
    response["Cache-Control"] = "private, no-store"
    return response


@staff_required
@require_http_methods(["GET", "HEAD", "POST"])
def chortke_settings(request):
    from django.conf import settings
    config = SiteConfiguration.current()
    form = ChortkeSettingsForm(request.POST if request.method == "POST" else None, instance=config)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تنظیمات چرتکه ذخیره شد؛ همگام‌سازی بعدی از این تنظیمات استفاده می‌کند.")
        return redirect("controlpanel:chortke-settings")
    database_key = bool(config.chortke_api_key_encrypted)
    response = render(request, "controlpanel/chortke_settings.html", {
        "form": form, "active_base": config.chortke_base_url or settings.CHORTKE_API_BASE_URL,
        "active_endpoint": config.chortke_products_endpoint,
        "key_configured": database_key or bool(settings.CHORTKE_ACCESS_TOKEN),
        "key_source": "تنظیمات پنل (رمز‌شده)" if database_key else "فایل محیطی سرور" if settings.CHORTKE_ACCESS_TOKEN else "ثبت نشده",
        "provider": "chortke",
    })
    response["Cache-Control"] = "private, no-store"
    return response


@staff_required
@require_POST
def reveal_integration_secret(request, provider):
    from django.conf import settings
    from django.http import JsonResponse
    config = SiteConfiguration.current()
    if provider == "ai":
        secret = config.get_ai_api_key()
    elif provider == "chortke":
        secret = config.get_chortke_api_key() or settings.CHORTKE_ACCESS_TOKEN
    else:
        return JsonResponse({"error": "سرویس نامعتبر است."}, status=404)
    response = JsonResponse({"secret": secret})
    response["Cache-Control"] = "private, no-store, max-age=0"
    response["Pragma"] = "no-cache"
    return response

from django.db import models
from django.core.validators import MinValueValidator

DEFAULT_PRICE_NOTICE = "قیمت قطعی نیست و ممکن است تغییر کند."


class SiteConfiguration(models.Model):
    hide_prices = models.BooleanField("نمایش تماس بگیرید به جای قیمت‌ها", default=False, help_text="قیمت‌ها برای همه پنهان می‌شوند؛ ثبت سفارش مشتریان تأییدشده فعال می‌ماند. با برداشتن تیک، قیمت‌ها دوباره نمایش داده می‌شوند.")
    show_price_notice = models.BooleanField("نمایش یادداشت زیر قیمت کالا", default=False)
    price_notice_text = models.CharField(
        "متن یادداشت قیمت", max_length=200, blank=True, default=DEFAULT_PRICE_NOTICE,
        help_text="اگر متن را خالی بگذارید، متن پیش‌فرض نمایش داده می‌شود.",
    )
    intro_video = models.FileField(upload_to="site/videos/", blank=True)
    shop_name = models.CharField(max_length=160, default="لوازم یدکی سبزی", verbose_name="نام فروشگاه")
    contact_phone = models.CharField(max_length=40, blank=True, verbose_name="شماره تماس")
    contact_mobile = models.CharField(max_length=40, blank=True, verbose_name="موبایل فروشگاه")
    contact_address = models.TextField(max_length=800, default="شوشتر، کوی نیرو، روبه‌روی اداره آب و فاضلاب", verbose_name="آدرس فروشگاه")
    contact_email = models.EmailField(blank=True, verbose_name="ایمیل فروشگاه")
    business_hours = models.CharField(max_length=200, blank=True, verbose_name="ساعات کاری")
    map_url = models.URLField(blank=True, verbose_name="لینک موقعیت روی نقشه")
    ai_api_key_encrypted = models.TextField(blank=True, default="", editable=False)
    chortke_api_key_encrypted = models.TextField(blank=True, default="", editable=False)
    ai_base_url = models.URLField("آدرس پایه سرویس هوش مصنوعی", blank=True, max_length=500)
    ai_chat_endpoint = models.CharField("مسیر API چت", max_length=200, default="/chat/completions")
    ai_api_format = models.CharField("قالب API چت", max_length=30, default="chat_completions", choices=(("chat_completions", "Chat Completions"), ("responses", "Responses")))
    ai_system_role = models.CharField("نحوه ارسال دستور راهنما", max_length=20, default="auto", choices=(("auto", "خودکار بر اساس مدل"), ("system", "System"), ("developer", "Developer"), ("user", "همراه پیام کاربر")))
    ai_vision_model = models.CharField("مدل خواندن تصویر فاکتور", max_length=150, default="gpt-6-luna")
    ai_embedding_endpoint = models.CharField("مسیر بردارسازی", max_length=200, default="/embeddings")
    ai_research_endpoint = models.CharField("مسیر جست‌وجوی وب (Responses)", max_length=200, default="/responses")
    ai_research_model = models.CharField("مدل جست‌وجوی وب", max_length=150, blank=True)
    chortke_base_url = models.URLField("آدرس پایه چرتکه", max_length=500, blank=True)
    chortke_products_endpoint = models.CharField("مسیر دریافت کالاهای چرتکه", max_length=200, default="/v2/products/list")
    ai_model = models.CharField(max_length=100, default="gpt-6-astra")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "تنظیمات سایت"
        verbose_name_plural = "تنظیمات سایت"

    def __str__(self):
        return "تنظیمات سایت"

    @property
    def price_notice(self):
        return (self.price_notice_text.strip() or DEFAULT_PRICE_NOTICE) if self.show_price_notice else ""

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]


    def set_ai_api_key(self, raw_key):
        import base64
        import hashlib
        from cryptography.fernet import Fernet
        from django.conf import settings
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
        self.ai_api_key_encrypted = Fernet(key).encrypt(raw_key.encode("utf-8")).decode("ascii")

    def get_ai_api_key(self):
        if not self.ai_api_key_encrypted:
            return ""
        import base64
        import hashlib
        from cryptography.fernet import Fernet, InvalidToken
        from django.conf import settings
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
        try:
            return Fernet(key).decrypt(self.ai_api_key_encrypted.encode("ascii")).decode("utf-8")
        except InvalidToken:
            return ""

    def set_chortke_api_key(self, raw_key):
        self.chortke_api_key_encrypted = self._encrypt_secret(raw_key)

    def get_chortke_api_key(self):
        return self._decrypt_secret(self.chortke_api_key_encrypted)

    @staticmethod
    def _encrypt_secret(raw_key):
        import base64, hashlib
        from cryptography.fernet import Fernet
        from django.conf import settings
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
        return Fernet(key).encrypt(raw_key.encode("utf-8")).decode("ascii")

    @staticmethod
    def _decrypt_secret(encrypted):
        if not encrypted:
            return ""
        import base64, hashlib
        from cryptography.fernet import Fernet, InvalidToken
        from django.conf import settings
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest())
        try:
            return Fernet(key).decrypt(encrypted.encode("ascii")).decode("utf-8")
        except InvalidToken:
            return ""


class DailyStorySelection(models.Model):
    day = models.DateField(unique=True)
    product_ids = models.JSONField(default=list)


class Announcement(models.Model):
    title = models.CharField("عنوان", max_length=160)
    body = models.TextField("متن اطلاعیه", max_length=3000)
    is_active = models.BooleanField("نمایش در سایت", default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-pk")
        verbose_name = "اطلاعیه"
        verbose_name_plural = "اطلاعیه‌ها"

    def __str__(self):
        return self.title


class OrderAdministration(models.Model):
    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="administration")
    payment_method = models.CharField("روش پرداخت", max_length=80, blank=True)
    payment_status = models.CharField("وضعیت پرداخت", max_length=16, blank=True, choices=[
        ("unpaid", "پرداخت نشده"), ("partial", "پرداخت بخشی"), ("paid", "پرداخت شده"),
        ("refunded", "برگشت داده شده"),
    ])
    shipping_method = models.CharField("روش ارسال", max_length=80, blank=True)
    tracking_code = models.CharField("کد رهگیری", max_length=100, blank=True)


class Employee(models.Model):
    name = models.CharField("نام و نام خانوادگی", max_length=120)
    phone = models.CharField("موبایل", max_length=24)

    class Meta:
        ordering = ("name", "pk")

    def __str__(self):
        return f"{self.name} · {self.phone}"


class EmployeePayment(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="payments", verbose_name="کارمند")
    amount = models.DecimalField("مبلغ (ریال)", max_digits=18, decimal_places=0, validators=[MinValueValidator(1)])
    paid_on = models.DateField("تاریخ پرداخت", db_index=True)
    kind = models.CharField("نوع پرداخت", max_length=12, choices=[
        ("salary", "حقوق"), ("advance", "مساعده"), ("bonus", "پاداش"), ("other", "سایر"),
    ])
    note = models.CharField("توضیح کوتاه", max_length=300, blank=True)

    class Meta:
        ordering = ("-paid_on", "-pk")
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name="employee_payment_positive")]


class BaleConfiguration(models.Model):
    token_encrypted = models.TextField(blank=True, editable=False)
    chat_id = models.CharField(max_length=32, blank=True)

    def set_token(self, token):
        self.token_encrypted = SiteConfiguration._encrypt_secret(token)

    def get_token(self):
        return SiteConfiguration._decrypt_secret(self.token_encrypted)

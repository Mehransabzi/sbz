from pathlib import Path
from django import forms
from .models import Announcement, SiteConfiguration


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ("title", "body", "is_active")
        widgets = {"body": forms.Textarea(attrs={"rows": 6})}


class SiteConfigurationForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = ("hide_prices", "show_price_notice", "price_notice_text", "shop_name", "contact_phone", "contact_mobile", "contact_address", "contact_email", "business_hours", "map_url", "intro_video")
        labels = {"intro_video": "ویدیوی معرفی فروشگاه"}
        widgets = {"intro_video": forms.ClearableFileInput(attrs={"accept": "video/mp4,video/webm,video/quicktime"})}

    def clean_intro_video(self):
        video = self.cleaned_data.get("intro_video")
        if not video or not hasattr(video, "name"):
            return video
        suffix = Path(video.name).suffix.lower()
        if suffix not in {".mp4", ".webm", ".mov"}:
            raise forms.ValidationError("فقط فایل ویدیویی MP4، WebM یا MOV قابل بارگذاری است.")
        if video.size > 250 * 1024 * 1024:
            raise forms.ValidationError("حجم ویدیو نباید بیشتر از ۲۵۰ مگابایت باشد.")
        return video


class CustomerDebtForm(forms.Form):
    debt = forms.DecimalField(label="کل مانده بدهی (ریال)", min_value=0, max_digits=18, decimal_places=0, widget=forms.TextInput(attrs={"inputmode": "numeric"}))


class ProductImageForm(forms.Form):
    image = forms.ImageField(
        label="انتخاب عکس کالا",
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp", "data-product-image-input": ""}),
    )

    def clean_image(self):
        from io import BytesIO
        import uuid
        import warnings
        from PIL import Image, ImageOps, UnidentifiedImageError
        from django.core.files.base import ContentFile

        upload = self.cleaned_data["image"]
        if upload.size > 12 * 1024 * 1024:
            raise forms.ValidationError("حجم عکس حداکثر ۱۲ مگابایت باشد.")
        try:
            upload.seek(0)
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(upload) as source:
                    if source.format not in {"JPEG", "PNG", "WEBP"}:
                        raise forms.ValidationError("عکس باید JPG، PNG یا WebP باشد.")
                    if source.width * source.height > 25_000_000:
                        raise forms.ValidationError("ابعاد عکس بیش از حد بزرگ است؛ عکس کوچک‌تری انتخاب کنید.")
                    image = ImageOps.exif_transpose(source)
                    image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
                    image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
                    output = BytesIO()
                    image.save(output, format="WEBP", quality=80, method=6)
            return ContentFile(output.getvalue(), name=uuid.uuid4().hex + ".webp")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise forms.ValidationError("عکس معتبر نیست؛ فایل دیگری انتخاب کنید.")


class ConnectionSettingsForm(forms.ModelForm):
    """Connection URLs never contain credentials; secrets use separate encrypted fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name.endswith(("base_url", "endpoint", "model")) or name.endswith("api_key"):
                field.widget.attrs.update({"dir": "ltr", "spellcheck": "false", "autocomplete": "new-password" if name.endswith("api_key") else "off"})

    def clean(self):
        from urllib.parse import urlsplit
        cleaned = super().clean()
        for name, value in list(cleaned.items()):
            if name.endswith("base_url") and value:
                parsed = urlsplit(value)
                if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
                    self.add_error(name, "آدرس HTTPS معتبر، بدون توکن، نام کاربری، query یا fragment وارد کنید.")
                else:
                    cleaned[name] = value.rstrip("/")
            if name.endswith("endpoint") and value:
                value = value.strip()
                if not value.startswith("/") or value.startswith("//") or any(c in value for c in ("?", "#", "\\", "\r", "\n", " ")) or "://" in value:
                    self.add_error(name, "مسیر باید با / شروع شود؛ فقط مسیر API و بدون آدرس دامنه یا توکن وارد کنید.")
                else:
                    cleaned[name] = value
        return cleaned


class AISettingsForm(ConnectionSettingsForm):
    ai_api_key = forms.CharField(label="کلید API جدید", required=False, strip=True, max_length=2000, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}), help_text="برای نگه‌داشتن کلید فعلی خالی بگذارید. کلید باید متعلق به همین آدرس سرویس باشد.")

    class Meta:
        model = SiteConfiguration
        fields = ("ai_base_url", "ai_model", "ai_chat_endpoint", "ai_api_format", "ai_system_role", "ai_vision_model", "ai_embedding_endpoint", "ai_research_endpoint", "ai_research_model")
        labels = {"ai_model": "شناسه دقیق مدل چت"}
        help_texts = {"ai_base_url": "برای نمونه https://api.gapgpt.app/v1؛ خالی یعنی آدرس پیش‌فرض سرور.", "ai_model": "شناسه را دقیقاً مطابق فهرست مدل‌های سرویس وارد کنید؛ تغییر مدل چت، مدل تصویر را تغییر نمی‌دهد.", "ai_api_format": "قالب باید با مسیر API انتخابی سازگار باشد.", "ai_chat_endpoint": "Chat Completions: /chat/completions — Responses: /responses", "ai_vision_model": "مدلی انتخاب کنید که ورودی تصویر را پشتیبانی کند.", "ai_research_model": "برای جست‌وجوی واقعی وب باید مدل از ابزار web_search پشتیبانی کند؛ خالی یعنی مدل چت."}
        widgets = {"ai_base_url": forms.URLInput(attrs={"dir": "ltr"}), "ai_model": forms.TextInput(attrs={"dir": "ltr", "list": "provider-models"})}

    def clean(self):
        cleaned = super().clean()
        base = cleaned.get("ai_base_url", "")
        for suffix, api_format in (("/chat/completions", "chat_completions"), ("/responses", "responses")):
            if base.endswith(suffix):
                cleaned["ai_base_url"] = base[:-len(suffix)]
                cleaned["ai_chat_endpoint"] = suffix
                cleaned["ai_api_format"] = api_format
        endpoint = cleaned.get("ai_chat_endpoint")
        api_format = cleaned.get("ai_api_format")
        if endpoint in {"/chat/completions", "/responses"}:
            cleaned["ai_chat_endpoint"] = "/responses" if api_format == "responses" else "/chat/completions"
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get("ai_api_key"):
            instance.set_ai_api_key(self.cleaned_data["ai_api_key"])
        if commit:
            instance.save()
        return instance


class ChortkeSettingsForm(ConnectionSettingsForm):
    chortke_api_key = forms.CharField(label="توکن دسترسی جدید چرتکه (Bearer)", required=False, strip=True, max_length=4000, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}), help_text="فقط مقدار توکن را وارد کنید. خالی یعنی نگه‌داشتن توکن فعلی؛ مقدار پنل بر توکن فایل محیطی اولویت دارد.")

    class Meta:
        model = SiteConfiguration
        fields = ("chortke_base_url", "chortke_products_endpoint")
        widgets = {"chortke_base_url": forms.URLInput(attrs={"dir": "ltr"}), "chortke_products_endpoint": forms.TextInput(attrs={"dir": "ltr"})}
        help_texts = {"chortke_base_url": "خالی یعنی آدرس پیش‌فرض سرور؛ معمولاً https://api.chortke.app", "chortke_products_endpoint": "مسیر API با خروجی products و paginate؛ معمولاً /v2/products/list"}

    def clean_chortke_api_key(self):
        value = self.cleaned_data.get("chortke_api_key", "").strip()
        return value[7:].strip() if value.lower().startswith("bearer ") else value

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get("chortke_api_key"):
            instance.set_chortke_api_key(self.cleaned_data["chortke_api_key"])
        if commit:
            instance.save()
        return instance

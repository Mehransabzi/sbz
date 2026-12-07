# آزمون محلی پنل مدیریت

این تغییرات در مسیر `/panel/` هستند. مهاجرت فقط جدول‌های جدید می‌سازد و داده‌های قبلی را بازنویسی نمی‌کند. روی پایگاه داده محلی یا آزمایشی این فرمان‌ها را اجرا کنید:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

1. با مدیر وارد `/panel/` شوید. در عرض موبایل، «بخش‌های مدیریت» را باز و بسته کنید. در داشبورد، «مدیریت سفارش‌ها» باید به فهرست سفارش‌ها برود. فروش بر اساس سفارش‌های تأییدشده و ارسال‌شده محاسبه می‌شود؛ جمع ثبت‌شده همه وضعیت‌ها را شامل می‌شود.
2. یک سفارش آزمایشی را باز کنید و کالا اضافه کنید، تعداد را عوض کنید و یک قلم را حذف کنید. جمع سفارش باید بعد از هر ذخیره درست باشد. اطلاعات پرداخت، ارسال و شهر را در «پرداخت و ارسال» وارد کنید. در فهرست، جمع تمام نتایج فیلتر را بررسی کنید، حتی اگر نتایج چند صفحه باشند.
3. در مشتریان، نام مشتری را بزنید و بدهی ثبت‌شده و سفارش‌هایش را ببینید. دو حساب با نام و نام خانوادگی یکسان و موبایل متفاوت باید علامت هم‌نام داشته باشند. بدهی واردنشده به‌عنوان صفرِ ثبت‌شده همراه با توضیح نشان داده می‌شود؛ بدهی از روی سفارش‌ها حدس زده نمی‌شود.
4. با حساب مدیر کل (Django superuser)، در «پرداختی کارکنان» یک کارمند و یک پرداخت ثبت کنید. جمع فرد و جمع کل، فیلتر ماه شمسی، ویرایش و حذف را بررسی کنید. کاربر عادی پنل نباید به صفحه دسترسی داشته باشد.
5. در «تنظیمات سایت ← تنظیمات بات بله»، توکن بات و شناسه یک چت آزمایشی را وارد کنید. «ارسال پیام آزمایشی» را بزنید. یک سفارش آزمایشی ثبت کنید و کد سفارش، نام، موبایل و مبلغ پیام را بررسی کنید. توکن در فرم دوباره نمایش داده نمی‌شود؛ خالی‌کردن شناسه چت ارسال خودکار را غیرفعال می‌کند.
6. صفحه دوم «گزارش همگام‌سازی» را در صورت وجود بیش از پنج نوبت باز کنید. خطاهای تصویر در بخش بازشونده‌اند. در «گفت‌وگوهای مشتریان»، یک گفت‌وگو را باز کنید و تاریخ شمسی و عرض مناسب متن را بررسی کنید.

آزمون خودکار با پایگاه داده موقت و بدون ارسال واقعی به بله:

```powershell
.\.venv\Scripts\python.exe -X utf8 manage.py test store.controlpanel store.storefront store.catalog store.integrations.chortke --noinput
```

فایل‌های این تغییر، همگی زیر `store/controlpanel/`:

- ظاهر: `static/controlpanel/liquid-glass.css` و `static/controlpanel/admin-theme.js`.
- منطق: `views.py`، `urls.py`، `models.py`، `apps.py`، `management_forms.py`، `management_views.py`، `bale.py`، `calendar.py` و `templatetags/panel_dates.py`.
- قالب‌ها: `base.html`، `dashboard.html`، `orders.html`، `order_detail.html`، `order_summary_table.html`، `customers.html`، `customer_detail.html`، `employee_payments.html`، `bale_settings.html`، `site_settings.html`، `sync_report.html`، `pagination.html`، `ai_customer_chats.html`، `ai_analysis.html`، `daily_stories.html` و `image_usage.html` در `templates/controlpanel/`.
- مهاجرت: `migrations/0012_management_features.py`؛ آزمون: `test_management_features.py`.

# بررسی سرعت نسخهٔ محلی

این اعداد زمان پردازش درخواست در Django با Test Client، ۷۷۹ کالا و کش حافظه در فرایند آزمون‌اند. زمان رندر مرورگر، اینترنت و سایت عمومی در آن‌ها نیست. ستون تکرار، میانهٔ ده درخواست بعد از اولین درخواست است.

| مسیر | اولین درخواست، قبل ← بعد (ms) | درخواست تکراری، قبل ← بعد (ms) |
|---|---:|---:|
| خانه | 53.54 ← 55.31 | 5.47 ← 0.91 |
| کاتالوگ | 38.02 ← 50.51 | 19.51 ← 0.96 |
| جست‌وجوی «لنت ترمز» | 2401.60 ← 32.94 | 11.82 ← 1.00 |
| API پیشنهاد | 80.57 ← 93.01 | 10.46 ← 0.90 |
| جزئیات محصول | 6.51 ← 8.18 | 4.32 ← 1.68 |
| داشبورد | 18.35 ← 23.86 | 8.09 ← 6.29 |
| سفارش‌ها | 9.60 ← 10.45 | 6.54 ← 5.90 |
| گزارش همگام‌سازی | 118.92 ← 127.75 | 240.85 ← 7.59 |

برای آزمون با دیتابیس محلی/آزمایشی:

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py build_mobile_images
.\.venv\Scripts\python.exe manage.py warm_panel_stats
.\.venv\Scripts\python.exe -X utf8 manage.py shell -c "exec(open('deployment/benchmark_store.py').read())"
.\.venv\Scripts\python.exe manage.py runserver
```

- در Network مرورگر بررسی کنید ابتدا پوستر دیده می‌شود و فایل ویدیو هنگام پخش دریافت می‌شود. نسخهٔ فشرده با پیش‌فرض محلی ۲٬۰۸۸٬۹۰۵ بایتی ساخته شده و ۳۰۱٬۸۳۵ بایت است. ویدیوی سفارشی مدیر جایگزین نمی‌شود.
- در عرض موبایل مقدار `currentSrc` لوگو و محصولات دارای نسخهٔ کوچک را بررسی کنید. ساخت نسخهٔ کوچک برای عکس‌های محلی جدید با اجرای دوبارهٔ `build_mobile_images` انجام می‌شود؛ برای فایل‌های بیرونی، تصویر اصلی حفظ می‌شود.
- به صورت مهمان کاتالوگ و پیشنهادها را باز کنید؛ پاسخ `ETag` دارد و با `If-None-Match` یکسان، ۳۰۴ می‌دهد. صفحات دارای نشست و پاسخ‌های دارای کوکی یا توکن فرم وارد کش مهمان نمی‌شوند.
- عبارت «لنت ترمز» را جست‌وجو کنید. در پنل، فیلتر سفارش‌ها و دکمه‌های قبل/بعد سفارش‌ها و گزارش را بررسی کنید. فرمان `warm_panel_stats` آمار را از قبل ذخیره می‌کند؛ آمار با سیاست تازگی دو دقیقه‌ای نگهداری می‌شود.
- برای مقایسهٔ LCP و CLS، هر دو نسخه را جداگانه در Chrome DevTools با viewport و throttling یکسان، یک‌بار با کش سرد و یک‌بار با کش گرم اندازه بگیرید.

فایل‌های این تغییر:

- تنظیم کش: `config/settings.py`، `store/storefront/response_cache.py` و `store/storefront/views.py`.
- جست‌وجو: `store/catalog/search/fulltext.py`، `engine.py` و `normalization.py` در همان پوشه، `store/catalog/migrations/0010_product_search_fts.py` و `store/catalog/tests.py`.
- مدیریت: `store/controlpanel/views.py`، `cursors.py`، `management/commands/warm_panel_stats.py`، قالب‌های `orders.html`، `sync_report.html` و `cursor_pagination.html` و تست `test_management_features.py`.
- تصویر و ظاهر: `.gitignore`، `deployment/build_css_bundle.py`، قالب‌های ویترین `base.html`، `home.html`، `404.html`، `catalog.html`، `product_detail.html`، `partials/product_card.html`، `partials/product_table.html`، `partials/photo_dialog.html` و `includes/critical_css.html`. فایل‌های CSS: `theme.css` و `site-bundle.min.css`. فایل‌های رسانه‌ای: `brand-logo-240.webp`، `store-intro-lite.mp4` و `store-intro-poster.jpg`.
- تصاویر موبایل و JS: `store/storefront/responsive_images.py`، `templatetags/responsive_images.py`، `management/commands/build_mobile_images.py`، `static/storefront/js/site.js` و `catalog-photo.js` در همان پوشه. تست‌ها در `store/storefront/tests.py`؛ ابزار اندازه‌گیری در `deployment/benchmark_store.py`.

# راهنمای جامع پروژه فروشگاه لوازم یدکی سبزی

> راهنمای مالک سایت، توسعه‌دهنده و هوش مصنوعی بعدی — تهیه‌شده در ۲ نوامبر ۲۰۲۶ بر اساس کد پس از commit `b18fe4b`.
>
> این فایل اطلاعات محرمانه، توکن، رمز یا داده مشتری ندارد. تنظیمات واقعی محلی و هاست می‌توانند متفاوت باشند و پس از این تاریخ تغییر کنند.

## فهرست

1. [معرفی و معماری](#overview)
2. [ساختار پوشه‌ها](#layout)
3. [نصب و اجرای محلی از صفر](#local)
4. [تنظیمات محیط](#settings)
5. [مدل‌های داده](#data)
6. [مجوز و نمایش قیمت](#access)
7. [کاتالوگ، سبد و سفارش](#orders)
8. [آموزش پنل مدیریت](#panel)
9. [چرتکه و تصاویر](#chortke)
10. [جست‌وجو و بردارسازی](#search)
11. [هوش مصنوعی](#ai)
12. [پشتیبانی انسانی](#support)
13. [ظاهر، تم و نصب سایت](#ui)
14. [SEO، HTTPS و ۴۰۴](#seo)
15. [مرجع مسیرها](#routes)
16. [کش و کارایی](#cache)
17. [استقرار روی هاست](#host)
18. [Git و انتشار](#release)
19. [پشتیبان و بازیابی](#backup)
20. [عیب‌یابی](#debug)
21. [راهنمای تغییر کد و تحویل به AI](#handoff)
22. [محدودیت‌ها و نکات تاریخی](#limits)
23. [فهرست کامل فایل‌ها](#files)

<a id="overview"></a>
## ۱. معرفی و معماری

پروژه یک فروشگاه فارسی و راست‌به‌چپ لوازم یدکی عمده‌فروشی است. مشتری کالا می‌بیند، ثبت‌نام می‌کند و پس از تأیید مدیر سفارش می‌دهد. کالا و قیمت از چرتکه دریافت می‌شوند. سفارش داخل سایت ذخیره و در فروشگاه بررسی می‌شود.

| جزء | پیاده‌سازی |
|---|---|
| Backend | Python و Django با محدوده `>=5.2,<6.0` |
| API | Django REST Framework |
| رابط | Django Templates، CSS و JavaScript معمولی |
| دیتابیس | SQLite در `db.sqlite3` |
| تصویر | Pillow و WebP |
| PDF | WeasyPrint با وابستگی‌های سیستمی |
| ارتباط خارجی | requests؛ چرتکه و سرویس سازگار AI |
| رمزگذاری توکن پنل | cryptography/Fernet با کلید مشتق از SECRET_KEY |
| جست‌وجو | تطبیق فارسی، RapidFuzz و بردار در دیتابیس |
| کش | FileBasedCache در `tmp/django-cache` |
| تولید | cPanel، Apache/Passenger و Python 3.12 |
| زبان و زمان | fa-ir، Asia/Tehran و USE_TZ=True |

اجرای پروژه به Node.js، npm یا React نیاز ندارد. سازنده CSS هم Python است. Redis، Celery و درگاه پرداخت آنلاین جزو معماری فعلی نیستند.

```text
مرورگر → Apache/Passenger یا runserver
       → config/urls.py → urls.py اپ → view و مجوز
       → مدل / سرویس داخلی / API بیرونی → HTML یا JSON
```

سه مرجع را از هم تشخیص دهید: چرتکه منبع کالا است؛ SQLite داده محلی مشتری، سفارش و snapshot محصول است؛ media فایل‌ها را نگه می‌دارد. Git جای نگهداری کد است و شامل داده زنده نیست.

<a id="layout"></a>
## ۲. ساختار پوشه‌ها

```text
D:\shopsite\
├── manage.py              فرمان‌های Django
├── requirements.txt       وابستگی‌ها
├── .env.example           نمونه تنظیمات بدون کلید واقعی
├── .env                   تنظیمات محرمانه؛ خارج Git
├── .cpanel.yml            وظایف انتشار cPanel
├── passenger_wsgi.py      نقطه ورود تولید
├── config\                settings، URL، WSGI و ASGI
├── store\
│   ├── accounts\          کاربر، ورود، تأیید و فاکتور مشتری
│   ├── catalog\           کالا، تصویر، API و جست‌وجو
│   ├── storefront\        صفحات عمومی، SEO، تم و PWA
│   ├── orders\            مدل سفارش و ردیف‌ها
│   ├── integrations\chortke\ اتصال و گزارش سینک
│   ├── ai\                چت، تصویر فاکتور و مصرف
│   ├── support\           پشتیبانی انسانی
│   └── controlpanel\      مدیریت اختصاصی، تنظیمات و محتوا
├── templates\             قالب مشترک و ادمین
├── deployment\            ابزار انتشار و اسناد تخصصی
├── db.sqlite3             دیتابیس؛ خارج Git
├── media\                 فایل‌های آپلودی؛ خارج Git
├── staticfiles\           خروجی collectstatic؛ خارج Git
├── tmp\                   کش، قفل، بکاپ و restart؛ خارج Git
├── release\               بسته خصوصی نصب اولیه؛ خارج Git
└── .venv\                 محیط Python؛ خارج Git
```

منبع static داخل اپ‌ها است. `staticfiles` خروجی است و با collectstatic بازتولید می‌شود. migrationها تاریخچه ساخت دیتابیس‌اند و باید همراه کد حفظ شوند.

<a id="local"></a>
## ۳. نصب و اجرای محلی از صفر

### پیش‌نیاز و دریافت

Python 3.12 و Git لازم‌اند. برای PDF، نصب pip ممکن است کافی نباشد؛ Pango/libgobject و وابستگی‌های WeasyPrint باید در همان محیط قابل دسترسی باشند.

دستورهای زیر برای نصب تازه‌اند. اگر پروژه موجود است، `.env` و دیتابیس آن را جایگزین نکنید:

```powershell
git clone https://github.com/Mehransabzi/sbz.git D:\shopsite
cd D:\shopsite
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

فایل `.env` تازه را با ویرایشگر باز کنید. برای ساخت SECRET_KEY جدید:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
```

خروجی را فقط در `.env` همین نصب نگه دارید. تعویض کلید نصب موجود بدون انتقال رمزگذاری، توکن‌های رمز‌شده را ناخوانا می‌کند.

### دیتابیس، مدیر و اجرا

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

| مقصد | آدرس |
|---|---|
| سایت | `http://127.0.0.1:8000/` |
| کالاها | `http://127.0.0.1:8000/catalog/` |
| پنل | `http://127.0.0.1:8000/panel/` |
| ادمین Django | `http://127.0.0.1:8000/admin/` |
| سلامت | `http://127.0.0.1:8000/api/health/` |

اجرای مستقیم python.exe محیط مجازی نیاز به activation ندارد. روش اختیاری: `.\.venv\Scripts\Activate.ps1`؛ خروج: `deactivate`.

نصب تازه محصول و مشتری زنده ندارد. اتصال‌ها را در پنل تنظیم کنید. اگر دریافت واقعی کالا لازم است:

```powershell
.\.venv\Scripts\python.exe manage.py sync_chortke_products
```

این فرمان داده محصولات و فایل تصاویر را تغییر می‌دهد و بردارسازی می‌تواند هزینه API داشته باشد؛ فرمان صرفاً تشخیصی نیست. برای توسعه از داده آزمایشی یا پشتیبان مجاز و محافظت‌شده استفاده کنید.

<a id="settings"></a>
## ۴. تنظیمات محیط

`config/settings.py` فایل `.env` ریشه را با python-dotenv می‌خواند. متغیر موجود در محیط پردازه معمولاً بر فایل اولویت دارد؛ Environment Variables در cPanel را هم بررسی کنید.

| نام | کاربرد / پیش‌فرض |
|---|---|
| DJANGO_SECRET_KEY | امضا و پایه رمزگذاری؛ تولید حداقل ۵۰ کاراکتر |
| DJANGO_DEBUG | محلی true؛ config.cpanel صریحاً DEBUG=False دارد |
| DJANGO_ALLOWED_HOSTS | محلی localhost/127.0.0.1؛ تولید دامنه اصلی و www |
| DJANGO_CSRF_TRUSTED_ORIGINS | originهای تولید با https؛ با Host تفاوت دارد |
| DJANGO_SECURE_SSL_REDIRECT | تولید false؛ هدایت معمول در Apache |
| DJANGO_TRUST_PROXY_SSL_HEADER | false؛ فقط با تأیید رفتار پراکسی هاست فعال شود |
| DJANGO_SECURE_HSTS_SECONDS | پیش‌فرض Django برابر ۰؛ HSTS وب‌سرور جدا است |
| CHORTKE_API_BASE_URL | `https://api.chortke.app`؛ fallback مقدار خالی پنل |
| CHORTKE_ACCESS_TOKEN | fallback وقتی توکن رمز‌شده پنل موجود نیست |
| CHORTKE_PRICE_DIVISOR | ۱؛ قیمت دریافتی بر آن تقسیم می‌شود؛ باید مثبت باشد |
| CHORTKE_PAGE_SIZE | ۱۰۰، محدودشده به بازه ۱ تا ۵۰۰ |
| SBZ_IMAGE_UPLOAD_TOKEN | توکن مستقل مسیر ویژه عکس محصول |
| GAPGPT_PROXY_URL | پراکسی اختیاری AI؛ خودش ممکن است محرمانه باشد |
| SEARCH_EMBEDDING_MODEL | `text-embedding-3-small`؛ مستقل از مدل چت |
| SEARCH_SEMANTIC_ENABLED | محلی true و cpanel false به‌صورت پیش‌فرض |
| DJANGO_SETTINGS_MODULE | انتخاب تنظیمات برای فرمان؛ Passenger صریحاً config.cpanel |

مقادیر ثابت مهم در settings: ابعاد embedding برابر ۳۸۴، حداکثر ضلع عکس ۹۶۰، کیفیت WebP برابر ۷۶ و سقف دانلود تصویر ۱۲ مگابایت است. SITE_ORIGIN ثابت `https://sbzpart.ir` است. GAPGPT_API_BASE_URL هم در کد ثابت است؛ مقدار ai_base_url پنل آن را جایگزین می‌کند. اضافه‌کردن متغیر هم‌نام به env بدون کد خواندن آن اثر ندارد.

`config/cpanel.py` secure cookie، session HTTPOnly، nosniff، X-Frame-Options=DENY، referrer same-origin و timeout SQLite برابر ۳۰ ثانیه را تنظیم می‌کند. مدل، کلید و داده محلی و تولید الزاماً یکسان نیستند.

<a id="data"></a>
## ۵. مدل‌های داده

| مدل | فیلدها و نقش مهم |
|---|---|
| accounts.User | AbstractUser با phone، address، debt، debt_updated_at، is_approved و created_at؛ groups حذف شده؛ customer_profile یک property سازگاری است |
| catalog.Product | chortke_code یکتا/پایدار، chortke_id یکتا/nullable، source_code، accounting_code، barcode، name، category، description، description_override، unit، stock، sale_price، تصویر، is_active، is_visible، synced_at |
| catalog.ProductEmbedding | یک‌به‌یک محصول؛ content_hash، model_name، vector JSON و updated_at |
| orders.Order | کاربر اختیاری، شماره یکتا، مشخصات، note، total، status و زمان |
| orders.OrderItem | سفارش، محصول اختیاری و snapshot نام/کد/تعداد/قیمت زمان سفارش |
| controlpanel.SiteConfiguration | تنظیم اصلی pk=1؛ اطلاعات تماس، ویدئو، hide_prices، اتصال‌ها و توکن رمز‌شده |
| controlpanel.Announcement | عنوان، متن، فعال‌بودن و زمان‌ها |
| controlpanel.DailyStorySelection | روز یکتا و شناسه‌های انتخاب‌شده آن روز |
| chortke.SyncRun | زمان، وضعیت، درصد/مرحله، شمارش‌ها، پیام، image_errors، image_fallbacks، catalog_summary و search_index |
| ai.ChatConversation | کاربر، عنوان و زمان‌ها |
| ai.ChatMessage | مکالمه، نقش user/assistant، محتوا و زمان |
| ai.CustomerImageUsage | کاربر و روز یکتا، تعداد تلاش و زمان تغییر |
| support.Ticket | کاربر، عنوان، open/closed؛ حداکثر یک تیکت باز برای هر کاربر |
| support.SupportMessage | تیکت، فرستنده اختیاری، نام، is_staff، متن و زمان |

```text
User ← Order ← OrderItem → Product ← ProductEmbedding
User ← ChatConversation ← ChatMessage
User ← Ticket ← SupportMessage
User ← CustomerImageUsage
```

حذف محصول ارجاع OrderItem.product را null می‌کند ولی snapshot ردیف باقی می‌ماند. سینک محصول غایب را غیرفعال می‌کند. حذف کاربر، مکالمه‌ها و تیکت‌های وابسته را cascade می‌کند و Order.user را null می‌کند.

### تفاوت شناسه‌های محصول

- pk: شناسه عددی داخلی و URL محصول.
- chortke_id: هویت واقعی و یکتای منبع.
- source_code: کد نمایشی؛ ممکن است تکراری باشد.
- chortke_code: کلید پایدار سبد/سفارش؛ برای کد مشترک می‌تواند متفاوت ساخته شود.
- display_code: source_code یا در نبود آن chortke_code.

دسته‌بندی مدل مستقل ندارد؛ رشته روی Product است. تغییر آن در فیلتر، جست‌وجو و sitemap اثر دارد.

<a id="access"></a>
## ۶. مجوز و نمایش قیمت

مرجع تجاری `store/accounts/permissions.py` است:

```python
can_order = authenticated and (is_staff or is_approved)
can_view_prices = can_order and not prices_hidden()
```

| حساب | کالا عمومی | سفارش | قیمت عمومی | پنل |
|---|---|---|---|---|
| مهمان | بله | خیر | خیر | خیر |
| واردشده تأییدنشده | بله | خیر | خیر | خیر |
| تأییدشده | بله | بله | اگر hide_prices خاموش باشد | خیر |
| staff | بله | بله | در رابط مشتری تابع hide_prices | بله |

مدیریت سفارش و فاکتور مدیریتی مبلغ داخلی را دارند. is_staff با is_superuser و مجوز مدل Django یکی نیست؛ لینک ادمین مجوز اضافه نمی‌دهد.

ثبت‌نام فعلی نام، نام خانوادگی، موبایل و آدرس می‌گیرد. ارقام و +98 یکسان‌سازی می‌شوند. username و رمز اولیه شماره موبایل‌اند؛ OTP در کد فعلی نیست. مشتری از تغییر رمز می‌تواند آن را عوض کند. این رفتار فعلی است و تغییر امنیت ورود باید جدا طراحی شود.

### حالت تماس بگیرید

پنل ← تنظیمات سایت ← «نمایش تماس بگیرید به جای قیمت‌ها» ← ذخیره. با برداشتن تیک حالت عادی برمی‌گردد.

این گزینه قیمت دیتابیس را حذف/صفر نمی‌کند. مبلغ از کاتالوگ، جزئیات، سبد، API مشتری، سوابق و PDF مشتری پنهان می‌شود. سفارش مشتری تأییدشده برقرار است و مبلغ داخلی از دیتابیس محاسبه می‌شود. تب قدیمی باید تازه شود؛ تسویه داده فعلی سرور را می‌گیرد.

در AI مشتری، قیمت/مبلغ سفارش از context حذف و تاریخچه قدیمی برای پاسخ جدید ارسال نمی‌شود. تحلیل مدیریتی دسترسی داخلی دارد. تغییر این قابلیت باید قالب، API، PDF، context و cache را با هم پوشش دهد.

<a id="orders"></a>
## ۷. کاتالوگ، سبد و سفارش

صفحه اصلی معرفی، تماس، دسته‌ها، ویدئو در صورت تنظیم، اطلاعیه، تم و نصب دارد. کاتالوگ کارت/جدول و صفحه جزئیات دارد. محصول عمومی باید فعال و قابل نمایش باشد. پارامترهای اصلی catalog برابر q، category، sort و page هستند. صفحه عمومی معمولاً ۲۴ قلم و فهرست پنل ۲۵ قلم دارد.

سبد در localStorage ذخیره می‌شود؛ سبد مرورگر سفارش دیتابیس نیست. کد مدیریت آن در `storefront/static/storefront/js/site.js` است. تسویه از `/api/catalog/cart-products/` داده فعلی می‌گیرد.

### مسیر ثبت

1. مشتری تأییدشده کالا و تعداد را انتخاب می‌کند.
2. فرم، cart_items به شکل JSON و یادداشت می‌فرستد.
3. سرور ساختار، کد و تعداد را اعتبارسنجی می‌کند.
4. فقط کالای فعال و قابل نمایش خوانده و مبلغ از دیتابیس محاسبه می‌شود؛ قیمت مرورگر مبنا نیست.
5. Order و OrderItem در تراکنش با snapshot قیمت ساخته می‌شوند.
6. شماره با `SBZ-` و مقدار تصادفی طولانی ساخته می‌شود.
7. وضعیت pending_confirmation و رسید مخصوص صاحب سفارش است.
8. مدیر به confirmed، shipped یا cancelled تغییر می‌دهد.

سقف فعلی ۵۰ ردیف ورودی و تعداد صحیح ۱ تا ۹۹۹ برای هر قلم است؛ تکراری‌ها ادغام و مجموع هم محدود می‌شود. موجودی قطعی و رزرو/کسر آن تضمین نشده است. این مسیر درگاه پرداخت ندارد و سفارش را به‌صورت فاکتور به چرتکه ارسال نمی‌کند.

PDF مشتری از accounts/views.py و accounts/invoice.html ساخته می‌شود؛ PDF مدیریتی مسیر جدا دارد. بررسی مالکیت سفارش و پنهان‌کردن مبلغ را حفظ کنید.

<a id="panel"></a>
## ۸. آموزش پنل مدیریت

ورود `/panel/` نیازمند حساب واردشده staff است. مخفی‌کردن لینک جای بررسی مجوز در view نیست.

| بخش | کار |
|---|---|
| داشبورد | شمارش، منتظرهای تأیید، سفارش تازه و سینک اخیر |
| مشتریان | جست‌وجو، تأیید، بدهی و آمار تصویر |
| محصولات | جست‌وجو، قابل نمایش/پنهان/غیرفعال/همه، تغییر عکس/توضیح/نمایش |
| سفارش‌ها | جست‌وجو، وضعیت، جزئیات و فاکتور |
| همگام‌سازی | شروع worker و پیشرفت |
| گزارش سینک | شمارش، fallback تصویر و پوشش embedding |
| اطلاعیه‌ها | افزودن، ویرایش، غیرفعال‌کردن یا حذف |
| تنظیمات سایت | تماس، نام، ساعات، نقشه، ویدئو و تماس بگیرید |
| تنظیمات AI | مدل، base URL، مسیر/پروتکل، کلید و diagnostic |
| تنظیمات چرتکه | base، مسیر محصول و نمایش/تغییر توکن |
| تحلیل AI | پرسش مدیریتی با context داخلی |
| گفتگوهای مشتریان | مشاهده و حذف؛ آمار تصویر با حذف گفتگو پاک نمی‌شود |
| مصرف تصویر | مجموع و روزانه مشتریان |
| استوری | انتخاب روزانه و دانلود خروجی برای انتشار دستی |
| پشتیبانی | پاسخ انسانی و مدیریت تیکت |
| ادمین جنگو | ورود به admin با مجوزهای عادی Django |

ویدئوی معرفی در فرم MP4/WebM/MOV تا ۲۵۰ مگابایت پذیرفته می‌شود؛ سقف upload وب‌سرور ممکن است کمتر باشد.

توضیح مدیر در description_override و منابع در description_sources ذخیره و در سینک حفظ می‌شود. ساخت پیش‌نویس AI با ذخیره نهایی متن دو مرحله جدا هستند.

استوری روزانه تا پنج کالای فعال و قابل نمایش دارای عکس را برای روز انتخاب می‌کند. انتخاب آن روز ثابت و خروجی PNG عمودی ۱۰۸۰×۱۹۲۰ است. نمایش قیمت اختیاری و انتشار اجتماعی دستی است.

<a id="chortke"></a>
## ۹. چرتکه و تصاویر

پنل ← تنظیمات چرتکه: base پیش‌فرض `https://api.chortke.app`، مسیر `/v2/products/list`، Bearer token و POST با limit/page/isProduct.

توکن خالی فرم، مقدار فعلی را نگه می‌دارد. توکن رمز‌شده پنل بر env اولویت دارد؛ آرگومان صریح ChortkeClient از هر دو بالاتر است. endpoint تازه باید قرارداد درخواست/پاسخ سازگار با client داشته باشد.

### مسئولیت فایل‌ها

- client.py: HTTP و صفحه‌بندی.
- identity.py: تشخیص هویت و تطبیق با رکورد قدیم.
- services.py: هماهنگ‌کننده و ثبت گزارش.
- catalog/images.py: دانلود، تبدیل، نسل‌بندی و قفل سینک.
- models.py: SyncRun؛ management/commands: اجرای دستی و worker.

### ترتیب سینک

1. گزارش و قفل جلوگیری از اجرای هم‌زمان.
2. دریافت همه صفحات و برنامه تطبیق هویت.
3. آماده‌سازی نسل تازه تصویر و ثبت پیشرفت.
4. حل خطای تصویر با قبلی سالم، عکس مدیر یا placeholder.
5. در تراکنش، غیرفعال‌کردن snapshot قبلی و ذخیره پاسخ تازه.
6. حفظ توضیح اختصاصی، نمایش و عکس آپلودی مدیر.
7. پاک‌سازی نسل قبلی پس از ثبت موفق.
8. بردارسازی متن جدید/تغییرکرده و ثبت پوشش.
9. ابطال کش و ثبت نتیجه نهایی.

اگر پاسخ هیچ کالای معتبر نداشته باشد ولی قبلاً محصول فعال موجود بوده، عملیات برای جلوگیری از حذف ناخواسته متوقف می‌شود. بردارسازی بعد از ثبت کالا است؛ شکست آن می‌تواند warning بدهد بدون بازگشت کل کالاها.

### اختلاف تاریخی تعداد

در بررسی مستند ۲۲ اکتبر ۲۰۲۶، ۸۱۶ شناسه واقعی و ۸۱۱ کد نمایشی یکتا وجود داشت؛ پنج جفت کد روی یکدیگر نوشته می‌شدند. سه سابقه قدیمی هم از پاسخ منبع حذف شده بودند. اکنون هویت بر chortke_id استوار است، نه کد نمایشی.

تعریف‌ها: total=active+inactive؛ active=public+hidden. مرجع `catalog/inventory.py` است. کل سوابق الزاماً برابر کاتالوگ نیست. نتیجه تاریخی ۸۱۶ فعال/عمومی و ۸۱۹ کل بود؛ تعداد امروز از دیتابیس خوانده می‌شود.

### fallback تصویر

خطاهای موقت و 429/500/502/503/504 تا سه تلاش با فاصله افزایشی پیگیری می‌شوند. 404 فایل اصلی ندارد؛ fallback ثبت و در image_fallbacks دیده می‌شود. موفقیت با fallback یعنی سایت بدون عکس شکسته ادامه داده، نه اینکه عکس اصلی بازیابی شده باشد.

ترتیب نمایش مدل: custom_image مدیر، سپس image_url چرتکه و سپس placeholder. مدیر از کاتالوگ با دکمه «عکس کالا · دوربین / فایل» عکس را انتخاب، پیش‌نمایش و ذخیره می‌کند. عکس مدیر هنگام همگام‌سازی حفظ می‌شود. تصویر قبلی سالم چرتکه پیش از حذف نسل‌ها به نسل جدید منتقل می‌شود.

```powershell
.\.venv\Scripts\python.exe manage.py sync_chortke_products
.\.venv\Scripts\python.exe manage.py rebuild_product_search --sync-run 14
```

`run_catalog_sync RUN_ID` فرمان worker برای گزارش از قبل ایجادشده است. پنل subprocess پایتون جدا راه می‌اندازد؛ بستن پنجره پیشرفت کار را قطع نمی‌کند. این یک صف بادوام Celery نیست؛ restart یا محدودیت میزبان ممکن است worker را متوقف کند.

`optimize_product_images` بازپردازش تصاویر فعلی و حذف نسل‌های قبلی انجام می‌دهد؛ فرمان read-only نیست.

<a id="search"></a>
## ۱۰. جست‌وجو و بردارسازی

| فایل catalog/search | کار |
|---|---|
| normalization.py | یکسان‌سازی حروف/ارقام و متن سند |
| engine.py | تطبیق نام/کد، املایی، معنایی و رتبه‌بندی |
| embeddings.py | درخواست بردار با کلید AI و endpoint تنظیم‌شده |
| indexing.py | hash متن، اعتبار بردار، rebuild و پوشش |

بردار در دیتابیس است. اعتبار با content_hash و model_name بررسی می‌شود. rebuild عادی فقط فعال‌های جدید/تغییرکرده را در batchهای ۳۲تایی می‌فرستد و بردار غیرفعال‌ها را پاک می‌کند. متن کالا به سرویس خارجی می‌رود و مصرف API دارد.

```powershell
.\.venv\Scripts\python.exe manage.py rebuild_product_search
.\.venv\Scripts\python.exe manage.py rebuild_product_search --force
.\.venv\Scripts\python.exe manage.py rebuild_product_search --sync-run 14
```

force همه فعال‌ها را بازسازی می‌کند و مصرف بیشتری دارد. بردار پرسش کش می‌شود. در قطع سرویس، جست‌وجوی املایی باقی می‌ماند. SEARCH_SEMANTIC_ENABLED=false استفاده معنایی هنگام جست‌وجو را خاموش می‌کند و به معنی خاموش‌شدن rebuild نیست.

تغییر مدل embedding از چت مستقل است. اگر سرویس embedding با همان نام مدل عوض شود، تشخیص hash/model ممکن است تفاوت سرویس را نبیند؛ سازگاری ابعاد و نیاز به force را بررسی کنید.

<a id="ai"></a>
## ۱۱. هوش مصنوعی

مصرف‌کنندگان: چت مشتری، تحلیل مدیر، خواندن فاکتور تصویری، پیش‌نویس توضیح، تحقیق وب و embedding. موفقیت چت به معنی پشتیبانی مدل از تصویر، web_search یا بردارسازی نیست.

### تعویض مدل/سرویس

1. پنل ← تنظیمات AI؛ base مثل `https://api.gapgpt.app/v1`.
2. مسیر چت معمول `/chat/completions` یا `/responses`.
3. قالب Chat Completions یا Responses مطابق سرویس.
4. کلید جدید در صورت نیاز و ذخیره؛ خالی یعنی حفظ کلید.
5. دریافت مدل‌ها از GET `/models`؛ سرویس باید این مسیر را داشته باشد.
6. انتخاب شناسه دقیق مدل و ذخیره؛ انتخاب فهرست به‌تنهایی ذخیره نیست.
7. بررسی اتصال، درخواست کوتاه واقعی و احتمالاً دارای هزینه است.
8. مدل تصویر، مدل/مسیر تحقیق و مسیر embedding را جدا بررسی کنید.

مدل embedding از env سرور می‌آید. base باید HTTPS و endpoint مسیر با `/` باشد؛ credential/query/fragment در آدرس فرم پذیرفته نمی‌شود. چسباندن endpoint کامل رایج در base قابل تفکیک توسط فرم است. قراردادهای دیگر نیازمند adapter هستند.

حالت auto برای Gemma دستور راهنما را با user می‌فرستد و پیام هم‌نقش را ادغام می‌کند؛ برای سایر مدل‌ها system است. انتخاب دستی system/developer/user هم وجود دارد. temperature اجباری حذف شده؛ stream خاموش است. متن ساده، content چندبخشی و Responses پردازش می‌شوند.

### فایل‌ها

- ai/client.py: HTTP، base، پراکسی، models و امضای تنظیمات کش.
- ai/protocol.py: payload، تبدیل پاسخ، complete و AIServiceError امن.
- ai/services.py: context و منطق مشتری/مدیر، تطبیق کالا و تصویر.
- ai/views.py: مجوز، session مکالمه، محدودیت و fallback.
- ai/cache.py و usage.py: کش و آمار مستقل تصاویر.
- controlpanel/research.py: تحقیق واقعی Responses/web_search.
- controlpanel/content_services.py: پیش‌نویس و محتوا.

### محدودیت و داده

چت مشتری برای حساب مجاز سفارش است؛ مکالمه باید متعلق به کاربر و فعال در session باشد. context متناسب با حساب می‌تواند داده مجاز همان مشتری داشته باشد؛ تحلیل مدیر داده داخلی بیشتری دارد. تغییر ارائه‌دهنده مقصد این داده‌ها را هم تغییر می‌دهد.

پیام حداکثر ۴۰۰۰ کاراکتر، حدود ۳۰ درخواست در پنجره کش ۶۰ثانیه‌ای و lookup کالا تا ۱۲۰ است. فایل‌کش rate limiter دقیق توزیع‌شده نیست؛ در خرابی کش، مسیر اصلی پیام fail-open می‌شود.

تصویر JPG/PNG/WebP تا ۶ مگابایت و ۳۰ میلیون پیکسل است. سهمیه هر مشتری روزانه پنج تلاش با تاریخ تهران و قبل از تماس سرویس رزرو می‌شود؛ شکست سرویس هم تلاش پذیرفته‌شده را مصرف می‌کند. حذف گفتگو سهمیه را پاک نمی‌کند. اقلام عکس فقط پیشنهادند و بدون تأیید به سبد نمی‌روند.

در خطای upstream ممکن است پاسخ محلی داده شود؛ متن پاسخ اثبات پاسخ مدل خارجی نیست. staff خطای امن می‌بیند. از diagnostic پنل استفاده کنید و توکن/بدنه حساس را لاگ نکنید.

### رمزگذاری کلید

Fernet با کلید مشتق از SECRET_KEY قابل رمزگشایی است؛ hash یک‌طرفه نیست. دیتابیس و SECRET_KEY کنار هم امکان بازیابی توکن دارند و هر دو محرمانه‌اند.

کلید در HTML اولیه نیست. نمایش با POST، CSRF، staff و no-store است؛ پس از ۴۵ ثانیه یا پنهان‌شدن صفحه پاک می‌شود. برای مستندسازی/اسکرین‌شات کلید را نمایش ندهید. تغییر تنظیمات AI امضای کش را عوض می‌کند تا پاسخ تنظیم قبلی استفاده نشود.

<a id="support"></a>
## ۱۲. پشتیبانی انسانی

پشتیبانی با AI متفاوت است. کاربر واردشده حتی تأییدنشده از `/support/` استفاده و فقط تیکت خودش را می‌بیند. staff از `/panel/support/` پاسخ می‌دهد، باز/بسته می‌کند یا با تأیید رابط پیام/گفتگو را حذف می‌کند.

پیام در SQLite است؛ JS تقریباً هر چهار ثانیه تازه‌سازی و تاریخچه قدیمی را جدا دریافت می‌کند. WebSocket یا پیام‌رسان بیرونی در معماری فعلی نیست. در تغییر query، مالکیت و مجوز سمت سرور را نگه دارید.

<a id="ui"></a>
## ۱۳. ظاهر، تم و نصب سایت

قالب پایه عمومی storefront/base.html و پنل controlpanel/base.html است. روشن عمومی در light.css و تم پنل در admin-theme.css/panel.css است. تم عمومی با pwa.js و کلید localStorage به نام sabzi-theme نگه داشته می‌شود؛ پنل کنترل تم خودش را دارد.

### تغییر CSS

1. منبع مرتبط را ویرایش کنید؛ ترتیب ورودی bundle در اسکریپت تعیین می‌شود.
2. خروجی را بسازید:

```powershell
.\.venv\Scripts\python.exe deployment/build_css_bundle.py
```

3. site-bundle.min.css و admin-bundle.min.css در Git هستند؛ منبع و خروجی را هماهنگ منتشر کنید.
4. نسخه query فایل در قالب را تغییر دهید چون کش static طولانی است.
5. تولید: collectstatic و restart.

ویرایش صرف منبع بدون rebuild ممکن است دیده نشود؛ ویرایش staticfiles با collectstatic از دست می‌رود. سازنده فعلی minifier داخلی دارد و به npm یا rcssmin نیاز ندارد. فونت/آیکن داخل static storefront است.

### PWA

manifest در `/manifest.webmanifest` و worker در `/service-worker.js` سرو می‌شود. مرورگر سازگار beforeinstallprompt می‌دهد و دکمه نصب آن را باز می‌کند؛ در iOS/مرورگر دیگر راهنمای Add to Home Screen نشان داده می‌شود. نمایش به HTTPS، مرورگر و نصب قبلی وابسته است.

Worker فعلی صفحات شخصی، حساب یا سفارش را آفلاین کش نمی‌کند؛ در قطعی اینترنت پیام تلاش دوباره می‌دهد و کش قدیمی shell را پاک می‌کند. این قابلیت فروشگاه کامل آفلاین نیست.

<a id="seo"></a>
## ۱۴. SEO، HTTPS و ۴۰۴

origin اصلی `https://sbzpart.ir` است. storefront/seo.py canonical می‌سازد؛ در کاتالوگ category/q/sort/page را نگه می‌دارد و پارامتر ردیابی را حذف می‌کند. Host ورودی مرجع origin نیست.

robots مسیرهای خصوصی admin/panel/accounts/checkout/orders/support/api/ربات را disallow و sitemap را معرفی می‌کند؛ robots ابزار مجوز نیست.

sitemap در هر درخواست از خانه، کاتالوگ، دسته و کالاهای فعال قابل نمایش ساخته می‌شود؛ فایل ثابت نیست و پس از سینک بلافاصله داده تازه دارد. پیاده‌سازی فعلی یک urlset است؛ در رشد بیش از ظرفیت یک نقشه، تقسیم لازم می‌شود.

configure_https.py بلوک مدیریت‌شده به .htaccess موجود اضافه و از قبل backup می‌گیرد. HTTP/www به origin اصلی می‌روند. پس از بررسی 301، مقصد، حفظ مسیر/پارامتر و نبود حلقه، HSTS یک‌ساله فعال می‌شود؛ includeSubDomains/preload فعال نمی‌شوند. شکست بررسی فایل قبل را برمی‌گرداند.

```bash
python deployment/configure_https.py --document-root /home/sbzparti/public_html
curl -sI http://sbzpart.ir/
curl -sI https://www.sbzpart.ir/
curl -sI https://sbzpart.ir/
```

اسکریپت تنظیم وب‌سرور را تغییر می‌دهد و فقط در انتشار مرتبط با مسیر صحیح اجرا شود. نمونه public_html.htaccess را کورکورانه جایگزین کل فایل واقعی نکنید.

۴۰۴ در storefront/404.html با handler404 در config.urls است. middleware توسعه همان صفحه را برای DEBUG نشان می‌دهد؛ API/admin/static/media از بازنویسی محلی مستثنی‌اند. پاسخ ۴۰۴ واقعی، no-store و noindex, follow است.

ثبت Search Console انجام‌شده فرض نمی‌شود؛ کاربر قبلاً ثبت مالکیت/ارسال را به بعد موکول کرده است. وجود sitemap به معنی ثبت آن در حساب گوگل نیست.

<a id="routes"></a>
## ۱۵. مرجع مسیرها

مسیر نهایی ترکیب config/urls.py و urls اپ است. متد و مجوز دقیق را در view بخوانید؛ GET عمومی لزوماً قیمت نمی‌دهد.

| مسیر | نقش |
|---|---|
| `/`، `/catalog/`، `/products/<id>/` | عمومی؛ فقط کالای قابل عرضه |
| `/checkout/` | فرم؛ ثبت مجوز جدا دارد |
| `/orders/submit/` | POST سفارش حساب مجاز |
| `/orders/<number>/` | رسید صاحب سفارش |
| `/accounts/register/`، `/login/`، `/logout/` | ورود و ثبت‌نام؛ prefix accounts برای هر سه |
| `/accounts/profile/` | حساب و سفارش‌های خود کاربر |
| `/accounts/profile/orders/<number>/` و زیرمسیر `invoice/` | جزئیات و PDF |
| `/accounts/password/change/`، `/accounts/password/changed/` | تغییر رمز |
| `/smart-wholesale-bot/` | دستیار مشتری |
| `/api/health/` | GET عمومی سلامت برنامه؛ تضمین سرویس خارجی نیست |
| `/api/catalog/products/?q=...&category=...` | GET JSON کالا؛ price فاقد مجوز null |
| `/api/catalog/cart-products/?code=...&code=...` | GET تا ۱۰۰ کد، حساب مجاز سفارش |
| `/api/ai/chat/` | GET سهمیه، POST پیام/تصویر/product_search |
| `/api/ai/conversations/` | مکالمه تازه؛ session مرتبط لازم است |
| `/api/ai/admin-analysis/` | تحلیل، IsAdminUser |
| `/api/integrations/chortke/status/` | وضعیت؛ مجوز در views اپ |
| `/support/` | گفتگوی انسانی کاربر واردشده |
| `/support/<id>/messages/`، `/status/`، `/delete/` | پیام و مدیریت با کنترل مالکیت/مدیر |
| `/support/message/<id>/delete/` | حذف پیام مجاز |
| `/panel/` | داشبورد staff |
| `/panel/settings/` | تنظیم عمومی |
| `/panel/settings/ai/`، `/panel/settings/chortke/` | اتصال مستقل |
| `/panel/settings/secrets/<provider>/` | POST محرمانه staff/CSRF/no-store |
| `/panel/products/` | فهرست و visibility |
| `/panel/products/<id>/visibility/`، `/image/`، `/description/` | عملیات محصول |
| `/panel/api/products/<id>/image/` | مسیر عکس با سازوکار توکن مستقل در view |
| `/panel/customers/` و زیرمسیر `<id>/approval/`، `<id>/debt/` | مشتری |
| `/panel/orders/` و زیرمسیر `<id>/`، `<id>/status/`، `<id>/invoice/` | سفارش |
| `/panel/sync/`، `/panel/sync/report/`، `/panel/sync/status/<id>/` | سینک و گزارش |
| `/panel/announcements/` و `<id>/edit/`، `<id>/delete/` | اطلاعیه |
| `/panel/ai/`، `/panel/ai/cache/clear/` | تحلیل و کش |
| `/panel/ai/customer-chats/` و مسیر حذف تکی/همه در urls.py | گفتگو |
| `/panel/ai/image-usage/`، `/panel/stories/`، `/panel/support/` | آمار، استوری، پشتیبانی |
| `/admin/` | Django Admin |
| `/robots.txt`، `/sitemap.xml` | کشف موتور جست‌وجو |
| `/manifest.webmanifest`، `/service-worker.js` | نصب وب‌اپ |

```bash
curl 'https://sbzpart.ir/api/catalog/products/?q=filter'
curl 'https://sbzpart.ir/api/health/'
```

API تغییر‌دهنده نیازمند متد صحیح، احراز هویت و CSRF مربوط است. فیلد id در serializer محصول chortke_code است و با pk عددی URL یکی نیست. بعضی فیلدهای برند/امتیاز/ضمانت مقدار پیش‌فرض دارند و بانک نقد یا برند واقعی نیستند. تغییر نام فیلد با JS و serializer هماهنگ شود.

<a id="cache"></a>
## ۱۶. کش و کارایی

فایل‌کش بین پردازه‌های همان هاست مشترک است؛ tmp/django-cache، timeout عمومی ۶۰۰ ثانیه و MAX_ENTRIES=10000. بخش‌ها timeout اختصاصی دارند.

storefront/cache.py نسخه کاتالوگ را نگه می‌دارد. سینک و تغییر نمایش/عکس/توضیح باید کش را باطل کنند. سطح دسترسی و حالت قیمت در key مهم‌اند؛ داده خصوصی مشتری نباید کش مشترک شود. تغییر تنظیم AI امضای پاسخ را تغییر می‌دهد.

Apache برای static کش یک‌ساله immutable و media پنج دقیقه با بازاعتبارسنجی تنظیم می‌کند؛ نسخه URL مهم است. کش مرورگر، Django و پاسخ AI سه لایه متفاوت‌اند. HTTP/2 و cold start Passenger به میزبان وابسته‌اند.

<a id="host"></a>
## ۱۷. استقرار روی هاست

| مورد | استقرار شناخته‌شده |
|---|---|
| دامنه | https://sbzpart.ir |
| root برنامه | /home/sbzparti/sbz |
| Python | /home/sbzparti/virtualenv/sbz/3.12/bin/python |
| document root | /home/sbzparti/public_html |
| startup / entry | passenger_wsgi.py / application |
| settings | config.cpanel |
| restart | tmp/restart.txt یا Setup Python App |

در هاست دیگر USER، نسخه، مسیرها و .cpanel.yml را هماهنگ اصلاح کنید.

### نصب تازه

1. دامنه و SSL معتبر آماده کنید.
2. Setup Python App: Python 3.12، root بیرون public_html، startup و entry بالا.
3. کد، env امن، allowed hosts و CSRF را آماده کنید.
4. requirements و کتابخانه‌های سیستمی PDF را نصب کنید.
5. دیتابیس تازه migrate و مدیر بسازید؛ یا snapshot تأییدشده همراه SECRET_KEY متناظر منتقل کنید.
6. collectstatic، مسیر static/media و مجوز نوشتن SQLite/media/tmp را آماده کنید؛ chmod 777 ندهید.
7. restart و بررسی انجام دهید.

```bash
cd /home/sbzparti/sbz
source /home/sbzparti/virtualenv/sbz/3.12/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate --settings=config.cpanel
python manage.py createsuperuser --settings=config.cpanel
python manage.py collectstatic --noinput --settings=config.cpanel
python manage.py check --settings=config.cpanel
mkdir -p tmp
touch tmp/restart.txt
```

اگر مسیر قبلی وجود ندارد و symlink مجاز است:

```bash
ln -s /home/sbzparti/sbz/staticfiles /home/sbzparti/public_html/static
ln -s /home/sbzparti/sbz/media /home/sbzparti/public_html/media
```

مسیر موجود را حذف/جایگزین نکنید. در مسدودبودن symlink از پشتیبانی mapping بخواهید. DEBUG=False به معنی سرو خودکار media/static نیست.

build_cpanel_release.py بسته خصوصی نصب اولیه با دیتابیس/media/env می‌سازد و توکن snapshot را برای SECRET_KEY تازه بازرمزگذاری می‌کند. این بسته عمومی یا ابزار به‌روزرسانی سایت فعال نیست؛ استخراج روی داده زنده می‌تواند سفارش تازه را از بین ببرد. CPANEL-SETUP.fa.md راهنمای تکمیلی است و بخش‌هایی تاریخی دارد.

<a id="release"></a>
## ۱۸. Git و انتشار

مخزن `https://github.com/Mehransabzi/sbz`، شاخه محلی بررسی‌شده Mehran و شاخه انتشار main است. انتشار اخیر با HEAD:main انجام شد؛ پیش از اقدام وضعیت واقعی را ببینید. force-push جزو روال عادی نیست.

```powershell
git status --short
git diff --stat
git diff
```

فقط فایل مرتبط stage شود. env/db/media/staticfiles/tmp/release/.venv خارج Git هستند. فایل شخصی HTML آموزش در workspace جزو برنامه فرض نشود. فرمان‌های بررسی اختیاری:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
git diff --check
```

### انتشار دستی روی هاست موجود

پس از commit و push مجاز، status هاست را ببینید؛ تغییر محلی را بازنویسی نکنید. دستورها مرحله‌ای‌اند و در هر خطا متوقف شوید:

```bash
cd /home/sbzparti/sbz
git status --short
git log -1 --oneline
/home/sbzparti/virtualenv/sbz/3.12/bin/python deployment/backup_database.py
git pull --ff-only origin main
/home/sbzparti/virtualenv/sbz/3.12/bin/python manage.py migrate --noinput --settings=config.cpanel
/home/sbzparti/virtualenv/sbz/3.12/bin/python manage.py collectstatic --noinput --settings=config.cpanel
/home/sbzparti/virtualenv/sbz/3.12/bin/python manage.py check --settings=config.cpanel
touch tmp/restart.txt
git log -1 --oneline
```

برای اسکریپت یکپارچه توقف هنگام خطا یا && لازم است. اگر requirements تغییر کرد، pip را در venv صحیح پیش از migrate اجرا کنید. برای HTTPS مرتبط configure_https با document root صحیح لازم است.

### روش cPanel Git Version Control

روش دیگر clone مدیریتی جدا، Update from Remote و Deploy HEAD Commit است. .cpanel.yml فعلی با git archive فایل tracked را استخراج، backup، migrate، collectstatic، restart و configure_https می‌کند. pip خودکار و پاک‌سازی جامع فایل قدیمی ندارد.

استخراج archive لزوماً HEAD مخزن داخل root اجرای برنامه را جلو نمی‌برد؛ دو روش را بی‌بررسی مخلوط نکنید. انتشار اخیر با git pull در root برنامه بوده است.

پس از انتشار خانه، کاتالوگ، static، پنل، قابلیت تغییرکرده، ۴۰۴ و SEO را بررسی کنید. health فقط بالا بودن برنامه را ثابت می‌کند. SECRET_KEY و دیتابیس محلی را روی هاست فعال کپی نکنید.

<a id="backup"></a>
## ۱۹. پشتیبان و بازیابی

مجموعه بازیابی: دیتابیس، env/SECRET_KEY متناظر، media، commit و تنظیم وب‌سرور/Passenger. backup SQLite به‌تنهایی عکس یا کلید ندارد.

```bash
cd /home/sbzparti/sbz
/home/sbzparti/virtualenv/sbz/3.12/bin/python deployment/backup_database.py
```

اسکریپت از API backup SQLite snapshot سازگار در tmp/deployment-backups با زمان UTC و مجوز محدود می‌سازد؛ نبود دیتابیس باعث توقف است. انتقال خارج هاست و retention خودکار در آن تعریف نشده؛ فضای دیسک و نسخه خارجی را مدیریت کنید.

### روند بازیابی

1. زمان، commit و مجموعه متناظر مشخص شود.
2. از وضعیت فعلی هم نسخه بگیرید و نوشتن جدید را متوقف کنید.
3. برنامه و worker نویسنده ایزوله/متوقف شوند؛ روی SQLite فعال کپی نکنید.
4. دیتابیس/media متناظر و SECRET_KEY سازگار قرار دهید.
5. schema و migration نسخه کد را بررسی کنید؛ برگشت کد schema را خودکار عقب نمی‌برد.
6. static، مجوز، restart و مالکیت سفارش‌ها بررسی شود.

restore قدیمی سفارش‌های بعد از آن زمان را عقب می‌برد. برای خطای صرف کد، اصلاح رو به جلو را بسنجید. تعویض SECRET_KEY بدون بازرمزگذاری یا ورود مجدد کلیدها، API ذخیره‌شده را ناخوانا می‌کند.

<a id="debug"></a>
## ۲۰. عیب‌یابی

| نشانه | بررسی |
|---|---|
| 500/503 | Passenger/Errors، venv، requirements، settings، migration و مجوز فایل؛ DEBUG عمومی روشن نشود |
| DisallowedHost | ALLOWED_HOSTS بدون scheme/slash؛ Environment Variables هم بررسی شود |
| CSRF 403 | HTTPS، origin، session و token؛ اعتماد proxy فقط با تأیید میزبان |
| redirect loop | تعارض Force HTTPS، Apache، proxy و SECURE_SSL_REDIRECT |
| CSS قدیمی | منبع، rebuild، collectstatic، نسخه URL و کش مرورگر |
| عکس 404/403 | mapping، فایل، مجوز و fallback؛ خطای upstream با مسیر محلی فرق دارد |
| readonly database | فایل و پوشه والد برای journal باید قابل نوشتن باشند |
| database is locked | نویسنده هم‌زمان و محدودیت SQLite؛ timeout درمان دائمی نیست |
| سینک شروع نمی‌شود | subprocess، executable، گزارش running و قفل؛ بدون بررسی پردازه قفل را پاک نکنید |
| تعداد مختلف | total/active/public/hidden/inactive و chortke_id |
| هشدار بردار | کلید، مدل، endpoint، quota و index_status؛ --sync-run برای پیگیری |
| AI 401/403 | کلید یا دسترسی؛ تغییر SECRET_KEY هم بررسی شود |
| AI 404 | base، endpoint و شناسه دقیق مدل |
| AI 400/422 | Chat/Responses و نقش راهنما و قابلیت مدل |
| AI 429 | اعتبار/سهمیه/نرخ؛ تکرار سریع نکنید |
| AI timeout | شبکه هاست، proxy و سرعت مدل؛ موفقیت محلی کافی نیست |
| پاسخ عمومی ربات | احتمال fallback؛ diagnostic و خطای امن staff |
| PDF خراب | Pango/libgobject، فونت، قالب و مالکیت سفارش |
| نصب در دسترس نیست | HTTPS، مرورگر، manifest/worker و نصب قبلی |
| اولین بازشدن کند | cold start Passenger و تنظیم میزبان |

بررسی رفتاری پس از تغییر: مجوز مهمان/تأییدنشده، سفارش تأییدشده، مالکیت، مخفی‌بودن مبلغ در API/PDF، تم موبایل، کش مدل جدید و دسترسی staff. تست موجود به معنی اجرای آخرین نسخه یا پوشش کامل نیست. تهیه این راهنما خودش تست، سینک یا فراخوانی پولی API اجرا نکرده است.

<a id="handoff"></a>
## ۲۱. راهنمای تغییر کد و تحویل به AI

| هدف | نقطه شروع |
|---|---|
| صفحه اصلی | storefront/views.py و home.html |
| روشن عمومی | light.css و bundle |
| منوی پنل | controlpanel/base.html |
| تنظیم جدید | models، migration، forms، views و template پنل |
| فیلد محصول | catalog/models، migration، sync defaults و serializer |
| هویت چرتکه | integrations/chortke/identity.py و services.py |
| قرارداد چرتکه | client.py |
| مدل/endpoint | ابتدا پنل، سپس ai/client.py و protocol.py در صورت نیاز |
| context ربات | ai/services.py با حفظ مجوز قیمت و مالکیت |
| جست‌وجو | search/engine.py و normalization.py |
| سفارش | storefront/views.py و orders/models.py |
| PDF | accounts/views.py و invoice.html؛ مدیریتی جدا |
| PWA | pwa.js، manifest، worker و config/urls.py |
| SEO | storefront/seo.py و قالب پایه |
| HTTPS/کش Apache | deployment/configure_https.py |

### ترتیب توسعه

1. سند، کد مربوط و git status/diff را بخوانید.
2. رفتار را با کد فعلی تطبیق دهید؛ README قدیمی حقیقت قطعی نیست.
3. تغییر کوچک منسجم بسازید؛ فایل نامرتبط و داده را حفظ کنید.
4. مدل جدید migration لازم دارد؛ migration منتشرشده را بی‌دلیل بازنویسی نکنید.
5. قیمت/مجوز را در سرور، API، قالب، PDF، AI و کش هماهنگ کنید.
6. CSS منبع، bundle و نسخه URL هماهنگ شوند.
7. بررسی مجاز انجام و نتیجه واقعی گزارش شود؛ شکست upstream موفق معرفی نشود.
8. commit/push/انتشار یا تغییر بیرونی فقط در دامنه مجوز کاربر باشد.
9. این سند را با تغییر رفتار به‌روز کنید.

### متن آماده برای دستیار بعدی

```text
پروژه Django در D:\shopsite است. ابتدا PROJECT-GUIDE.fa.md،
config/settings.py، config/urls.py و git status/diff را بخوان.
هدف: [درخواست دقیق]. دامنه: [محلی / GitHub / هاست].
env، دیتابیس، media، توکن و اطلاعات مشتری را چاپ یا commit نکن.
محلی و هاست ممکن است متفاوت باشند؛ SECRET_KEY تولید را جایگزین نکن.
قیمت تابع can_view_prices و سفارش تابع can_order باشد.
هویت چرتکه chortke_id است؛ source_code ممکن است تکراری باشد.
CSS منبع و bundle و نسخه URL هماهنگ شوند.
تعویض مدل ابتدا از تنظیمات مستقل AI بررسی شود.
فایل نامرتبط حفظ، عملیات مخرب و force-push انجام نشود.
قبل از انتشار پشتیبان بگیر و نتیجه واقعی را گزارش کن.
```

برای بررسی AI دیگر، این سند را همراه کد همان commit بدهید؛ env/db/media خصوصی/cache/log را حذف کنید. بازتولید خطا با stack trace پاک‌سازی‌شده و نمونه بی‌نام انجام شود، نه توکن یا شماره مشتری.

<a id="limits"></a>
## ۲۲. محدودیت‌ها و نکات تاریخی

- README قدیمی درباره تم فقط پنل، حذف عکس قبلی و تنظیم AI در صفحه عمومی توضیح منسوخ دارد؛ رفتار فعلی این سند بر کد مبناست.
- مهاجرت SQLite به PostgreSQL/MySQL انجام نشده و پروژه جداست.
- endpoint مستند چرتکه موجودی قطعی ندارد؛ stock می‌تواند null باشد و رزرو تضمین نیست.
- رفع fallback به معنی بازیابی هفت فایل 404 منبع نیست.
- مدل هاست در آخرین diagnostic همین روز gpt-6-luna پاسخ داد؛ مقدار داده است، نه تضمین مدل آینده یا پیش‌فرض مدل Django.
- آخرین انتشار پیش از راهنما b18fe4b بود؛ ساخت سند به معنی commit/push یا انتشار تازه نیست.
- این سند ممیزی امنیتی کامل، گزارش تست جامع یا تأیید تمام قابلیت‌های ارائه‌دهنده نیست.

<a id="files"></a>
## ۲۳. فهرست کامل فایل‌ها

فهرست زیر از فایل‌های tracked همین checkout ساخته می‌شود. فایل‌های محرمانه و خروجی‌های ignored عمداً نیستند. نام کلاس/تابع سطح اول Python برای یافتن نقطه ورود آمده؛ امضا و متدها را در خود فایل ببینید.

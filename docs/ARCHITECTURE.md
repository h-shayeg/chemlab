# معماری جامع ChemLab ELN

Dec 14, 2026 · @Hadi

## ۱. اهداف و تصمیم‌های کلیدی

ChemLab ELN یک دفترچه آزمایشگاه الکترونیکی SaaS روی Telegram Mini App به همراه یک ربات است. بک‌اند به‌صورت Modular Monolith با Python روی Docker Compose و یک VPS اجرا می‌شود. پرداخت در نسخه اول کارت‌به‌کارت با تایید دستی ادمین است و توسعه بدون GitHub، با git محلی و بازبینی diff انجام می‌شود.

**اهداف محصول**

- ثبت سریع سنتز و تست از داخل تلگرام، Mobile-First و هماهنگ با تم تلگرام
- آرشیو فایل‌های خام دستگاه با تاریخ دقیق و اتصال مستقیم به نمونه و تست
- ردیابی تکرار سنتز (parent\_sample\_id) و تکرار تست (parent\_run\_id)
- QR روی ویال برای پرش مستقیم به پرونده دیجیتال نمونه
- درآمد از توکن (نمودار در Animated Chart Studio Pro، گزارش Word/PDF) و اشتراک Pro/تیمی
- آماده برای تیم (استاد + دانشجو) بدون بازنویسی

**تصمیم‌های کلیدی**

| موضوع | تصمیم | دلیل |
| --- | --- | --- |
| معماری | Modular Monolith؛ یک image بک‌اند برای api، bot و worker | یک کدبیس، توسعه سریع، جداسازی بعدی ممکن |
| چندکاربره | ستون workspace\_id روی همه جدول‌های داده و فیلتر اجباری در Service | فاز ۴ بدون مهاجرت سنگین |
| پرداخت | کارت‌به‌کارت + فیش + تایید ادمین در ربات؛ اینترفیس PaymentProvider | Stars برای کاربر ایرانی عملی نیست؛ درگاه بعداً اضافه می‌شود |
| توکن | Ledger فقط‌افزودنی + موجودی کش‌شده با قفل ردیف و idempotency\_key | جلوگیری از کسر دوباره و Race Condition |
| فایل | آپلود مستقیم با Presigned URL؛ StorageProvider قابل تعویض | فایل سنگین از API عبور نمی‌کند |
| صف پس‌زمینه | ARQ روی Redis | async-native و سبک‌تر از Celery |
| آفلاین | TanStack Query + persist؛ IndexedDB کامل بعداً | فاز ۱ سبک بماند |
| کیفیت کد | pre-commit + ruff + mypy + pytest داخل Docker، بدون CI | GitHub در دسترس نیست |
| روند توسعه | Gemini کد می‌نویسد، هر تسک یک patch، بازبینی diff در همین پروژه | صرفه‌جویی توکن |

**خارج از محدوده نسخه اول:** ویرایش هم‌زمان چندنفره، تحلیل طیف با AI، پارسرهای اختصاصی دستگاه، درگاه پرداخت آنلاین، اپ موبایل جدا.

**اصول ثابت**

1. هیچ کوئری داده‌ای بدون workspace\_id اجرا نمی‌شود.
2. هر تغییر توکن یک ردیف Ledger با idempotency\_key یکتا است؛ ویرایش و حذف Ledger ممنوع است.
3. فایل سنگین از API عبور نمی‌کند.
4. هر تغییر دیتابیس فقط با Alembic.
5. هر تسک یک PR کوچک (حدود ۳۰۰ خط diff) همراه با تست.
6. ماژول‌ها فقط از طریق service.py با هم حرف می‌زنند.
7. همه زمان‌ها در دیتابیس UTC هستند و نمایش با Asia/Tehran است.
8. داده کاربر به telegram\_id بسته است، نه به ربات؛ پس تعویض ربات بدون از دست رفتن داده ممکن است.

## ۲. مدل دامنه و دیتابیس

دیتابیس ۲۳ جدول دارد و سلسله‌مراتب اصلی Workspace → Project → Sample → TestRun است. تکرار سنتز با parent\_sample\_id و تکرار تست با parent\_run\_id ثبت می‌شود و هیچ رکوردی جایگزین رکورد قبلی نمی‌شود.

### قراردادهای مشترک

- کلید اصلی: `id uuid` از نوع UUIDv7 که در اپ ساخته می‌شود (کتابخانه `uuid-utils`)، چون ترتیب زمانی دارد و ایندکس را تکه‌تکه نمی‌کند.
- همه جدول‌ها `created_at timestamptz not null default now()` دارند. جدول‌های قابل ویرایش `updated_at` هم دارند.
- جدول‌های lab و files حذف نرم دارند: `deleted_at timestamptz null`. همه کوئری‌های لیست `deleted_at is null` را فیلتر می‌کنند.
- وضعیت‌ها `text` با `CHECK` هستند، نه ENUM پستگرس، تا افزودن مقدار جدید فقط یک migration ساده باشد.
- هر جدول داده‌ای `workspace_id uuid not null` دارد. والدها `UNIQUE(workspace_id, id)` دارند و فرزندها FK ترکیبی `(workspace_id, parent_id)` می‌زنند تا اتصال بین دو workspace در سطح دیتابیس غیرممکن باشد.
- همه FKها `ON DELETE RESTRICT` هستند، جز workspace\_members که CASCADE است.
- مقادیر پول به ریال و توکن‌ها `bigint` صحیح هستند. اعشار در پول ممنوع است.
- JSONBها با `jsonb_path_ops` و ایندکس GIN ایندکس می‌شوند.

### هویت و فضای کاری

| جدول | ستون‌ها | کلیدها و ایندکس‌ها |
| --- | --- | --- |
| users | id، telegram\_id bigint not null، username، first\_name، last\_name، language\_code، is\_platform\_admin bool default false، is\_blocked bool default false، last\_seen\_at، created\_at | UNIQUE(telegram\_id) |
| workspaces | id، name، kind text CHECK in (personal, team)، owner\_user\_id FK users، storage\_used\_bytes bigint default 0، created\_at، updated\_at | index(owner\_user\_id)؛ partial UNIQUE(owner\_user\_id) WHERE kind = personal |
| workspace\_members | workspace\_id، user\_id، role text CHECK in (owner, admin, member, viewer)، created\_at | PK(workspace\_id, user\_id)؛ index(user\_id) |
| workspace\_invites (فاز ۴) | id، workspace\_id، token\_hash، role، expires\_at، created\_by، used\_by null، used\_at null | UNIQUE(token\_hash)؛ index(workspace\_id) |

### آزمایشگاه

| جدول | ستون‌ها | کلیدها و ایندکس‌ها |
| --- | --- | --- |
| test\_types (سراسری، بدون workspace\_id) | code text PK مثل FTIR، category text CHECK in (spectroscopy, microscopy, structural, thermal, electrochemistry)، name\_en، name\_fa، metadata\_schema jsonb (JSON Schema)، schema\_version int، sort\_order، is\_active | با data migration در Alembic پر می‌شود |
| projects | id، workspace\_id، title not null، description، status CHECK in (active, archived) default active، created\_by، created\_at، updated\_at، deleted\_at | UNIQUE(workspace\_id, id)؛ index(workspace\_id, status, created\_at desc) |
| samples | id، workspace\_id، project\_id، code not null، code\_prefix، batch\_no int، material\_name not null، synthesis\_date date not null، conditions jsonb default '{}'، notes، status CHECK in (planned, done, failed) default done، parent\_sample\_id null، qr\_token not null، metadata jsonb default '{}'، schema\_version smallint default 1، created\_by، created\_at، updated\_at، deleted\_at | UNIQUE(workspace\_id, code)؛ UNIQUE(qr\_token)؛ UNIQUE(workspace\_id, id)؛ FK(workspace\_id, project\_id)؛ FK(workspace\_id, parent\_sample\_id)؛ index(workspace\_id, project\_id, synthesis\_date desc)؛ GIN(conditions)؛ GIN(metadata) |
| sample\_code\_counters | workspace\_id، prefix، day date، last\_n int | PK(workspace\_id, prefix, day) |
| test\_runs | id، workspace\_id، sample\_id، test\_type\_code FK test\_types، run\_at timestamptz not null، status CHECK in (pending, valid, failed, needs\_rerun) default pending، parent\_run\_id null، lineage\_root\_id not null، attempt\_no int default 1، instrument، operator، notes، metadata jsonb default '{}'، schema\_version smallint، created\_by، created\_at، updated\_at، deleted\_at | UNIQUE(workspace\_id, id)؛ FK(workspace\_id, sample\_id)؛ FK(workspace\_id, parent\_run\_id)؛ CHECK(parent\_run\_id <> id)؛ index(workspace\_id, sample\_id, run\_at desc)؛ index(lineage\_root\_id, attempt\_no)؛ index(workspace\_id, test\_type\_code, run\_at desc)؛ GIN(metadata) |

### فایل

| جدول | ستون‌ها | کلیدها و ایندکس‌ها |
| --- | --- | --- |
| files | id، workspace\_id، sample\_id null، test\_run\_id null، kind CHECK in (raw, processed, image, chart, report, other)، source CHECK in (upload, bot, chart\_studio, report)، storage\_key، original\_name، caption null، mime\_type، size\_bytes bigint، sha256 null، status CHECK in (pending, ready, failed, deleted)، uploaded\_by، created\_at، confirmed\_at، deleted\_at | UNIQUE(storage\_key)؛ FK(workspace\_id, sample\_id)؛ FK(workspace\_id, test\_run\_id)؛ index(workspace\_id, test\_run\_id)؛ index(workspace\_id, sample\_id)؛ partial index(workspace\_id, created\_at desc) WHERE sample\_id و test\_run\_id هر دو null (صندوق Inbox)؛ partial index(created\_at) WHERE status = pending |

### Billing و پرداخت

| جدول | ستون‌ها | کلیدها و ایندکس‌ها |
| --- | --- | --- |
| plans | code text PK (free, pro, team)، name\_fa، is\_active | seed |
| plan\_features | plan\_code، feature\_key، value jsonb | PK(plan\_code, feature\_key) |
| subscriptions | id، workspace\_id، plan\_code، status CHECK in (active, expired, canceled)، starts\_at، ends\_at، payment\_request\_id null، created\_at | partial UNIQUE(workspace\_id) WHERE status = active؛ index(status, ends\_at) |
| entitlement\_overrides | workspace\_id، feature\_key، value jsonb، expires\_at null، reason، created\_by | PK(workspace\_id, feature\_key) |
| token\_accounts | workspace\_id PK، balance bigint not null default 0 CHECK(balance >= 0)، updated\_at | ردیف با ساخت workspace ساخته می‌شود |
| token\_ledger | id، workspace\_id، delta bigint CHECK(delta <> 0)، balance\_after bigint CHECK(>= 0)، reason CHECK in (signup\_gift, purchase, subscription\_grant, chart\_studio, report, refund, admin\_adjust)، ref\_type، ref\_id null، idempotency\_key not null، actor\_user\_id null، note، created\_at | UNIQUE(idempotency\_key)؛ index(workspace\_id, created\_at desc)؛ تریگر که UPDATE و DELETE را رد می‌کند |
| products | code text PK مثل tokens\_100 یا pro\_30d، kind CHECK in (tokens, subscription)، token\_amount null، plan\_code null، duration\_days null، price\_rial bigint، is\_active، sort\_order | seed |
| payment\_requests | id، workspace\_id، user\_id، product\_code، provider text default manual\_card، amount\_rial (snapshot قیمت)، ref\_code، status CHECK in (awaiting\_receipt, pending\_review, approved, rejected, expired, canceled)، receipt\_storage\_key، receipt\_sha256، receipt\_tg\_file\_id، bank\_tracking\_no، payer\_card\_last4، paid\_at، reviewed\_by، reviewed\_at، reject\_reason، admin\_message\_id bigint، provider\_payload jsonb، idempotency\_key، expires\_at، created\_at، updated\_at | UNIQUE(ref\_code)؛ UNIQUE(idempotency\_key)؛ index(status, created\_at)؛ index(workspace\_id, created\_at desc)؛ partial UNIQUE(bank\_tracking\_no) و partial UNIQUE(receipt\_sha256) WHERE status in (pending\_review, approved) |

### یکپارچه‌سازی و عملیات

| جدول | ستون‌ها | کلیدها و ایندکس‌ها |
| --- | --- | --- |
| chart\_handoffs | id، workspace\_id، test\_run\_id، file\_id، user\_id، token\_hash، status CHECK in (issued, consumed, completed, expired, failed)، cost\_tokens، ledger\_entry\_id null، expires\_at، consumed\_at، completed\_at، result\_file\_id null، created\_at | UNIQUE(token\_hash)؛ index(workspace\_id, test\_run\_id)؛ index(status, expires\_at) |
| report\_jobs (فاز ۳) | id، workspace\_id، scope\_type CHECK in (project, sample, run)، scope\_id، format CHECK in (docx, pdf)، status CHECK in (queued, running, done, failed)، cost\_tokens، ledger\_entry\_id، file\_id، error، created\_by، created\_at، finished\_at | index(workspace\_id, created\_at desc) |
| audit\_log | id bigserial، workspace\_id null، actor\_user\_id null، action، entity\_type، entity\_id، data jsonb، created\_at | index(workspace\_id, created\_at desc)؛ index(entity\_type, entity\_id) |
| feature\_flags | key PK، enabled bool، rules jsonb (مثلاً allow\_user\_ids)، updated\_at | کش Redis با TTL شصت ثانیه |
| app\_settings | key PK، value jsonb، updated\_at | شماره کارت، نام صاحب کارت، هزینه توکنی هر سرویس، تعداد توکن هدیه |

### تولید کد نمونه

کد نمونه به شکل `{prefix}-{YYMMDD}-B{n}` است، مثلاً `Cu-261214-B1`، و بعد از ساخت هرگز تغییر نمی‌کند.

1. prefix را کاربر وارد می‌کند و باید با `^[A-Za-z][A-Za-z0-9]{0,9}$` بخواند (Cu، ZnO، LLZO).
2. YYMMDD از synthesis\_date میلادی ساخته می‌شود.
3. n با یک دستور اتمیک گرفته می‌شود: `INSERT INTO sample_code_counters (workspace_id, prefix, day, last_n) VALUES (:ws, :p, :d, 1) ON CONFLICT (workspace_id, prefix, day) DO UPDATE SET last_n = sample_code_counters.last_n + 1 RETURNING last_n`.
4. این دستور و INSERT نمونه در یک تراکنش اجرا می‌شوند. قفل ردیف شمارنده ساخت هم‌زمان را سریالی می‌کند و rollback شماره را هدر نمی‌دهد.
5. qr\_token یک رشته تصادفی ۱۲ کاراکتری base32 است (`secrets.token_bytes`).

### Lineage

- تست ریشه: `lineage_root_id = id` و `attempt_no = 1`.
- تکرار تست (`POST /runs/{id}/rerun`): ردیف جدید با `parent_run_id = parent.id`، `lineage_root_id = parent.lineage_root_id` و `attempt_no = parent.attempt_no + 1`. سرویس بررسی می‌کند sample\_id و test\_type\_code با والد یکی باشد.
- زنجیره کامل با یک کوئری خوانده می‌شود: `WHERE lineage_root_id = :root ORDER BY attempt_no, run_at`. دو تکرار از یک والد مجاز است و رابط کاربری آن را درختی نشان می‌دهد.
- تکرار سنتز (`POST /samples/{id}/repeat`): نمونه جدید با کد جدید، `parent_sample_id = old.id` و کپی conditions.

### متادیتای JSONB

- `samples.conditions` با مدل Pydantic به نام `SynthesisConditions` اعتبارسنجی می‌شود (`extra = allow`). کلیدهای استاندارد: `temperature_c`، `duration_min`، `solvent`، `molar_ratio`، `atmosphere`، `ph`، `reagents[]` شامل name، amount و unit.
- `test_runs.metadata` با `test_types.metadata_schema` و کتابخانه `jsonschema` اعتبارسنجی می‌شود. مثال XRD: `two_theta_start`، `two_theta_end`، `step`، `radiation`.
- `schema_version` نسخه اسکیمای همان test\_type را هنگام ذخیره نگه می‌دارد تا داده قدیمی بعد از تغییر اسکیمای دستگاه هم قابل خواندن بماند.
- جستجو روی JSONB با اپراتور `@>` انجام می‌شود تا ایندکس GIN استفاده شود.

## ۳. ماژول‌ها و قوانین Service Layer

بک‌اند ده ماژول دارد که هر کدام فقط از طریق `service.py` با بقیه حرف می‌زند. api، bot و worker سه نقطه ورود روی همین کد هستند و هیچ‌کدام منطق کسب‌وکار ندارند.

| ماژول | مسئولیت | فاز |
| --- | --- | --- |
| core (زیرساخت، نه ماژول دامنه) | config، اتصال DB و Redis، خطاها، لاگ، pagination، feature flags، app\_settings | ۱ |
| auth | اعتبارسنجی initData، صدور JWT، current\_user، قفل کانال | ۱ |
| workspaces | users، workspaces، members، نقش‌ها، WorkspaceCtx | ۱ |
| lab | projects، samples، test\_runs، test\_types، کد نمونه، QR، lineage، جستجو | ۱ و ۲ |
| storage | اینترفیس StorageProvider، جدول files، presign، confirm، سهمیه | ۲ |
| billing | plans، entitlements، subscriptions، token ledger | ۳ |
| payments | products، payment\_requests، اینترفیس PaymentProvider، تایید و رد | ۳ |
| integrations | Chart Studio (handoff، exchange، webhook) | ۳ |
| reports | تولید Word/PDF در worker | ۳ |
| admin | API ادمین: صف پرداخت، کاربران، تنظیم توکن، flags | ۳ |
| bot (نقطه ورود) | روترهای Aiogram: start، Quick Capture، رسید، بررسی ادمین، chat\_member | ۱ تا ۳ |

### ساختار داخلی هر ماژول

```text
modules/<name>/
  models.py       # SQLAlchemy
  schemas.py      # Pydantic: ورودی/خروجی API و DTOهای بین‌ماژولی
  repository.py   # فقط کوئری؛ همیشه workspace_id می‌گیرد
  service.py      # منطق کسب‌وکار؛ API عمومی ماژول
  router.py       # FastAPI؛ فقط فراخوانی service
  deps.py         # وابستگی‌های FastAPI
  errors.py       # خطاهای دامنه
```

### قوانین

1. هر ماژول فقط `service` و `schemas` ماژول دیگر را import می‌کند. import از `models` یا `repository` ماژول دیگر ممنوع است و `import-linter` آن را می‌گیرد.
2. جریان یک‌طرفه است: router → service → repository. router کوئری نمی‌زند و service از `Request` و `HTTPException` خبر ندارد.
3. هر متد service که داده workspace را لمس می‌کند، اولین آرگومانش `ctx: WorkspaceCtx` است که `workspace_id`، `user_id` و `role` دارد. workspace\_id فقط از مسیر URL و بعد از بررسی عضویت می‌آید، نه از body.
4. نقش‌ها: viewer فقط می‌خواند، member می‌نویسد، admin عضو و تنظیمات را مدیریت می‌کند، owner مالک billing است. بررسی با `ctx.require(Role.MEMBER)` در service انجام می‌شود.
5. تراکنش: هر درخواست API یک session و یک تراکنش دارد (`get_uow`). service هرگز `commit` نمی‌زند. task‌های worker و handlerهای bot با `async with uow()` تراکنش خودشان را می‌سازند.
6. اثر جانبی بعد از commit: ارسال پیام تلگرام یا enqueue کار ARQ با `uow.after_commit(fn)` ثبت می‌شود تا اگر تراکنش برگشت، پیام اشتباه نرود.
7. خطاها: service فقط خطای دامنه می‌اندازد (`NotFound`، `Forbidden`، `Conflict`، `InsufficientTokens`، `QuotaExceeded`، `GateRequired`). یک handler مرکزی آن‌ها را به HTTP تبدیل می‌کند با بدنه `{"error": {"code": "...", "message": "..."}}`.
8. هر تغییر مهم (ساخت، حذف، تغییر وضعیت، پرداخت، تغییر توکن) یک ردیف audit\_log می‌نویسد.
9. config فقط از env و با `pydantic-settings` خوانده می‌شود. هیچ secret در کد نیست.
10. لاگ JSON با `structlog` و `request_id` در هر خط. مقدار initData، JWT و شماره کارت هرگز لاگ نمی‌شود.
11. pagination با cursor روی `(created_at, id)`؛ حداکثر ۵۰ آیتم در هر صفحه.
12. همه endpointهای نوشتنی که ممکن است دوبار ارسال شوند (ساخت پرداخت، کسر توکن) هدر یا فیلد `idempotency_key` می‌گیرند.

## ۴. API

همه مسیرها زیر `/api/v1` هستند و به‌جز auth، webhook‌ها و health، هدر `Authorization: Bearer <JWT>` می‌خواهند. مسیرهای داده workspace با `/w/{ws}` شروع می‌شوند و dependency مشترک عضویت کاربر را بررسی می‌کند. مستندات خودکار در `/api/docs` فقط در محیط dev باز است.

### Auth و کاربر

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| POST | /auth/telegram | دریافت `init_data`، اعتبارسنجی، ساخت کاربر و workspace شخصی در اولین ورود، خروجی JWT و لیست workspaceها | ۱ |
| GET | /me | پروفایل، workspaceها، وضعیت قفل کانال | ۱ |
| GET | /me/gate | `{member, channel_url}`؛ با `?refresh=1` کش را دور می‌زند (حداکثر یک بار در ۳۰ ثانیه) | ۱ |

### Workspace

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| GET | /workspaces | لیست workspaceهای کاربر با نقش | ۱ |
| GET، PATCH | /w/{ws} | جزئیات و تغییر نام | ۱ |
| GET، POST، PATCH، DELETE | /w/{ws}/members | مدیریت اعضا | ۴ |
| POST | /w/{ws}/invites | لینک دعوت (deep link ربات) | ۴ |
| POST | /invites/{token}/accept | پذیرش دعوت | ۴ |

### Lab

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| GET | /test-types | taxonomy و اسکیمای metadata (کش طولانی) | ۱ |
| GET، POST | /w/{ws}/projects | لیست و ساخت پروژه | ۱ |
| GET، PATCH، DELETE | /w/{ws}/projects/{id} | جزئیات، ویرایش، حذف نرم | ۱ |
| GET | /w/{ws}/projects/{id}/samples | لیست نمونه‌ها با فیلتر تاریخ، وضعیت، prefix و cursor | ۱ |
| POST | /w/{ws}/samples | ساخت نمونه و تولید کد (project\_id در body) | ۱ |
| GET، PATCH، DELETE | /w/{ws}/samples/{id} | جزئیات (با runها و فایل‌ها)، ویرایش، حذف نرم | ۱ |
| POST | /w/{ws}/samples/{id}/repeat | تکرار سنتز به‌عنوان بچ جدید | ۱ |
| GET | /w/{ws}/samples/{id}/qr | تصویر QR با `?format=png` یا `svg` و برچسب کد | ۲ |
| GET | /qr/{qr\_token} | تبدیل توکن QR به `{workspace_id, sample_id}` اگر کاربر عضو باشد | ۲ |
| GET | /w/{ws}/samples/{id}/runs | لیست تست‌های نمونه | ۱ |
| POST | /w/{ws}/runs | ساخت تست (sample\_id در body) | ۱ |
| GET، PATCH، DELETE | /w/{ws}/runs/{id} | جزئیات، ویرایش وضعیت و metadata، حذف نرم | ۱ |
| POST | /w/{ws}/runs/{id}/rerun | تکرار تست با parent\_run\_id | ۱ |
| GET | /w/{ws}/runs/{id}/lineage | کل زنجیره تکرار | ۱ |
| GET | /w/{ws}/search | جستجو روی کد، نام ماده، نوع تست، بازه تاریخ و فیلتر JSONB | ۲ |

### Storage

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| POST | /w/{ws}/files/presign | ورودی: نام، mime، اندازه، kind، sample\_id یا test\_run\_id. خروجی: file\_id و URL موقت PUT | ۲ |
| POST | /w/{ws}/files/{id}/confirm | بررسی وجود و اندازه در S3، status = ready، به‌روزرسانی مصرف فضا | ۲ |
| GET | /w/{ws}/files/{id}/download | URL موقت GET | ۲ |
| DELETE | /w/{ws}/files/{id} | حذف نرم و آزاد کردن سهمیه | ۲ |
| GET | /w/{ws}/inbox | فایل‌های Quick Capture بدون نمونه | ۲ |
| POST | /w/{ws}/files/{id}/assign | اتصال فایل Inbox به نمونه یا تست | ۲ |

### Billing و پرداخت

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| GET | /w/{ws}/billing/summary | پلن، entitlements، موجودی توکن، مصرف فضا | ۳ |
| GET | /w/{ws}/billing/ledger | تاریخچه تراکنش‌های توکن | ۳ |
| GET | /products | محصولات فعال و قیمت | ۳ |
| POST | /w/{ws}/payments | ساخت درخواست پرداخت با product\_code و idempotency\_key. خروجی: مبلغ، شماره کارت، ref\_code، مهلت | ۳ |
| POST | /w/{ws}/payments/{id}/receipt/presign | URL آپلود عکس فیش | ۳ |
| POST | /w/{ws}/payments/{id}/submit | ثبت شماره پیگیری، ۴ رقم آخر کارت، زمان واریز؛ وضعیت pending\_review | ۳ |
| GET | /w/{ws}/payments | لیست درخواست‌ها و وضعیت | ۳ |
| POST | /w/{ws}/payments/{id}/cancel | لغو قبل از بررسی | ۳ |

### یکپارچه‌سازی و گزارش

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| POST | /w/{ws}/runs/{id}/chart-studio | بررسی entitlement و موجودی، صدور توکن یکبارمصرف، خروجی redirect\_url | ۳ |
| POST | /integrations/chart-studio/exchange | سرور به سرور، امضای HMAC؛ توکن را مصرف و داده خام و محورها را برمی‌گرداند | ۳ |
| POST | /integrations/chart-studio/webhook | سرور به سرور، امضای HMAC؛ دریافت خروجی نمودار | ۳ |
| POST | /w/{ws}/reports | ساخت job گزارش با scope و format | ۳ |
| GET | /w/{ws}/reports/{id} | وضعیت و لینک دانلود | ۳ |

### Admin (فقط is\_platform\_admin)

| متد | مسیر | کار | فاز |
| --- | --- | --- | --- |
| GET | /admin/payments | صف بررسی با فیلتر status | ۳ |
| POST | /admin/payments/{id}/approve | تایید و شارژ (idempotent) | ۳ |
| POST | /admin/payments/{id}/reject | رد با دلیل | ۳ |
| GET | /admin/users | جستجوی کاربر با telegram\_id یا username | ۳ |
| POST | /admin/workspaces/{id}/tokens | تنظیم دستی توکن (admin\_adjust) | ۳ |
| POST | /admin/workspaces/{id}/subscription | فعال‌سازی دستی اشتراک | ۳ |
| GET، PUT | /admin/flags و /admin/settings | مدیریت feature flags و app\_settings | ۳ |

### سیستم

- `GET /healthz`: زنده بودن پروسه.
- `GET /readyz`: اتصال DB و Redis.
- `POST /tg/webhook/{secret}`: webhook ربات که Caddy به کانتینر bot می‌فرستد، با هدر `X-Telegram-Bot-Api-Secret-Token`.

## ۵. توپولوژی Docker Compose

همه سرویس‌ها با یک Docker Compose روی یک VPS خارج از ایران اجرا می‌شوند و تنها پورت‌های عمومی ۸۰ و ۴۴۳ روی Caddy هستند. سرور باید خارج از ایران باشد چون تلگرام در ایران فیلتر است و سرور داخلی به api.telegram.org دسترسی ندارد.

*Diagram: همه درخواست‌ها از یک ورودی امن می‌گذرند و فایل‌ها مستقیم به فضای ذخیره می‌روند (توپولوژی Docker Compose · ۸ کانتینر روی یک VPS)*

خط چین مسیر آپلود است: مینی‌اپ فایل را با URL امضاشده مستقیم به Storage می‌فرستد و api فقط لینک می‌سازد.

| سرویس | image و فرمان | نقش | پورت | volume |
| --- | --- | --- | --- | --- |
| caddy | build از `infra/caddy` (Caddy 2 + خروجی build فرانت) | TLS خودکار، سرو فرانت، reverse proxy | ۸۰ و ۴۴۳ عمومی | caddy\_data، caddy\_config |
| migrate | image بک‌اند، `alembic upgrade head`، `restart: "no"` | اجرای migration قبل از بقیه | ندارد | ندارد |
| api | image بک‌اند، `uvicorn app.main:app --workers 2` | API اصلی | ۸۰۰۰ داخلی | ندارد |
| bot | همان image، `python -m app.bot` | webhook ربات | ۸۰۸۰ داخلی | ندارد |
| worker | همان image، `arq app.worker.WorkerSettings` | تسک‌های پس‌زمینه و cron | ندارد | ندارد |
| postgres | `postgres:16-alpine` | دیتابیس | ۵۴۳۲ فقط شبکه داخلی | pg\_data |
| redis | `redis:7-alpine` با `--appendonly yes` | کش، rate limit، صف ARQ | ۶۳۷۹ داخلی | redis\_data |
| storage | `chrislusf/seaweedfs` | ذخیره‌ساز S3 روی همان سرور (dev و prod) | ۸۳۳۳ داخلی | storage\_data |

**قواعد Compose**

- سه فایل: `compose.yml` (پایه)، `compose.dev.yml` (hot reload، Vite dev server، پورت‌های دیباگ)، `compose.prod.yml` (محدودیت منابع و لاگ).
- api، bot و worker به migrate با `condition: service_completed_successfully` و به postgres و redis با `service_healthy` وابسته‌اند.
- healthcheck: postgres با `pg_isready`، redis با `redis-cli ping`، api با `/healthz`.
- دو شبکه: `backend` با `internal: true` برای postgres و redis، و `edge` برای caddy، api، bot و worker که به اینترنت نیاز دارند.
- همه secretها در `.env` روی سرور، با نمونه بی‌مقدار در `.env.example`.

**Caddyfile**

- `handle /api/*` → `reverse_proxy api:8000`
- `handle /tg/*` → `reverse_proxy bot:8080`
- بقیه → `root /srv/web` با `try_files {path} /index.html` و `file_server`
- assetهای hash‌دار: `Cache-Control: public, max-age=31536000, immutable`؛ `index.html`: `no-cache`
- هدر `X-Frame-Options` گذاشته نمی‌شود، چون Telegram Web مینی‌اپ را در iframe باز می‌کند.
- فایل‌ها: Caddy مسیر `/{S3_BUCKET}/*` را به `storage:8333` می‌دهد تا URLهای presigned روی همان دامنه باشند.

## ۶. احراز هویت و قفل کانال

کاربر هرگز رمز نمی‌سازد: initData تلگرام در بک‌اند با HMAC-SHA256 تایید و یک JWT شصت‌دقیقه‌ای صادر می‌شود. عضویت کانال در Redis با TTL پانزده دقیقه کش و با رویداد chat\_member فوراً به‌روز می‌شود.

### اعتبارسنجی initData (`auth/telegram.py`)

1. فرانت رشته خام `Telegram.WebApp.initData` را به `POST /auth/telegram` می‌فرستد؛ هرگز `initDataUnsafe`.
2. بک‌اند با `parse_qsl(init_data, strict_parsing=True)` جفت‌ها را جدا و `hash` را خارج می‌کند. فقط `hash` حذف می‌شود؛ فیلد `signature` اگر باشد داخل رشته می‌ماند.
3. `data_check_string` = جفت‌های `key=value`، مرتب الفبایی، با `\n` به هم چسبیده.
4. `secret_key = HMAC_SHA256(key=b"WebAppData", msg=BOT_TOKEN)` به‌صورت bytes خام، نه hex.
5. `HMAC_SHA256(key=secret_key, msg=data_check_string).hexdigest()` با `hmac.compare_digest` با hash مقایسه می‌شود.
6. `auth_date` حداکثر ۲۴ ساعت قدیمی و حداکثر ۶۰ ثانیه در آینده (`AUTH_MAX_AGE_SECONDS=86400`).
7. فیلد `user` (JSON) خوانده و روی telegram\_id در users با upsert ذخیره می‌شود. کاربر is\_blocked خطای ۴۰۳ می‌گیرد.
8. اولین ورود در همان تراکنش: workspace شخصی، عضویت owner و ردیف token\_accounts ساخته می‌شود.
9. خروجی JWT با HS256 و claimهای `sub` (user\_id)، `tg` (telegram\_id)، `iat`، `exp` (۶۰ دقیقه). کلید `JWT_SECRET` حداقل ۳۲ بایت تصادفی.

- **تمدید:** refresh token نداریم. فرانت بعد از ۴۰۱ همان initData را دوباره می‌فرستد؛ اگر آن هم منقضی بود، پیام «مینی‌اپ را دوباره باز کنید» نمایش داده می‌شود.
- **تعویض ربات:** `TELEGRAM_BOT_TOKEN` اصلی است و `TELEGRAM_LEGACY_BOT_TOKENS` اختیاری. initData با هر کدام که معتبر باشد پذیرفته می‌شود تا اگر ربات مسدود شد، کاربران با ربات جدید به همان داده برسند.
- **Rate limit:** در Redis با الگوی fixed window (`INCR` + `EXPIRE`). `/auth/telegram` ده درخواست در دقیقه برای هر IP، بقیه ۱۲۰ در دقیقه برای هر کاربر. اعداد در env قابل تغییرند.
- **تست‌های اجباری:** داده سالم، یک فیلد دستکاری‌شده، توکن اشتباه، auth\_date منقضی، hash غایب، وجود فیلد signature. نمونه سالم در تست با یک helper ساخته می‌شود که خودش hash را با توکن تستی امضا می‌کند، و یک بار هم با initData واقعی از ربات dev امتحان می‌شود.

### قفل کانال (`auth/gate.py`)

1. تنظیمات: `REQUIRED_CHANNEL_ID` (مثل `-100...`) و `CHANNEL_URL`. ربات باید ادمین کانال باشد؛ بدون آن getChatMember و رویداد chat\_member کار نمی‌کنند.
2. `is_member(telegram_id)` اول کلید `gate:{telegram_id}` را در Redis می‌خواند.
3. اگر نبود، `getChatMember` صدا زده می‌شود. وضعیت member، administrator، creator و restricted با `is_member=true` یعنی عضو.
4. نتیجه مثبت با `EX 900` و منفی با `EX 60` ذخیره می‌شود تا کاربری که تازه عضو شده زود باز شود.
5. ربات با `allowed_updates` شامل `chat_member` تغییر وضعیت را می‌گیرد و کلید را فوراً بازنویسی می‌کند (خروج = 0، ورود = 1).
6. اگر تلگرام خطا یا ۴۲۹ داد، قفل fail-open است: نتیجه ۱ با `EX 60` و یک خط لاگ هشدار. قفل ابزار بازاریابی است، نه امنیتی.
7. اعمال با dependency به نام `require_gate` روی همه مسیرهای `/w/*` به‌جز billing و payments، تا کاربر بتواند برای برداشتن قفل اشتراک بخرد. اگر entitlement `channel_gate.required` برابر false باشد (Pro و تیمی)، بررسی انجام نمی‌شود.
8. عدم عضویت = خطای ۴۰۳ با کد `GATE_REQUIRED` و `channel_url`. فرانت صفحه عضویت را با دکمه `openTelegramLink` و دکمه «بررسی دوباره» (`/me/gate?refresh=1`) نشان می‌دهد.

یک شیء `Bot` مشترک aiogram در `core/telegram.py` (بدون polling) برای getChatMember در api و ارسال پیام در worker استفاده می‌شود. مرجع الگوریتم: [Telegram Mini Apps: init data](https://docs.telegram-mini-apps.com/platform/init-data).

## ۷. ذخیره‌سازی فایل

فایل‌ها با URL امضاشده PUT مستقیم از مینی‌اپ به S3 می‌روند و api فقط رکورد files و سهمیه را مدیریت می‌کند. ارائه‌دهنده (MinIO، آروان، R2) فقط با env عوض می‌شود.

### اینترفیس (`storage/provider.py`)

```python
class StorageProvider(Protocol):
    async def presign_put(self, key: str, content_type: str, expires: int = 900) -> str: ...
    async def presign_get(self, key: str, filename: str, expires: int = 300) -> str: ...
    async def head(self, key: str) -> ObjectInfo | None: ...      # size, etag
    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None: ...
    async def delete(self, key: str) -> None: ...
```

- پیاده‌سازی اصلی `S3StorageProvider` با `aioboto3`. env: `S3_ENDPOINT_URL`، `S3_PUBLIC_ENDPOINT_URL` (برای امضا با دامنه عمومی، وقتی آدرس داخلی فرق دارد)، `S3_REGION`، `S3_BUCKET`، `S3_ACCESS_KEY`، `S3_SECRET_KEY`، `S3_ADDRESSING_STYLE` (path برای MinIO و آروان).
- در تست‌ها `InMemoryStorageProvider` جایگزین می‌شود.
- presigned POST استفاده نمی‌شود چون R2 آن را ندارد. محدودیت اندازه در مرحله confirm اعمال می‌شود.

### جریان آپلود

1. `POST /w/{ws}/files/presign` با نام، content\_type، اندازه، kind و sample\_id یا test\_run\_id.
2. سرویس نقش member، `size <= MAX_UPLOAD_BYTES` (پیش‌فرض ۵۰۰ مگابایت در env) و سهمیه `storage_used_bytes + size <= storage.quota_bytes` را چک می‌کند.
3. رکورد files با status = pending و کلید `ws/{workspace_id}/{yyyy}/{mm}/{file_id}/{safe_name}` ساخته می‌شود. safe\_name فقط `[A-Za-z0-9._-]` دارد.
4. خروجی: `file_id`، `upload_url`، هدر `Content-Type` و `expires_in = 900`.
5. فرانت با XHR (برای نوار پیشرفت) فایل را PUT می‌کند.
6. `POST /files/{id}/confirm`: HEAD روی شیء، سپس به‌روزرسانی اتمیک `UPDATE workspaces SET storage_used_bytes = storage_used_bytes + :size WHERE id = :ws AND storage_used_bytes + :size <= :quota RETURNING id`. اگر ردیفی برنگشت، شیء حذف و فایل failed می‌شود.
7. بعد از confirm کار `post_process_file` در صف می‌رود: محاسبه sha256، تصویر کوچک برای عکس‌ها و (فاز ۴) پارس فرمت دستگاه.

### قواعد امنیت و نگهداری

- باکت خصوصی است. دانلود فقط با URL امضاشده ۵ دقیقه‌ای و `Content-Disposition: attachment` انجام می‌شود تا فایل HTML یا SVG آپلودشده اجرا نشود.
- CORS باکت: origin = `https://{DOMAIN}`، متدهای PUT، GET و HEAD، هدر Content-Type، expose ETag.
- cron ساعتی: فایل‌های pending قدیمی‌تر از ۲۴ ساعت بررسی و پاک می‌شوند.
- cron شبانه: شیء فایل‌هایی که بیش از ۷ روز deleted هستند حذف می‌شود. سهمیه همان لحظه حذف نرم آزاد می‌شود.

### Quick Capture از ربات

1. کاربر عکس یا فایل را با caption اختیاری به ربات می‌فرستد.
2. handler فقط کار `ingest_telegram_file` را در صف می‌گذارد و فوراً پاسخ «دریافت شد» می‌دهد.
3. worker با getFile فایل را دانلود، با `put_bytes` ذخیره و رکورد files را با source = bot و بدون نمونه (Inbox) ثبت می‌کند.
4. ربات پنج نمونه اخیر را با دکمه inline نشان می‌دهد تا فایل به یکی وصل شود، یا در Inbox بماند.
5. Bot API فقط فایل‌های تا ۲۰ مگابایت را با getFile می‌دهد. برای فایل بزرگ‌تر، ربات کاربر را به آپلود از مینی‌اپ هدایت می‌کند.

### گزینه‌های Storage

| گزینه | مزیت | محدودیت |
| --- | --- | --- |
| MinIO روی همان VPS | رایگان، شروع سریع، بدون وابستگی بیرونی | دیسک VPS محدود است و بکاپ جدا لازم دارد |
| آروان Object Storage | دیتاسنتر تهران یا تبریز، پرداخت ریالی، نزدیک به کاربر ایرانی | endpoint مثل `s3.ir-thr-at1.arvanstorage.com`؛ دسترسی بین‌المللی ممکن است در اختلال‌های شبکه قطع شود |
| Cloudflare R2 | بدون هزینه خروجی داده | پرداخت ارزی؛ برخی IPهای Cloudflare در ایران کند هستند |

**انتخاب T15:** SeaweedFS روی همان VPS (سرویس `storage` در compose)، چون مخزن نسخه رایگان MinIO بایگانی شده و دیگر به‌روزرسانی نمی‌شود. پیشنهاد قبلی: فاز ۱ و ۲ با MinIO. وقتی حجم یا تعداد کاربر بالا رفت، با تغییر env و یک اسکریپت `rclone sync` به آروان مهاجرت کنید. [مرجع endpointهای آروان در rclone](https://data-programs.gitbook.io/singularity/zh/cli-reference/storage/update/s3/arvancloud)

## ۸. Billing و پرداخت کارت‌به‌کارت

موجودی توکن هر workspace یک عدد کش‌شده است که فقط همراه یک ردیف Ledger و زیر قفل ردیف تغییر می‌کند. پرداخت نسخه اول کارت‌به‌کارت است: کاربر فیش می‌فرستد، ادمین در ربات با یک دکمه تایید می‌کند و شارژ با idempotency\_key یکتا فقط یک بار انجام می‌شود.

### Entitlements (`billing/entitlements.py`)

- ترتیب محاسبه: override منقضی‌نشده، سپس feature پلن اشتراک فعال، سپس feature پلن free.
- نتیجه در Redis با کلید `ent:{ws}` و TTL شصت ثانیه کش می‌شود و با هر تغییر اشتراک یا override پاک می‌شود.
- در کد هیچ `if plan == "pro"` وجود ندارد؛ فقط `ent.require("report.enabled")` یا `ent.get_int("storage.quota_bytes")`.

| feature\_key | free | pro | team |
| --- | --- | --- | --- |
| storage.quota\_bytes | ۵۰۰ مگابایت | ۲۰ گیگابایت | ۱۰۰ گیگابایت |
| channel\_gate.required | true | false | false |
| members.max | ۱ | ۱ | تعیین با Hadi |
| tokens.monthly\_grant | ۰ | تعیین با Hadi | تعیین با Hadi |
| chart\_studio.enabled | true | true | true |
| report.enabled | true | true | true |

هزینه توکنی هر سرویس (`cost.chart_studio`، `cost.report`) و هدیه ثبت‌نام (`gift.signup_tokens = 30`) در app\_settings هستند و بدون deploy تغییر می‌کنند.

### Token Ledger (`billing/ledger.py`)

تنها راه تغییر موجودی تابع `apply(ws, delta, reason, idempotency_key, ref_type, ref_id, actor)` است:

1. `SELECT ... FROM token_accounts WHERE workspace_id = :ws FOR UPDATE`
2. اگر ردیفی با همان idempotency\_key در token\_ledger هست، همان را برگردان (بدون تغییر).
3. `new = balance + delta`؛ اگر منفی شد، `InsufficientTokens` (HTTP 402).
4. `UPDATE token_accounts SET balance = new` و `INSERT token_ledger (..., balance_after = new)`.

- قفل اول گرفته می‌شود و بعد کلید چک می‌شود، پس دو درخواست هم‌زمان با یک کلید فقط یک بار اثر دارند. UNIQUE روی idempotency\_key لایه دوم حفاظت است.
- تریگر `token_ledger_immutable` هر UPDATE و DELETE روی ledger را رد می‌کند.
- اگر سرویسی بعد از کسر شکست خورد (مثلاً گزارش)، worker با reason = refund و کلید `refund:{original_key}` برمی‌گرداند.
- cron شبانه `reconcile_ledger` بررسی می‌کند جمع delta هر workspace با balance برابر باشد و اختلاف را لاگ می‌کند.
- تست اجباری هم‌زمانی: ۲۰ کسر موازی یک‌توکنی روی موجودی ۱۰ دقیقاً ۱۰ موفق و موجودی نهایی ۰.

| رویداد | idempotency\_key |
| --- | --- |
| هدیه ثبت‌نام (اولین عبور از قفل کانال) | `gift:signup:{user_id}` |
| خرید تاییدشده | `payment:{payment_request_id}` |
| سهمیه ماهانه اشتراک | `grant:{subscription_id}:{yyyymm}` |
| Chart Studio | `chart:{handoff_id}` |
| گزارش | `report:{report_job_id}` |
| بازگشت وجه | `refund:{original_key}` |
| تنظیم دستی ادمین | `admin:{uuid ساخته‌شده در کلاینت}` |

**اشتراک:** تایید محصول اشتراکی اگر اشتراک فعال از همان پلن باشد ends\_at را تمدید می‌کند، وگرنه اشتراک جدید می‌سازد. cron روزانه اشتراک‌های گذشته را expired می‌کند، سه روز قبل از پایان به کاربر پیام می‌دهد و سهمیه ماهانه را با کلید ماه واریز می‌کند.

### PaymentProvider (`payments/providers/`)

```python
class PaymentProvider(Protocol):
    code: str  # "manual_card"؛ بعداً "zarinpal" یا "idpay"
    async def start(self, req: PaymentRequest) -> PaymentInstruction: ...
    async def verify(self, req: PaymentRequest, data: dict) -> VerifyResult: ...
```

- `ManualCardProvider.start` شماره کارت، نام صاحب کارت، مبلغ دقیق و ref\_code را از app\_settings برمی‌گرداند. `verify` همان تصمیم ادمین است.
- درگاه بعدی (زرین‌پال یا IDPay) در `start` آدرس redirect و در `verify` نتیجه callback درگاه را برمی‌گرداند.
- `fulfill(payment_request)` مستقل از provider است: شارژ توکن یا فعال‌سازی اشتراک، در همان تراکنشی که status = approved می‌شود.

*Diagram: شارژ فقط بعد از تایید ادمین و فقط یک بار انجام می‌شود (چرخه درخواست پرداخت کارت‌به‌کارت · ۶ وضعیت)*

کاربر می‌تواند قبل از بررسی لغو کند (canceled). درخواست ردشده دوباره باز نمی‌شود و کاربر درخواست تازه می‌سازد.

### جریان کارت‌به‌کارت

1. کاربر محصول را انتخاب می‌کند. `POST /payments` درخواست awaiting\_receipt با snapshot مبلغ، ref\_code شش‌کاراکتری و مهلت ۲۴ ساعت می‌سازد. نمایش: شماره کارت، نام صاحب کارت، مبلغ دقیق به تومان و ref\_code.
2. کاربر فیش را می‌فرستد: در ربات (عکس، سپس شماره پیگیری به‌صورت متن) یا در صفحه وب پرداخت (آپلود presigned و فرم). وضعیت pending\_review می‌شود. sha256 عکس محاسبه می‌شود و فیش یا شماره پیگیری تکراری با partial unique index رد می‌شود.
3. worker پیام را به گروه خصوصی ادمین (`ADMIN_CHAT_ID`) می‌فرستد: عکس فیش، کاربر، محصول، مبلغ، شماره پیگیری، ۴ رقم آخر کارت، زمان، ref\_code و تعداد خریدهای قبلی کاربر، با دکمه‌های inline «تایید» و «رد». admin\_message\_id ذخیره می‌شود.
4. ادمین بعد از دیدن واریز در حساب بانکی «تایید» را می‌زند. callback\_data = `pay:approve:{id}`. ربات بررسی می‌کند `from.id` در `ADMIN_TELEGRAM_IDS` باشد و `payments.approve` را صدا می‌زند: قفل ردیف پرداخت، اگر وضعیت pending\_review نیست پاسخ «قبلاً بررسی شده»، وگرنه fulfill و audit.
5. بعد از commit: پیام ادمین ویرایش می‌شود (دکمه‌ها حذف، «تایید شد توسط ...» اضافه) و به کاربر پیام موفقیت می‌رود.
6. «رد» دلیل‌های آماده نشان می‌دهد: مبلغ نادرست، فیش ناخوانا، تکراری، واریز پیدا نشد. وضعیت rejected و پیام به کاربر.
7. صفحه `/admin/payments` در مینی‌اپ (فقط ادمین) همان سرویس‌ها را صدا می‌زند تا اگر ربات در دسترس نبود کار متوقف نشود.

**ضدتقلب:** سیستم نمی‌تواند واریز را تایید کند، پس ادمین همیشه حساب بانکی را چک می‌کند. حداکثر ۳ درخواست باز برای هر workspace. اختیاری: `payment.amount_jitter` در app\_settings چند تومان تصادفی به مبلغ اضافه می‌کند تا تطبیق با پیامک بانک ساده شود.

### ریسک سیاست تلگرام

تلگرام اعلام کرده پرداخت کالا و خدمات دیجیتال داخل ربات و مینی‌اپ، از جمله اشتراک و توکن، فقط باید با Stars انجام شود و در غیر این صورت ممکن است ربات برای کاربران موبایل نمایش داده نشود ([مستند Bot Payments](https://core.telegram.org/bots/payments-stars)، [اعلام نوامبر ۲۰۲۶](https://meduza.io/en/news/2026/11/18/telegram-to-bar-in-app-card-payments-for-digital-services-exempting-vpn-bots-in-authoritarian-countries)). کاهش ریسک: خرید و آپلود فیش در یک صفحه وب جدا روی دامنه خودمان (`/pay`) انجام می‌شود که مینی‌اپ آن را با `openLink` در مرورگر خارجی و با یک توکن ورود یک‌بارمصرف ۱۵ دقیقه‌ای باز می‌کند. داخل مینی‌اپ قیمت و دکمه خرید نیست؛ فقط موجودی و یک دکمه خنثی «مدیریت حساب». دریافت فیش در ربات پشت flag `payments.bot_receipts` است. چون داده به telegram\_id بسته است، در صورت مسدودی ربات با یک ربات جدید ادامه می‌دهیم.

## ۹. اتصال به Animated Chart Studio Pro

کاربر با یک توکن یک‌بارمصرف پنج‌دقیقه‌ای به Chart Studio می‌رود، داده خام سرور به سرور تحویل می‌شود و نمودار نهایی با webhook امضاشده به همان TestRun برمی‌گردد. توکن هنگام تحویل داده (exchange) کسر می‌شود، نه هنگام کلیک، پس اگر کاربر منصرف شود چیزی پرداخت نمی‌کند.

### امضای سرور به سرور

- هر درخواست بین دو سرور سه هدر دارد: `X-CS-Timestamp` (ثانیه unix)، `X-CS-Nonce` (حداقل ۱۶ بایت تصادفی)، `X-CS-Signature`.
- `signature = hex(HMAC_SHA256(CHART_STUDIO_SECRET, f"{timestamp}.{nonce}." + raw_body))`.
- گیرنده با `hmac.compare_digest` مقایسه می‌کند، اختلاف زمان را حداکثر ۳۰۰ ثانیه می‌پذیرد و nonce را با `SET cs:nonce:{nonce} 1 NX EX 600` در Redis ثبت می‌کند؛ nonce تکراری ۴۰۹ می‌گیرد.
- هر دو طرف همین قرارداد را پیاده می‌کنند. نمونه کد امضا در `docs/chart-studio-contract.md` داخل ریپو نگهداری می‌شود.

### مراحل

1. **مینی‌اپ:** روی صفحه تست، کاربر فایل خام را انتخاب و «رسم نمودار» را می‌زند: `POST /w/{ws}/runs/{id}/chart-studio` با `file_id`.
2. **api:** `chart_studio.enabled`، موجودی کافی (بدون کسر) و تعلق فایل به همان run را چک می‌کند. `token = secrets.token_urlsafe(32)` ساخته و فقط sha256 آن در chart\_handoffs با status = issued و `expires_at = now + 5m` ذخیره می‌شود. خروجی: `redirect_url = {CHART_STUDIO_BASE_URL}/import?t={token}` که فرانت با `openLink` باز می‌کند.
3. **Chart Studio → exchange:** `POST /integrations/chart-studio/exchange` با `{token}`. api در یک تراکنش: handoff با status = issued و منقضی‌نشده را قفل می‌کند، `ledger.spend(cost.chart_studio, key=chart:{handoff_id})`، status = consumed. خروجی: handoff\_id، URL موقت دانلود فایل (۱۰ دقیقه)، نام و mime فایل، نوع تست، کد نمونه، run\_at و پیشنهاد محورها از `test_types.metadata_schema["x-chart"]` (مثلاً XRD: x = 2θ (°)، y = Intensity (a.u.)).
4. **کاربر** نمودار را در Chart Studio طراحی می‌کند.
5. **Chart Studio → webhook:** `POST /integrations/chart-studio/webhook` با `{handoff_id, status: completed یا failed, outputs: [{url, mime, filename}]}`.
6. **api:** اگر handoff قبلاً completed است، همان ۲۰۰ را برمی‌گرداند (idempotent). اگر completed است، کار `import_chart_outputs` در صف می‌رود. اگر failed است، status = failed و refund با کلید `refund:chart:{handoff_id}`.
7. **worker:** خروجی‌ها را دانلود، با kind = chart و source = chart\_studio به همان run وصل و به کاربر در ربات با deep link پیام می‌دهد. دانلود فقط از host خود Chart Studio و با https مجاز است (جلوگیری از SSRF) و حداکثر اندازه هر خروجی ۲۰۰ مگابایت است.
8. **cron:** handoffهای issued منقضی‌شده بدون کسر توکن expired می‌شوند.

**تست‌های اجباری:** امضای درست و غلط، timestamp قدیمی، nonce تکراری، توکن مصرف‌شده، توکن منقضی، webhook تکراری، موجودی ناکافی هنگام exchange، URL خروجی با host غیرمجاز.

**گزارش Word/PDF هم همین الگو را دارد:** `POST /reports` موجودی را چک و job را queued می‌کند، worker هنگام شروع با کلید `report:{job_id}` کسر می‌کند، با `python-docx` فایل Word و با `WeasyPrint` از HTML فایل PDF می‌سازد (فونت وزیرمتن برای فارسی داخل image)، و در صورت خطا refund می‌کند.

## ۱۰. فرانت‌اند و UX بومی تلگرام

فرانت یک SPA با React، TypeScript و Vite است که رنگ و دکمه‌های خود را از تلگرام می‌گیرد، فارسی و RTL است، و با TanStack Query بین صفحات بدون لودینگ اضافه جابه‌جا می‌شود.

### پشته

- React + TypeScript در حالت `strict`، Vite، pnpm، React Router.
- `@twa-dev/sdk` برای WebApp API.
- Tailwind CSS که رنگ‌هایش به متغیرهای `--tg-theme-*` نگاشت شده‌اند؛ هیچ رنگ ثابتی در کد نیست.
- TanStack Query v5. از فاز ۲ کش با `@tanstack/query-async-storage-persister` و `idb-keyval` در IndexedDB ذخیره می‌شود (maxAge ۲۴ ساعت، buster = نسخه اپ).
- کلاینت API با `openapi-typescript` و `openapi-fetch` از OpenAPI بک‌اند تولید می‌شود (`pnpm gen:api`)؛ تایپ‌ها دستی نوشته نمی‌شوند.
- فرم‌ها با `react-hook-form` و `zod`.
- تاریخ با `Intl.DateTimeFormat('fa-IR', {timeZone: 'Asia/Tehran'})` که شمسی نشان می‌دهد؛ تاریخ سنتز شمسی و میلادی کنار هم.
- متن‌ها در `src/i18n/fa.ts`؛ انگلیسی بعداً با همان کلیدها.

### قواعد بومی تلگرام

1. شروع: `ready()`، `expand()`، `disableVerticalSwipes()` تا اسکرول فرم مینی‌اپ را نبندد.
2. **MainButton** اکشن اصلی هر صفحه است با hook `useMainButton(text, onClick, {enabled, loading})` که هنگام ارسال `showProgress` می‌گیرد. دکمه HTML تکراری برای همان کار نمی‌سازیم.
3. **BackButton** در همه مسیرهای غیرریشه با `useBackButton()` که به `navigate(-1)` وصل است.
4. **HapticFeedback:** `impactOccurred('light')` روی لمس آیتم، `notificationOccurred('success')` بعد از ذخیره و `'error'` بعد از خطا.
5. **تم:** از `themeParams` و رویداد `themeChanged`؛ حالت تاریک از `colorScheme`.
6. حذف با `showConfirm`؛ `alert()` مرورگر ممنوع.
7. لینک t.me با `openTelegramLink` و لینک بیرونی با `openLink`.
8. **Deep link:** `start_param` هنگام باز شدن خوانده می‌شود: `s_{qr_token}` به صفحه نمونه، `inbox` به Inbox.
9. **اسکن ویال:** دکمه «اسکن QR» با `showScanQrPopup` در خود مینی‌اپ (فاز ۲).
10. `CloudStorage` تلگرام برای تنظیمات کوچک مثل آخرین workspace.

### سرعت و Optimistic UI

- کد splitting در سطح مسیر، skeleton به‌جای spinner، prefetch داده صفحه بعد روی `touchstart`. هدف حجم JS اولیه: ۲۰۰ کیلوبایت gzip.
- mutationها با `onMutate` کش را فوراً به‌روز و در خطا rollback می‌کنند. برای ساخت نمونه که کد را سرور می‌سازد، ردیف موقت «در حال ثبت» تا رسیدن پاسخ نمایش داده می‌شود.
- JWT فقط در حافظه نگهداری می‌شود. با هر باز شدن مینی‌اپ initData تازه هست و دوباره مبادله می‌شود.
- بیرون از تلگرام: پیام «این برنامه فقط داخل تلگرام کار می‌کند». در dev مقدار `VITE_DEV_INIT_DATA` که اسکریپت `backend/scripts/make_init_data.py` با توکن ربات dev امضا می‌کند استفاده می‌شود.

### صفحات

| مسیر | صفحه | MainButton | فاز |
| --- | --- | --- | --- |
| / | لیست پروژه‌ها | پروژه جدید | ۱ |
| /p/:id | نمونه‌های پروژه با فیلتر | نمونه جدید | ۱ |
| /s/:id | پرونده نمونه: شرایط، تست‌ها، فایل‌ها، QR، تکرار سنتز | تست جدید | ۱ |
| /r/:id | تست: وضعیت، metadata، فایل‌ها، lineage، نمودار | آپلود فایل | ۱ و ۲ |
| /new/sample و /new/run | فرم ساخت | ذخیره | ۱ |
| /inbox | فایل‌های Quick Capture | ندارد | ۲ |
| /search | جستجو | ندارد | ۲ |
| /gate | عضویت کانال | عضو شدم | ۱ |
| /account | موجودی، پلن، فضا، دکمه «مدیریت حساب» | ندارد | ۳ |
| /admin/payments | صف پرداخت (فقط ادمین) | ندارد | ۳ |

صفحه وب پرداخت (`/pay`) بخشی از همین build است اما بدون SDK تلگرام و با ورود توکن یک‌بارمصرف کار می‌کند.

## ۱۱. ساختار مونوریپو

یک ریپوی git محلی با چهار بخش backend، frontend، infra و docs. هر تسک یک فایل در `docs/tasks/` دارد تا Gemini فقط همان را بخواند.

```text
chemlab/
├── GEMINI.md                 # قوانین ثابت برای Gemini (بخش ۱۶)
├── Makefile                  # up, migrate, lint, test, check, patch, deploy
├── .pre-commit-config.yaml
├── .env.example
├── compose.yml  compose.dev.yml  compose.prod.yml
├── patches/                  # خروجی make patch (در .gitignore)
├── docs/
│   ├── architecture.md       # لینک این سند + تصمیم‌های بعدی
│   ├── chart-studio-contract.md
│   └── tasks/T01.md ... T39.md
├── backend/
│   ├── Dockerfile            # python:3.12-slim + uv
│   ├── pyproject.toml  uv.lock  alembic.ini
│   ├── migrations/versions/
│   ├── scripts/make_init_data.py
│   ├── app/
│   │   ├── main.py           # FastAPI app factory
│   │   ├── worker.py         # ARQ WorkerSettings + cron
│   │   ├── core/             # config db redis uow errors logging ids
│   │   │                     # security ratelimit telegram flags settings_store pagination
│   │   ├── modules/          # auth workspaces lab storage billing
│   │   │                     # payments integrations reports admin
│   │   ├── bot/              # __main__.py + handlers/ (start capture receipts admin_review membership)
│   │   └── jobs/             # files payments billing charts reports cleanup
│   └── tests/
│       ├── conftest.py       # DB تست، factoryها، client، FakeTelegram، InMemoryStorage
│       ├── unit/
│       └── integration/
├── frontend/
│   ├── package.json  pnpm-lock.yaml  vite.config.ts  tsconfig.json  tailwind.config.ts
│   └── src/
│       ├── main.tsx  App.tsx  router.tsx
│       ├── api/              # client.ts، schema.d.ts (تولیدی)، queries/
│       ├── telegram/         # sdk useMainButton useBackButton haptics theme startParam
│       ├── features/         # auth gate projects samples runs files billing admin pay
│       ├── components/       # List Section Field Skeleton EmptyState Badge
│       ├── i18n/fa.ts
│       └── lib/              # dates format idempotency
└── infra/
    ├── caddy/Dockerfile      # multi-stage: build فرانت → caddy:2
    ├── caddy/Caddyfile
    └── scripts/              # deploy.sh backup.sh restore.sh post-receive
```

**نام‌گذاری**

- branch: `t05-samples`؛ commit: `T05: samples CRUD and code generator`.
- migration: `alembic revision --autogenerate -m "t05_samples"` با naming convention ثابت برای constraintها (`pk_`، `fk_`، `uq_`، `ix_`، `ck_`) در `core/db.py`.
- Pydantic: `SampleIn`، `SampleOut`، `SamplePatch`.
- شاخه اصلی `main` است و فقط با `git merge --squash` بعد از تایید تغییر می‌کند.

## ۱۲. تست و کنترل کیفیت بدون CI

چون GitHub Actions نداریم، دستور `make check` همان کار CI را داخل Docker انجام می‌دهد و خلاصه آن همراه هر patch برای بازبینی فرستاده می‌شود. patch بدون PASS بررسی نمی‌شود.

| ابزار | کار | تنظیم |
| --- | --- | --- |
| ruff | lint و format | line-length 100، قواعد E، F، I، B، UP، ASYNC، S |
| mypy | بررسی تایپ | `strict = true` با پلاگین pydantic |
| import-linter | منع import بین models و repository ماژول‌ها | contractها در pyproject |
| pytest + pytest-asyncio + httpx | تست unit و integration | `asyncio_mode = auto` |
| pytest-cov | پوشش | حداقل ۸۰٪ برای auth، billing، payments، integrations |
| alembic check | migration جاافتاده | اگر مدل با migration نخواند شکست می‌خورد |
| eslint + prettier + `tsc --noEmit` | فرانت | بدون `any` |
| vitest | تست hookها و utilهای فرانت | فقط منطق، نه UI |
| pre-commit | اجرای خودکار قبل از commit | ruff، ruff-format، eslint، prettier، detect-private-key، check-added-large-files |

**دستورهای Makefile**

```bash
make up        # compose.yml + compose.dev.yml up -d
make migrate   # alembic upgrade head داخل کانتینر api
make lint      # ruff + mypy + lint-imports + eslint + tsc
make test      # pytest با Postgres و Redis واقعی (profile test، داده روی tmpfs)
make check     # lint + test + alembic check → یک خط PASS یا FAIL با نام مرحله شکست‌خورده
make patch T=T05   # patches/T05.patch + patches/T05.check.txt
```

**راهبرد تست**

- تست روی Postgres واقعی اجرا می‌شود، نه SQLite، چون JSONB و `FOR UPDATE` لازم هستند.
- هر تست داخل یک تراکنش اجرا و rollback می‌شود. تست‌های هم‌زمانی با مارکر `@pytest.mark.concurrency` commit واقعی دارند و بعد از آن truncate می‌شود.
- جایگزین‌ها: `FakeTelegram` (پیام‌های ارسالی را ثبت و getChatMember را شبیه‌سازی می‌کند)، `InMemoryStorageProvider` و `time-machine` برای زمان.
- دسترسی بین workspaceها همیشه ۴۰۴ می‌دهد، نه ۴۰۳، تا وجود رکورد لو نرود.

| حوزه | حداقل تست |
| --- | --- |
| auth | شش حالت initData (بخش ۶)، JWT منقضی، کاربر مسدود، دو ورود هم‌زمان با یک workspace |
| جداسازی workspace | برای هر router: کاربر A داده B را نمی‌خواند و نمی‌نویسد |
| lab | ۲۰ ساخت موازی نمونه → کدهای B1 تا B20 بدون تکرار، rerun، lineage، metadata نامعتبر |
| storage | سهمیه، confirm بدون شیء، حذف و آزادسازی فضا |
| billing | هم‌زمانی ledger، idempotency، تریگر immutable، reconcile |
| payments | تایید دوباره بی‌اثر، فیش تکراری، انقضا، callback از غیرادمین |
| integrations | همه موارد بخش ۹ |

## ۱۳. استقرار روی VPS

یک VPS لینوکسی خارج از ایران با Docker کافی است. کد بدون GitHub با `git push` روی SSH به یک ریپوی bare روی همان سرور می‌رود و hook آن deploy را اجرا می‌کند. بکاپ شبانه رمزنگاری‌شده به یک Storage دوم می‌رود.

### سرور

- شروع: ۲ vCPU، ۴ گیگابایت RAM، ۸۰ گیگابایت SSD، Ubuntu 24.04 LTS، دیتاسنتر اروپایی (دسترسی به api.telegram.org لازم است). پرداخت ریالی از طریق فروشنده‌های داخلی VPS خارجی ممکن است.
- دامنه با رکورد A به IP سرور. Caddy گواهی TLS را خودکار می‌گیرد.
- بعد از راه‌اندازی، مینی‌اپ را از اینترنت ایران بدون VPN تست کنید. اگر کند یا مسدود بود، CDN آروان را جلوی دامنه بگذارید (origin همان VPS).

### راه‌اندازی اول

1. کاربر غیر root با sudo، ورود SSH فقط با کلید، `ufw` با پورت‌های ۲۲، ۸۰ و ۴۴۳، `fail2ban`، `unattended-upgrades`.
2. نصب Docker Engine و پلاگین compose.
3. ساخت ربات در BotFather، ثبت Mini App با `/newapp` و دکمه منو با آدرس `https://DOMAIN`. یک ربات dev جدا هم برای توسعه.
4. ربات را ادمین کانال کنید. یک گروه خصوصی ادمین بسازید، ربات را اضافه و `ADMIN_CHAT_ID` را بردارید.
5. ریپوی bare: `git init --bare /srv/chemlab.git` و hook `post-receive` که شاخه main را در `/srv/chemlab` checkout و `infra/scripts/deploy.sh` را اجرا می‌کند. روی سیستم Hadi: `git remote add prod ssh://user@SERVER/srv/chemlab.git`.
6. فایل `/srv/chemlab/.env` با `chmod 600` از روی `.env.example`.
7. اولین `git push prod main`. deploy.sh: `docker compose -f compose.yml -f compose.prod.yml build` سپس `up -d`؛ کانتینر migrate قبل از بقیه اجرا می‌شود.
8. `docker compose exec bot python -m app.bot set-webhook` با `secret_token` و `allowed_updates` شامل message، callback\_query، chat\_member و my\_chat\_member.
9. تست دود: `/api/v1/readyz`، باز کردن مینی‌اپ، ساخت یک نمونه.

### به‌روزرسانی بدون قطعی محسوس

- migrationها expand/contract هستند: ستون جدید nullable اضافه می‌شود، کد جدید deploy می‌شود، backfill انجام می‌شود و NOT NULL یا حذف ستون قدیمی در انتشار بعدی می‌آید. rename و drop هم‌زمان با تغییر کد ممنوع است.
- image قبل از `up` ساخته می‌شود، پس جایگزینی کانتینر چند ثانیه طول می‌کشد. تلگرام update‌های webhook ناموفق را دوباره می‌فرستد و asset‌های hash‌دار فرانت برای کاربر باز خراب نمی‌شوند.
- برای قطعی صفر در آینده: دو replica از api پشت Caddy با health check.

### بکاپ و پایش

- Postgres: cron شبانه `pg_dump -Fc`، رمزنگاری با `age`، آپلود به بکاپ‌خانه دوم (مثلاً یک باکت آروان)، نگهداری ۷ روزانه و ۴ هفتگی. `restore.sh` ماهی یک بار در کانتینر موقت تست می‌شود.
- اگر MinIO استفاده می‌شود: `rclone sync` شبانه به Storage دوم.
- `.env` جدا در password manager نگهداری می‌شود. ریپو سه نسخه دارد: سیستم Hadi، bare روی سرور و یک بکاپ دوره‌ای `git bundle`.
- لاگ: درایور json-file با `max-size: 10m` و `max-file: 5`.
- پایش: یک سرویس uptime بیرونی روی `/healthz`. خطاهای worker و شکست بکاپ با rate limit به گروه ادمین در تلگرام اعلام می‌شوند.

## ۱۴. گردش کار Gemini و بازبینی diff

هر تسک یک branch محلی، یک فایل patch و یک بازبینی در همین پروژه است. Gemini فقط GEMINI.md، فایل تسک و فایل‌های نام‌برده را می‌خواند و Claude فقط diff و خلاصه `make check` را.

| نقش | کار |
| --- | --- |
| Hadi | اجرای دستورها، دادن پرامپت به Gemini، آپلود patch، merge و deploy |
| Gemini | نوشتن کد و تست، اجرای `make check` تا PASS، commit |
| Claude | نوشتن دستور هر تسک، بازبینی diff، تایید ادغام یا لیست اصلاحات |

### چرخه هر تسک

1. Hadi دستور تسک Txx را از Claude می‌خواهد. خروجی حداکثر حدود ۴۰ خط است شامل هدف، فایل‌های مجاز، معیار پذیرش، تست‌ها و خارج از محدوده، و به‌عنوان `docs/tasks/Txx.md` ذخیره می‌شود.
2. `git checkout main && git checkout -b txx-name`
3. پرامپت به Gemini: «GEMINI.md و docs/tasks/Txx.md را بخوان و اجرا کن.»
4. Gemini کد می‌نویسد، `make check` را تا PASS اجرا و commit می‌کند.
5. `make patch T=Txx` دو فایل می‌سازد: `patches/Txx.patch` و `patches/Txx.check.txt`.
6. Hadi هر دو فایل را اینجا آپلود می‌کند (یا اگر کوتاه است، paste).
7. Claude فقط diff را بررسی می‌کند و یکی از دو خروجی را می‌دهد: «تایید ادغام» یا لیست شماره‌دار اصلاحات.
8. دور اصلاح: لیست به Gemini داده می‌شود، روی همان branch. فقط diff جدید ارسال می‌شود: `make patch T=Txx-r2 BASE=<آخرین commit بررسی‌شده>`.
9. بعد از تایید: `git checkout main && git merge --squash txx-name && git commit -m "Txx: ..."`، سپس در صورت نیاز `git push prod main`.

### `make patch`

```bash
BASE ?= main
patch:
	mkdir -p patches
	git diff --stat $(BASE)...HEAD > patches/$(T).check.txt
	$(MAKE) check 2>&1 | tail -n 30 >> patches/$(T).check.txt
	git diff $(BASE)...HEAD -- . ':(exclude)*.lock' ':(exclude)pnpm-lock.yaml' \
	  ':(exclude)frontend/src/api/schema.d.ts' > patches/$(T).patch
```

فایل‌های lock و تولیدی از patch حذف می‌شوند و فقط در آمار `--stat` می‌آیند.

### چک‌لیست بازبینی

1. دامنه تغییر با تسک یکی است و تغییر نامربوط ندارد.
2. هر کوئری فیلتر workspace\_id دارد و تست جداسازی هست.
3. migration هست، downgrade کار می‌کند، نام constraintها طبق convention است و داده از دست نمی‌رود.
4. تراکنش، قفل و idempotency در billing و payments درست است.
5. ورودی‌ها اعتبارسنجی و خطاها نگاشت شده‌اند؛ secret لاگ نمی‌شود.
6. تست‌ها معیار پذیرش را پوشش می‌دهند و `make check` PASS است.
7. استایل طبق GEMINI.md، بدون کد مرده، و diff (بدون تست) حدود ۳۰۰ خط.

### قالب خروجی بازبینی

```text
نتیجه: اصلاح لازم (۲ مورد)
1. backend/app/modules/lab/repository.py:42 — فیلتر workspace_id ندارد → .where(Sample.workspace_id == ctx.workspace_id)
2. migrations/versions/0005_samples.py — downgrade ایندکس GIN را حذف نمی‌کند → op.drop_index("ix_samples_conditions")
```

### قوانین صرفه‌جویی توکن

- Gemini ریپو را اسکن نمی‌کند؛ فقط فایل‌های نام‌برده در تسک.
- Claude ریپو را نمی‌خواند؛ اگر به فایلی خارج از diff نیاز باشد، فقط همان بخش را می‌خواهد.
- از لاگ‌ها فقط بخش شکست‌خورده فرستاده می‌شود.
- GEMINI.md انگلیسی است چون متن انگلیسی توکن کمتری مصرف می‌کند.

## ۱۵. نقشه راه فازبندی‌شده

کار در چهار فاز و ۳۹ تسک انجام می‌شود. هر تسک یک patch حدود ۳۰۰ خطی (بدون تست) است و تا تسک قبلی تایید نشود، بعدی شروع نمی‌شود. اگر تسکی بزرگ‌تر شد، هنگام نوشتن دستورش به a و b تقسیم می‌شود.

*Diagram: هر فاز وقتی تمام است که دروازه‌اش در محیط واقعی رد شود (نقشه راه · ۴ فاز، ۳۹ تسک، یک دروازه برای هر فاز)*

### فاز ۱: هسته و اسکلت

| تسک | عنوان | محتوا | معیار پذیرش |
| --- | --- | --- | --- |
| T01 | اسکلت ریپو و ابزار کیفیت | پوشه‌ها، pyproject با uv، ruff، mypy، pytest، import-linter، Makefile، pre-commit، .env.example، GEMINI.md، docs/tasks | `make lint` و `pre-commit run -a` روی ریپوی خالی PASS |
| T02 | Docker Compose پایه | Dockerfile بک‌اند، compose.yml و dev، postgres، redis، minio، api با /healthz و /readyz، Caddy با `tls internal` | `make up` و readyz برابر ۲۰۰؛ همه healthcheckها سبز |
| T03 | هسته بک‌اند | config، db async، uow با after\_commit، errors، structlog، UUIDv7، cursor pagination، Alembic async با naming convention | `alembic upgrade head` و `alembic check` بی‌خطا؛ تست error handler و cursor |
| T04 | users و workspaces | مدل و migration سه جدول هویت، WorkspaceCtx، بررسی نقش | downgrade کار می‌کند؛ تست نقش‌ها |
| T05 | احراز هویت | auth/telegram.py، `POST /auth/telegram`، `/me`، JWT، rate limit، make\_init\_data.py | شش تست initData، JWT منقضی، کاربر مسدود، دو ورود هم‌زمان = یک workspace |
| T06 | قفل کانال | core/telegram.py، gate service، require\_gate، `/me/gate`، FakeTelegram | cache hit بدون تماس تلگرام؛ TTL منفی ۶۰؛ fail-open؛ بدنه GATE\_REQUIRED |
| T07 | اسکلت ربات | webhook aiogram، /start با دکمه Mini App، handler chat\_member، دستور set-webhook، route /tg | secret اشتباه = ۴۰۱؛ chat\_member کش را عوض می‌کند |
| T08 | test\_types و projects | مدل، migration با seed ۲۱ نوع تست، CRUD پروژه | `/test-types` = ۲۱ مورد؛ ۴۰۴ بین workspace؛ حذف نرم |
| T09 | samples و کد نمونه | مدل، sample\_code\_counters، create، list، get، patch، delete، repeat | ۲۰ ساخت موازی = B1 تا B20؛ code تغییرناپذیر؛ repeat شرایط را کپی می‌کند |
| T10 | test\_runs و lineage | مدل، اعتبارسنجی metadata با jsonschema، status، rerun، lineage | rerun ریشه و attempt درست؛ sample نامطابق رد؛ metadata نامعتبر ۴۲۲ |
| T11 | اسکلت فرانت | Vite، React، Tailwind با تم تلگرام، RTL، router، hookهای MainButton و BackButton و haptics، کلاینت OpenAPI، ورود، صفحه gate | `pnpm build` و `tsc` سبز؛ داخل تلگرام وارد می‌شود؛ بیرون تلگرام پیام می‌دهد |
| T12 | صفحات پروژه و نمونه | لیست و ساخت پروژه، لیست نمونه با فیلتر، فرم و پرونده نمونه | ساخت با MainButton؛ BackButton؛ skeleton؛ به‌روزرسانی optimistic |
| T13 | صفحات تست | فرم با فیلدهای پویا از اسکیما، صفحه تست، تغییر وضعیت، rerun، نمای lineage | فرم XRD فیلدهای اسکیما را دارد؛ rerun در lineage دیده می‌شود |
| T14 | انتشار فاز ۱ | compose.prod، deploy.sh، post-receive، backup.sh، restore.sh، set-webhook | مینی‌اپ روی دامنه واقعی کار می‌کند؛ بکاپ ساخته و restore آزموده شد |

### فاز ۲: فایل‌ها و تجربه کاربری

| تسک | عنوان | محتوا | معیار پذیرش |
| --- | --- | --- | --- |
| T15 | Storage و فایل‌ها | StorageProvider با S3 و InMemory، جدول files، presign، confirm، download، delete، سهمیه موقت ۵۰۰ مگابایت | تست سهمیه، confirm بدون شیء، حذف و آزادسازی فضا |
| T16 | آپلود در فرانت | کامپوننت آپلود با XHR و پیشرفت و retry، لیست فایل، دانلود | آپلود ۱۰۰ مگابایتی از موبایل؛ قطع شبکه = retry |
| T17 | worker و Quick Capture | ARQ WorkerSettings، ingest\_telegram\_file، handler عکس و فایل، دکمه‌های اتصال | فایل بالای ۲۰ مگابایت پیام راهنما می‌گیرد؛ callback مالکیت را چک می‌کند |
| T18 | Inbox | `/inbox` و assign در API و مینی‌اپ | فایل به نمونه وصل و از Inbox خارج می‌شود |
| T19 | QR | qr\_token، تصویر QR با segno، `/qr/{token}`، deep link `s_`، اسکن با showScanQrPopup، صفحه چاپ برچسب | QR چاپ‌شده پرونده درست را باز می‌کند؛ کاربر غیرعضو ۴۰۴ |
| T20 | جستجو و کش آفلاین | `/search` با فیلتر JSONB، صفحه جستجو، persist کش در IndexedDB | EXPLAIN استفاده از GIN را نشان می‌دهد؛ باز شدن دوباره بدون لودینگ |
| T21 | پردازش و پاک‌سازی فایل | sha256، thumbnail با Pillow، cron پاک‌سازی pending و deleted | تست cronها با time-machine |

### فاز ۳: درآمد و یکپارچه‌سازی

| تسک | عنوان | محتوا | معیار پذیرش |
| --- | --- | --- | --- |
| T22 | Entitlements | plans، plan\_features، overrides، app\_settings، feature\_flags، کش، جایگزینی سهمیه موقت، gate بر اساس entitlement | override بر پلن غالب است؛ کش با تغییر پاک می‌شود |
| T23 | Token Ledger | token\_accounts با backfill، token\_ledger با تریگر، apply، reconcile، هدیه ثبت‌نام، summary و ledger | تست ۲۰ کسر موازی؛ idempotency؛ UPDATE روی ledger خطا می‌دهد |
| T24 | درخواست پرداخت | products، payment\_requests، ManualCardProvider، endpointهای کاربر، cron انقضا | فیش و شماره پیگیری تکراری رد؛ حداکثر ۳ درخواست باز |
| T25 | بررسی ادمین در ربات | ارسال به گروه ادمین، callback تایید و رد، fulfill، ویرایش پیام، اطلاع به کاربر، API ادمین | تایید دوباره بی‌اثر؛ callback غیرادمین رد؛ شارژ درست |
| T26 | چرخه اشتراک | فعال‌سازی و تمدید، cron انقضا، یادآوری، سهمیه ماهانه | تمدید روی اشتراک فعال؛ سهمیه هر ماه فقط یک بار |
| T27 | صفحه وب پرداخت و حساب | لینک ورود یک‌بارمصرف، صفحه `/pay`، صفحه `/account` | لینک بعد از ۱۵ دقیقه یا یک بار مصرف باطل است |
| T28 | Chart Studio بک‌اند | handoff، exchange، webhook، import\_chart\_outputs، chart-studio-contract.md | همه تست‌های بخش ۹ |
| T29 | Chart Studio فرانت | دکمه رسم نمودار، نمایش خروجی‌ها روی صفحه تست | رفت‌وبرگشت کامل با سرور آزمایشی Chart Studio |
| T30 | گزارش Word | report\_jobs، worker با python-docx، کسر و refund | گزارش یک پروژه با جدول نمونه‌ها و تست‌ها ساخته می‌شود |
| T31 | گزارش PDF و UI | WeasyPrint با فونت Vazirmatn، صفحه گزارش در مینی‌اپ | PDF فارسی درست راست‌به‌چپ است |
| T32 | پنل ادمین | صف پرداخت، جستجوی کاربر، تنظیم توکن، flags و settings در مینی‌اپ | فقط is\_platform\_admin دسترسی دارد |

### فاز ۴: تیم و تحلیل

| تسک | عنوان | محتوا | معیار پذیرش |
| --- | --- | --- | --- |
| T33 | workspace تیمی | ساخت workspace تیمی، سوییچر، نقش‌ها در UI | viewer نمی‌تواند بنویسد |
| T34 | دعوت اعضا | دعوت با deep link `inv_`، پذیرش، حذف عضو، تغییر نقش | توکن دعوت یک‌بارمصرف و منقضی‌شونده |
| T35 | billing تیمی | توکن مشترک، اعمال members.max، خرید پلن تیمی | عضو بیش از سقف رد می‌شود |
| T36 | چارچوب parser | رجیستری parser بر اساس نوع تست و پسوند، XRD و FTIR اول، پیش‌نمایش downsample‌شده | فایل نمونه XRD به JSON پیش‌نمایش تبدیل می‌شود |
| T37 | پیش‌نمایش نمودار در اپ | نمودار سبک (مثلاً uPlot) از داده پارس‌شده | نمودار روی موبایل بدون گیر رسم می‌شود |
| T38 | درگاه پرداخت (اختیاری) | ZarinpalProvider یا IDPay پشت همان PaymentProvider | callback تکراری بی‌اثر |
| T39 | Rust/PyO3 (فقط در صورت نیاز) | بازنویسی parser کند بعد از profiling | بهبود اندازه‌گیری‌شده نسبت به نسخه پایتون |

**دروازه‌ها:** فاز ۱ وقتی تمام است که یک کاربر واقعی در تلگرام پروژه، نمونه با کد و تست با rerun بسازد و restore بکاپ آزموده شود. فاز ۲ با آپلود ۱۰۰ مگابایتی از موبایل و اسکن QR روی ویال واقعی. فاز ۳ با یک خرید واقعی کارت‌به‌کارت از ثبت تا شارژ، یک نمودار رفت‌وبرگشت و reconcile سالم دفتر توکن. فاز ۴ با یک استاد و دو دانشجو در یک workspace با نقش‌های جدا.

## ۱۶. محتوای GEMINI.md

این فایل در ریشه ریپو قرار می‌گیرد و Gemini در هر تسک فقط همین و فایل تسک را می‌خواند. به انگلیسی است تا توکن کمتری مصرف شود. Hadi آن را قبل از T01 (همراه این سند به‌صورت \`docs/ARCHITECTURE.md\`) در ریپو می‌گذارد و فقط با تایید Claude تغییر می‌کند. Gemini این سند کامل را نمی‌خواند؛ هر فایل تسک جزئیات لازم را خودش دارد.

```markdown
# ChemLab ELN — rules for Gemini

## Product
Telegram Mini App + bot ELN for chemistry labs. Workspace > Project > Sample (batch) > TestRun.
Repeat synthesis = new sample with parent_sample_id. Repeat test = new run with parent_run_id.
Never overwrite or hard-delete lab records. Sample code: {prefix}-{YYMMDD}-B{n}, immutable.

## Stack
Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 async (asyncpg), Alembic, Redis 7,
  ARQ, Aiogram 3, aioboto3, uv. Frontend: React + TS strict + Vite, Tailwind, @twa-dev/sdk,
  TanStack Query, openapi-fetch, pnpm. Infra: Docker Compose (caddy api bot worker migrate
  postgres redis minio), Caddy.

## Layout
backend/app/core/*                infra code (config db uow errors ids telegram ...)
backend/app/modules/<m>/          models schemas repository service router deps errors
  m = auth workspaces lab storage billing payments integrations reports admin
backend/app/bot/  backend/app/jobs/  backend/tests/{unit,integration}
frontend/src/{api,telegram,features,components,i18n,lib}   infra/   docs/tasks/Txx.md

## Hard rules
1. Read ONLY this file, docs/tasks/<task>.md and files the task names. Do not scan the repo.
   docs/ARCHITECTURE.md (Persian) is read only for a section the task names.
2. Do ONLY the task. No unrelated refactors, renames or reformatting. Diff <= ~300 lines
   excluding tests. If it will be bigger, stop and say so.
3. A module imports only other modules' service.py and schemas.py, never models/repository.
4. router -> service -> repository. No queries in routers. No HTTP types in services.
5. Every query on workspace data filters by ctx.workspace_id. Cross-workspace access = 404.
6. Child tables: composite FK (workspace_id, parent_id). Soft delete with deleted_at.
7. Every model change = one Alembic migration with a working downgrade. Never edit an
   applied migration. Status columns: text + CHECK. IDs: UUIDv7 (core.ids). Times: UTC.
8. Services never commit; the unit of work does. Telegram calls and job enqueues go
   through uow.after_commit.
9. Token balance changes ONLY via billing ledger.apply() with a unique idempotency_key
   under SELECT ... FOR UPDATE. token_ledger is append-only.
10. Raise domain errors from core/errors.py. Never HTTPException inside services.
11. Config only via core/config.py. No secrets in code. Never log initData, JWT, card data.
12. Files move by presigned URL only. The API never streams file bytes.
13. Frontend: MainButton for the main action, BackButton on non-root routes,
    HapticFeedback, Telegram theme vars only, RTL, strings in i18n/fa.ts,
    API types generated by `pnpm gen:api` (never hand-written).
14. auth, billing, payments, integrations changes must include tests.

## Style
Python: full type hints, async only, ruff (line 100), mypy strict. Pydantic: XIn / XOut / XPatch.
TS: no any, function components, hooks in features/<x>/hooks.ts.
Commit message: "Txx: <summary>".

## Done means
- `make check` prints `CHECK: PASS` (its steps grow per task: ruff, mypy, lint-imports,
  pytest, then alembic check, eslint, tsc when those exist).
- Every acceptance criterion in docs/tasks/<task>.md is met, with a test where possible.
- Run `make patch T=<task>` and stop. Report in 5 lines max: files changed, anything skipped.
```

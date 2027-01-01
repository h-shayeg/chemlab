<div dir="rtl">

# راهنمای راه‌اندازی روی سرور

برنامه روی یک سرور خارج از ایران اجرا می‌شه. کد رو سرور خودش از GitHub می‌گیره. رمزها فقط توی یک فایل روی سرور می‌مونن و هیچ‌وقت وارد GitHub یا چت نمی‌شن.

## پیش‌نیازها

- **سرور:** خارج از ایران، Ubuntu 24.04، حداقل 2 هسته و 4 گیگ رم و 80 گیگ فضا.
- **دامنه:** یک رکورد از نوع `A` بساز که به IP سرور اشاره کنه.
- **ربات:** با [BotFather](https://t.me/BotFather) بساز. توکنش رو فقط روی سرور وارد کن.

توی دستورهای زیر، به‌جای `SERVER_IP` آدرس IP سرورت رو بذار.

## نصب بار اول

**۱. وصل شدن به سرور** (توی WSL):

```bash
ssh root@SERVER_IP
```

**۲. ساختن کلید خوندن کد** (از این‌جا به بعد همه‌چیز روی سروره):

```bash
apt-get update && apt-get install -y git
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

خطی که چاپ شد رو کپی کن و [این‌جا](https://github.com/h-shayeg/chemlab/settings/keys/new) اضافه کن. تیک `Allow write access` رو **نزن**.

**۳. گرفتن کد و آماده کردن سرور:**

```bash
git clone git@github.com:h-shayeg/chemlab.git /srv/chemlab
cd /srv/chemlab
bash infra/scripts/server-init.sh
```

اگه پرسید `Are you sure you want to continue connecting`، بنویس `yes`.

**۴. کلید پشتیبان (خیلی مهم):** آخر مرحله‌ی قبل دو دستور چاپ می‌شه. دستور اول کلید رو نشون می‌ده. کل متنش رو توی یک برنامه‌ی نگه‌داری رمز ذخیره کن، بعد دستور دوم رو بزن تا از سرور پاک بشه. **بدون این کلید، پشتیبان‌ها باز نمی‌شن.**

**۵. وارد کردن تنظیمات:**

```bash
bash infra/scripts/init-env.sh
```

دامنه، ایمیل، اسم کاربری ربات و توکن رو می‌پرسه. موقع تایپ توکن چیزی دیده نمی‌شه. کانال اجباری رو می‌تونی خالی بذاری.

**۶. روشن کردن برنامه:**

```bash
bash infra/scripts/deploy.sh
```

بار اول چند دقیقه طول می‌کشه. آخرش باید بنویسه `Deployed`.

**۷. تنظیم ربات** (توی BotFather، دستور `/mybots` و انتخاب ربات):

- از مسیر `Bot Settings` و `Configure Mini App`، گزینه‌ی `Enable Mini App` رو بزن و آدرس `https://دامنه‌ی‌تو` رو بده. بدون این، لینک دعوت دوستان باز نمی‌شه.
- از مسیر `Bot Settings` و `Menu Button` هم همون آدرس رو بده.
- اگه کانال اجباری گذاشتی، ربات رو ادمین کانال کن.

**۸. امتحان:** توی تلگرام به ربات `/start` بده، برنامه رو باز کن و یک پروژه و نمونه بساز.

## به‌روزرسانی

بعد از هر تغییری که ادغام شد، این رو توی WSL بزن:

```bash
ssh root@SERVER_IP 'bash /srv/chemlab/infra/scripts/deploy.sh'
```

قبل از به‌روزرسانی، خودش یک پشتیبان می‌گیره.

## عوض کردن تنظیمات

روی سرور:

```bash
cd /srv/chemlab
nano .env
bash infra/scripts/deploy.sh --no-pull
```

## پشتیبان‌گیری

هر شب ساعت ۳ بامداد به وقت ایران، یک پشتیبان رمزشده توی `/srv/backups` ساخته می‌شه (۷ تای روزانه و ۴ تای هفتگی).

**این پشتیبان‌ها روی همون سرورن.** اگه سرور از دست بره، اون‌ها هم می‌رن. برای همین هفته‌ای یک بار یک نسخه روی کامپیوترت بیار (توی WSL):

```bash
scp -r root@SERVER_IP:/srv/backups /mnt/c/Users/Lenovo/Downloads/chemlab-backups
```

## بازیابی

اول کلیدی که ذخیره کرده بودی رو روی سرور توی یک فایل بذار. دستور زیر رو بزن، کلید رو بچسبون، بعد `Ctrl+O` و `Enter` و `Ctrl+X`:

```bash
nano /root/restore.key
```

دیدن اسم پشتیبان‌ها:

```bash
ls /srv/backups/daily
```

امتحان سالم بودن پشتیبان (به داده‌ی اصلی دست نمی‌زنه). به‌جای `FILE` اسم فایل رو بذار:

```bash
cd /srv/chemlab
bash infra/scripts/restore.sh /srv/backups/daily/FILE /root/restore.key
```

برگردوندن واقعی: همون دستور با `--replace` در آخرش. ازت می‌پرسه و باید `yes` بنویسی. داده‌ی قبلی با اسم `chemlab_old` نگه داشته می‌شه.

بعد از کار، فایل کلید رو پاک کن:

```bash
rm /root/restore.key
```

## اگه مشکلی پیش اومد

این رو بزن و خروجیش رو بفرست. قبل از فرستادن نگاه کن که توکن یا رمزی توش نباشه:

```bash
cd /srv/chemlab
docker compose ps
docker compose logs --tail=50 api bot caddy migrate
```

</div>

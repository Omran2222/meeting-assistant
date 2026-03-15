# دليل نشر Meeting AI على Flathub / Bazzite

## المتطلبات الأساسية

```bash
# تثبيت أدوات Flatpak
sudo dnf install flatpak flatpak-builder  # Fedora / Bazzite
sudo apt install flatpak flatpak-builder  # Debian / Ubuntu

# إضافة Flathub remote
flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo

# تثبيت SDK المطلوب
flatpak install flathub org.freedesktop.Platform//23.08
flatpak install flathub org.freedesktop.Sdk//23.08
flatpak install flathub org.freedesktop.Sdk.Extension.python311
```

---

## الخطوة 1: تجهيز هوية التطبيق (App ID)

عدّل كل الملفات لتستبدل `YOUR_USERNAME` باسم حسابك على GitHub:

```bash
cd /home/amarty2030/meeting-assistant

# ابحث واستبدل في كل الملفات
grep -rl "YOUR_USERNAME" flatpak/ | xargs sed -i 's/YOUR_USERNAME/amarty2030/g'
grep -rl "YOUR_NAME" flatpak/ | xargs sed -i 's/YOUR_NAME/اسمك هنا/g'
```

---

## الخطوة 2: تحميل Python wheels مسبقاً

Flathub يبني في بيئة بدون إنترنت — يجب تحميل كل الـ wheels مسبقاً:

```bash
mkdir -p flatpak/wheels

pip3 download \
    PyQt5==5.15.10 \
    PyQt5-sip==12.13.0 \
    openai \
    requests \
    python-dotenv \
    numpy \
    sounddevice \
    faster-whisper \
    --dest flatpak/wheels/ \
    --platform manylinux_2_28_x86_64 \
    --python-version 311 \
    --only-binary=:all:
```

> إذا فشل بعض الحزم مع `--only-binary`، أزل هذا الخيار ونزّلها كـ source.

---

## الخطوة 3: بناء محلي واختبار

```bash
cd /home/amarty2030/meeting-assistant

flatpak-builder --force-clean build-dir \
    flatpak/io.github.amarty2030.MeetingAI.yaml

# تشغيل من build-dir
flatpak-builder --run build-dir \
    flatpak/io.github.amarty2030.MeetingAI.yaml meeting-ai
```

---

## الخطوة 4: تثبيت محلي للاختبار

```bash
flatpak-builder --user --install --force-clean build-dir \
    flatpak/io.github.amarty2030.MeetingAI.yaml

# تشغيل
flatpak run io.github.amarty2030.MeetingAI
```

---

## الخطوة 5: رفع على GitHub

```bash
# إنشاء مستودع عام على GitHub باسم: meeting-ai
git init
git add .
git commit -m "Initial release v1.0.0"
git remote add origin https://github.com/amarty2030/meeting-ai.git
git push -u origin main
```

---

## الخطوة 6: فتح PR على Flathub

1. Fork مستودع Flathub:
   ```
   https://github.com/flathub/flathub
   ```

2. أنشئ فرعاً جديداً باسم: `new-pr/io.github.amarty2030.MeetingAI`

3. أضف مجلداً جديداً:
   ```
   apps/io.github.amarty2030.MeetingAI/
   ├── io.github.amarty2030.MeetingAI.yaml       ← manifest
   └── io.github.amarty2030.MeetingAI.metainfo.xml ← metadata
   ```

4. افتح Pull Request باتباع قواعد Flathub:
   - https://docs.flathub.org/docs/for-app-authors/submission

---

## متطلبات Flathub الإلزامية قبل التقديم

| المتطلب | الحالة |
|---------|--------|
| `metainfo.xml` صالح | ✅ موجود |
| أيقونة SVG 128×128 | ✅ موجود في `assets/icon.svg` |
| لا شبكة أثناء البناء | ⚠ تأكد من تحميل كل wheels مسبقاً |
| `finish-args` محدودة | ✅ فقط صلاحيات ضرورية |
| لا `--filesystem=host:rw` | ✅ فقط `host:ro` للـ pactl |
| Screenshot واحد على الأقل | ❌ أضف screenshot قبل التقديم |
| `content_rating` موجود | ✅ موجود |
| `release` element | ✅ موجود |

---

## ملاحظات خاصة بـ Bazzite

Bazzite هو natively Flatpak-first. التطبيق سيعمل مباشرة بعد التثبيت من Flathub.

```bash
# على Bazzite — تثبيت مباشر بعد النشر
flatpak install flathub io.github.amarty2030.MeetingAI
```

لمتجر Bazaar (GNOME Software / KDE Discover) — التطبيق سيظهر تلقائياً بعد قبوله على Flathub.

---

## تحديث التطبيق لاحقاً

```bash
# عدّل version في metainfo.xml ثم:
git tag v1.0.1
git push origin v1.0.1

# افتح PR تحديث على مستودع Flathub الخاص بك
```

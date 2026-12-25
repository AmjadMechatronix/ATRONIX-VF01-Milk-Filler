# بناء كتالوج ATRONIX في InDesign

## 1. قبل التشغيل

ثبّت الخطوط الأربعة: Poppins SemiBold · Inter Regular · IBM Plex Sans Arabic SemiBold/Regular.
وفي InDesign فعّل دعم العربية:
`Preferences → Advanced Type → Complex Scripts`، ثم `Paragraph → World-Ready Composer`.
بلا هذا تظهر الحروف العربية مفككة ومن اليسار.

## 2. بناء المستند

`File → Scripts → atronix-catalog.jsx` ← نقرتان.

ينشئ السكربت: المستند A4 بالهوامش والشبكة، كل الـ Swatches بـ CMYK،
ثلاثة عشر Paragraph Style ونمط كائن واحد، أربع Master Pages، الغلاف،
صفحة لكل منتج وصفحة مواصفات معها، وصفحة الاتصال — ثم يكمل العدد إلى مضاعف 4.

**كل المحتوى في كائن `DATA` بأعلى الملف.** عدّله هناك وأعد التشغيل، ولا تعدّل أسفله.

## 3. ربط الصور

كل إطار صورة يحمل اسم ملفه في الـ Script Label.
لرؤيته: `Window → Utilities → Script Label` مع الإطار محدّدًا.

```
atronix_logo        شعار الغلاف
VF01P-50_hero       اللقطة البطلة
VF01P-50_detail     لقطة تفصيلية
VF01P-50_context    لقطة سياق الاستخدام
```

ضع الملفات في `docs/assets/` بالأسماء نفسها، ثم `File → Place` في كل إطار.
المواصفة: TIFF أو PNG · 300 ppi عند الحجم النهائي · CMYK · مسار قص للقطات العزل.

## 4. الدمج لعدة منتجات

منتج واحد: `DATA.products` يكفي.
عدة منتجات: `Window → Utilities → Data Merge → Select Data Source` ← `products.csv`.
الأعمدة التي تبدأ بـ `@` تُستورد كصور — ضع ملفاتها في `docs/assets/`.
احفظ `products.csv` بترميز **UTF-8 with BOM**، وإلا قرأ InDesign العربية رموزًا.

## 5. الفحص قبل التصدير

`Window → Output → Preflight`. يجب أن يكون صفرًا في:
- نص فائض (Overset Text)
- صورة تحت 300 ppi
- لون RGB
- خط مفقود

ثم `Type → Show Baseline Grid` وتأكد أن `Body` و `Step/Text` على الشبكة.

## 6. التصدير

| الغرض | الإعداد |
|---|---|
| الطباعة | `File → Export → PDF (Print)` ← **PDF/X-4:2010** ← Marks and Bleeds: Use Document Bleed + Crop Marks |
| العرض | نفس المسار ← Smallest File Size ← بلا علامات |

احفظ الناتج في `docs/release/` باسم `ATX-VF01-PC-001_RevA_print.pdf` و `_web.pdf`.

## 7. عند كل مراجعة

1. عدّل `DATA.doc.rev` و `DATA.doc.date` في السكربت.
2. أعد التشغيل في مستند جديد — لا تعدّل القديم يدويًا.
3. أضف سطرًا في جدول سجل المراجعات بآخر المستند المصدر في `docs/product/`.

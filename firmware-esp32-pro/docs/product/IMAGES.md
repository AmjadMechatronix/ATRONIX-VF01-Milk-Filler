# جدول الصور المطلوبة

كلها TIFF أو PNG · 300 ppi عند الحجم النهائي · CMYK · مسار قص للقطات العزل.
تُحفظ في `docs/assets/` بالاسم نفسه الموجود في عمود الملف.

**الاتساق عبر المجموعة:** نفس حرارة الإضاءة (5500 كلفن) · نفس الخلفية · الظل من
الأعلى يسارًا دائمًا · الجهاز بالزاوية نفسها في كل لقطة بطلة.

| # | المستند | الملف | نوع اللقطة | الحالة |
|---|---|---|---|---|
| 1 | PC · الغلاف | `atronix_logo` | الشعار متجهًا | ⬜ متوفر من ملف الهوية |
| 2 | PC · DS | `VF01P-50_hero.tif` | اللقطة البطلة | ⬜ لم تُلتقط |
| 3 | PC | `VF01P-50_detail.tif` | تفصيلية — الفوهة والشاشة | ⬜ لم تُلتقط |
| 4 | PC | `VF01P-50_context.tif` | سياق — الجهاز في محل | ⬜ لم تُلتقط |
| 5 | PC · SM | `VF01P-50_exploded.tif` | انفجارية | ⬜ لم تُرسم |
| 6 | QS | `QS-01.tif` … `QS-06.tif` | ست خطوات | ⬜ لم تُلتقط |
| 7 | UM | `UM-01.tif` | شاشة التعبئة | ⬜ تنتظر استقرار الواجهة |
| 8 | SM | `SM-wiring.svg` | مخطط الأسلاك متجهًا | ⬜ لم يُرسم |

---

## اللقطة البطلة — `VF01P-50_hero`

**الإخراج:** الجهاز بزاوية ثلاثة أرباع من الأمام، مرتفعًا 15 درجة فوق مستوى الشاشة
ليُقرأ المعروض عليها. عدسة 85 مم. ضوء رئيسي كبير ناعم من أعلى اليسار، وملء خفيف
من اليمين، وحافة ضوء على الحرف الخلفي. خلفية رمادية فاتحة متدرّجة. ظل اتصال ناعم
تحت القاعدة. الشاشة مضاءة وعليها شاشة اختيار الحجم.

**Prompt:**
`Industrial liquid filling machine on a light grey seamless gradient background, three-quarter front view, slightly elevated camera, 85mm lens, f/8, large soft key light from upper left, subtle rim light on the rear edge, soft contact shadow under the base, illuminated 3.5 inch control screen, brushed stainless steel and matte black housing, studio product photography, sharp focus throughout, 4:5`

**alt:** جهاز تعبئة ATRONIX VF-01 Pro بزاوية ثلاثة أرباع، وشاشته مضاءة على قائمة اختيار الحجم.

---

## اللقطة التفصيلية — `VF01P-50_detail`

**الإخراج:** الفوهة ولوحة الأزرار الستة في إطار واحد. عدسة ماكرو 100 مم، عمق ميدان
ضيق يُبقي الشاشة مقروءة والخلفية ذائبة. **يُبرز:** الأزرار الستة والفوهة — هما كل ما
يلمسه المشغّل.

**Prompt:**
`Macro detail of a stainless steel dispensing nozzle and a six-key membrane keypad on an industrial filling machine, 100mm macro lens, f/4, shallow depth of field, soft directional light from upper left, cool neutral white balance, crisp texture on brushed metal, dark blurred background, studio product photography, 3:2`

**alt:** الفوهة ولوحة الأزرار الستة عن قرب.

---

## لقطة السياق — `VF01P-50_context`

**الإخراج:** الجهاز على منضدة في محل ألبان، ويد تضع عبوة تحت الفوهة. الوجه خارج
الإطار — الجهاز هو الموضوع. ضوء نهار من نافذة جانبية. عدسة 35 مم.

**Prompt:**
`Industrial liquid filling machine on a clean stainless counter in a small dairy shop, a hand placing an empty bottle under the nozzle, face out of frame, natural daylight from a side window, 35mm lens, f/4, realistic working environment, warm neutral tones, documentary product photography, 3:2`

**alt:** يد تضع عبوة فارغة تحت فوهة الجهاز على منضدة محل ألبان.

---

## لقطات الخطوات — `QS-01` إلى `QS-06` و `UM-*`

**الإخراج الموحّد:** زاوية المشغّل نفسها في كل اللقطات. اليد في وضع الفعل لا في وضع
الإشارة. الجزء المتغيّر مُعلَّم بدائرة بلون `Atronix/Brass` تُضاف في InDesign لا في
الصورة. عدسة 50 مم. إضاءة مسطّحة بلا ظل حاد يخفي زرًا.

**Prompt (نموذج، يُبدَّل الفعل):**
`Over-the-shoulder view of an operator's hand pressing the OK key on an industrial filling machine control panel, 50mm lens, f/5.6, flat even lighting, no harsh shadows, screen clearly legible, neutral white balance, instructional photography, 3:2`

**alt (نموذج):** إصبع يضغط زر موافق على لوحة التحكم.

---

## صور الشاشة

**التقاط حقيقي من الجهاز، لا محاكاة.** وتُعاد مع كل `Rev.` يغيّر الواجهة.
لذلك لا تُلتقط صور دليل المشغّل قبل أن تستقر الواجهة — وإلا التُقطت مرتين.

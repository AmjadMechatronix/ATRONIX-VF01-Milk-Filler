/*
 * ATRONIX VF-01 Pro — بناء مستند الكتالوج في InDesign
 * ATX-VF01-PC-001 · Rev. A · 2026-12-05
 *
 * التشغيل:  InDesign → File → Scripts → atronix-catalog.jsx
 * عدّل المحتوى من كائن DATA أدناه وحده. لا تعدّل ما تحته.
 */

// ===================== المحتوى — عدّل هنا =====================
var DATA = {
    doc: {
        number: "ATX-VF01-PC-001",
        rev: "Rev. A",
        date: "2026-12-05",
        firmware: "7.2.0",
        brand: "ATRONIX",
        tagline: "Engineering Precision & Innovation",
        phone: "777443770",
        email: "Atronix2025@gmail.com",
        city: "صنعاء",
        rtl: true
    },
    products: [{
        sku: "VF01P-50",
        name: "ATRONIX VF-01 Pro",
        tagline: "يملأ العبوة بكمية مضبوطة، ويحسب ثمنها، ويسجّل الدفعة — بضغطة واحدة.",
        description: "محطة تعبئة سوائل غذائية بتحكم رقمي. تختار الحجم من خمسة محفوظة أو تُدخل أي كمية بين 50 و5000 مل، فتبدأ المضخة بإقلاع متدرّج يمنع الفوران، وتتباطأ قبل النهاية، وتفرمل كهربائيًا فلا تقطر.",
        benefits: [
            "إقلاع متدرّج 220 مللي ثانية وفرملة 40 مللي ثانية — لا رغوة ولا قطرة بين عبوة وأخرى.",
            "نبض 20 كيلوهرتز فوق حد السمع — ثماني ساعات عمل بلا صفير من المضخة.",
            "خمسة أحجام معايرة، كل حجم بسرعته وأزمنته — نفس المستوى صباحًا ومساءً.",
            "قطع الدوران الجاف خلال 3.5 ثانية — المضخة لا تتلف في خزان فارغ.",
            "مراقب حراسة 20 ثانية وإيقاف يدوي بموافق+رجوع — لا حالة معلّقة.",
            "تحديث لاسلكي بفحص SHA-256 وتراجع تلقائي — لا جهاز ميت عند العميل."
        ],
        outcome: "تعبئة متطابقة لا تعتمد على يد العامل ولا على عينه، وحساب وردية جاهز آخر اليوم.",
        useCase: "محل ألبان يعبّئ 200 عبوة يوميًا: كان العامل يوقف الصنبور بعينه عند خط تقديري، والحساب يُجمع من ورقة. الآن يختار الحجم ويضغط موافق، والجهاز يخصم من الخزان ويحسب الثمن ويطبع تقرير الوردية.",
        specs: [
            ["المتحكّم", "ESP32 · MicroPython"],
            ["الشاشة", "ILI9488 · 3.5\" · 480×320"],
            ["سائق المضخة", "BTS7960 · نبض 20 kHz"],
            ["الأحجام", "خمسة محفوظة + 50–5000 مل"],
            ["الخزان", "50 لترًا مسجّلة"],
            ["الغسيل CIP", "1–60 دقيقة · 20–100٪"],
            ["الشبكة", "واي فاي 2.4 GHz · ATRONIX-VF01"],
            ["اللغة", "عربية كاملة + إنجليزية"]
        ],
        limits: [
            "لا يحمل اعتماد مترولوجيا قانونية.",
            "لا يرى شبكات واي فاي 5 جيجاهرتز.",
            "لا يعمل بالإعدادات على الشاشة ولوحة الويب معًا.",
            "دورة CIP تشطف المسار ولا تحل محل التعقيم الحراري."
        ],
        images: ["VF01P-50_hero", "VF01P-50_detail", "VF01P-50_context"]
    }]
};

// ===================== مواصفة المستند =====================
var SPEC = {
    pageW: 210, pageH: 297, bleed: 3, slug: 5,
    mTop: 20, mBottom: 22, mInside: 22, mOutside: 16,
    columns: 12, gutter: 4,
    baseline: 4, baselineStart: 20,
    swatches: [
        ["Atronix/Ink",      [0, 0, 0, 100]],
        ["Atronix/Graphite", [0, 0, 0, 72]],
        ["Atronix/Steel",    [0, 0, 0, 28]],
        ["Atronix/Paper",    [0, 0, 0, 4]],
        ["Atronix/Brass",    [18, 26, 62, 6]]
    ],
    styles: [
        // name, size, leading, color, case, tracking
        ["H1/Product",      34, 38, "Atronix/Ink",      "normal", -10],
        ["H2/Section",      20, 26, "Atronix/Ink",      "normal",   0],
        ["H3/Label",         9, 12, "Atronix/Graphite", "upper",   80],
        ["Body",           9.5, 16, "Atronix/Ink",      "normal",   0],
        ["Lead",            12, 20, "Atronix/Graphite", "normal",   0],
        ["Step/Number",     14, 18, "Atronix/Brass",    "normal",   0],
        ["Step/Text",      9.5, 16, "Atronix/Ink",      "normal",   0],
        ["Spec/Key",       8.5, 12, "Atronix/Graphite", "normal",   0],
        ["Spec/Value",     8.5, 12, "Atronix/Ink",      "normal",   0],
        ["Callout/Warning",  9, 13, "Atronix/Ink",      "normal",   0],
        ["Fault/Code",       9, 12, "Atronix/Ink",      "normal",   0],
        ["Caption",        7.5, 11, "Atronix/Graphite", "normal",   0],
        ["Folio",            8, 10, "Atronix/Brass",    "normal",   0]
    ]
};

// ===================== البناء =====================
(function () {
    var oldUnits, doc;

    function mm(v) { return v + "mm"; }

    function makeSwatches(d) {
        for (var i = 0; i < SPEC.swatches.length; i++) {
            var nm = SPEC.swatches[i][0], val = SPEC.swatches[i][1], sw;
            try { sw = d.colors.itemByName(nm); sw.name; }
            catch (e) { sw = d.colors.add(); }
            sw.name = nm;
            sw.model = ColorModel.PROCESS;
            sw.space = ColorSpace.CMYK;
            sw.colorValue = val;
        }
    }

    function makeStyles(d) {
        for (var i = 0; i < SPEC.styles.length; i++) {
            var s = SPEC.styles[i], ps;
            try { ps = d.paragraphStyles.itemByName(s[0]); ps.name; }
            catch (e) { ps = d.paragraphStyles.add({ name: s[0] }); }
            ps.pointSize = s[1];
            ps.leading = s[2];
            try { ps.fillColor = d.colors.itemByName(s[3]); } catch (e) {}
            ps.capitalization = (s[4] === "upper") ? Capitalization.ALL_CAPS : Capitalization.NORMAL;
            ps.tracking = s[5];
            ps.alignToBaseline = (s[0] === "Body" || s[0] === "Step/Text");
            if (DATA.doc.rtl) {
                try { ps.paragraphDirection = ParagraphDirectionOptions.RIGHT_TO_LEFT_DIRECTION; } catch (e) {}
                try { ps.composer = "Adobe World-Ready Paragraph Composer"; } catch (e) {}
                try { ps.justification = Justification.RIGHT_ALIGN; } catch (e) {}
            }
        }
        // نمط الكائن لإطارات الصور
        var os;
        try { os = d.objectStyles.itemByName("Image/Frame"); os.name; }
        catch (e) { os = d.objectStyles.add({ name: "Image/Frame" }); }
        try {
            os.enableStroke = true;
            os.strokeWeight = 0.5;
            os.strokeColor = d.colors.itemByName("Atronix/Steel");
        } catch (e) {}
    }

    function textFrame(page, x, y, w, h, style, content) {
        var f = page.textFrames.add({
            geometricBounds: [mm(y), mm(x), mm(y + h), mm(x + w)]
        });
        f.contents = content;
        try { f.parentStory.appliedParagraphStyle = doc.paragraphStyles.itemByName(style); } catch (e) {}
        if (DATA.doc.rtl) { try { f.parentStory.storyPreferences.storyDirection = StoryDirectionOptions.RIGHT_TO_LEFT_DIRECTION; } catch (e) {} }
        return f;
    }

    function imageFrame(page, x, y, w, h, label) {
        var f = page.rectangles.add({
            geometricBounds: [mm(y), mm(x), mm(y + h), mm(x + w)]
        });
        f.label = label;                 // Script Label = اسم ملف الصورة
        try { f.appliedObjectStyle = doc.objectStyles.itemByName("Image/Frame"); } catch (e) {}
        return f;
    }

    function rule(page, x, y, w) {      // خط 0.5pt بلون Steel أعلى كل عنوان قسم
        var l = page.graphicLines.add({
            geometricBounds: [mm(y), mm(x), mm(y), mm(x + w)]
        });
        l.strokeWeight = 0.5;
        try { l.strokeColor = doc.colors.itemByName("Atronix/Steel"); } catch (e) {}
        return l;
    }

    function corner(page, x, y) {       // زاوية مثلثية 12 مم مشتقة من الشعار
        var p = page.polygons.add();
        p.paths[0].entirePath = [
            [mm(x), mm(y)], [mm(x + 12), mm(y)], [mm(x), mm(y + 12)]
        ];
        try {
            p.fillColor = doc.colors.itemByName("Atronix/Brass");
            p.strokeColor = doc.swatches.itemByName("None");
        } catch (e) {}
        return p;
    }

    function docHeaderLine() {
        return DATA.doc.number + " · " + DATA.doc.rev + " · " + DATA.doc.date +
               " · يسري على الفيرموير " + DATA.doc.firmware + "+";
    }

    // ---- 1. المستند ----
    oldUnits = app.scriptPreferences.measurementUnit;
    app.scriptPreferences.measurementUnit = MeasurementUnits.MILLIMETERS;

    doc = app.documents.add();
    with (doc.documentPreferences) {
        pageWidth = mm(SPEC.pageW);
        pageHeight = mm(SPEC.pageH);
        facingPages = true;
        documentBleedTopOffset = mm(SPEC.bleed);
        documentBleedBottomOffset = mm(SPEC.bleed);
        documentBleedInsideOrLeftOffset = mm(SPEC.bleed);
        documentBleedOutsideOrRightOffset = mm(SPEC.bleed);
        slugBottomOffset = mm(SPEC.slug);
    }
    with (doc.marginPreferences) {
        top = mm(SPEC.mTop); bottom = mm(SPEC.mBottom);
        left = mm(SPEC.mInside); right = mm(SPEC.mOutside);
        columnCount = SPEC.columns; columnGutter = mm(SPEC.gutter);
    }
    with (doc.gridPreferences) {
        baselineStart = mm(SPEC.baselineStart);
        baselineDivision = mm(SPEC.baseline);
        baselineGridShown = true;
    }
    doc.viewPreferences.rulerOrigin = RulerOrigin.PAGE_ORIGIN;

    makeSwatches(doc);
    makeStyles(doc);

    // ---- 2. الصفحات الرئيسية ----
    var masters = {};
    var names = [["A", "Cover"], ["B", "Content"], ["C", "Spec"], ["D", "Back"]];
    for (var i = 0; i < names.length; i++) {
        var m;
        try { m = doc.masterSpreads.itemByName(names[i][0] + "-" + names[i][1]); m.name; }
        catch (e) { m = doc.masterSpreads.add(); }
        m.namePrefix = names[i][0];
        m.baseName = names[i][1];
        masters[names[i][0]] = m;
    }
    // ترقيم الصفحات على B-Content
    var mp = masters["B"].pages[0];
    var folio = mp.textFrames.add({
        geometricBounds: [mm(SPEC.pageH - 16), mm(SPEC.mOutside), mm(SPEC.pageH - 8), mm(SPEC.pageW - SPEC.mInside)]
    });
    folio.contents = SpecialCharacters.AUTO_PAGE_NUMBER;
    try { folio.parentStory.appliedParagraphStyle = doc.paragraphStyles.itemByName("Folio"); } catch (e) {}

    // ---- 3. الغلاف ----
    var cover = doc.pages[0];
    cover.appliedMaster = masters["A"];
    corner(cover, SPEC.pageW - 12, 0);
    imageFrame(cover, SPEC.mOutside, 40, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 120, "atronix_logo");
    textFrame(cover, SPEC.mOutside, 175, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 14, "H1/Product", DATA.doc.brand);
    textFrame(cover, SPEC.mOutside, 190, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 10, "Lead", DATA.doc.tagline);
    textFrame(cover, SPEC.mOutside, 250, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 12, "H3/Label", docHeaderLine());

    // ---- 4. صفحة لكل منتج ----
    for (var p = 0; p < DATA.products.length; p++) {
        var it = DATA.products[p];
        var pg = doc.pages.add(LocationOptions.AT_END);
        pg.appliedMaster = masters["B"];

        var x = SPEC.mOutside;
        var w = SPEC.pageW - SPEC.mOutside - SPEC.mInside;
        var y = SPEC.mTop;

        textFrame(pg, x, y, w, 6, "H3/Label", it.sku);                       y += 8;
        textFrame(pg, x, y, w, 14, "H1/Product", it.name);                   y += 16;
        textFrame(pg, x, y, w, 10, "Lead", it.tagline);                      y += 14;
        imageFrame(pg, x, y, w, 70, it.images[0]);                           y += 72;
        textFrame(pg, x, y, w, 3, "Caption", "IMG: " + it.images[0]);        y += 6;
        textFrame(pg, x, y, w, 20, "Body", it.description);                  y += 24;

        rule(pg, x, y, w);                                                   y += 3;
        textFrame(pg, x, y, w, 8, "H2/Section", "المزايا");                  y += 10;
        var bl = "";
        for (var b = 0; b < it.benefits.length; b++) { bl += it.benefits[b] + "\r"; }
        textFrame(pg, x, y, w, it.benefits.length * 7, "Body", bl);

        // ---- صفحة المواصفات ----
        var sp = doc.pages.add(LocationOptions.AT_END);
        sp.appliedMaster = masters["C"];
        corner(sp, SPEC.pageW - 12, 0);
        var sy = SPEC.mTop;
        rule(sp, x, sy, w);                                                  sy += 3;
        textFrame(sp, x, sy, w, 8, "H2/Section", "ماذا يعني هذا لك");        sy += 10;
        textFrame(sp, x, sy, w, 14, "Lead", it.outcome);                     sy += 18;

        rule(sp, x, sy, w);                                                  sy += 3;
        textFrame(sp, x, sy, w, 8, "H2/Section", "حالة استخدام");            sy += 10;
        textFrame(sp, x, sy, w, 24, "Body", it.useCase);                     sy += 28;
        imageFrame(sp, x, sy, w, 50, it.images[2]);                          sy += 52;
        textFrame(sp, x, sy, w, 3, "Caption", "IMG: " + it.images[2]);       sy += 8;

        rule(sp, x, sy, w);                                                  sy += 3;
        textFrame(sp, x, sy, w, 8, "H2/Section", "المواصفات الفنية");        sy += 10;
        var kw = w * 0.45;
        for (var s = 0; s < it.specs.length; s++) {
            textFrame(sp, x, sy, kw, 5, "Spec/Key", it.specs[s][0]);
            textFrame(sp, x + kw, sy, w - kw, 5, "Spec/Value", it.specs[s][1]);
            sy += 6;
        }
        sy += 4;
        rule(sp, x, sy, w);                                                  sy += 3;
        textFrame(sp, x, sy, w, 8, "H2/Section", "ما لا يفعله الجهاز");      sy += 10;
        var ll = "";
        for (var l = 0; l < it.limits.length; l++) { ll += it.limits[l] + "\r"; }
        textFrame(sp, x, sy, w, it.limits.length * 6, "Callout/Warning", ll);
    }

    // ---- 5. صفحة الاتصال ----
    var back = doc.pages.add(LocationOptions.AT_END);
    back.appliedMaster = masters["D"];
    textFrame(back, SPEC.mOutside, 100, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 12, "H2/Section", DATA.doc.brand);
    textFrame(back, SPEC.mOutside, 114, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 24, "Body",
        DATA.doc.tagline + "\r" + DATA.doc.phone + "\r" + DATA.doc.email + "\r" + DATA.doc.city);
    textFrame(back, SPEC.mOutside, 250, SPEC.pageW - SPEC.mOutside - SPEC.mInside, 10, "H3/Label", docHeaderLine());

    // ---- 6. عدد الصفحات مضاعف 4 ----
    while (doc.pages.length % 4 !== 0) { doc.pages.add(LocationOptions.AT_END); }

    app.scriptPreferences.measurementUnit = oldUnits;
    alert("تم بناء المستند: " + doc.pages.length + " صفحة.\n" +
          "اربط الصور من Links، واقرأ BUILD.md للخطوات الباقية.");
})();

"""مكان واحد يعرّف شكل المشروع: أي ملف فيرموير، وكيف يُبنى، وما يُرفع إلى اللوحة.

كل أداة (deploy.py و atronox_sync.py) تقرأ من هنا، فلا تتفرّق القوائم.
تخطيط المستودع:
    firmware/           مصادر الفيرموير  (تُبنى إلى .mpy)
    firmware/assets/    assets.bin و admin.html والشعارات  (تُرفع كما هي)
    build/              ناتج mpy-cross   (غير متتبّع في git)
    tools/              أدوات المضيف
    tests/hardware/     اختبار كل قطعة على حدة
    tests/flow/         اختبارات حساس التدفق والمعايرة
    docs/               التوثيق وسجل الإصدارات
    legacy/             نسخ قديمة بملف واحد — ليست للتشغيل
جذر اللوحة مسطّح: كل ما في القوائم أدناه يُرفع إلى "/" مباشرة لأن
MicroPython يستورد من الجذر فقط.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIRMWARE = os.path.join(ROOT, "firmware")
ASSETS = os.path.join(FIRMWARE, "assets")
BUILD = os.path.join(ROOT, "build")
TESTS = os.path.join(ROOT, "tests", "hardware")

# وحدات تُبنى إلى .mpy لتوفير الذاكرة. الترتيب لا يهم.
MODULES = (
    "pins",                      # يُبنى أولًا: كل الباقي يستورده
    "fault_codes",               # جدول رموز الأعطال: يستورده كل موضع عرض
    "app_core", "tft_drv", "cfg_util", "ops_log", "api_ops",
    "admin_api", "admin_ota", "admin_ext", "net_web", "net_setup",
    "ui_screens", "ui_idle", "ui_set", "ui_menu",
    "ui_a", "ui_b", "ui_c", "ui_d", "ui_dcfg", "ui_e", "ui_f", "ui_m", "ui_w",
)

# تُرفع كمصدر .py: main.py نقطة الدخول ويجب أن تُقرأ بالعين عند الإنقاذ.
SOURCE_FILES = ("main.py",)

# تُرفع كما هي من firmware/assets
ASSET_FILES = (
    "assets.bin", "ar_pack.bin", "admin.html.gz",
    "lb_a_ico.bin", "lb_a_logo.bin", "lb_cip_due.bin",
    "lb_kp_rng.bin", "lb_no_bot.bin", "lb_u_wake.bin",
)

# أعلام mpy-cross. xtensawin لازمة لـ tft_drv (كود viper)، و-O1 يحذف
# التوكيدات وسلاسل التوثيق. تغييرها يغيّر كل بصمة .mpy — لا تُعدّل بلا سبب.
MPY_FLAGS = ("-march=xtensawin", "-O1")

# ملفات تُنشَأ على اللوحة نفسها ولا تُرفع أبدًا: ستمسح إعدادات العميل.
BOARD_ONLY = ("config.json", "stats.json", "wifi.txt", "events.log", "upd.txt", "boot.py")


def test_set():
    """اختبارات العتاد كمصدر .py: تُرفع عند الطلب فقط (--tests)، لأنها أدوات
    ورشة لا جزء من الفيرموير، وتُقرأ بالعين على اللوحة عند الإنقاذ."""
    import glob
    out = []
    for path in sorted(glob.glob(os.path.join(TESTS, "*.py"))):
        out.append((path, os.path.basename(path)))
    return out


def module_src(name):
    return os.path.join(FIRMWARE, name + ".py")


def module_out(name):
    return os.path.join(BUILD, name + ".mpy")


def deploy_set():
    """[(مسار محلي، الاسم على اللوحة)] لكل ما يُرفع، بالترتيب الآمن."""
    items = [(module_out(m), m + ".mpy") for m in MODULES]
    items += [(os.path.join(ASSETS, a), a) for a in ASSET_FILES]
    items += [(os.path.join(FIRMWARE, s), s) for s in SOURCE_FILES]   # main.py آخرًا
    return items

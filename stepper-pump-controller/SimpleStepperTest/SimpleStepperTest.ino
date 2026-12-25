// كود بسيط جداً لتشغيل محرك Stepper على CNC Shield V3 (محور X)
// بدون جمبرات (200 خطوة لكل دورة)

#define STEP_PIN 2
#define DIR_PIN  5
#define EN_PIN   8

// ========= غيّر هذه القيم فقط =========
int rpm = 20;            // السرعة (دورة/دقيقة): زد الرقم لتسريع المحرك، وقلّله لتبطيئه (جرب 15 إلى 40 بدون جمبرات)
int stepsPerRev = 200;   // عدد خطوات الدورة (200 بدون جمبرات)
bool dirCW = true;       // اتجاه الدوران: true = يمين | false = يسار
// =======================================

void setup() {
  digitalWrite(EN_PIN, HIGH);
  pinMode(EN_PIN, OUTPUT);
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);

  digitalWrite(DIR_PIN, dirCW ? HIGH : LOW);
  digitalWrite(EN_PIN, LOW); // تفعيل الدرايفر
  delay(10);
}

void loop() {
  long stepPeriodUs = 60000000L / ((long)rpm * (long)stepsPerRev);
  long lowWaitUs = stepPeriodUs - 10; // طرح زمن النبضة المرتفعة

  digitalWrite(STEP_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(STEP_PIN, LOW);

  if (lowWaitUs >= 1000) {
    delay(lowWaitUs / 1000);
    delayMicroseconds(lowWaitUs % 1000);
  } else if (lowWaitUs > 0) {
    delayMicroseconds(lowWaitUs);
  }
}

#define STEP 2
#define DIR  5
#define EN   8

// إعدادات المضخة
bool pumpDirection = HIGH;          // اتجاه الضخ (HIGH أو LOW)
unsigned long runDurationMs = 5000; // زمن التشغيل بالميلي ثانية (5000 = 5 ثوانٍ)
unsigned long pauseDurationMs = 3000; // زمن التوقف بين الدورات (3000 = 3 ثوانٍ)
unsigned long stepDelayUs = 1500;   // نصف فترة النبضة بالميكروثانية (يتحكم بالسرعة)

void runPumpForTime(bool direction, unsigned long durationMs, unsigned long delayUs) {
  digitalWrite(DIR, direction);
  digitalWrite(EN, LOW); // تفعيل الدرايفر (معظم درايفرات الخطوة مثل A4988/DRV8825 تتفعل بـ LOW)
  delay(10);

  unsigned long startTime = millis();

  while (millis() - startTime < durationMs) {
    digitalWrite(STEP, HIGH);
    delayMicroseconds(delayUs);

    digitalWrite(STEP, LOW);
    delayMicroseconds(delayUs);
  }

  digitalWrite(EN, HIGH); // إيقاف تيار الملفات بعد انتهاء الضخ لتقليل السخونة
}

void setup() {
  pinMode(EN, OUTPUT);
  pinMode(STEP, OUTPUT);
  pinMode(DIR, OUTPUT);

  digitalWrite(EN, HIGH);
  digitalWrite(STEP, LOW);
  digitalWrite(DIR, pumpDirection);
}

void loop() {
  // تشغيل المضخة لمدة 5 ثوانٍ بسرعة محددة
  runPumpForTime(pumpDirection, runDurationMs, stepDelayUs);

  // توقف لمدة 3 ثوانٍ (إذا أردت ضخًا مستمرًا احذف هذا السطر واجعل runDurationMs كبيرة)
  delay(pauseDurationMs);
}
/*
 * ============================================================================
 *  كود التحكم الصناعي بمحركات الخطوة - ملف واحد جاهز للنسخ في Arduino IDE
 *  Arduino UNO R3 + CNC Shield V3 (A4988 / DRV8825)
 * ============================================================================
 *  المنافذ القياسية للشيلد:
 *    ENABLE (مشترك Active LOW) -> D8
 *    X (STEP=2, DIR=5) | Y (STEP=3, DIR=6) | Z (STEP=4, DIR=7) | A (STEP=12, DIR=13)
 */

#include <Arduino.h>
#include <ctype.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

// ============================================================================
//  1) الإعدادات التي تغيّرها حسب مشروعك (عدّل الأرقام هنا فقط)
// ============================================================================
#define MOTOR_STEPS_PER_REV   200     // محرك 1.8 درجة = 200 | محرك 0.9 درجة = 400
#define MICROSTEP_FACTOR      1       // بدون جمبرات = 1 | جمبرات: 2 أو 4 أو 8 أو 16

#define DEFAULT_RPM           60.0f   // السرعة الافتراضية (دورة/دقيقة)
#define START_RPM             10.0f   // سرعة الانطلاق البطيئة لمنع الاهتزاز
#define ACCEL_RPM_PER_SEC     120.0f  // معدل التسارع والتباطؤ (RPM/sec)

#define AUTO_TEST_ON_BOOT     1       // 1 = يدور تلقائياً دورة يمين ويسار عند التشغيل | 0 = ينتظر الأوامر فقط
#define HOLD_TORQUE_WHEN_IDLE true    // true = يبقي المحرك ممسوكاً بعد التوقف | false = يرخيه لتقليل الحرارة
#define ENABLE_EXT_BUTTONS    0       // 1 = تفعيل أزرار خارجية (A2 تشغيل، A1 إيقاف، A0 طوارئ مع GND)

// ============================================================================
//  2) ثوابت التوصيل والتوقيت (لا تغيرها إلا عند تغيير الهاردوير)
// ============================================================================
#define PIN_ENABLE            8
#define PIN_BTN_ESTOP         A0      // Abort
#define PIN_BTN_STOP          A1      // Hold
#define PIN_BTN_START         A2      // Resume

#define STEP_PULSE_US         4       // >= 1us لـ A4988 و >= 1.9us لـ DRV8825
#define DIR_SETUP_US          5
#define EN_WAKE_DELAY_MS      5
#define MAX_SAFE_SPS          6000.0f

enum AxisId : uint8_t { AXIS_X = 0, AXIS_Y = 1, AXIS_Z = 2, AXIS_A = 3, AXIS_COUNT = 4 };
enum class RunMode : uint8_t { IDLE = 0, MOVE_POS, RUN_CONT, STOPPING };

struct StepperAxis {
  const char* name;
  uint8_t stepPin;
  uint8_t dirPin;
  bool invertDir;
  bool cw;

  uint32_t stepsPerRev;
  float startSps;
  float targetSps;
  float currentSps;
  float accelSps2;
  float decelSps2;

  RunMode mode;
  int32_t posSteps;
  uint32_t totalSteps;
  uint32_t doneSteps;
  uint32_t accelLimit;
  uint32_t decelCount;
  uint32_t intervalUs;
  uint32_t lastStepUs;

  void init(const char* n, uint8_t sPin, uint8_t dPin, bool inv = false) {
    name = n;
    stepPin = sPin;
    dirPin = dPin;
    invertDir = inv;
    cw = true;
    mode = RunMode::IDLE;
    posSteps = 0;
    pinMode(stepPin, OUTPUT);
    pinMode(dirPin, OUTPUT);
    digitalWrite(stepPin, LOW);
    setMicrostep(MICROSTEP_FACTOR);
    applyDir(true);
  }

  void setMicrostep(uint16_t ms) {
    if (mode != RunMode::IDLE || ms == 0) return;
    stepsPerRev = (uint32_t)MOTOR_STEPS_PER_REV * (uint32_t)ms;
    startSps = clampSps(rpmToSps(START_RPM));
    setAccel(ACCEL_RPM_PER_SEC);
  }

  void setAccel(float rpmPerSec) {
    float a = rpmToSps(rpmPerSec);
    accelSps2 = (a > 1.0f) ? a : 1.0f;
    decelSps2 = accelSps2;
  }

  float rpmToSps(float rpm) const {
    return (fabsf(rpm) * (float)stepsPerRev) / 60.0f;
  }

  float clampSps(float sps) const {
    if (sps < 1.0f) return 1.0f;
    if (sps > MAX_SAFE_SPS) return MAX_SAFE_SPS;
    return sps;
  }

  void applyDir(bool clockwise) {
    cw = clockwise;
    digitalWrite(dirPin, (invertDir ? !clockwise : clockwise) ? HIGH : LOW);
    delayMicroseconds(DIR_SETUP_US);
  }

  bool moveSteps(int32_t signedSteps, float rpm) {
    if (signedSteps == 0 || rpm <= 0.0f || mode != RunMode::IDLE) return false;
    bool clockwise = (signedSteps > 0);
    uint32_t absSteps = (uint32_t)(clockwise ? signedSteps : -signedSteps);

    float vmax = clampSps(rpmToSps(rpm));
    float v0 = (startSps < vmax) ? startSps : vmax;
    uint32_t nAcc = 0, nDec = 0;

    if (vmax > v0) {
      float dv2 = (vmax * vmax) - (v0 * v0);
      nAcc = (uint32_t)(dv2 / (2.0f * accelSps2));
      nDec = (uint32_t)(dv2 / (2.0f * decelSps2));
      if (nAcc + nDec > absSteps) {
        nAcc = (uint32_t)(((float)absSteps * decelSps2) / (accelSps2 + decelSps2));
        nDec = absSteps - nAcc;
      }
    }

    applyDir(clockwise);
    targetSps = vmax;
    currentSps = v0;
    totalSteps = absSteps;
    doneSteps = 0;
    accelLimit = nAcc;
    decelCount = nDec;
    intervalUs = (uint32_t)(1000000.0f / currentSps);
    lastStepUs = micros() - intervalUs;
    mode = RunMode::MOVE_POS;
    return true;
  }

  bool moveRevolutions(float rev, float rpm) {
    return moveSteps(lroundf(rev * (float)stepsPerRev), rpm);
  }

  bool moveAngle(float deg, float rpm) {
    return moveSteps(lroundf((deg / 360.0f) * (float)stepsPerRev), rpm);
  }

  bool runContinuous(bool clockwise, float rpm) {
    if (rpm <= 0.0f) return false;
    float vmax = clampSps(rpmToSps(rpm));
    if (mode == RunMode::IDLE) {
      applyDir(clockwise);
      targetSps = vmax;
      currentSps = (startSps < vmax) ? startSps : vmax;
      intervalUs = (uint32_t)(1000000.0f / currentSps);
      lastStepUs = micros() - intervalUs;
      mode = RunMode::RUN_CONT;
      return true;
    }
    if (mode == RunMode::RUN_CONT && cw == clockwise) {
      targetSps = vmax;
      return true;
    }
    return false;
  }

  void stopSmooth() {
    if (mode == RunMode::IDLE) return;
    if (mode == RunMode::RUN_CONT) {
      mode = RunMode::STOPPING;
    } else if (mode == RunMode::MOVE_POS) {
      float v0 = (startSps < currentSps) ? startSps : currentSps;
      uint32_t stopSteps = 1;
      if (currentSps > v0) {
        stopSteps = (uint32_t)(((currentSps * currentSps) - (v0 * v0)) / (2.0f * decelSps2)) + 1;
      }
      uint32_t rem = totalSteps - doneSteps;
      if (stopSteps < rem) {
        totalSteps = doneSteps + stopSteps;
        decelCount = stopSteps;
      }
    }
  }

  void forceStop() {
    mode = RunMode::IDLE;
    currentSps = 0.0f;
    digitalWrite(stepPin, LOW);
  }

  void update(uint32_t nowUs) {
    if (mode == RunMode::IDLE) return;
    if ((uint32_t)(nowUs - lastStepUs) < intervalUs) return;
    lastStepUs = nowUs;

    digitalWrite(stepPin, HIGH);
    delayMicroseconds(STEP_PULSE_US);
    digitalWrite(stepPin, LOW);
    posSteps += cw ? 1 : -1;

    if (mode == RunMode::MOVE_POS) {
      uint32_t i = doneSteps++;
      if (doneSteps >= totalSteps) {
        mode = RunMode::IDLE;
        currentSps = 0.0f;
        return;
      }
      uint32_t rem = totalSteps - doneSteps;
      float v0 = (startSps < targetSps) ? startSps : targetSps;
      if (rem <= decelCount) {
        float vDec = sqrtf((v0 * v0) + (2.0f * decelSps2 * (float)rem));
        if (vDec < currentSps) currentSps = vDec;
        if (currentSps < v0) currentSps = v0;
      } else if (i < accelLimit && currentSps < targetSps) {
        currentSps += accelSps2 * ((float)intervalUs * 1e-6f);
        if (currentSps > targetSps) currentSps = targetSps;
      }
    } else if (mode == RunMode::RUN_CONT) {
      float dt = (float)intervalUs * 1e-6f;
      if (currentSps < targetSps) {
        currentSps += accelSps2 * dt;
        if (currentSps > targetSps) currentSps = targetSps;
      } else if (currentSps > targetSps) {
        currentSps -= decelSps2 * dt;
        if (currentSps < targetSps) currentSps = targetSps;
      }
    } else if (mode == RunMode::STOPPING) {
      currentSps -= decelSps2 * ((float)intervalUs * 1e-6f);
      if (currentSps <= startSps) {
        mode = RunMode::IDLE;
        currentSps = 0.0f;
        return;
      }
    }
    intervalUs = (uint32_t)(1000000.0f / clampSps(currentSps));
  }
};

StepperAxis axes[AXIS_COUNT];
bool driversEnabled = false;
bool estopLatched = false;
char cmdBuf[64];
uint8_t cmdIdx = 0;

void setDrivers(bool en) {
  if (en && estopLatched) return;
  driversEnabled = en;
  digitalWrite(PIN_ENABLE, en ? LOW : HIGH);
  if (en) delay(EN_WAKE_DELAY_MS);
}

bool anyMoving() {
  for (uint8_t i = 0; i < AXIS_COUNT; i++) {
    if (axes[i].mode != RunMode::IDLE) return true;
  }
  return false;
}

void waitAxisDone(uint8_t idx) {
  while (axes[idx].mode != RunMode::IDLE) {
    axes[idx].update(micros());
  }
}

int8_t parseAxis(const char* tok) {
  if (!tok) return -1;
  switch (toupper((unsigned char)tok[0])) {
    case 'X': return AXIS_X;
    case 'Y': return AXIS_Y;
    case 'Z': return AXIS_Z;
    case 'A': return AXIS_A;
    default:  return -1;
  }
}

void printHelp() {
  Serial.println(F("\n=== Avail Commands (115200 baud) ==="));
  Serial.println(F("TEST                     : X +1 rev then -1 rev"));
  Serial.println(F("MOVE X REV <n> <rpm>     : Move revolutions (e.g. MOVE X REV 2.5 60)"));
  Serial.println(F("MOVE X DEG <d> <rpm>     : Move degrees (e.g. MOVE X DEG 90 45)"));
  Serial.println(F("RUN X <rpm>              : Continuous run (+CW / -CCW)"));
  Serial.println(F("STOP X  | STOP ALL       : Smooth stop"));
  Serial.println(F("ACCEL X <rpm_s>          : Set accel/decel"));
  Serial.println(F("MS X <1|2|4|8|16>        : Match jumper microstepping"));
  Serial.println(F("EN <1|0>                 : Enable/Disable motors"));
  Serial.println(F("STATUS                   : Show position & RPM"));
  Serial.println(F("ESTOP   | CLEAR          : Emergency stop & reset"));
}

void handleCmd(char* line) {
  for (uint8_t i = 0; line[i]; i++) line[i] = (char)toupper((unsigned char)line[i]);
  char* cmd = strtok(line, " \t\r\n");
  if (!cmd) return;

  if (strcmp(cmd, "HELP") == 0) { printHelp(); return; }
  if (strcmp(cmd, "ESTOP") == 0) {
    for (uint8_t i = 0; i < AXIS_COUNT; i++) axes[i].forceStop();
    setDrivers(false);
    estopLatched = true;
    Serial.println(F("ALARM: ESTOP!"));
    return;
  }
  if (strcmp(cmd, "CLEAR") == 0) { estopLatched = false; Serial.println(F("OK: CLEAR")); return; }
  if (strcmp(cmd, "STATUS") == 0) {
    for (uint8_t i = 0; i < AXIS_COUNT; i++) {
      Serial.print(axes[i].name);
      Serial.print(F(" steps=")); Serial.print(axes[i].posSteps);
      Serial.print(F(" rev=")); Serial.println((float)axes[i].posSteps / axes[i].stepsPerRev, 2);
    }
    return;
  }
  if (strcmp(cmd, "EN") == 0) {
    char* a = strtok(nullptr, " \t\r\n");
    if (a) setDrivers(atoi(a) != 0);
    return;
  }
  if (strcmp(cmd, "TEST") == 0) {
    if (estopLatched || axes[AXIS_X].mode != RunMode::IDLE) return;
    setDrivers(true);
    Serial.println(F("TEST: X +1 rev -> pause -> -1 rev"));
    axes[AXIS_X].moveRevolutions(1.0f, 40.0f);
    waitAxisDone(AXIS_X);
    delay(500);
    axes[AXIS_X].moveRevolutions(-1.0f, 40.0f);
    waitAxisDone(AXIS_X);
    Serial.println(F("TEST DONE"));
    return;
  }
  if (strcmp(cmd, "STOP") == 0) {
    char* t = strtok(nullptr, " \t\r\n");
    if (!t || strcmp(t, "ALL") == 0) {
      for (uint8_t i = 0; i < AXIS_COUNT; i++) axes[i].stopSmooth();
    } else {
      int8_t idx = parseAxis(t);
      if (idx >= 0) axes[idx].stopSmooth();
    }
    return;
  }
  if (strcmp(cmd, "MOVE") == 0) {
    int8_t idx = parseAxis(strtok(nullptr, " \t\r\n"));
    char* unit = strtok(nullptr, " \t\r\n");
    char* valT = strtok(nullptr, " \t\r\n");
    char* rpmT = strtok(nullptr, " \t\r\n");
    if (idx < 0 || !unit || !valT) return;
    float val = (float)atof(valT);
    float rpm = rpmT ? (float)atof(rpmT) : DEFAULT_RPM;
    if (!driversEnabled) setDrivers(true);
    if (strcmp(unit, "REV") == 0) axes[idx].moveRevolutions(val, rpm);
    else if (strcmp(unit, "DEG") == 0) axes[idx].moveAngle(val, rpm);
    return;
  }
  if (strcmp(cmd, "RUN") == 0) {
    int8_t idx = parseAxis(strtok(nullptr, " \t\r\n"));
    char* rpmT = strtok(nullptr, " \t\r\n");
    if (idx < 0 || !rpmT) return;
    float rpm = (float)atof(rpmT);
    if (fabsf(rpm) < 0.1f) { axes[idx].stopSmooth(); return; }
    if (!driversEnabled) setDrivers(true);
    axes[idx].runContinuous(rpm > 0.0f, fabsf(rpm));
    return;
  }
  if (strcmp(cmd, "ACCEL") == 0) {
    int8_t idx = parseAxis(strtok(nullptr, " \t\r\n"));
    char* a = strtok(nullptr, " \t\r\n");
    if (idx >= 0 && a) axes[idx].setAccel((float)atof(a));
    return;
  }
  if (strcmp(cmd, "MS") == 0) {
    int8_t idx = parseAxis(strtok(nullptr, " \t\r\n"));
    char* m = strtok(nullptr, " \t\r\n");
    if (idx >= 0 && m) axes[idx].setMicrostep((uint16_t)atoi(m));
    return;
  }
}

void setup() {
  digitalWrite(PIN_ENABLE, HIGH);
  pinMode(PIN_ENABLE, OUTPUT);
  digitalWrite(PIN_ENABLE, HIGH);

#if ENABLE_EXT_BUTTONS
  pinMode(PIN_BTN_ESTOP, INPUT_PULLUP);
  pinMode(PIN_BTN_STOP,  INPUT_PULLUP);
  pinMode(PIN_BTN_START, INPUT_PULLUP);
#endif

  axes[AXIS_X].init("X", 2, 5);
  axes[AXIS_Y].init("Y", 3, 6);
  axes[AXIS_Z].init("Z", 4, 7);
  axes[AXIS_A].init("A", 12, 13);

  Serial.begin(115200);
  Serial.println(F("READY. Type HELP"));

#if AUTO_TEST_ON_BOOT
  delay(2000);
  setDrivers(true);
  axes[AXIS_X].moveRevolutions(1.0f, 40.0f);
  waitAxisDone(AXIS_X);
  delay(800);
  axes[AXIS_X].moveRevolutions(-1.0f, 40.0f);
  waitAxisDone(AXIS_X);
#endif
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmdIdx > 0) { cmdBuf[cmdIdx] = '\0'; handleCmd(cmdBuf); cmdIdx = 0; }
    } else if (cmdIdx < sizeof(cmdBuf) - 1) {
      cmdBuf[cmdIdx++] = c;
    }
  }

#if ENABLE_EXT_BUTTONS
  if (digitalRead(PIN_BTN_ESTOP) == LOW) {
    for (uint8_t i = 0; i < AXIS_COUNT; i++) axes[i].forceStop();
    setDrivers(false);
    estopLatched = true;
  } else if (digitalRead(PIN_BTN_STOP) == LOW) {
    for (uint8_t i = 0; i < AXIS_COUNT; i++) axes[i].stopSmooth();
  } else if (digitalRead(PIN_BTN_START) == LOW && !estopLatched && axes[AXIS_X].mode == RunMode::IDLE) {
    setDrivers(true);
    axes[AXIS_X].runContinuous(true, DEFAULT_RPM);
  }
#endif

  uint32_t nowUs = micros();
  for (uint8_t i = 0; i < AXIS_COUNT; i++) {
    axes[i].update(nowUs);
  }

  if (!HOLD_TORQUE_WHEN_IDLE && driversEnabled && !anyMoving()) {
    setDrivers(false);
  }
}

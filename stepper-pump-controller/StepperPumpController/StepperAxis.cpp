#include "StepperAxis.h"
#include <math.h>

StepperAxis::StepperAxis()
    : name_("?"),
      stepPin_(255),
      dirPin_(255),
      invertDir_(false),
      currentClockwise_(true),
      fullStepsPerRev_(MOTOR_FULL_STEPS_PER_REV),
      microstepFactor_(DEFAULT_MICROSTEP_FACTOR),
      stepsPerRev_(MOTOR_FULL_STEPS_PER_REV * DEFAULT_MICROSTEP_FACTOR),
      startSpeedSps_(10.0f),
      targetSpeedSps_(200.0f),
      currentSpeedSps_(0.0f),
      accelSps2_(400.0f),
      decelSps2_(400.0f),
      mode_(MotionMode::IDLE),
      positionSteps_(0),
      totalMoveSteps_(0),
      executedMoveSteps_(0),
      accelStepsLimit_(0),
      decelStepsCount_(0),
      stepIntervalUs_(10000),
      lastStepUs_(0) {}

void StepperAxis::init(const char* name, uint8_t stepPin, uint8_t dirPin,
                       uint16_t fullStepsPerRev, uint16_t microstepFactor,
                       bool invertDir) {
  name_ = name;
  stepPin_ = stepPin;
  dirPin_ = dirPin;
  fullStepsPerRev_ = (fullStepsPerRev > 0) ? fullStepsPerRev : 200;
  microstepFactor_ = (microstepFactor > 0) ? microstepFactor : 1;
  invertDir_ = invertDir;

  pinMode(stepPin_, OUTPUT);
  pinMode(dirPin_, OUTPUT);
  digitalWrite(stepPin_, LOW);

  recalculateStepsPerRev();
  setStartRpm(DEFAULT_START_RPM);
  setAccelDecelRpmPerSec(DEFAULT_ACCEL_RPM_PER_SEC, DEFAULT_DECEL_RPM_PER_SEC);
  applyDirection(true);
}

void StepperAxis::recalculateStepsPerRev() {
  stepsPerRev_ = (uint32_t)fullStepsPerRev_ * (uint32_t)microstepFactor_;
}

void StepperAxis::setMicrostepFactor(uint16_t microstepFactor) {
  if (mode_ != MotionMode::IDLE || microstepFactor == 0) {
    return;
  }
  microstepFactor_ = microstepFactor;
  recalculateStepsPerRev();
  setStartRpm(DEFAULT_START_RPM);
  setAccelDecelRpmPerSec(DEFAULT_ACCEL_RPM_PER_SEC, DEFAULT_DECEL_RPM_PER_SEC);
}

void StepperAxis::setInvertDirection(bool invert) {
  invertDir_ = invert;
}

float StepperAxis::rpmToStepsPerSec(float rpm) const {
  return (fabsf(rpm) * (float)stepsPerRev_) / 60.0f;
}

float StepperAxis::clampStepsPerSec(float sps) const {
  if (sps < 1.0f) return 1.0f;
  if (sps > MAX_SAFE_STEPS_PER_SEC) return MAX_SAFE_STEPS_PER_SEC;
  return sps;
}

void StepperAxis::setStartRpm(float startRpm) {
  startSpeedSps_ = clampStepsPerSec(rpmToStepsPerSec(startRpm));
}

void StepperAxis::setAccelDecelRpmPerSec(float accelRpmPerSec, float decelRpmPerSec) {
  float a = rpmToStepsPerSec(accelRpmPerSec);
  float d = rpmToStepsPerSec(decelRpmPerSec);
  accelSps2_ = (a > 1.0f) ? a : 1.0f;
  decelSps2_ = (d > 1.0f) ? d : 1.0f;
}

void StepperAxis::applyDirection(bool clockwise) {
  currentClockwise_ = clockwise;
  bool pinState = invertDir_ ? !clockwise : clockwise;
  digitalWrite(dirPin_, pinState ? HIGH : LOW);
  delayMicroseconds(DIR_SETUP_US);
}

void StepperAxis::emitStepPulse() {
  digitalWrite(stepPin_, HIGH);
  delayMicroseconds(MIN_STEP_PULSE_US);
  digitalWrite(stepPin_, LOW);

  if (currentClockwise_) {
    positionSteps_++;
  } else {
    positionSteps_--;
  }
}

bool StepperAxis::moveSteps(int32_t signedSteps, float targetRpm) {
  if (signedSteps == 0 || targetRpm <= 0.0f) {
    return false;
  }
  if (mode_ != MotionMode::IDLE) {
    return false;
  }

  bool clockwise = (signedSteps > 0);
  uint32_t absSteps = (uint32_t)(clockwise ? signedSteps : -signedSteps);

  float vmax = clampStepsPerSec(rpmToStepsPerSec(targetRpm));
  float v0 = (startSpeedSps_ < vmax) ? startSpeedSps_ : vmax;

  // Compute exact trapezoidal / triangular phase step counts
  float sAcc = 0.0f;
  float sDec = 0.0f;
  if (vmax > v0) {
    float dv2 = (vmax * vmax) - (v0 * v0);
    sAcc = dv2 / (2.0f * accelSps2_);
    sDec = dv2 / (2.0f * decelSps2_);
  }

  uint32_t nAcc = (uint32_t)sAcc;
  uint32_t nDec = (uint32_t)sDec;
  if (nAcc + nDec > absSteps) {
    // Triangular move: peak velocity < vmax
    nAcc = (uint32_t)(((float)absSteps * decelSps2_) / (accelSps2_ + decelSps2_));
    nDec = absSteps - nAcc;
  }

  applyDirection(clockwise);
  targetSpeedSps_ = vmax;
  currentSpeedSps_ = v0;
  totalMoveSteps_ = absSteps;
  executedMoveSteps_ = 0;
  accelStepsLimit_ = nAcc;
  decelStepsCount_ = nDec;
  stepIntervalUs_ = (uint32_t)(1000000.0f / currentSpeedSps_);
  lastStepUs_ = micros() - stepIntervalUs_; // Ready to fire first step cleanly
  mode_ = MotionMode::POSITION_MOVE;
  return true;
}

bool StepperAxis::moveRevolutions(float revolutions, float targetRpm) {
  int32_t steps = lroundf(revolutions * (float)stepsPerRev_);
  return moveSteps(steps, targetRpm);
}

bool StepperAxis::moveAngle(float angleDegrees, float targetRpm) {
  int32_t steps = lroundf((angleDegrees / 360.0f) * (float)stepsPerRev_);
  return moveSteps(steps, targetRpm);
}

bool StepperAxis::runContinuous(bool clockwise, float targetRpm) {
  if (targetRpm <= 0.0f) {
    return false;
  }

  float vmax = clampStepsPerSec(rpmToStepsPerSec(targetRpm));
  if (mode_ == MotionMode::IDLE) {
    applyDirection(clockwise);
    targetSpeedSps_ = vmax;
    currentSpeedSps_ = (startSpeedSps_ < vmax) ? startSpeedSps_ : vmax;
    stepIntervalUs_ = (uint32_t)(1000000.0f / currentSpeedSps_);
    lastStepUs_ = micros() - stepIntervalUs_;
    mode_ = MotionMode::CONTINUOUS_RUN;
    return true;
  }

  if (mode_ == MotionMode::CONTINUOUS_RUN && currentClockwise_ == clockwise) {
    targetSpeedSps_ = vmax;
    return true;
  }

  return false;
}

bool StepperAxis::updateContinuousRpm(float newRpm) {
  if (mode_ != MotionMode::CONTINUOUS_RUN || newRpm <= 0.0f) {
    return false;
  }
  targetSpeedSps_ = clampStepsPerSec(rpmToStepsPerSec(newRpm));
  return true;
}

void StepperAxis::stopSmooth() {
  if (mode_ == MotionMode::IDLE) {
    return;
  }

  if (mode_ == MotionMode::CONTINUOUS_RUN) {
    targetSpeedSps_ = startSpeedSps_;
    mode_ = MotionMode::STOPPING;
  } else if (mode_ == MotionMode::POSITION_MOVE) {
    // Convert remaining distance to an immediate deceleration ramp
    float v0 = (startSpeedSps_ < currentSpeedSps_) ? startSpeedSps_ : currentSpeedSps_;
    uint32_t stopSteps = 1;
    if (currentSpeedSps_ > v0) {
      stopSteps = (uint32_t)(((currentSpeedSps_ * currentSpeedSps_) - (v0 * v0)) / (2.0f * decelSps2_)) + 1;
    }
    uint32_t rem = totalMoveSteps_ - executedMoveSteps_;
    if (stopSteps < rem) {
      totalMoveSteps_ = executedMoveSteps_ + stopSteps;
      decelStepsCount_ = stopSteps;
    }
  }
}

void StepperAxis::forceStop() {
  mode_ = MotionMode::IDLE;
  currentSpeedSps_ = 0.0f;
  totalMoveSteps_ = 0;
  executedMoveSteps_ = 0;
  digitalWrite(stepPin_, LOW);
}

void StepperAxis::update(uint32_t nowUs) {
  if (mode_ == MotionMode::IDLE) {
    return;
  }

  if ((uint32_t)(nowUs - lastStepUs_) < stepIntervalUs_) {
    return;
  }
  lastStepUs_ = nowUs;

  emitStepPulse();

  if (mode_ == MotionMode::POSITION_MOVE) {
    uint32_t i = executedMoveSteps_;
    executedMoveSteps_++;

    if (executedMoveSteps_ >= totalMoveSteps_) {
      mode_ = MotionMode::IDLE;
      currentSpeedSps_ = 0.0f;
      return;
    }

    uint32_t rem = totalMoveSteps_ - executedMoveSteps_;
    float v0 = (startSpeedSps_ < targetSpeedSps_) ? startSpeedSps_ : targetSpeedSps_;

    if (rem <= decelStepsCount_) {
      // Exact step-domain deceleration curve landing cleanly at v0
      float vDec = sqrtf((v0 * v0) + (2.0f * decelSps2_ * (float)rem));
      if (vDec < currentSpeedSps_) {
        currentSpeedSps_ = vDec;
      }
      if (currentSpeedSps_ < v0) {
        currentSpeedSps_ = v0;
      }
    } else if (i < accelStepsLimit_ && currentSpeedSps_ < targetSpeedSps_) {
      float dt = (float)stepIntervalUs_ * 1e-6f;
      currentSpeedSps_ += accelSps2_ * dt;
      if (currentSpeedSps_ > targetSpeedSps_) {
        currentSpeedSps_ = targetSpeedSps_;
      }
    }
  } else if (mode_ == MotionMode::CONTINUOUS_RUN) {
    float dt = (float)stepIntervalUs_ * 1e-6f;
    if (currentSpeedSps_ < targetSpeedSps_) {
      currentSpeedSps_ += accelSps2_ * dt;
      if (currentSpeedSps_ > targetSpeedSps_) {
        currentSpeedSps_ = targetSpeedSps_;
      }
    } else if (currentSpeedSps_ > targetSpeedSps_) {
      currentSpeedSps_ -= decelSps2_ * dt;
      if (currentSpeedSps_ < targetSpeedSps_) {
        currentSpeedSps_ = targetSpeedSps_;
      }
    }
  } else if (mode_ == MotionMode::STOPPING) {
    float dt = (float)stepIntervalUs_ * 1e-6f;
    currentSpeedSps_ -= decelSps2_ * dt;
    if (currentSpeedSps_ <= startSpeedSps_) {
      mode_ = MotionMode::IDLE;
      currentSpeedSps_ = 0.0f;
      return;
    }
  }

  stepIntervalUs_ = (uint32_t)(1000000.0f / clampStepsPerSec(currentSpeedSps_));
}

float StepperAxis::getPositionRevolutions() const {
  return (float)positionSteps_ / (float)stepsPerRev_;
}

float StepperAxis::getPositionDegrees() const {
  return ((float)positionSteps_ / (float)stepsPerRev_) * 360.0f;
}

float StepperAxis::getCurrentRpm() const {
  if (mode_ == MotionMode::IDLE) return 0.0f;
  return (currentSpeedSps_ * 60.0f) / (float)stepsPerRev_;
}

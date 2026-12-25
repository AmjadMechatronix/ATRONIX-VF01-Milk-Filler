#ifndef STEPPER_AXIS_H
#define STEPPER_AXIS_H

#include <Arduino.h>
#include "Config.h"

enum class MotionMode : uint8_t {
  IDLE = 0,
  POSITION_MOVE,  CONTINUOUS_RUN,
  STOPPING
};

class StepperAxis {
public:
  StepperAxis();

  void init(const char* name, uint8_t stepPin, uint8_t dirPin,
            uint16_t fullStepsPerRev, uint16_t microstepFactor,
            bool invertDir = false);

  // Configuration
  void setMicrostepFactor(uint16_t microstepFactor);
  void setInvertDirection(bool invert);
  void setStartRpm(float startRpm);
  void setAccelDecelRpmPerSec(float accelRpmPerSec, float decelRpmPerSec);

  // Motion commands (non-blocking)
  bool moveSteps(int32_t signedSteps, float targetRpm);
  bool moveRevolutions(float revolutions, float targetRpm);
  bool moveAngle(float angleDegrees, float targetRpm);
  bool runContinuous(bool clockwise, float targetRpm);
  bool updateContinuousRpm(float newRpm);
  void stopSmooth();
  void forceStop();

  // Must be called as frequently as possible inside loop()
  void update(uint32_t nowUs);

  // Telemetry & state
  bool isMoving() const { return mode_ != MotionMode::IDLE; }
  MotionMode getMode() const { return mode_; }
  const char* getName() const { return name_; }
  uint32_t getStepsPerRev() const { return stepsPerRev_; }
  int32_t getPositionSteps() const { return positionSteps_; }
  float getPositionRevolutions() const;
  float getPositionDegrees() const;
  float getCurrentRpm() const;
  void zeroPosition() { positionSteps_ = 0; }

private:
  void applyDirection(bool clockwise);
  void emitStepPulse();
  void recalculateStepsPerRev();
  float rpmToStepsPerSec(float rpm) const;
  float clampStepsPerSec(float sps) const;

  const char* name_;
  uint8_t stepPin_;
  uint8_t dirPin_;
  bool invertDir_;
  bool currentClockwise_;

  uint16_t fullStepsPerRev_;
  uint16_t microstepFactor_;
  uint32_t stepsPerRev_;

  // Speed & acceleration in steps/s and steps/s^2
  float startSpeedSps_;
  float targetSpeedSps_;
  float currentSpeedSps_;
  float accelSps2_;
  float decelSps2_;

  // Trapezoidal / triangular profile counters (finite moves)
  MotionMode mode_;
  int32_t positionSteps_;
  uint32_t totalMoveSteps_;
  uint32_t executedMoveSteps_;
  uint32_t accelStepsLimit_;
  uint32_t decelStepsCount_;

  // Timing state
  uint32_t stepIntervalUs_;
  uint32_t lastStepUs_;
};

#endif // STEPPER_AXIS_H

#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// ============================================================================
// CNC Shield V3 + Arduino UNO R3 Pin Mapping
// ============================================================================
#define PIN_ENABLE          8   // Shared ENABLE across X, Y, Z, A (Active LOW)

// Axis STEP & DIR pins (CNC Shield V3 standard mapping)
#define PIN_X_STEP          2
#define PIN_X_DIR           5

#define PIN_Y_STEP          3
#define PIN_Y_DIR           6

#define PIN_Z_STEP          4
#define PIN_Z_DIR           7

// 4th Axis (A-Axis): requires placing the two A-axis jumpers on D12 & D13
// headers on CNC Shield V3 (instead of cloning X/Y/Z).
#define PIN_A_STEP          12
#define PIN_A_DIR           13

// Optional Hardware Push-Buttons (CNC Shield V3 edge headers, Active LOW to GND)
// Note: Set ENABLE_HARDWARE_BUTTONS to 1 when momentary NO buttons are wired.
#define ENABLE_HARDWARE_BUTTONS 0
#define PIN_BTN_ESTOP       A0  // Abort header -> Emergency Stop
#define PIN_BTN_STOP        A1  // Hold header  -> Smooth Stop
#define PIN_BTN_START       A2  // Resume header -> Start / Run Default Profile
#define BTN_DEBOUNCE_MS     30

// ============================================================================
// Unconfirmed Motor & Driver Parameters (MUST MATCH PHYSICAL HARDWARE)
// ============================================================================
// 1. Stepper motor full steps per mechanical revolution:
//    - Standard 1.8 deg NEMA 17 = 200
//    - Precision 0.9 deg NEMA 17 = 400
#define MOTOR_FULL_STEPS_PER_REV  200

// 2. Microstepping factor set by jumpers under the driver socket (M0/M1/M2):
//    - No jumpers installed         = 1  (Full Step)
//    - M0 (MS1) only                = 2  (1/2 Step)
//    - M1 (MS2) only                = 4  (1/4 Step)
//    - M0 + M1 (MS1 + MS2)          = 8  (1/8 Step)
//    - M0 + M1 + M2 (all 3 jumpers) = 16 (1/16 Step for A4988; 1/32 for DRV8825)
#define DEFAULT_MICROSTEP_FACTOR  1

// 3. Driver timing & safety margins:
//    - A4988 minimum STEP high pulse = 1.0 us; DRV8825 = 1.9 us
//    - 4 us satisfies both safely.
#define MIN_STEP_PULSE_US         4
#define DIR_SETUP_US              5
#define ENABLE_WAKE_DELAY_MS      5

// 4. Motion limits & defaults for Arduino UNO (16 MHz)
#define DEFAULT_START_RPM         10.0f   // Gentle initial speed (avoids start stall)
#define DEFAULT_TARGET_RPM        60.0f   // Default operating speed
#define DEFAULT_ACCEL_RPM_PER_SEC 120.0f  // Smooth acceleration rate
#define DEFAULT_DECEL_RPM_PER_SEC 120.0f  // Smooth deceleration rate
#define MAX_SAFE_STEPS_PER_SEC    6000.0f // Conservative ceiling for multi-axis UNO loop

// 5. Holding torque behavior after finite move completion:
//    - true  = Keep EN LOW so motor holds position against external load/pressure
//    - false = Disable EN (HIGH) when all axes are idle (reduces heat, zero hold torque)
#define HOLD_TORQUE_WHEN_IDLE     true

#define SERIAL_BAUD_RATE          115200

enum AxisId : uint8_t {
  AXIS_X = 0,
  AXIS_Y = 1,
  AXIS_Z = 2,
  AXIS_A = 3,
  AXIS_COUNT = 4
};

#endif // CONFIG_H

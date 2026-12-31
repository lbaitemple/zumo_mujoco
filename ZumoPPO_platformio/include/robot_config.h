#pragma once
#include <stdint.h>

// Built-in Zumo 32U4 OLED and buzzer. Set volume to 0 to mute.
// Set USE_OLED to 0 for a headless build if a larger actor needs flash.
#define USE_OLED 1
constexpr uint8_t BUZZER_VOLUME = 12;   // 0..15
static_assert(BUZZER_VOLUME <= 15, "Buzzer volume must be 0..15.");

// Commission ONCE for your particular robot, not after every PPO training.
// Leave false for setup. After s and t pass, change to true and upload again.
// The 14 -> 12 -> 12 -> 2 actor needs no encoder calibration. Unplug USB to arm.
constexpr bool MOTOR_OUTPUT_ENABLED = true;
// Low-power supervised trials first. Increase only after verification.
constexpr int16_t MAX_PWM = 250;  // Limit is 400. Above 300 the trained actor may oversteer.
constexpr uint32_t RUN_LIMIT_MS = 150000;  // Match length. The actor sees how much is left.
constexpr uint32_t CONTROL_MS = 100;      // Match the browser actor's 0.1 s step.
constexpr uint32_t ARM_DELAY_MS = 3000;
constexpr uint32_t FLOOR_POLL_MS = 10;
constexpr float EDGE_THRESHOLD = 0.65f;

// Default immediately stops and disarms on a detected white boundary.
// Optional short back-off is for a contained test ring, only after calibration.
// There are no rear floor sensors; never use recovery on a raised arena.
constexpr bool ENABLE_EDGE_RECOVERY = true;
constexpr uint32_t BACKOFF_MS = 230;
constexpr float BACKOFF_COMMAND = 0.75f;

// The trained actor already turns left when it sees nothing. This is a backup:
// when all six IR counts are 0, spin toward the side that last saw the
// opponent (or away from the edge just hit), then let the actor drive a bit.
// Not used in lighter mode. Set ENABLE_SEARCH to false for the bare PPO policy.
constexpr bool ENABLE_SEARCH = true;
constexpr float SEARCH_COMMAND = 0.45f;   // spin speed, fraction of MAX_PWM
constexpr uint8_t SCAN_TICKS = 18;        // about one full turn; tune on robot
constexpr uint8_t DRIVE_TICKS = 8;        // then drive forward this long

// Confirm actual motor directions with tracks elevated.
// +1 means an increasing PWM produces forward motion.
constexpr int8_t MOTOR_SIGN_L = 1, MOTOR_SIGN_R = 1;

// Direction check for the IMU: send s over USB while you hold the robot still.
// Nose up must raise X, left side up must raise Y, and turning it to the left
// must give a positive turn rate. Change +1 to -1 for any that go the other way.
constexpr int8_t IMU_SIGN_X = 1, IMU_SIGN_Y = 1, IMU_SIGN_TURN = 1;

// Hit recorder: a push harder than this starts a recording. 1 = 0.3 m/s2.
// Too low only means that weak bumps are recorded until harder ones replace them.
constexpr uint8_t HIT_LEVEL = 26;  // about 8 m/s2
// The same for a push from behind, and for every push in the hit test.
constexpr uint8_t PUSH_LEVEL = 13;  // about 4 m/s2

// IR normalization: 0 means clear/no return; 1 means near/strong return.
// Pololu library reports counts of brightness levels, not measured distance.
// Left, front, right receiver. Set a baseline if ambient reflections produce false readings.
constexpr uint8_t IR_CLEAR[3] = {1,0,1};
// 0 uses the library's number of brightness levels; otherwise measured close count.
constexpr uint8_t IR_NEAR[3] = {0,0,0};
// Raw line calibration samples must be separated enough to be reliable.
constexpr uint16_t MIN_LINE_DELTA = 100;

static_assert(HIT_LEVEL > 0 && HIT_LEVEL < 127 && PUSH_LEVEL > 0 && PUSH_LEVEL < 127, "Hit levels must be 1..126.");
static_assert(MAX_PWM > 0 && MAX_PWM <= 400, "MAX_PWM must be 1..400.");
static_assert(CONTROL_MS == 100, "Match policy timing or retrain the actor.");
static_assert(RUN_LIMIT_MS > 0 && RUN_LIMIT_MS <= 150000UL, "Run limit must be 1..150000 ms.");
static_assert(FLOOR_POLL_MS > 0 && FLOOR_POLL_MS < CONTROL_MS, "Invalid floor polling period.");
static_assert(ARM_DELAY_MS >= 1000, "Allow time to step clear.");
static_assert(BACKOFF_MS <= 300 && BACKOFF_MS > 0, "Limit optional edge recovery.");
static_assert((MOTOR_SIGN_L == 1 || MOTOR_SIGN_L == -1) && (MOTOR_SIGN_R == 1 || MOTOR_SIGN_R == -1), "Motor sign must be ±1.");


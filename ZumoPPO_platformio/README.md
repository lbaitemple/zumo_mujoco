# Zumo 32U4 sumo robot (PlatformIO)

1. In VS Code, install the **PlatformIO IDE** extension.
2. **File > Open Folder** and choose this folder (the one with `platformio.ini`).
   The first time, wait while PlatformIO downloads the AVR tools.
3. Click the check mark in the bottom bar to build, the arrow to upload, and
   the plug to open the serial monitor. Click the monitor, then type `t` to run
   the self-test or `s` for status. The motors stay off while USB is connected.
4. Unplug USB to run: A = heavier, B = lighter, C = equal. Any button stops.

| File | What it is |
|---|---|
| `src/main.cpp` | The robot program (was `ZumoPPO.ino`) |
| `include/robot_config.h` | Settings such as `MAX_PWM` |
| `include/imu.h` | Reads the accelerometer and gyro |
| `include/hits.h` | Records the hardest hits of a match or hit test |
| `include/zumo_actor.h` | Trained weights, 14 → 12 → 12 → 2. Replace it after retraining in the lab |
| `lib/` | Pololu libraries, unchanged, with their licenses |

If upload cannot find the robot, press its reset button twice quickly and
upload again within a few seconds.

The program nearly fills the board: 28,408 of 28,672 bytes. Keep both hidden
layers at 12 in the lab, because 16 does not fit, and keep the `build_flags`
line in `platformio.ini`.

## Check the IMU directions once

The program was tested in an emulator, not on a real robot. Connect USB,
open the serial monitor, and send `s` while you hold the robot in each position:

| Hold it like this | The `IMU` line must show |
|---|---|
| Level and still | X, Y and turn near 0 |
| Nose up | X clearly above 0 |
| Left side up | Y clearly above 0 |
| Turning to the left while you send `s` | turn above 0 |

If one shows a minus instead, change that `IMU_SIGN_...` in
`include/robot_config.h` from 1 to -1. In a match the readings are zeroed during
the last second of the countdown, so do not touch the robot then.

## Record real hits

The robot records the IMU around the hardest hits, about 0.5 s each: up to three
from behind and two others. Hits from behind are softer than head-on crashes, so
they have their own places and a lower limit.

### Hit test: the best way to record hits from behind

In a normal match the robot turns to face the other one, so hits from behind are
rare. In the hit test its motors stay off and it waits to be hit.

1. Unplug USB, put the robot on black, and **hold A, B or C for 2 seconds**. The
   screen shows HIT TEST. After the 3-second countdown it records.
2. Drive or push the other robot into it: up to three times from behind and up to
   two times from other sides. Wait a second between hits and note the order.
3. Press any button to stop. A push over the white line also stops it.
4. **Plug in USB before you switch the robot off:** the record is in memory and is
   lost without power. The next match or hit test also erases it.
5. Open the serial monitor and send `r`. Copy the text into a file.

A normal match records in the same way. Start it with a short press.

### What it prints

The hit is at 0 ms:

```
HIT 1 FROM BEHIND at 1.0 s, motors 0 0, IR 000000
ms,forward cm/s2,left cm/s2,turn left deg/s
-12,31,-31,0
0,620,62,0
12,31,-31,0
```

- **FROM BEHIND**: the robot was pushed forward, saw nothing in front, and was not
  speeding up by itself. This is a guess. In simulated matches it was right a bit
  more than half the time, so keep your own notes.
- **motors**: left and right command just before the hit, in percent of `MAX_PWM`.
- **IR**: which of the six IR inputs saw something, in the order left, left,
  front, front, right, right.
- **forward** is positive when the robot is pushed forward, **left** when it is
  pushed to the left. Readings come in steps of 31 cm/s2 and 9 deg/s, and stop at
  about 39 m/s2. They are raw: a small constant value at rest is normal.

Send `l` for live readings with the motors off, until you send any key.

If hits are missing, lower `PUSH_LEVEL` (from behind, and all hits in the hit
test) or `HIT_LEVEL` (other hits in a match) in `include/robot_config.h`. If the
robot's own movements fill the record, raise them.

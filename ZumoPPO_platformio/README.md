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
| `include/zumo_actor.h` | Trained weights. Replace it after retraining in the lab |
| `lib/` | Pololu libraries, unchanged, with their licenses |

If upload cannot find the robot, press its reset button twice quickly and
upload again within a few seconds.

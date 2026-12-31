# Zumo 32U4 sensor model

The 14-input actor (three floor sensors, six IR readings, match time left, weight category and three IMU readings) uses the Pololu 32U4 arrangement rather than three virtual directional range sensors. Reference: [Pololu front sensor array](https://www.pololu.com/docs/0J63/3.5) and [proximity sensing](https://www.pololu.com/docs/0J63/3.6).

| Index | Input | Normalization |
|---:|---|---|
| 0–2 | Floor left, center, right | 0 dark, 1 white; brown starting lines read in between and black border text reads about 0.05 |
| 3–4 | Left receiver, left/right LED group | count / 6 |
| 5–6 | Front receiver, left/right LED group | count / 6 |
| 7–8 | Right receiver, left/right LED group | count / 6 |
| 9 | Match time left | 1 at the start, 0 at 150 s |
| 10 | Weight category | +1 heavier, 0 equal, −1 lighter than the opponent |
| 11 | Forward acceleration | m/s² / 3, positive when pushed or driven forward |
| 12 | Sideways acceleration | m/s² / 3, positive to the left |
| 13 | Turn rate | rad/s / 10, positive turning left (counter-clockwise from above) |

Actor: 14–12–12–2; centralized critic: 28–64–64–1 (14 privileged pose/velocity values plus 14 actor values). Version 5 also fed track speeds and previous commands to the actor (13 inputs); they were removed because they need encoder calibration on the robot. Default control rate remains 10 Hz; match length remains 150 s. Existing reward and three-round validation logic are unchanged.

## Geometry and optics assumptions

`sensor_geometry.json` (mirrored in `web/src/sensor_geometry.json`) defines robot-frame x forward, y left and nominal metres/degrees. Forward emitters are placed by the blade and aim forward; middle emitters sit between the wheels and point sideways. The three receivers are on the front sensor array, facing left, front and right. The left emitter pair and right emitter pair are treated as two separately fired groups. These are **estimated** placement/angle values, not measurements from a PCB CAD file.

The model samples the four outward-facing edges of the opponent's planar envelope derived from the current chassis and pusher geometry. Each candidate reflected path must illuminate and be visible to the receiver, with both legs inside their respective angular lobes and surface incidence weighted by its outward normal. Strength diminishes with the mean path distance (nominal 0.35 m cutoff); a maximum over both LEDs in a group models the strongest path. Strength is converted to one of seven normalized levels (0/6…6/6). Within about 5 cm the modelled beams no longer overlap, which used to make a robot read zero while pushing. `near_field_m` (0.055) in `sensor_geometry.json` corrects this: readings rise to 6/6 on contact, as real reflective sensors do. Set it to 0 in both copies of the file to restore the earlier model. There is no direct transmitter-to-receiver signal and no privileged opponent position given to the actor. The geometry model uses the actual MuJoCo poses but is not a ray-traced optical or electronics model. Reflectivity, interference, chassis occlusion, receiver sensitivity, exact beams and physical brightness thresholds still need calibration.

The browser animation distinguishes the four transmitters (orange/violet groups) and three blue receivers. Direction lines are not range readings.

## IMU

Each reading is the average over one 0.1 s decision, in the robot's own frame, clipped to −1…+1. The `imu` block in `sensor_geometry.json` sets how it is simulated:

| Setting | Values (forward, left, turn) | Meaning |
|---|---|---|
| `scale` | 3 m/s², 3 m/s², 10 rad/s | reading that gives 1 |
| `noise` | 0.4, 0.4, 0.05 | random error, new every decision |
| `offset` | 0.15, 0.15, 0.02 | leftover zero error, fixed for a match |
| `gain_error` | 5% | size error, fixed for a match |
| `memory` | 0.7, 0.7, 0 | how much of the last acceleration reading carries over |

The memory is there because the network has none: a push lasts one or two decisions, and the carry-over keeps it visible for about half a second. The robot program does the same calculation with the same numbers, so change both together (`include/imu.h` in the robot project). Noise and offset values are estimates, not measurements from a Zumo.

## Policy compatibility and deployment

The bundled seed is **untrained**. An 11-input NPZ actor from the previous version loads with three added IMU inputs at zero weight. 11-input JSON checkpoints and all 6/9/10/13-input files are rejected because the inputs changed. Native full checkpoints must carry sensor-model version `zumo32u4-ir9-time-weight-imu-v1`. Use a fresh training run, not previous validation results. For real hardware, map Pololu's six receiver-group counts to the exact order above; normalize by 6 for the default six brightness settings. Recalibrate floor and proximity responses and test inference vectors before operating hardware. Exported C++ is inference only, not motor-control firmware.

## Checks

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_ir13.py' -v
python -m unittest discover -s tests -v
cd web
npm ci
node --test test/proximity.test.mjs test/qualification.test.mjs
node test/worker-qualification.mjs
node test/stages.test.mjs
node smoke-node.mjs
npm run build
```

The fixture test compares 108 native and browser geometry cases. The worker qualification test uses mocked match results but real TensorFlow.js PPO updates. The browser smoke test uses actual MuJoCo WASM for step, test, checkpoint and reload operations. These are software checks, not win-rate measurements.

## Ring markings

`ring_markings.json` describes the two brown starting lines (1 cm × 10 cm, outer edges 10 cm apart, as in mini-sumo rules) and the black text on the white border. The floor sensors, browser arena, MuJoCo viewer and replays all use it. The text wording, its height and the brown brightness are placeholders to replace with your own ring.

`brightness_range` is the calibrated floor reading on brown (0 black, 1 white). It is drawn at random for each match because paint and lighting vary. Measure it on the real ring: if brown reads above 0.65, both the simulator's edge shield and the robot sketch treat it as the white edge.

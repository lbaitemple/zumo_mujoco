# Dashboard v5: Zumo 32U4 IR13 model

The 13-input actor uses the Pololu 32U4 arrangement rather than three virtual directional range sensors. Reference: [Pololu front sensor array](https://www.pololu.com/docs/0J63/3.5) and [proximity sensing](https://www.pololu.com/docs/0J63/3.6).

| Index | Input | Normalization |
|---:|---|---|
| 0–2 | Floor left, center, right | 0 dark, 1 white |
| 3–4 | Left receiver, left/right LED group | count / 6 |
| 5–6 | Front receiver, left/right LED group | count / 6 |
| 7–8 | Right receiver, left/right LED group | count / 6 |
| 9–10 | Left/right track velocity | m/s / 0.30, clipped to [-1,1] |
| 11–12 | Previous left/right commanded motors | [-1,1], before safety/delay |

Actor: 13–32–32–2; centralized critic: 27–64–64–1 (14 privileged pose/velocity values plus 13 actor values). Default control rate remains 10 Hz; match length remains 150 s. Existing reward and three-round validation logic are unchanged.

## Geometry and optics assumptions

`sensor_geometry.json` (mirrored in `web/src/sensor_geometry.json`) defines robot-frame x forward, y left and nominal metres/degrees. Forward emitters are placed by the blade and aim forward; middle emitters sit between the wheels and point sideways. The three receivers are on the front sensor array, facing left, front and right. The left emitter pair and right emitter pair are treated as two separately fired groups. These are **estimated** placement/angle values, not measurements from a PCB CAD file.

The model samples the four outward-facing edges of the opponent's planar envelope derived from the current chassis and pusher geometry. Each candidate reflected path must illuminate and be visible to the receiver, with both legs inside their respective angular lobes and surface incidence weighted by its outward normal. Strength diminishes with the mean path distance (nominal 0.35 m cutoff); a maximum over both LEDs in a group models the strongest path. Strength is converted to one of seven normalized levels (0/6…6/6). There is no direct transmitter-to-receiver signal and no privileged opponent position given to the actor. The geometry model uses the actual MuJoCo poses but is not a ray-traced optical or electronics model. Reflectivity, interference, chassis occlusion, receiver sensitivity, exact beams and physical brightness thresholds still need calibration.

The browser animation distinguishes the four transmitters (orange/violet groups) and three blue receivers. Direction lines are not range readings.

## Policy compatibility and deployment

The new bundled actor is an **untrained seed**. Old 6/10-input NPZ and JSON checkpoints are rejected because the IR signal semantics and input positions changed. Native full checkpoints must carry sensor-model version `zumo32u4-ir13-v1`. Use a fresh training run, not previous validation results. For real hardware, map Pololu's six receiver-group counts to the exact order above; normalize by 6 for the default six brightness settings. Recalibrate encoders, floor and proximity responses and test inference vectors before operating hardware. Exported C++ is inference only, not motor-control firmware.

## Checks

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_ir13.py' -v
python -m unittest discover -s tests -v
cd web
npm ci
node --test test/proximity.test.mjs test/qualification.test.mjs
node test/worker-qualification.mjs
node smoke-node.mjs
npm run build
```

The fixture test compares 68 native and browser geometry cases. The worker qualification test uses mocked match results but real TensorFlow.js PPO updates. The browser smoke test uses actual MuJoCo WASM for step, test, checkpoint and reload operations. These are software checks, not win-rate measurements.

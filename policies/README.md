# Policies

`seed.npz` is an untrained, deterministic random initialization using NumPy RNG seed 42 and the 14–12–12–2 actor. Both native and browser NPZ files carry identical weights. It is not a trained or 90%-winning policy.

An 11-input `.npz` policy from the previous version still loads: it gets three IMU inputs with zero weights and plays exactly as before. Older 6/9/10/13-input policies are incompatible. Retrain, validate and test with disjoint seeds. The input order is nine sensor readings, time left, weight category, forward acceleration, left acceleration, turn rate.

`trained.npz` is a trained 14–12–12–2 actor. Its three IMU inputs have zero weights, so it does not use the IMU until you train it further. Import it in the lab with **Import previous policy**, or convert it with `python export.py --checkpoint policies/trained.npz --out export/zumo_actor.h`.

`imu_experiment.npz` is a 14–16–16–2 actor that uses the IMU, mostly the turn rate. It is for the lab: with the hit recorder in the robot program, only 12-wide networks fit on the Zumo 32U4. In simulation it is no better in matches and slower to face the opponent, so it is not the one on the robot. See "What the IMU adds" in the main README.

## How `trained.npz` was trained

With the browser lab's PPO code, 16 arenas, rollout 128, 4 epochs, mixed opponents (random, idle, forward, rule), starts facing any direction, and heavier / equal / lighter drawn at random every match:

1. Start: the earlier nine-input policy, with zero weights for the two new inputs.
2. 1,200,000 steps on mixed opponents with the default rewards, learning rate 0.0003.
3. 1,000,000 steps on mixed opponents with heading alignment 3, turning penalty 0, learning rate 0.00015. This was the previous `trained.npz`.
4. Five-stage curriculum with the same rewards, learning rate 0.0002: all stages passed after 314,600 steps (stage 5 at an 85% mark), then 400,000 more steps on all five.
5. 1,800,000 steps on mixed opponents with 30–40% curriculum drills in between, learning rate 0.0002, then 0.00015.
6. Three IMU inputs added with zero weights. No further training.
7. The policy so far had 16 units per hidden layer. A 12-wide network was trained to give the same motor commands, on about 210,000 situations it met while driving itself. The two differ by less than 0.02 in 99% of the motor commands (range −1 to 1).

A 12-wide network can also learn from the untrained seed: one run passed all six stages after 473,000 steps.

## Results

300 tries per cell with a seed that was not used for training or for choosing the policy. "Time" is a win because the 150 s ran out, which only the lighter robot can get.

| Curriculum stage | Passed |
|---|---|
| 1 No opponent | 100% |
| 2 Opponent in front | 95% |
| 3 Opponent on the left | 92% |
| 4 Opponent on the right | 94% |
| 5 Bumped from the side or behind | 84% |
| 6 Opponent fights back (own copy) | 43% |

| Opponent | Heavier: win / loss | Equal: win / loss / draw | Lighter: win (push + time) / loss |
|---|---|---|---|
| Random | 100% / 0% | 100% / 0% / 0% | 100% (100 + 0) / 0% |
| Idle | 99% / 1% | 99% / 0% / 1% | 100% (100 + 0) / 0% |
| Forward | 64% / 36% | 56% / 0% / 44% | 100% (54 + 46) / 0% |
| Rule-based | 59% / 41% | 49% / 11% / 40% | 77% (43 + 34) / 23% |

The 16-wide version scored the same within the noise: on one shared set of matches against forward and rule-based opponents it won 68% and the 12-wide one 66% (200 tries per cell).

Percentages are rounded. It is simulator-tested only. Failed drills almost always ran out of time; almost none left the ring in stages 1–5. In stage 6, 24% did.

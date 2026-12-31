# Policies

`seed.npz` is an untrained, deterministic random initialization using NumPy RNG seed 42 and the 11–16–16–2 actor. Both native and browser NPZ files carry identical weights. It is not a trained or 90%-winning policy.

Older 6/9/10/13-input policies are incompatible. Retrain, validate and test with disjoint seeds. Use only policies trained with this eleven-input observation order (nine sensor readings, time left, weight category).

`trained.npz` is a trained 11–16–16–2 actor. Import it in the lab with **Import previous policy**, or convert it with `python export.py --checkpoint policies/trained.npz --out export/zumo_actor.h`.

## How it was trained

With the browser lab's PPO code, 16 arenas, rollout 128, 4 epochs, mixed opponents (random, idle, forward, rule), starts facing any direction, and heavier / equal / lighter drawn at random every match:

1. Start: the earlier nine-input policy, with zero weights for the two new inputs.
2. 1,200,000 steps on mixed opponents with the default rewards, learning rate 0.0003.
3. 1,000,000 steps on mixed opponents with heading alignment 3, turning penalty 0, learning rate 0.00015. This was the previous `trained.npz`.
4. Five-stage curriculum with the same rewards, learning rate 0.0002: all stages passed after 314,600 steps (stage 5 at an 85% mark), then 400,000 more steps on all five.
5. 1,800,000 steps on mixed opponents with 30–40% curriculum drills in between, learning rate 0.0002, then 0.00015.

## Results

300 tries per cell with a seed that was not used for training or for choosing the policy. "Time" is a win because the 150 s ran out, which only the lighter robot can get.

| Curriculum stage | Passed |
|---|---|
| 1 No opponent | 100% |
| 2 Opponent in front | 92% |
| 3 Opponent on the left | 94% |
| 4 Opponent on the right | 93% |
| 5 Bumped from the side or behind | 82% |

| Opponent | Heavier: win / loss | Equal: win / loss / draw | Lighter: win (push + time) / loss |
|---|---|---|---|
| Random | 100% / 0% | 100% / 0% / 0% | 100% (100 + 0) / 0% |
| Idle | 100% / 0% | 99% / 0% / 1% | 100% (99 + 1) / 0% |
| Forward | 65% / 35% | 54% / 2% / 44% | 98% (50 + 48) / 2% |
| Rule-based | 55% / 45% | 48% / 15% / 37% | 76% (42 + 34) / 24% |

Percentages are rounded. It is simulator-tested only. Failed drills almost always ran out of time; fewer than 1% left the ring.

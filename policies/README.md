# Policies

`seed.npz` is an untrained, deterministic random initialization using NumPy RNG seed 42 and the 11–16–16–2 actor. Both native and browser NPZ files carry identical weights. It is not a trained or 90%-winning policy.

Older 6/9/10/13-input policies are incompatible. Retrain, validate and test with disjoint seeds. Use only policies trained with this eleven-input observation order (nine sensor readings, time left, weight category).

`trained.npz` is a trained 11–16–16–2 actor. Import it in the lab with **Import previous policy**, or convert it with `python export.py --checkpoint policies/trained.npz --out export/zumo_actor.h`.

## How it was trained

With the browser lab's PPO code, 16 arenas, rollout 128, 4 epochs, mixed opponents (random, idle, forward, rule), starts facing any direction, and heavier / equal / lighter drawn at random every match:

1. Start: the earlier nine-input policy, with zero weights for the two new inputs.
2. 1,200,000 steps with the default rewards, learning rate 0.0003.
3. 1,000,000 steps with heading alignment 3, turning penalty 0, learning rate 0.00015.

## Results

300 matches per cell with a seed that was not used for training or for choosing the policy. "Time" is a win because the 150 s ran out, which only the lighter robot can get.

| Opponent | Heavier: win / loss | Equal: win / loss / draw | Lighter: win (push + time) / loss |
|---|---|---|---|
| Random | 100% / 0% | 100% / 0% / 0% | 99% (99 + 1) / 1% |
| Idle | 99% / 1% | 99% / 0% / 1% | 100% (99 + 1) / 0% |
| Forward | 62% / 38% | 49% / 2% / 49% | 98% (50 + 48) / 2% |
| Rule-based | 46% / 54% | 40% / 17% / 43% | 75% (39 + 36) / 25% |

Percentages are rounded. The heavier robot loses mostly on time (37 of the 38 points against forward, 40 of the 54 against rule-based). It is simulator-tested only.

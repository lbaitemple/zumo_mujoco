# Policies

`seed.npz` is an untrained, deterministic random initialization using NumPy RNG seed 42 and the 9–16–16–2 actor. Both native and browser NPZ files carry identical weights. It is not a trained or 90%-winning policy.

Older 6/10/13-input policies are incompatible. Retrain, validate and test with disjoint seeds. Use only policies trained with this nine-input observation order.

`trained.npz` is a trained 9–16–16–2 actor (1,000,000 steps from `seed.npz`, using the browser lab's PPO code). Import it in the lab with **Import previous policy**, or convert it with `python export.py --checkpoint policies/trained.npz --out export/zumo_actor.h`.

Settings: random opponent, starts facing any direction, heading alignment 3, turning penalty 0, other rewards at their defaults, learning rate 0.0003, 16 arenas, rollout 128, 4 epochs. It is simulator-tested only, and it still draws most matches against the rule-based and forward opponents.

> Historical notes for the earlier 13-input version (v5). The current version uses 11 inputs and an 11 → 16 → 16 → 2 actor; see README.md.

# Zumo MuJoCo IR13 — Dashboard v5 update

This is a source + prebuilt website **overlay**, based on the existing `lbaitemple/zumo_mujoco` main branch at commit `6e30dd1a58e9b889e482c528ec800f0f0143458b`. It is not a replacement for unrelated repository files. Keep your saved checkpoints outside the source tree.

## Apply on your Mac

1. Clone or open your existing repository. Commit any unfinished work first.
2. In Terminal, from the root of your local repository, extract the ZIP over the project:

   ```bash
   unzip -o ~/Downloads/zumo_mujoco_IR13_v5_update.zip
   python3 -m http.server 8000 --directory docs
   ```

3. Open http://localhost:8000/lab/ and confirm Dashboard v5 and 13 → 32 → 32 → 2. Since the site is prebuilt, Node is not required. Stop the server with Ctrl-C.
4. Inspect and commit the changes, and push to the existing main branch:

   ```bash
   git status
   git add README.md APPLY_IR13_UPDATE.md environment.py proximity.py sensor_geometry.json ppo.py train_gpu.py evaluate_parallel.py demo.py replay_match.py export.py policies scripts tests web docs
   git commit -m "Model Zumo 32U4 IR transmitter groups with 13-input PPO actor"
   git push origin main
   ```

   Existing hashed files inside docs/lab/assets may remain after extraction; they are harmless and no longer referenced. To clean them, back up the old directory and replace the entire docs/lab directory with the one in this ZIP before staging. GitHub Pages should publish from main /docs as before. Wait for Pages deployment and reload the lab.

## What changed

- Four emitters with front and middle-side placement; three independent receivers.
- Six IR readings: left RX + left/right TX, front RX + left/right TX, right RX + left/right TX. Values are six-level brightness counts divided by 6, not distances.
- 13–32–32–2 actor, 27–64–64–1 critic. Remaining 7 features: three floor, two track velocities, two previous commands.
- Browser UI shows all 13 inputs and depicts the separate emitters/receivers.
- Browser and Python simulators implement the same optical approximation and geometry. Updated checkpoint guards and export order. New untrained seed; previous 6/10-input archives are incompatible.
- Reward, timing, match limit, independent testing and three consecutive 500-match validation rules retained.

See docs/IR13_SENSOR_MODEL.md for the exact observation order, model assumptions and testing commands.

## Validation performed for this package

- Production Vite build completed.
- Native MuJoCo IR13 tests (3) and existing match/reward controls (5) passed.
- Browser/native geometry parity: 68 cases.
- Browser qualification unit test and mocked-match, real-PPO worker integration passed.
- Actual MuJoCo WASM CPU smoke test (physics, step, partial validation, independent test, NPZ/JSON export/import) passed.
- Native generated C++ header compiled and matched expected 13-input actor inference test vectors.
- Full native PyTorch training/resume suite and a real browser rendering check were not run here. Browser worker was exercised using Node.js with real MuJoCo WASM. Hardware validation and actual beam calibration have not been performed. No 90% winning claim is made.

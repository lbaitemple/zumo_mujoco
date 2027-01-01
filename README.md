> **Dashboard v12 (push-outs):** the page now says whether the opponent was pushed out or left by itself, and shows its distance to the edge. The stage 5 opponent no longer backs out of the ring on its own. See [Six-stage curriculum](#six-stage-curriculum).

> **Dashboard v11 (smaller network):** the default network is now 14 → 12 → 12 → 2. It plays like the 16-wide one and leaves room on the robot for a recorder of real hits. See [Recording real hits](#recording-real-hits). 16-wide policies still load in the lab, but no longer fit on the robot next to the recorder.

> **Dashboard v10 (IMU):** the network now also gets the Zumo's IMU: forward acceleration, sideways acceleration and turn rate. Older 11-input `.npz` policies still load; their three IMU weights start at zero. See [What the IMU adds](#what-the-imu-adds).

> **Dashboard v9 (six-stage curriculum):** the robot can learn in six stages: alone, opponent in front, on the left, on the right, bumped from the side or behind, then against a copy of itself that fights back. You set the pass marks. See [Six-stage curriculum](#six-stage-curriculum).

> **14 inputs:** a 14 → 12 → 12 → 2 actor: three floor sensors, six IR readings, match time left, whether this robot is heavier, equal or lighter, and three IMU readings. No encoder calibration, and it fits the Zumo 32U4. Older 6/9/10/13-input checkpoints are incompatible. See the [sensor guide](docs/IR13_SENSOR_MODEL.md) and [match rules](#match-rules).

> **Dashboard qualification:** browser training requires three consecutive 500-match passes on a frozen actor, default 90%. Training auto-continues after failures. See [qualification and update guide](docs/QUALIFICATION_V4.md).

# Browser-first Zumo Training Lab

Open the published GitHub Pages URL, or serve the prebuilt docs folder locally. Browser training is the default and does not require Python or PyTorch. See **[Browser quick start: upload, import, train and export](docs/BROWSER_QUICKSTART.md)**. Native training in the remaining sections is optional.

# Zumo MuJoCo RL — Train, test, deploy

A compact Physical AI teaching and research repository for two Zumo-style
sumo robots, modeled after the **install → baseline → PPO fine-tune → test →
export** lab sequence used in the Mini Pupper V4 training workshop. This is
an independent simulator/toolchain, not a Pololu product or a copy of the
Mini Pupper implementation.

**Training objective:** 90% empirical wins in a named, independently seeded
simulator benchmark. The included seed is not a 90%-verified champion.
The simulation has an approximate planar differential-track model; real-world
motor/sensor calibration and hardware safety still need validation.

| Component | Design |
|---|---|
| Simulator | MuJoCo rigid-body chassis contacts, CPU workers |
| Actor | 14 → 12 → 12 → 2 by default; continuous left/right motor commands |
| Critic | 28 → 64 → 64 → 1, centralized privileged state |
| Training | PyTorch PPO, curriculum, frozen historical opponent pool |
| Devices | NVIDIA CUDA, CPU, experimental Apple Metal/MPS |
| Evaluation | deterministic actor; independent seeds; wins/losses/draws |
| Robot export | portable float C++ inference + test vectors, AVR flash support |

## 1. Install and verify

Python 3.12 recommended. If you already have a working Python environment
from V2, reuse it; run the verification command in that exact interpreter.

**Windows PowerShell, NVIDIA GPU**:

```powershell
cd "$HOME\Downloads\Zumo_MuJoCo_RL_GitHub"
python -m pip install -r requirements.txt
python scripts/verify.py --device cuda
```

If CUDA is unavailable, install the CUDA PyTorch wheel from the
[official PyTorch install selector](https://pytorch.org/get-started/locally/)
using `python -m pip` in the same environment. The CUDA number in
`nvidia-smi` is driver support, not proof that the installed torch has CUDA.
For a new venv, use `py -3.12 -m venv .venv` if the Python launcher is available,
then use `.\.venv\Scripts\python.exe` for every Python command. For a CPU-only
install, use that Python to run `scripts/install.py --device cpu`.

**Mac M3 Max or Linux CPU**:

```bash
cd Zumo_Browser_Training_Lab
python3.12 -m venv .venv
source .venv/bin/activate
python scripts/install.py --device cpu
python scripts/verify.py --device cpu
```

Optional experimental Apple GPU: `python scripts/verify.py --device mps`,
then `python scripts/smoke.py --device mps`. If both pass, use
`--device mps` in training. MPS is not tested here; CPU is the reliable
starting choice for these tiny networks. MuJoCo physics remains CPU-only.
`--device auto` uses CUDA if available, otherwise CPU; choose MPS explicitly.

## 2. Run software checks and baseline evaluation

```bash
python -m unittest discover -s tests -v
python scripts/smoke.py --device cpu --out runs/smoke
python evaluate.py --checkpoint policies/seed.npz --opponent random --trials 100 --seed 390000 --out runs/baseline.csv
```

The smoke test trains, resumes, evaluates, exports and replays a short match;
it does not require 90% wins. It is a software check, not a performance claim.
To see the baseline in MuJoCo (on macOS use `mjpython` from the installed venv
for the GUI viewer):

```bash
python demo.py --checkpoint policies/seed.npz --opponent random --headless --out runs/baseline.html
```

Open the HTML file in your browser, or omit `--headless` on supported viewers.

## 3. Fine-tune PPO

Use the new deterministic untrained seed, or import a compatible **14-input** actor trained with this sensor model. An 11-input `.npz` actor from the previous version also loads: it gets three IMU inputs with zero weights, so it behaves as before until you train it. Browser JSON checkpoints from the 11-input version and all 6/9/10/13-input checkpoints are rejected. The trainer can widen hidden layers of a 9-input actor but cannot shrink them. Native full resumes additionally check the sensor-model version.

**Windows RTX 4090** (single-line command works in PowerShell):

```powershell
python train.py --device cuda --init policies/seed.npz --phase target --steps 5000000 --envs 32 --workers 8 --target-opponent random --target-win-rate 0.90 --validation-trials 200 --stop-at-target --out runs/rtx4090
```

**Mac M3 Max**, using CPU for initial training:

```bash
python train.py --device cpu --init policies/seed.npz --phase target --steps 1000000 --envs 16 --workers 8 --target-opponent random --validation-trials 100 --out runs/m3
```

For the Mac use `--device mps` only after verifying and smoke-testing MPS.
Use `--phase stages` for the [six-stage curriculum](#six-stage-curriculum), or
`--phase auto --steps 15000000` for the older schedule of harder opponents.
Use a fresh output directory, and omit `--stop-at-target` if you want all stages.
Train.py is an alias for the same trainer as train_gpu.py. The update count is
based on environment/control transitions, not gradient epochs.

For **true continuation** (same settings, additional transitions; omit
`--init`):

```bash
python train.py --device cuda --resume runs/rtx4090/latest.pt --steps 5000000 --stop-at-target
```

Use the appropriate device and path on Mac. Full checkpoints restore actor,
critic, optimizers, curriculum counters, random generator states and opponent
pool; new simulation episodes start on resume. To change the reward,
learning rate, network or curriculum, warm-start with `--init` and a new
directory (fresh PPO critic and optimizer). Do not unpickle untrusted .pt files.

## 4. Test the trained actor

Training's repeated validation selects `best.npz`. Use a separate seed for
the final test. If a publicly shared benchmark becomes part of tuning, change
the seed for your final assessment.

```bash
python test.py --checkpoint runs/rtx4090/best.npz --opponent random --trials 500 --seed 490000 --require-win-rate 0.90 --out runs/rtx4090/test_random.csv
python scripts/score.py runs/rtx4090/test_random.csv
```

450 or more wins out of 500 meets the empirical 90% goal. Draws are nonwins.
Exit code 2 means **TARGET NOT MET**; metrics are still written. It is not
a Python crash. `evaluate.py` is the non-gating evaluator; `test.py` applies
the 90% threshold by default. Test against several baselines:

```bash
python evaluate.py --checkpoint runs/rtx4090/best.npz --opponent all --trials 100 --seed 590000 --out runs/rtx4090/test_all.csv
```

Compare paired baseline vs trained results using the same opponent and seed,
but don't use the final test as an optimization target:

```bash
python evaluate.py --checkpoint policies/seed.npz --opponent random --trials 100 --seed 390000 --out runs/baseline.csv
python evaluate.py --checkpoint runs/rtx4090/best.npz --opponent random --trials 100 --seed 390000 --out runs/rtx4090/benchmark.csv
python scripts/score.py runs/baseline.csv runs/rtx4090/benchmark.csv
```

## 5. Replay and export

```bash
python replay_match.py --checkpoint runs/rtx4090/best.npz --matches runs/rtx4090/test_random_matches.csv --pick win --headless --out runs/rtx4090/win.html
python replay_match.py --checkpoint runs/rtx4090/best.npz --matches runs/rtx4090/test_random_matches.csv --pick draw --headless --out runs/rtx4090/draw.html
python export.py --checkpoint runs/rtx4090/best.npz --out runs/rtx4090/export/zumo_actor.h
```

A replay only exists if that outcome occurs; choose `--pick any` when unsure.
Keep the same checkpoint, simulator version and randomization settings. The
header is just inference, not firmware. Calibrate the real sensors
and motors and implement safety control before deployment to your Zumo 32U4.

## 6. GitHub Actions
The updated Run workflow form allows editing reward coefficients, choosing
the win-rate target and restoring checkpoints from another Actions run.
See [docs/ACTIONS_CONTROLS.md](docs/ACTIONS_CONTROLS.md) for field descriptions
and examples. Use warmstart when changing rewards; use full resume for the
same objective. The finishing preset is experimental.


After pushing the repository (including hidden .github/workflows):

| Workflow in Actions tab | Purpose |
|---|---|
| Zumo CI - software tests | Automatic push/PR tests on Ubuntu, Windows, macOS. No win-rate requirement. |
| Train and test - hosted CPU | Manual, small experiment on GitHub CPU: training plus independent paired baseline/test and threshold gate. |
| Train and test - private RTX 4090 runner | Manual on your dedicated private Windows GPU runner, if configured; same benchmark and gate. |

Actions uploads checkpoints, training and validation CSVs, baseline/test CSVs,
test JSON, summary, inference header and replay HTML. A failed performance gate
is intentionally reported as a failed job, but the artifacts are still
uploaded after an ordinary threshold failure. Runner interruption/timeouts may
prevent upload. Hosted-runner minutes/storage can count toward your plan quota.
The CPU workflow caps training at 100,000 transitions; use your workstation or
a dedicated GPU runner for serious training. Running Actions locally is not
required: the exact same commands work from the cloned project.

See [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md) for publishing, GitHub Actions
and private runner setup. See [docs/LECTURE_LAB.md](docs/LECTURE_LAB.md) for the
ordered student lab. [docs/RESEARCH_GUIDE.md](docs/RESEARCH_GUIDE.md) documents
the architecture and rewards.

## Files and data

- policies/seed.npz — untrained deterministic 14-input actor; see its provenance.
- policies/trained.npz — trained 14 → 12 → 12 → 2 actor; see [policies/README.md](policies/README.md).
- policies/imu_experiment.npz — a 16-wide version that uses the IMU, for experiments in the lab; see [What the IMU adds](#what-the-imu-adds).
- ring_markings.json — brown starting lines and black border text. Edit it, then run `python scripts/build_ring.py` and rebuild the browser lab (`cd web && npm ci && npm run build`).
- ring.py — what the floor sensors read on that ring; web/src/ring.js is the browser copy.
- models/sumo.xml — MuJoCo physical plant; models/ring.png is its ring picture, made by scripts/build_ring.py.
- environment.py — observation, motor mapping, reward, terminal conditions.
- ppo.py / gpu_ppo.py — deterministic actor and PPO/GAE.
- stages.py / curriculum_stages.json — the six-stage curriculum and its settings.
- curriculum.py / sim_pool.py — opponent schedule and physics worker processes.
- train.py / evaluate.py / test.py — primary lab interfaces.
- ZumoPPO_platformio/ — the robot program for VS Code, with the weights of policies/trained.npz.
- tests/ and scripts/smoke.py — software verification.
- runs/ and artifacts/ — ignored generated outputs; keep checkpoints private
  or publish selected/reviewed outputs as releases or Actions artifacts.

No upstream Mini Pupper assets are copied. Decide the license and repository
visibility before public release. This package has not been published to
GitHub yet. A short CPU run in the prior V2 version attained 79/100 held-out
random-opponent wins, not 90%; do not claim V2 is already a 90%-winning policy.

For repository-specific checks, see [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Interactive GitHub Pages training lab (Mac M3 + browser)

This version also includes the complete browser application and its prebuilt
static site. See [Browser and Mac M3 lab guide](docs/BROWSER_LAB.md).

- Open locally: from the repository root run `python3 -m http.server 8000 --directory docs`
  and visit http://localhost:8000/ .
- Publish the repository, then in **Settings → Pages** choose **Deploy from a branch**,
  **main**, **/docs**. No JS build is needed to publish the included site.
- The browser app uses MuJoCo WebAssembly, a CPU physics worker and TensorFlow.js PPO
  (CPU or optional WebGPU). For longer training use the Mac native command generator.
- Import/export portable actor NPZ files. A browser checkpoint JSON retains actor,
  critic, reward configuration and counters; it restarts Adam. The native .pt
  checkpoint restores the native trainer's full state, and remains Python-only.
- Browser and native evaluations use different RNG implementations and must each be
  independently tested. A validation snapshot is not proof of target wins.

**Match rule update:** 2:30 maximum (150 simulated seconds, 1,500 control
steps). Ring-outs terminate early; see [match rules](#match-rules) for timeouts. The browser Reward
monitor records the actual reward and signed components every displayed-arena
step, with cumulative return, step inspection and CSV download. Retrain and
independently evaluate prior actors under the new horizon; previous 20-second
validation records are not comparable. Legacy JSON preserves the actor only
for this horizon change; native old checkpoints must be warm-started via NPZ.

## Match rules

Each match picks one weight category at random: the learner is heavier, equal or lighter than its opponent. The weights differ by 5–30% (`WEIGHT_DIFFERENCE` in `environment.py` and `web/src/match.js`), and grip grows with weight, so the heavier robot usually wins a straight shove.

| Learner | Pushes opponent out | Time runs out (150 s) |
|---|---|---|
| Heavier (+1) | win | loss |
| Equal (0) | win | draw |
| Lighter (−1) | win | win |

The time penalty does not apply to the lighter robot, because time is on its side. All three categories share one actor and one reward function.

## Six-stage curriculum

The other robot is the obstacle. Each try ("drill") puts it in a known place around the learner, wherever the learner happens to be and whichever way it faces.

| Stage | Other robot | Passed when the learner |
|---|---|---|
| 1 `none` | Not on the ring | stays on for 15 s and looks all the way around |
| 2 `front` | Standing within 45° of straight ahead | pushes it out within 30 s |
| 3 `left` | Standing 45–135° to the left | pushes it out within 30 s |
| 4 `right` | Standing 45–135° to the right | pushes it out within 30 s |
| 5 `bump` | Starts right beside or behind it (60–180°), rams it three times, then stops | survives and pushes it out within 60 s |
| 6 `fight` | A frozen copy of the network that had just passed stage 5, driving and pushing back; starts in any direction | pushes it out within 60 s, or, when lighter, is still on the ring after 60 s |

The learner moves on when its last 100 tries in the current stage reach the stage's pass mark. The marks start at 85%; at 75% in stage 5, where even a well-trained policy reaches only about 82%; and at 50% in stage 6, because a network meets its equal there and an undecided fight does not count as a pass. **You can set each mark yourself**, also while training runs. 30% of the training time repeats earlier stages, so the learner does not forget them. It is a share of time, not of tries: fights last much longer than drills and would otherwise crowd them out.

**How do I know the opponent was pushed out?** A robot is out when its center is 0.50 m from the middle of the ring, the outer edge of the white border. A real referee is usually stricter: touching the floor outside already loses. While you watch a try, the page shows *Opponent to the edge* in cm and, above the arena, *Pushing the opponent outward* whenever it moves out. A try that ends within 0.5 s of contact says *OPPONENT PUSHED OUT*, otherwise *opponent left by itself*. In stages 2–4 the opponent's motors are off, and in stage 5 it stops when its tail reaches the edge, so every pass there is a real push. In Python, `env.step(...)` returns the same in `info["left_ring"]` and `info["pushed_out"]`.

The stage 6 opponent is frozen when stage 5 is passed and does not change after that. *Browser checkpoint (.json)* keeps it; the Python trainer writes it to `rival.npz`. **Watch** and the independent test before that moment play the current network against itself.

After stage 6 comes **main training**: every try is one of the six stages picked at random, or a full match against a random opponent. *Full matches* sets that share of the time (50% to start; 0% means random stages only), and the six stages share the rest equally. The 500-match check during main training uses the same mix, and each card shows how its stage is doing now.

Weights, reward and network are the same as in full matches, with two differences:

- Alone in stage 1 there is nothing to approach or push, so those terms are zero and a small search reward pays for driving and for turning steadily one way.
- A try that runs out of time is cut short, not lost. Training estimates what would have come next instead of giving a draw penalty.

**In the browser:** choose **Train the six stages**. **Watch** on a card plays that stage. To test, set the opponent to *All six stages* or to one stage; the result lists each stage separately. *Browser checkpoint (.json)* keeps the pass marks and the progress.

**In Python:**

```bash
python train.py --device cpu --init policies/seed.npz --phase stages --steps 3000000 --envs 16 --workers 8 --out runs/stages
python test.py --checkpoint runs/stages/latest.npz --opponent stages --trials 500 --out runs/stages/test.csv
python demo.py --checkpoint runs/stages/latest.npz --opponent bump
```

`--pass-rate 0.8` sets one mark for all stages, `--pass-rate 0.85 0.85 0.85 0.85 0.7 0.45` one for each, and `--match-share 0.3` the share of full matches in main training. All three also work with `--resume`. `--phase left` trains one stage only. All other settings are in `curriculum_stages.json`; copy it to `web/src/` and rebuild the site if you change it.

### Does it help?

Measured for the first five stages, before the stage 5 opponent was stopped from backing out by itself (about 1 in 20 passes). Six runs from the untrained seed, about 1.35 million steps each: three with the stages first and three with full matches only. Averages over the three seeds, 100 tries per cell and seed (lowest to highest seed in brackets):

| Test | Stages first | Matches only |
|---|---|---|
| Front, left and right stages | 82% (80–83) | 73% (64–79) |
| Bumped from the side or behind | 69% (62–73) | 48% (44–55) |
| Full matches, four opponents | 74% (69–80) | 70% (62–83) |

The stages teach the skills they practise. They made no clear difference to full-match wins, where the seed mattered more.

**Stage 6:** two more runs from the untrained seed passed all six stages after about 770,000 and 870,000 steps. Comparing each network just before and just after stage 6 (120 tries per cell) showed no clear change in full-match wins: 66% to 68%, and 64% to 64%. Against its own copy the already trained `policies/trained.npz` passes 44% of the fights. Treat stage 6 as a harder test and a base for longer training, not as a proven gain.

The IR sensors look forward and to the sides, so a hit from behind is felt only through the IMU.

### What the IMU adds

The IMU is in the simulator, the browser lab, the exporter and the robot program. **`policies/trained.npz` does not use it yet:** its IMU weights are zero, because no version that used the IMU did better. More training can change those weights.

These tests were made with 16-wide networks. `policies/imu_experiment.npz` does use the IMU, mostly the turn rate. It was taught to go along with a turn while pushing, then trained for 1,200,000 more steps. 200 tries per cell, same unseen seed, with the earlier stage 5 opponent:

| Test | Without the IMU (now `trained.npz`, then 16 wide) | `imu_experiment.npz` | The same, IMU switched off |
|---|---|---|---|
| Full matches against forward and rule-based, average of all weights | 68% | 67% | 64% |
| Stage 5, bumped from the side or behind | 77% | 65% | 72% |
| Stage 6, opponent fights back | 37% | 38% | 36% |
| Time to face the opponent, robot program in a separate rough simulation | 1.2 s | 2.4 s | 1.0 s |

Also tried without a gain: training from the untrained seed with the IMU, training on bumps only, a teacher that knew where each hit came from, and turn-rate corrections added by hand. Even perfect knowledge of the attacker's side did not raise the stage 5 score, because most of those failures happen while pushing, after the robot has turned around.

A simulated IMU is only as good as the simulated collisions, so the next step is to compare them with real ones.

### Recording real hits

The robot program records the IMU around the hardest hits, about 0.5 s each: up to three from behind and two others. Hold the start button for 2 seconds for a hit test: the motors stay off while you hit the robot from behind or from any side. Afterwards connect USB **before** switching the robot off and send `r` in the serial monitor. Details: [ZumoPPO_platformio/README.md](ZumoPPO_platformio/README.md).

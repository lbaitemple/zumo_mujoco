> **Dashboard v8 (five-stage curriculum):** the robot can now learn in five stages: alone, opponent in front, on the left, on the right, then bumped from the side or behind. See [Five-stage curriculum](#five-stage-curriculum). The network is unchanged, so v7 policies still load.

> **11 inputs:** an 11 → 16 → 16 → 2 actor: three floor sensors, six IR readings, match time left, and whether this robot is heavier, equal or lighter. No encoder calibration, and it fits the Zumo 32U4. Older 6/9/10/13-input checkpoints are incompatible. See the [sensor guide](docs/IR13_SENSOR_MODEL.md) and [match rules](#match-rules).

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
| Actor | 11 → 16 → 16 → 2 by default; continuous left/right motor commands |
| Critic | 25 → 64 → 64 → 1, centralized privileged state |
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

Use the new deterministic untrained seed, or import a compatible **11-input** actor trained with this sensor model. Previous 6/9/10/13-input checkpoints have different feature semantics and are rejected. The trainer can widen hidden layers of a 9-input actor but cannot shrink them. Native full resumes additionally check the sensor-model version.

**Windows RTX 4090** (single-line command works in PowerShell):

```powershell
python train.py --device cuda --init policies/seed.npz --phase target --steps 5000000 --envs 32 --workers 8 --target-opponent random --target-win-rate 0.90 --validation-trials 200 --stop-at-target --out runs/rtx4090
```

**Mac M3 Max**, using CPU for initial training:

```bash
python train.py --device cpu --init policies/seed.npz --phase target --steps 1000000 --envs 16 --workers 8 --target-opponent random --validation-trials 100 --out runs/m3
```

For the Mac use `--device mps` only after verifying and smoke-testing MPS.
Use `--phase stages` for the [five-stage curriculum](#five-stage-curriculum), or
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

- policies/seed.npz — untrained deterministic 11-input actor; see its provenance.
- policies/trained.npz — trained 11 → 16 → 16 → 2 actor; see [policies/README.md](policies/README.md).
- ring_markings.json — brown starting lines and black border text. Edit it, then run `python scripts/build_ring.py` and rebuild the browser lab (`cd web && npm ci && npm run build`).
- ring.py — what the floor sensors read on that ring; web/src/ring.js is the browser copy.
- models/sumo.xml — MuJoCo physical plant; models/ring.png is its ring picture, made by scripts/build_ring.py.
- environment.py — observation, motor mapping, reward, terminal conditions.
- ppo.py / gpu_ppo.py — deterministic actor and PPO/GAE.
- stages.py / curriculum_stages.json — the five-stage curriculum and its settings.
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

## Five-stage curriculum

The other robot is the obstacle. Each try ("drill") puts it in a known place around the learner, wherever the learner happens to be and whichever way it faces.

| Stage | Other robot | Passed when the learner |
|---|---|---|
| 1 `none` | Not on the ring | stays on for 15 s and looks all the way around |
| 2 `front` | Standing within 45° of straight ahead | pushes it out within 30 s |
| 3 `left` | Standing 45–135° to the left | pushes it out within 30 s |
| 4 `right` | Standing 45–135° to the right | pushes it out within 30 s |
| 5 `bump` | Starts right beside or behind it (60–180°), rams it three times, then stops | survives and pushes it out within 60 s |

The learner moves on when its last 100 tries in the current stage reach the stage's pass mark. The marks start at 85%, or 75% in stage 5, where even a well-trained policy reaches only about 82%. **You can set each mark yourself**, also while training runs. 30% of tries repeat earlier stages, so the learner does not forget them.

After stage 5 comes **main training**: every try is one of the five stages picked at random, or a full match against a random opponent. *Full matches* sets that share (50% to start; 0% means random stages only). The 500-match check during main training uses the same mix, and each card shows how its stage is doing now.

Weights, reward and network are the same as in full matches, with two differences:

- Alone in stage 1 there is nothing to approach or push, so those terms are zero and a small search reward pays for driving and for turning steadily one way.
- A try that runs out of time is cut short, not lost. Training estimates what would have come next instead of giving a draw penalty.

**In the browser:** choose **Train the five stages**. **Watch** on a card plays that stage. To test, set the opponent to *All five stages* or to one stage; the result lists each stage separately. *Browser checkpoint (.json)* keeps the pass marks and the progress.

**In Python:**

```bash
python train.py --device cpu --init policies/seed.npz --phase stages --steps 3000000 --envs 16 --workers 8 --out runs/stages
python test.py --checkpoint runs/stages/latest.npz --opponent stages --trials 500 --out runs/stages/test.csv
python demo.py --checkpoint runs/stages/latest.npz --opponent bump
```

`--pass-rate 0.8` sets one mark for all stages, `--pass-rate 0.85 0.85 0.85 0.85 0.7` one for each, and `--match-share 0.3` the share of full matches in main training. All three also work with `--resume`. `--phase left` trains one stage only. All other settings are in `curriculum_stages.json`; copy it to `web/src/` and rebuild the site if you change it.

### Does it help?

Six runs from the untrained seed, about 1.35 million steps each: three with the stages first and three with full matches only. Averages over the three seeds, 100 tries per cell and seed (lowest to highest seed in brackets):

| Test | Stages first | Matches only |
|---|---|---|
| Front, left and right stages | 82% (80–83) | 73% (64–79) |
| Bumped from the side or behind | 69% (62–73) | 48% (44–55) |
| Full matches, four opponents | 74% (69–80) | 70% (62–83) |

The stages teach the skills they practise. They made no clear difference to full-match wins, where the seed mattered more.

The robot has no sensor for a hit from behind: its IR sensors look forward and to the sides, and the bump is not one of the 11 inputs. It can only learn to keep turning until it sees the attacker.

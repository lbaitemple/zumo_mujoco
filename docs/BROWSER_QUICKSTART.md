# Zumo RL Training Lab — browser-only quick start

The **Browser training** tab is the main workflow. GitHub Pages simply serves the
prebuilt JavaScript and MuJoCo WASM; the simulation and PPO updates happen on
your Mac/PC browser. Python, PyTorch and an external training server are not
required to use the published page.

## A. Upload the website files to GitHub

Extract the delivered ZIP. Its root folder is `Zumo_Browser_Training_Lab`.
For a new repository called `zumo-training-lab`, open Terminal:

```bash
cd ~/Downloads/Zumo_Browser_Training_Lab
git init -b main
git add .
git commit -m "Zumo browser training lab"
gh repo create zumo-training-lab --public --source=. --remote=origin --push
```

The last command requires GitHub CLI installed and authenticated. If the
repository **already exists**, do not create it again. For example, clone it
outside the extracted folder and copy the static site:

```bash
cd ~/Downloads
git clone https://github.com/lbaitemple/zumo-training-lab.git zumo-training-lab-repo
cd zumo-training-lab-repo
mkdir -p docs
cp -R ../Zumo_Browser_Training_Lab/docs/. docs/
git add docs
git add -f docs/lab/assets/seed-*.npz
git commit -m "Update browser Zumo training lab"
git push
```

If the checkout already exists, use it rather than cloning again. Substitute
your actual account, repo and extracted folder names. Review changes before
committing; copying `docs/index.html` replaces that repository's Pages entry
point. To preserve an existing landing page, instead copy only `docs/lab/`
and link to `lab/` from the existing landing page. If using a source-based
development workflow also copy `web/` (excluding node_modules). The prebuilt
docs folder alone is enough to run the website.

Alternatively, use GitHub's web upload to upload the extracted **docs/** folder
and its contents, including docs/.nojekyll. Do not upload the ZIP itself as the
website or omit WASM/JS files. Use a new repo if other documentation must not
be replaced.

On GitHub choose **Settings → Pages → Deploy from a branch → main → /docs → Save**.
Visit https://lbaitemple.github.io/zumo-training-lab/ once deployment finishes,
assuming that is your actual repository name. A public GitHub repository is
visible to everyone; do not commit private policies or training checkpoints.

## B. Open the lab and import your previous trained network

1. Visit the GitHub Pages URL from Chrome on the Mac M3. The browser tab is
   selected by default.
2. Click **Import previous policy** (top of browser page).
3. In the Finder file chooser, locate the policy on your Mac, such as:
   `artifacts/run_m3_v3/latest.npz`, `best.npz`, or `champion.npz`.
   Choose an actual existing file. No Git upload is needed.
4. The lab validates the float32 arrays and architecture. A 6-input or 10-input
   Zumo actor with two hidden layers and two continuous motor outputs is
   supported. The message **Loaded: filename** confirms the successful import.
5. A native NPZ restores actor weights only. Actor optimizer and critic start
   fresh. Native .pt is not supported in the browser. If you previously saved
   a browser JSON checkpoint, import that instead to restore the browser's
   actor, critic and counters; Adam optimizer moments and RNG restart.

## C. Train and test in the browser

| Setting | Suggested first experiment |
|---|---|
| Opponent | Random |
| Reward | Finish matches |
| Desired win rate | 90% |
| Neural optimizer | Auto (WebGPU → CPU) |
| Transitions to add | 8,192 |
| Arenas | 4 |
| Rollout length | 64 |
| PPO epochs | 3 |
| Learning rate | 0.00015 |
| Validation matches | 20 initially; use larger validation for research |

Press **Train / continue**. GPU support depends on your browser and hardware;
the status badge shows the selected optimizer backend. CPU physics uses
MuJoCo WASM; GPU acceleration is optional. Keep the browser tab open and
disable automatic sleep during a long training session. Increase the
transition budget or repeat training if the validation target is not met.
Pause before changing settings; editing rewards preserves actor weights
but resets the critic and Adam. For a final independent test, choose the
best validation actor, 500 matches and a previously unused seed, e.g. 590000.
Click **Run independent test** and check the displayed W/L/D and win rate.
Do not treat the fixed validation result as an independent result.

## D. Download and load files again

After pausing or completing training, click **Save / export**.

| File | How to use |
|---|---|
| zumo_checkpoint.json | Save browser actor, critic, rewards, settings, counters and validation history. Import through the browser lab to continue. |
| latest.npz | Most recent actor weights only. |
| champion.npz | Best fixed-validation actor (not evidence of 90% wins). |
| browser_test.csv | Evaluation report for the last test. |
| zumo_policy_export.zip | Exact policy snapshot from the last **completed independent test**; report plus C++/Arduino inference files. |

The browser downloads to your Downloads folder or another location you
select. Check that the files exist before closing. A browser JSON is not a
bitwise optimizer resume: optimizer moments and RNG state restart. For an
exported tested ZIP, unzip, then load `tested_actor.npz` using the same
Import previous policy button. The tested bundle retains its original test
result even if you later train or import another policy; a failed target
remains labeled TARGET NOT MET. Save a fresh checkpoint if you want the
current session rather than the exact tested actor.

## E. Optional export to a physical Zumo 32U4

After a completed independent test, export the tested policy ZIP. It
contains `zumo_actor.h`, test vectors, `evaluation.csv`, `evaluation.json`
and `ZumoActorSelfTest/ZumoActorSelfTest.ino`. For an inference-only check:

1. Extract ZIP. Open the sketch in Arduino IDE, select correct Pololu Zumo 32U4
   board and port (install board support as needed).
2. With motors disabled, compile and upload. The sketch never actuates motors.
3. Open Serial Monitor at 115200 baud. It should print ACTOR TEST PASS.
4. Integrate the header only after verifying sensor normalization, IR and
   floor calibration, encoder speed estimates, motor polarity, policy timing
   and a separate boundary safety shield. Begin with low-speed, supervised
   testing in a contained arena, with an accessible stop.

Default architecture fits much more readily than large imported networks;
verify flash/SRAM and execution budget for the actual controller. No physical
Zumo testing has been performed. The exported sketch is a numerical inference
test, **not a complete autonomous control firmware**. Browser results do not
guarantee real-robot performance.

## Optional local viewing (no GitHub required)

If Python is installed, the prebuilt website can be served without installing
any RL libraries:

```bash
cd ~/Downloads/Zumo_Browser_Training_Lab
python3 -m http.server 8000 --directory docs
```

Open http://localhost:8000. Do not open the HTML via file://.

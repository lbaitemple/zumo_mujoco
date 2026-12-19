# Update your existing zumo_mujoco GitHub repository

This update is based on the previously delivered Zumo_MuJoCo_RL_GitHub repository. It is a patch, not a new repository. It changes the CPU/GPU Actions forms, numeric reward configuration and prior checkpoint loading. It does not alter your learned weights or existing run artifacts.

1. Download and extract this ZIP in Downloads.
2. Open Terminal or PowerShell **in your existing local clone of zumo_mujoco**, where train.py and .github/workflows/ are located.
3. Check that local changes are committed/backed up. Update the main branch (use your actual default branch if different).
4. Check/apply patch, then push.

```bash
git switch main
git pull --ff-only
git status --short
git apply --check "$HOME/Downloads/Zumo_GitHub_Reward_Checkpoint_Update/zumo-actions-update.patch"
```

Only if the check succeeds:

```bash
git apply "$HOME/Downloads/Zumo_GitHub_Reward_Checkpoint_Update/zumo-actions-update.patch"
git status
git add .
git commit -m "Add reward editing and checkpoint continuation to Actions"
git push
```

The slash-style path works in Git Bash/macOS and normally in PowerShell with Git for Windows. Adjust to your actual extracted path. If the patch fails because you edited the repository after the first version, do not force it. Review the provided replacement-files/ (same repository-relative paths, including hidden .github/workflows/) and merge the changed files into your version instead. Never overwrite your personal changes without checking. If you have no local clone, clone your own existing repository first; do not create a new repository.

After the push, open GitHub → Actions → Train and test - hosted CPU → Run workflow. The form now contains reward_profile, reward_weights, checkpoint_mode, source_run_id, source_artifact, stop_at_target and validation_trials, alongside target and existing inputs.

For an earlier 79% run, start with warmstart_best, the previous source_run_id and matching zumo-cpu-experiment artifact, target 0.90, and reward_profile finishing. Leave reward_weights {} for the preset, or enter JSON, e.g. {"push":25,"draw_penalty":10,"stall_penalty":0.03,"contact_bonus":0}. To keep the previous objective and restore PPO training state, select resume_latest (or resume_best) with reward_profile inherit and reward_weights {}. More information: replacement-files/docs/ACTIONS_CONTROLS.md.

Previous run ID example: in https://github.com/YOUR_ACCOUNT/zumo_mujoco/actions/runs/123456789, the illustrative ID is 123456789; use your real ID. An expired/missing artifact cannot be restored. Ordinary failed win-rate runs can still be continued if the artifact exists.

The update was tested locally, not pushed to your GitHub account. No 90% win-rate improvement is claimed. 

"""Manual Actions experiment: train, compare baseline and best, gate, export."""
import argparse,os,subprocess,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def run(*args,check=True):
    return subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,check=check).returncode

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",choices=("cpu","cuda"),required=True)
    p.add_argument("--out",type=Path,default=ROOT/"runs/action")
    p.add_argument("--steps",type=int,default=8192)
    p.add_argument("--envs",type=int,default=4)
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--trials",type=int,default=100)
    p.add_argument("--seed",type=int,default=490000)
    p.add_argument("--target",type=float,default=.90)
    p.add_argument("--opponent",choices=("idle","random","forward","rule"),default="random")
    p.add_argument("--phase",choices=("target","auto","selfplay"),default="target")
    # Workflow inputs enter as environment strings, not shell expressions.
    for field in ("steps","envs","workers","trials","seed","target","opponent","phase"):
        val=os.environ.get("ZUMO_"+field.upper())
        if val is not None:p.set_defaults(**{field:val})
    a=p.parse_args()
    max_steps=100000 if a.device=="cpu" else 50_000_000
    if not (1<=a.steps<=max_steps and 1<=a.envs<=128 and 1<=a.workers<=32 and
            1<=a.trials<=2000 and a.seed>=0 and 0<=a.target<=1):
        p.error(f"invalid or excessive experiment settings (max {max_steps:,} steps on {a.device})")
    if a.opponent not in ("idle","random","forward","rule") or a.phase not in ("target","auto","selfplay"):
        p.error("invalid opponent/phase")
    if a.seed<90100 and a.seed+a.trials>90000:
        p.error("evaluation seeds overlap with default training-validation seeds")
    out=a.out.resolve();train=out/"train"
    if out.exists() and any(out.iterdir()):p.error("use a new output directory")
    # Bounded CPU recipe, faster GPU recipe. Save initial actor and full checkpoint.
    run("train.py","--device",a.device,"--init","policies/seed.npz","--phase",a.phase,"--steps",a.steps,
        "--envs",a.envs,"--workers",a.workers,"--rollout",256 if a.device=="cuda" else 128,
        "--minibatch",512 if a.device=="cuda" else 128,"--target-opponent",a.opponent,
        "--target-win-rate",a.target,"--validation-trials",100 if a.device=="cuda" else 20,
        "--validation-every",20,"--out",train)
    # Baseline and trained model use the same evaluation seeds for fair paired comparison.
    run("evaluate.py","--checkpoint","policies/seed.npz","--opponent",a.opponent,"--trials",a.trials,
        "--seed",a.seed,"--envs",min(a.envs,16),"--workers",a.workers,"--out",out/"baseline.csv")
    status=run("test.py","--checkpoint",train/"best.npz","--opponent",a.opponent,"--trials",a.trials,
        "--seed",a.seed,"--envs",min(a.envs,16),"--workers",a.workers,"--require-win-rate",a.target,
        "--out",out/"test.csv",check=False)
    if status not in (0,2):raise SystemExit(status)
    result=json.loads((out/"test.json").read_text())["results"][0]
    run("scripts/score.py",out/"baseline.csv",out/"test.csv","--target",a.target)
    run("export.py","--checkpoint",train/"best.npz","--out",out/"export/zumo_actor.h")
    run("replay_match.py","--checkpoint",train/"best.npz","--matches",out/"test_matches.csv",
        "--pick","any","--headless","--out",out/"replay.html")
    summary=f"# Zumo competition test\n\nOpponent: {a.opponent}\n\nWins / losses / draws: {result['wins']} / {result['losses']} / {result['draws']} ({a.trials} trials)\n\nWin rate: **{result['win_rate']:.1%}**; target: **{a.target:.1%}**\n\n**{'TARGET MET' if status==0 else 'TARGET NOT MET'}**\n\nThis is a simulation benchmark, not hardware validation. Download experiment artifacts for full results."
    (out/"summary.md").write_text(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:f.write(summary+"\n")
    # Preserve the actual performance gate; Actions still uploads results on failure.
    raise SystemExit(status)

if __name__=="__main__":main()

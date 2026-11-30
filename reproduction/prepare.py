"""Prepare the LP-only Lean project from the pinned OpenAI Math source."""
import argparse
from pathlib import Path
import re
import subprocess


REPO = "https://github.com/openai/math.git"
REVISION = "3344da59991ed94f9ba711217b29c1d760badfa6"
LP_ROOT = "OAI/Optimization/LinearProgramming"
BIT_ROOT = "OAI/Computability/QuantumFactoring"
IMPORT = re.compile(r"^(?:(?:public|private|meta) )?import (?:all )?([\w.]+)", re.M)
ROOT = LP_ROOT.replace("/", ".")
TARGETS = {
    "smoke": ROOT + ".RAM.Basic",
    "campaign-oracle": ROOT + ".PriceGame.ControlCampaignDriver",
    "campaign": ROOT + ".PriceGame.ControlCampaignDriver",
    "prefix": ROOT + ".RAM.FrameFirstCall",
    "elimination": ROOT + ".Elimination.UniformSolve",
    "optimizer": ROOT + ".Optimization",
}


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True)


def content_at(repo, name):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{REVISION}:lean/{name}"])


def prepare(work, mode):
    upstream, project = work / "upstream", work / "lean"
    upstream.mkdir(parents=True, exist_ok=True)
    if not (upstream / ".git").exists():
        git(upstream, "init", "--quiet")
        git(upstream, "remote", "add", "origin", REPO)
        git(upstream, "config", "remote.origin.promisor", "true")
        git(upstream, "config", "remote.origin.partialclonefilter", "blob:none")
    pin_exists = subprocess.run(["git", "-C", str(upstream), "cat-file", "-e", REVISION],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if pin_exists.returncode:
        git(upstream, "fetch", "--quiet", "--depth=1", "--filter=blob:none", "origin", REVISION)
    git(upstream, "sparse-checkout", "set", f"lean/{LP_ROOT}", f"lean/{BIT_ROOT}", "lean/patches")
    git(upstream, "checkout", "--quiet", "--detach", REVISION)

    def install(name, content):
        target = project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_bytes() != content:
            target.write_bytes(content)

    pending = [TARGETS[mode]]
    if mode in ("campaign", "campaign-oracle"):
        pending.append(ROOT + ".PriceGame.CampaignRounds")
    if mode == "campaign-oracle":
        pending.append(ROOT + ".Geometry.Oracle")
    seen, mathlib, external = set(), set(), set()
    while pending:
        module = pending.pop()
        if module in seen:
            continue
        seen.add(module)
        name = Path(*module.split(".")).with_suffix(".lean").as_posix()
        source = upstream / "lean" / name
        content = source.read_bytes() if source.exists() else content_at(upstream, name)
        install(name, content)
        for dep in IMPORT.findall(content.decode()):
            if dep.startswith("OAI."):
                pending.append(dep)
            elif dep.startswith("Mathlib"):
                mathlib.add(dep)
            else:
                external.add(dep)

    install("lean-toolchain", content_at(upstream, "lean-toolchain"))
    hex_requirements = ""
    if any(dep.startswith("Hex") for dep in external):
        patch = "patches/HexBareiss-lean4341.patch"
        install(patch, content_at(upstream, patch))
        hex_requirements = '''require HexBareiss from git "https://github.com/leanprover/hex-bareiss.git" @ "fea7d537c14531b3a699530f5c7776f69f0ed9a9"
require HexLLLMathlib from git "https://github.com/leanprover/hex-lll-theory.git" @ "761108380d7bdae23181785d52703b4883388da1"
'''
    install("lakefile.lean", ('''import Lake
open Lake DSL
package LPRunner where
  leanOptions := #[⟨`autoImplicit, false⟩]
''' + hex_requirements + '''require mathlib from git "https://github.com/leanprover-community/mathlib4.git" @ "d13f23b723b8a846827a245b89c10fc7d3f11612"
lean_lib OAI
''').encode())
    (work / "mathlib-modules.txt").write_text("\n".join(sorted(mathlib)) + "\n")
    (work / "upstream-revision.txt").write_text(REVISION + "\n")
    print(f"Prepared {len(seen)} upstream Lean modules in {project}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--mode", choices=TARGETS, default="optimizer")
    args = parser.parse_args()
    prepare(args.destination.resolve(), args.mode)

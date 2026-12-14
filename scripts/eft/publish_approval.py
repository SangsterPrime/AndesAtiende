"""Publish a tested main commit and immutable GHCR digests to the deployment channel."""
import json
import os
import re
import subprocess

CHANNEL = "refs/heads/deploy-approved"
SERVICES = ("ia", "dominio", "carga", "front", "gateway")


def run(*args, data=None):
    return subprocess.check_output(args, input=data, text=True, timeout=180).strip()


def remote_sha(ref):
    line = run("git", "ls-remote", "origin", ref)
    return line.split()[0] if line else ""


def main():
    sha = os.environ["GITHUB_SHA"]
    repo = os.environ["GITHUB_REPOSITORY"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or os.environ["GITHUB_REF"] != "refs/heads/main":
        raise SystemExit("Only an exact main revision can be approved")
    if remote_sha("refs/heads/main") != sha:
        raise SystemExit("Main advanced; this run is superseded")
    manifest = {"schema": 1, "repository": repo, "commit": sha,
                "run_id": os.environ["GITHUB_RUN_ID"], "run_attempt": os.environ["GITHUB_RUN_ATTEMPT"],
                "images": {}}
    for service in SERVICES:
        base = f"ghcr.io/{repo.split('/')[0].lower()}/andesatiende-{service}"
        output = run("docker", "buildx", "imagetools", "inspect", f"{base}:sha-{sha[:7]}")
        match = re.search(r"(?m)^Digest:\s+(sha256:[0-9a-f]{64})\s*$", output)
        if not match:
            raise RuntimeError(f"Missing manifest digest for {service}")
        manifest["images"][service] = f"{base}@{match.group(1)}"
    blob = run("git", "hash-object", "-w", "--stdin", data=json.dumps(manifest, sort_keys=True) + "\n")
    tree = run("git", "mktree", data=f"100644 blob {blob}\tapproved.json\n")
    old = remote_sha(CHANNEL)
    parent = []
    if old:
        run("git", "fetch", "--no-tags", "origin", CHANNEL)
        parent = ["-p", old]
    approval = run("git", "-c", "user.name=github-actions[bot]", "-c",
                   "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                   "commit-tree", tree, *parent, "-m", f"Approve {sha} run {manifest['run_id']}/{manifest['run_attempt']}")
    if remote_sha("refs/heads/main") != sha:
        raise SystemExit("Main advanced; not publishing an obsolete approval")
    # Fast-forward only; never overwrite another publisher's history.
    run("git", "push", "origin", f"{approval}:{CHANNEL}")
    print(f"Approved {sha} via {approval}")


if __name__ == "__main__":
    main()

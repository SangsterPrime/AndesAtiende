"""EC2 pull agent: only deploy tested, digest-pinned revisions published to deploy-approved."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.request import urlopen

REPO = "SangsterPrime/AndesAtiende"
GIT_URL = f"https://github.com/{REPO}.git"
RAW = f"https://raw.githubusercontent.com/{REPO}"
ROOT = Path("/var/lib/andesatiende-deploy")
PRIVATE = ROOT / "private"
STATUS = ROOT / "status" / "status.json"
ENV_FILE = "/home/ubuntu/AndesAtiende/.env.ep3.local"
SERVICES = {"front": "front", "gateway": "gateway", "dominio": "dominio",
            "llm-worker": "dominio", "carga": "carga", "ia-1": "ia", "ia-2": "ia"}
FILES = ("compose.yaml", "compose.ep3.yaml", "compose.llm.yaml", "compose.eft.yaml", "scripts/eft/deploy.sh")


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def validate(manifest):
    if (not isinstance(manifest, dict) or manifest.get("schema") != 1
            or manifest.get("repository") != REPO or not valid_sha(manifest.get("commit"))):
        raise ValueError("Invalid approval manifest")
    for field in ("run_id", "run_attempt"):
        if not isinstance(manifest.get(field), str) or not re.fullmatch(r"[0-9]{1,20}", manifest[field]):
            raise ValueError("Invalid approval identity")
    images = manifest.get("images")
    if not isinstance(images, dict) or set(images) != set(SERVICES.values()):
        raise ValueError("Invalid service inventory")
    for name, image in images.items():
        pattern = rf"ghcr\.io/sangsterprime/andesatiende-{name}@sha256:[0-9a-f]{{64}}"
        if not isinstance(image, str) or not re.fullmatch(pattern, image):
            raise ValueError("Image must be pinned to the expected repository and digest")
    return manifest


def overlay(manifest):
    services = {name: {"image": manifest["images"][image]} for name, image in SERVICES.items()}
    services["gateway"]["volumes"] = [f"{STATUS.parent}:/run/andesatiende-deploy:ro"]
    return {"services": services}


def run(*args, timeout=30, **kwargs):
    return subprocess.check_output(args, text=True, timeout=timeout, **kwargs).strip()


def get(url):
    with urlopen(url, timeout=20) as response:
        data = response.read(1_048_577)
        if len(data) > 1_048_576:
            raise ValueError("File exceeds deployment limit")
        return data


def verify_images(manifest):
    for name, image in SERVICES.items():
        ref = manifest["images"][image]
        image_id, revision = run("docker", "image", "inspect", "--format",
                                 '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}}', ref).split()
        actual, state, exit_code = run("docker", "inspect", "--format",
                                       "{{.Image}} {{.State.Status}} {{.State.ExitCode}}",
                                       f"andesatiende-{name}-1").split()
        expected_state = "exited" if name == "carga" else "running"
        # The CI label must match the full commit, not merely its short tag.
        if actual != image_id or revision != manifest["commit"] or state != expected_state or exit_code != "0":
            raise RuntimeError(f"Container verification failed: {name}")


def write_status(value):
    fd, temp = tempfile.mkstemp(dir=STATUS.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream)
        os.chmod(temp, 0o644)
        os.replace(temp, STATUS)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def reconcile():
    line = run("git", "ls-remote", GIT_URL, "refs/heads/deploy-approved")
    if not line:
        print("No approved release yet", flush=True)
        return
    approval = line.split()[0]
    if not valid_sha(approval):
        raise ValueError("Invalid approval revision")
    attempted = PRIVATE / "attempted"
    if attempted.exists() and attempted.read_text().strip() == approval:
        print("Approval already attempted; rerun deploy in GitHub if not confirmed", flush=True)
        return
    manifest = validate(json.loads(get(f"{RAW}/{approval}/approved.json")))
    sha = manifest["commit"]
    main_ref = run("git", "ls-remote", GIT_URL, "refs/heads/main")
    if not main_ref or main_ref.split()[0] != sha:
        print("Approval superseded by a newer main; waiting for its approval", flush=True)
        return
    directory = PRIVATE / "releases" / approval
    directory.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(get(f"{RAW}/{sha}/{name}"))
    (directory / "compose.approved.yaml").write_text(json.dumps(overlay(manifest)))
    # Never keep an old success acknowledgement while changing containers.
    attempted.write_text(approval)
    STATUS.unlink(missing_ok=True)
    env = dict(os.environ, EFT_ENV_FILE=ENV_FILE, COMPOSE_PROJECT_NAME="andesatiende")
    subprocess.run(["bash", "scripts/eft/deploy.sh", "ghcr.io/sangsterprime", f"sha-{sha[:7]}"],
                   cwd=directory, env=env, check=True, timeout=300)
    verify_images(manifest)
    status = {"commit": sha, "approval": approval, "run_id": manifest["run_id"],
              "run_attempt": manifest["run_attempt"]}
    write_status(status)
    try:
        if json.loads(get("http://127.0.0.1:8080/deploy-status.json")) != status:
            raise RuntimeError("Gateway did not serve the current acknowledgement")
    except Exception:
        STATUS.unlink(missing_ok=True)
        raise
    print(f"Deployed and verified {sha}", flush=True)


def main():
    with (PRIVATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        reconcile()


if __name__ == "__main__":
    main()

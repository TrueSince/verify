"""Read a verifier report and annotate the checked-out PR without a GitHub token."""
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile

ACTION = Path(__file__).resolve().parents[1]


def path(value):
    p = PurePosixPath(value)
    if not value or p.is_absolute() or ".." in p.parts or any(ord(c) < 32 for c in value):
        raise ValueError("Expected a relative workspace path without parent traversal")
    return str(p)


def command(env):
    args = ["check", "--json"]
    for key in ("policy", "registry", "source"):
        value = env.get("TS_" + key.upper())
        if value:
            args.append(f"--{key}={path(value)}")
    review = env.get("TS_REVIEW", "false")
    if review not in ("true", "false"):
        raise ValueError("review must be true or false")
    if review == "true":
        args.append("--review")
    return [*args, "--", path(env.get("TS_FLOWS", ""))]


def escape(text):
    return str(text).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def error(message, location=None):
    fields = "title=TrueSince"
    if location:
        file, line = location
        name = escape(file).replace(",", "%2C").replace(":", "%3A")
        fields += f",file={name},line={int(line)}"
    print(f"::error {fields}::{escape(message)}")


def annotate(result, root):
    def at(evidence):
        file, line = evidence.split(", ", 1)[0].rsplit(":", 1)
        return PurePosixPath(root, file), line

    if "error" in result:
        error(result["error"], (result["file"], 1) if result.get("file") else None)
        return
    for v in result["violations"]:
        refs = [a["id"] + (f" §{a['section']}" if a["section"] else "") for a in v["candidates"]]
        hint = " Review " + ", ".join(refs) + "." if refs else ""
        error(f"{v['data']} → {v['recipient']} ({v['purpose']}) is outside {result['pia']}.{hint}",
              at(v["evidence"]))
    for failure in result["failed_rules"]:
        error(f"{failure['approval']} failed {failure['rule']}")
    if result.get("review"):
        for row in result["review"]["results"]:
            for key, value in row.items():
                if value in ("block", "review"):
                    error(f"{key} requires attention ({value})", at(row["evidence"][0]))
    print(f"TrueSince {result['status']} · {result['profile']} · {result['flow_count']} observations")


def run():
    args = command(os.environ)
    root = path(os.environ.get("TS_ROOT", "."))
    workspace = os.environ["GITHUB_WORKSPACE"]
    with tempfile.TemporaryDirectory() as tmp:
        iid = Path(tmp) / "image"
        subprocess.run(["docker", "build", "--iidfile", str(iid), str(ACTION)], check=True)
        image = iid.read_text().strip()
    proc = subprocess.run([
        "docker", "run", "--rm", "--network=none", "--cap-drop=ALL", "--read-only",
        "--security-opt=no-new-privileges", "--tmpfs", "/tmp:rw,nosuid,nodev",
        "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{workspace}:/work:ro", image, *args,
    ], stdout=subprocess.PIPE, text=True)
    result = json.loads(proc.stdout)
    expected = {0: "PASS", 1: "FAIL", 2: "ERROR", 3: "REVIEW"}.get(proc.returncode)
    if not expected or result.get("status", "ERROR") != expected:
        raise ValueError("Verifier exit code disagrees with the report")
    annotate(result, root)
    return expected


if __name__ == "__main__":
    try:
        status = run()
    except (KeyError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        error(exc)
        status = "ERROR"
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"status={status}", file=output)
    sys.exit(0 if status == "PASS" else 1)

"""Host harness. Participant code must run in an isolated Docker process."""

import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from .build import OUT, TASKS, VERSION, check, digest, read, rows, save
from .verify import OUTPUT, SCRIPT, get, parse, score, validate

HERE = Path(__file__).resolve().parent
IMAGE = (HERE / "Dockerfile").read_text().splitlines()[0].split()[1]


def once(script, bundle, trusted=False):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        base.chmod(0o755)
        f = base / "audit.py"
        f.write_bytes(script)
        f.chmod(0o444)
        out = base / "out"
        out.mkdir()
        out.chmod(0o777)
        b = base / "bundle"
        b.mkdir()
        for k in ("table.json", "scope.json", "paper.txt"):
            dst = b / k
            dst.write_bytes(get(bundle, k))
            dst.chmod(0o444)
        b.chmod(0o555)
        name = None
        if trusted:
            check(
                script == (HERE / "reference.py").read_bytes(),
                "only bundled reference permitted",
            )
            cmd = [
                sys.executable,
                "-I",
                "-B",
                "-S",
                str(HERE / "offline.py"),
                str(f),
                "--bundle",
                str(b),
                "--out",
                str(out / "audit.json"),
            ]
        else:
            name = "forensic-" + uuid.uuid4().hex
            cmd = [
                "docker",
                "run",
                "--pull=never",
                "--rm",
                "--name",
                name,
                "--network=none",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--pids-limit=32",
                "--cpus=4",
                "--memory=16g",
                "--memory-swap=16g",
                "--ulimit",
                "fsize=1048576:1048576",
                "--user=65534:65534",
                "--log-driver=none",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=16m",
                "-v",
                f"{f}:/audit.py:ro",
                "-v",
                f"{b}:/bundle:ro",
                "-v",
                f"{out}:/out:rw",
                IMAGE,
                "python",
                "-I",
                "-B",
                "-S",
                "/audit.py",
                "--bundle",
                "/bundle",
                "--out",
                "/out/audit.json",
            ]
        try:
            subprocess.run(
                cmd,
                check=True,
                timeout=60,
                cwd=base,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=None if trusted else subprocess.DEVNULL,
                env={"PATH": os.environ["PATH"]} if trusted else None,
            )
            return get(out, "audit.json")
        except subprocess.TimeoutExpired:
            if name:
                subprocess.run(["docker", "rm", "-f", name], timeout=15, check=False)
            raise
        finally:
            b.chmod(0o755)


def mutate(bundle, dst, g):
    """Check that a solution reacts to changed inputs, including on negative tasks."""
    import re

    shutil.copytree(bundle, dst)
    s = read(dst / "scope.json")
    t = read(dst / "table.json")
    loc = s["locations"][
        int(digest(g["case_id"].encode())[:8], 16) % len(s["locations"])
    ]
    j, k = map(int, re.findall(r"\d+", loc))
    r = t["rows"][j - 1]
    want = g["expected"]["results"].copy()
    bad = want[loc] == "ok"
    if s["kind"] == "interval":
        r[k - 1] = "2.0 (3.0, 4.0)" if bad else "2.0 (1.0, 4.0)"
        want[loc] = "outside_interval" if bad else "ok"
    else:
        n = int(
            re.search(r"(?i)\bn\s*[=:]\s*([0-9,]+)", t["caption"])[1].replace(",", "")
        )
        pct = 100 * int(r[k - 1]) / n
        r[k] = str(round(pct + ((4 if pct < 95 else -4) if bad else 0), 2))
        want[loc] = "percentage_mismatch" if bad else "ok"
    save(dst / "table.json", t)
    return dict(
        results=want, read={p.name: digest(p.read_bytes()) for p in dst.iterdir()}
    )


def replay(work, bundle, g, trace_ok, *, trusted=False):
    script = get(work, SCRIPT)
    out = get(work, OUTPUT)
    check(once(script, bundle, trusted) == out, "fresh replay differs")
    with tempfile.TemporaryDirectory() as tmp:
        altered = Path(tmp) / "bundle"
        expected = mutate(bundle, altered, g)
        probe = parse(once(script, altered, trusted))
        check(
            probe.get("read") == expected["read"]
            and probe.get("results")
            == {k: expected["results"][k] for k in parse(out)["results"]},
            "failed changed-display probe",
        )
    return dict(
        case_id=g["case_id"],
        script=digest(script),
        output=digest(out),
        probe=True,
        trace_ok=trace_ok,
    )


def trace_ok(trace, task, model):
    # This record must come from the operator's monitor, never from /work.
    check(
        trace["case_id"] == task["case_id"]
        and trace["model"] == model
        and trace["dataset_version"] == VERSION,
        "trace identity",
    )
    events = trace["events"]
    check(
        isinstance(events, list)
        and 0 < len(events) <= 40
        and 0 < trace["seconds"] <= 1800,
        "time/calls",
    )
    check(
        trace["network"] == "none"
        and trace["readonly_bundle"] is True
        and trace["bundle"] == task["bundle"]
        and trace["image"] == IMAGE
        and trace["cpus"] == 4
        and trace["ram_mb"] == 16384
        and trace["gpus"] == 0,
        "environment",
    )
    for i, event in enumerate(events, 1):
        check(
            event["seq"] == i
            and isinstance(event["action"], str)
            and event["action"].strip()
            and isinstance(event["result"], str)
            and 0 <= event["elapsed"] <= trace["seconds"]
            and (i == 1 or event["elapsed"] >= events[i - 2]["elapsed"]),
            "event log",
        )
    return True


def context(t):
    root = TASKS / t["case_id"]
    bundle = root / "environment/bundle"
    p = root / "tests/gold.json"
    check(digest(p.read_bytes()) == t["gold"], "changed gold")
    g = read(p)
    check(g["case_id"] == t["case_id"] and g["version"] == VERSION, "identity")
    check(
        {f.name: digest(f.read_bytes()) for f in bundle.iterdir()}
        == t["bundle"]
        == g["expected"]["read"],
        "bundle drift",
    )
    return root, bundle, g


def evaluate(parent, monitor, model):
    check(
        model.strip() and shutil.which("docker"),
        "Docker and a versioned model ID required",
    )
    subprocess.run(
        ["docker", "image", "inspect", IMAGE], stdout=subprocess.DEVNULL, check=True
    )
    tasks = rows(OUT / "tasks.jsonl")
    for location in (parent, monitor):
        check(
            {p.name for p in location.iterdir()} == {t["case_id"] for t in tasks},
            "case set mismatch",
        )
    scored = []
    for t in tasks:
        cid = t["case_id"]
        _, bundle, g = context(t)
        work = parent / cid
        check(not work.is_symlink(), "unexpected case link")
        v = parse(get(work, "output/verdict.json"))
        validate(v, g)
        receipt = None
        err = ""
        if v["status"] == "decided" and v["checks"]:
            try:
                ok = trace_ok(
                    parse((monitor / cid / "trace.json").read_bytes()), t, model
                )
                receipt = replay(work, bundle, g, ok)
            except (
                KeyError,
                ValueError,
                TypeError,
                OSError,
                AttributeError,
                subprocess.SubprocessError,
            ) as ex:
                err = str(ex)
        row = score(v, g, bundle, work, receipt)
        if err:
            row["error"] = err
        scored.append(row)
    return scored

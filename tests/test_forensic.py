import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forensic.build import OUT, VERSION, expected, flagged, read, rows
from forensic.legacy import D, inspect, run
from forensic.metrics import metrics
from forensic.reference import solve
from forensic.replay import IMAGE, context, once, replay, trace_ok
from forensic.verify import get, parse, score, validate


def setUpModule():
    # A clean checkout intentionally omits generated Harbor directories.
    first = rows(OUT / "tasks.jsonl")[0]["case_id"]
    if not (OUT.parents[1] / "harbor/tasks" / first / "solution/verdict.json").exists():
        from forensic.build import build
        from forensic.smoke import main

        build()
        main()


class Tests(unittest.TestCase):
    def setUp(self):
        self.task = rows(OUT / "tasks.jsonl")[0]
        self.root, self.b, self.g = context(self.task)
        self.v = read(self.root / "solution/verdict.json")
        self.receipt = read(self.root / "solution/trajectory.json")["receipt"]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name)
        dest = self.w / "artifacts/checks"
        dest.mkdir(parents=True)
        for src, name in [
            ("reference.py", "audit.py"),
            ("reproduction.json", "audit.json"),
        ]:
            shutil.copyfile(self.root / "solution" / src, dest / name)

    def grade(self):
        return score(self.v, self.g, self.b, self.w, self.receipt)

    def test_legacy(self):
        report = run()
        self.assertEqual(report["recomputed"]["macro_f1"], 0.65)
        self.assertEqual(report["titlecase_predicts_screened_hits"], 9)

    def test_leak_on_last_row(self):
        x = rows(D / "inputs.jsonl")
        x[-1]["label"] = False
        with self.assertRaises(ValueError):
            inspect(rows(D / "cases.jsonl"), x)

    def test_50_arithmetic(self):
        ts = rows(OUT / "tasks.jsonl")
        self.assertEqual(len(ts), 50)
        for t in ts:
            with self.subTest(case=t["case_id"]):
                root, b, g = context(t)
                self.assertEqual(solve(b), g["expected"])
                self.assertEqual(
                    read(root / "solution/reproduction.json"), g["expected"]
                )
                self.assertEqual(g["is_fraud"], bool(g["gold_targets"]))

    def test_screen_track(self):
        f = read(OUT / "pool.json")["frame"]
        s = flagged()
        for pos, neg in read(OUT / "screen_pairs.json"):
            self.assertIn(f[pos]["doi"], s)
            self.assertNotIn(f[neg]["doi"], s)
            self.assertEqual(f[pos]["year"], f[neg]["year"])

    def test_percentage_boundary(self):
        a = expected(
            dict(
                kind="percentage",
                cells=[[1, 2, "1", "1.55", "100"], [2, 2, "1", "1.55001", "100"]],
            )
        )
        self.assertEqual(a, {"R1C2": "ok", "R2C2": "percentage_mismatch"})

    def test_lookalike_booleans(self):
        for k, v in [
            ("is_fraud", 1),
            ("confidence", True),
            ("confidence", float("nan")),
            ("status", "insufficient_evidence"),
            ("case_id", "other"),
        ]:
            with self.assertRaises(ValueError):
                validate(dict(self.v, **{k: v}), self.g)

    def test_nonstandard_json(self):
        for data in ('{"a":1,"a":2}', "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                parse(data)

    def test_reference(self):
        self.assertEqual(self.grade()["evidence_score"], 2)
        self.assertEqual(score(self.v, self.g, self.b, self.w)["verified"], 0)

    def test_hash_tamper(self):
        self.v["checks"][0]["artifact_hash"] = "sha256:00"
        self.assertEqual(self.grade()["evidence_score"], 0)

    def test_tamper_script(self):
        (self.w / "artifacts/checks/audit.py").write_text("pass")
        self.assertEqual(self.grade()["verified"], 0)

    def test_tamper_quote(self):
        self.v["evidence"][0]["quote_or_result"] = "fake"
        self.assertEqual(self.grade()["evidence_score"], 0)

    def test_freeform_commands(self):
        self.v["checks"][0]["command"] = "python other.py"
        self.assertEqual(self.grade()["evidence_score"], 0)

    def test_symlink(self):
        (self.w / "alias").symlink_to(self.b)
        with self.assertRaises(ValueError):
            get(self.w, "alias/table.json")

    def test_reject_untrusted_local(self):
        with self.assertRaises(ValueError):
            once(b"pass", self.b, True)

    def test_reject_constant(self):
        fixed = (self.w / "artifacts/checks/audit.json").read_bytes()
        with patch("forensic.replay.once", return_value=fixed):
            with self.assertRaises(ValueError):
                replay(self.w, self.b, self.g, True)

    def test_trace(self):
        t = dict(
            case_id=self.task["case_id"],
            model="example-v1",
            dataset_version=VERSION,
            network="none",
            readonly_bundle=True,
            bundle=self.task["bundle"],
            cpus=4,
            ram_mb=16384,
            gpus=0,
            image=IMAGE,
            events=[dict(seq=1, elapsed=1, action="audit", result="done")],
            seconds=2,
        )
        self.assertTrue(trace_ok(t, self.task, "example-v1"))
        for k, v in [
            ("model", "other"),
            ("seconds", 1801),
            ("network", "enabled"),
            ("events", t["events"] * 41),
            ("readonly_bundle", False),
        ]:
            with self.assertRaises(ValueError):
                trace_ok(dict(t, **{k: v}), self.task, "example-v1")

    def test_overclaim(self):
        self.v["reason"] = "This proves fraud"
        self.assertEqual(self.grade()["evidence_score"], 1)

    def test_denominators(self):
        r = self.grade()
        r2 = dict(
            r,
            case_id="2",
            gold=False,
            prediction=None,
            binary=0,
            evidence_score=0,
            verified=0,
        )
        m = metrics([r, r2])
        self.assertEqual(
            (
                m["binary_score"],
                m["coverage"],
                m["selective_accuracy"],
                m["evidence_score"],
                m["fpr"],
            ),
            (50, 0.5, 1, 1, 0),
        )
        self.assertIsNone(metrics([r2])["selective_accuracy"])
        with self.assertRaises(ValueError):
            metrics([r, r])

    def test_all_baselines(self):
        report = read(OUT / "smoke.json")
        for trial in report["records"]:
            self.assertEqual(trial["reference"]["verified"], 1)
            self.assertEqual(trial["lucky"]["binary"], 1)
            for k in ("wrong", "lucky", "abstain", "invalid_citation"):
                self.assertEqual(trial[k]["verified"], 0)


class HarnessTests(unittest.TestCase):
    def test_container_protocol_with_mock_backend(self):
        from forensic.agent import run_task
        from types import SimpleNamespace

        task = rows(OUT / "tasks.jsonl")[0]
        root, _, _ = context(task)
        calls = []

        def docker(argv, **kw):
            calls.append(argv)
            if argv[1] == "run":
                self.assertIn("--network=none", argv)
                self.assertIn("--read-only", argv)
                self.assertIn("--cpus=4", argv)
                self.assertFalse(any("/solution" in a or "/tests" in a for a in argv))
                base = Path(
                    next(a.split(":")[0] for a in argv if a.endswith(":/work:rw"))
                )
                for file, dest in [
                    ("verdict.json", "output/verdict.json"),
                    ("reference.py", "artifacts/checks/audit.py"),
                    ("reproduction.json", "artifacts/checks/audit.json"),
                ]:
                    shutil.copyfile(root / "solution" / file, base / dest)
            return SimpleNamespace(returncode=0)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch(
                "forensic.agent.ask",
                side_effect=[
                    ("test", {"python": "print(1)"}),
                    ("done", {"done": True}),
                ],
            ),
            patch("forensic.agent.subprocess.run", side_effect=docker),
        ):
            run_task(task, Path(tmp), "fixture-v1", "unused")
            trace = read(Path(tmp) / "monitor" / task["case_id"] / "trace.json")
            self.assertTrue(trace_ok(trace, task, "fixture-v1"))
            self.assertEqual([c[1] for c in calls], ["run", "exec", "rm"])

    def test_missing_case_set(self):
        from forensic.replay import evaluate

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("forensic.replay.shutil.which", return_value="docker"),
            patch("forensic.replay.subprocess.run"),
        ):
            with self.assertRaisesRegex(ValueError, "case set mismatch"):
                evaluate(Path(tmp), Path(tmp), "fixture-v1")

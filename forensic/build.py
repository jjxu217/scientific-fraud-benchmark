"""Freeze the candidate frame once. Rebuild the actual tasks offline from JATS."""

import argparse
import copy
import csv
import gzip
import hashlib
import io
import json
import math
import random
import re
import xml.etree.ElementTree as ET
from decimal import Decimal as D
from functools import lru_cache
from pathlib import Path

from .legacy import OUT, ROOT, check, rows, run, save, sha

SEED = 20261219
RAW = OUT / "sources"
TASKS = ROOT / "harbor/tasks"
VERSION = "plos-table-dev-v1"
# Manually reviewed source locations. These are reporting checks, not allegations.
CI = {
    "0304903": 3,
    "0308634": 4,
    "0310225": 5,
    "0313996": 4,
    "0315121": 3,
    "0319432": 4,
    "0323387": 3,
    "0326236": 4,
    "0328819": 4,
    "0331466": 3,
    "0357626": 7,
    "0337190": 2,
    "0337919": 3,
    "0357043": 4,
}
PCT = {
    "0275700": 1,
    "0326749": 1,
    "0331624": 4,
    "0337715": 1,
    "0338436": 2,
    "0339116": 1,
}
MARKER = r"(?i)retract(?:ed|ion)|pubpeer|blacklight|expression of concern|positive_screened|negative_control|10\.\d{4,9}/|https?://"
NUM = r"(?:\d+\.?\d*|\.\d+)"
TRIPLE = re.compile(rf"({NUM})\s*[\[(]\s*({NUM})\s*[-–—,−]\s*({NUM})\s*[])][*a-z†‡\s]*")


def text(x):
    return " ".join("".join(x.itertext()).split()) if x is not None else ""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(data, mtime=0))


def unpack(path):
    return gzip.decompress(path.read_bytes())


def entry(raw):
    x = ET.fromstring(raw)
    m = x.find("front/article-meta")
    doi = text(m.find('article-id[@pub-id-type="doi"]')).lower()
    year = int(text(m.find("pub-date/year")))
    lic = m.find("permissions/license")
    check(
        lic is not None and "creativecommons.org/licenses/by/4.0" in str(lic.attrib),
        "license",
    )
    check(
        x.get("article-type") == "research-article"
        and x.find(".//related-article") is None,
        "type or update",
    )
    title = text(m.find("title-group/article-title"))
    abstract = text(m.find("abstract"))
    check(abstract and not re.search(MARKER, title + abstract), "abstract or title")
    body = x.find("body")
    tables = []
    for i, t in enumerate(body.findall(".//table-wrap"), 1):

        def lines(part):
            return [
                [text(v) for v in tr if v.tag in ("td", "th")]
                for tr in t.findall(".//" + part + "/tr")
            ]

        tables.append(
            dict(
                number=i,
                label=text(t.find("label")),
                caption=text(t.find("caption")),
                headers=lines("thead"),
                rows=lines("tbody"),
                notes=text(t.find("table-wrap-foot")),
            )
        )
    figs = [text(t.find("caption")) for t in body.findall(".//fig")]
    for node in list(body.iter()):
        if node.tag in {"fig", "table-wrap", "supplementary-material", "graphic"}:
            node.clear()
    paragraphs = [text(v) for v in body.iter() if v.tag in ("title", "p") and text(v)]
    clean = lambda s: re.sub(
        r"https?://\S+|10\.\d{4,9}/\S+|[\w.+-]+@[\w.-]+", "[link]", s
    )
    paper = clean("\n".join([abstract, *paragraphs, *figs]))
    check(not re.search(MARKER, paper), "marker")
    meta = dict(
        doi=doi,
        title=title,
        year=year,
        author=text(m.find("contrib-group/contrib/name"))
        or text(m.find("contrib-group/contrib/collab")),
        copyright=text(m.find("permissions/copyright-holder")),
        license="https://creativecommons.org/licenses/by/4.0/",
        words=len(paper.split()),
        figures=len(figs),
        tables=len(tables),
        supplements=len(x.findall(".//supplementary-material")),
    )
    return meta, abstract, paper, tables


def interval(x, a, b):
    if a > b:
        return "reversed_limits"
    if not a <= x <= b:
        return "outside_interval"
    return "ok"


def specs(t, paper):
    h = str(t["headers"])
    c = t["caption"]
    if re.search(MARKER, str(t)):
        return
    if (
        re.search(r"\b(?:[AUC]?OR|odds|aPR|cPR|uOR|adjOR|ARR|AHR|CHR|RR)\b", h, re.I)
        and re.search(r"C[Il]", h, re.I)
        and not re.search(r"bootstrap|bayesian", paper, re.I)
    ):
        cells = []
        for j, row in enumerate(t["rows"], 1):
            for k, s in enumerate(row, 1):
                match = TRIPLE.fullmatch(s)
                if match:
                    cells.append([j, k, *match.groups()])
        if len(cells) >= 6:
            yield dict(kind="interval", cells=cells)
    m = re.search(r"\bn\s*[=:]\s*([0-9,]+)", c, re.I)
    if not (
        m
        and re.search("freq|count|number", h, re.I)
        and re.search("percent|%", h, re.I)
    ) or re.search(r"\bweighted\b|weighting", paper, re.I):
        return
    n = int(m[1].replace(",", ""))
    if not n:
        return
    # Only include complete contiguous category blocks summing to the printed N.
    cells = []
    pending = []
    for j, row in enumerate(t["rows"], 1):
        if (
            len(row) < 2
            or not re.fullmatch(r"\d+", row[-2])
            or not re.fullmatch(r"\d+(?:\.\d+)?%?", row[-1])
        ):
            pending = []
            continue
        pending.append([j, len(row) - 1, row[-2], row[-1].rstrip("%"), str(n)])
        while pending and sum(int(v[2]) for v in pending) > n:
            pending.pop(0)
        if sum(int(v[2]) for v in pending) == n:
            if len(pending) > 1:
                cells += pending
            pending = []
    if len(cells) >= 6:
        yield dict(kind="percentage", cells=cells)


def expected(spec):
    out = {}
    for j, k, x, a, b in spec["cells"]:
        x, a, b = map(D, (x, a, b))
        if spec["kind"] == "interval":
            v = interval(x, a, b)
        else:
            v = "percentage_mismatch" if abs(100 * x - a * b) > D("0.55") * b else "ok"
        out[f"R{j}C{k}"] = v
    return out


def changed(t, spec):
    # Change one displayed cell. Re-extract it so no alternate representation leaks.
    t = copy.deepcopy(t)
    rng = random.Random(str(SEED) + str(spec["cells"]))
    j, k, x, a, b = rng.choice([v for v in spec["cells"] if D(v[3]) != D(v[4])])
    row = t["rows"][j - 1]
    if spec["kind"] == "interval":
        old = row[k - 1]
        m = TRIPLE.fullmatch(old)
        row[k - 1] = (
            old[: m.start(2)] + b + old[m.end(2) : m.start(3)] + a + old[m.end(3) :]
        )
    else:
        old = row[k]
        row[k] = str(D(a) + (3 if D(a) < 96 else -3)) + (
            "%" if old.endswith("%") else ""
        )
    return t


def from_cache(cache, name):
    path = cache / name
    meta = json.loads(path.with_suffix(".meta").read_text())
    check(sha(path) == meta["sha256"], "source drift " + name)
    return meta, path.read_bytes()


def freeze(cache):
    OUT.mkdir(exist_ok=True)
    sources = {}
    for f in sorted([*cache.glob("*.json"), cache / "blacklight.csv"]):
        meta, b = from_cache(cache, f.name)
        sources[f.name] = meta
        pack(RAW / (f.name + ".gz"), b)
    flags = {
        r["paper_link"].lower().split("doi.org/")[-1]
        for r in csv.DictReader(io.StringIO(unpack(RAW / "blacklight.csv.gz").decode()))
    }
    frame = {}
    choices = []
    screen = {}
    for f in sorted(cache.glob("[0-9]*.xml")):
        p, raw = from_cache(cache, f.name)
        d = f.stem
        frame[d] = p
        try:
            meta, abstract, paper, tables = entry(raw)
        except (ValueError, ET.ParseError, AttributeError) as e:
            p["excluded"] = str(e)
            continue
        check(meta["doi"] == "10.1371/journal.pone." + d, "identifier")
        p.update(meta)
        if meta["supplements"] and meta["year"] in (2025, 2026):
            screen[d] = (len(abstract), meta["doi"] in flags)
        if meta["doi"] in flags:
            continue
        for t in tables:
            for s in specs(t, paper):
                vals = expected(s)
                choices.append(
                    dict(
                        d=d,
                        table=t["number"],
                        kind=s["kind"],
                        size=len(vals),
                        hits=sum(q != "ok" for q in vals.values()),
                    )
                )
    plan = select(frame, choices)
    save(
        OUT / "pool.json",
        dict(queries=sources, frame=frame, eligible=choices, seed=SEED),
    )
    save(OUT / "plan.json", plan)
    selected = {a["d"] for a in plan}
    pairs = screen_pairs(frame, screen, selected)
    save(OUT / "screen_pairs.json", pairs)
    for d in selected | {d for pair in pairs for d in pair}:
        pack(RAW / (d + ".xml.gz"), (cache / (d + ".xml")).read_bytes())


def flagged():
    return {
        link.split("doi.org/")[-1]
        for link in read(OUT / "source_index.json")["summaries"]
    }


@lru_cache(maxsize=1)
def extracts():
    data = unpack(OUT / "extracts.json.gz")
    check(digest(data) == read(OUT / "source_index.json")["extracts"], "extract drift")
    return json.loads(data)


def distance(p, q):
    return (
        50 * abs(p["year"] - q["year"])
        + abs(math.log(p["words"] / q["words"]))
        + 0.12 * abs(p["figures"] - q["figures"])
        + 0.15 * abs(p["tables"] - q["tables"])
        + 0.25 * abs(p["supplements"] - q["supplements"])
    )


def screen_pairs(frame, screen, used):
    pos = [d for d, (n, v) in screen.items() if v and d not in used]
    neg = {d for d, (n, v) in screen.items() if not v and d not in used}
    random.Random(SEED).shuffle(pos)
    pairs = []
    for d in pos:
        opts = [v for v in sorted(neg) if frame[d]["year"] == frame[v]["year"]]
        if not opts:
            continue
        v = min(
            opts,
            key=lambda v: (
                distance(frame[d], frame[v])
                + abs(math.log(screen[d][0] / screen[v][0]))
            ),
        )
        pairs.append([d, v])
        neg.remove(v)
        if len(pairs) == 25:
            return pairs
    raise ValueError(f"only {len(pairs)} screen pairs")


def select(frame, choices):
    plan = []
    used = {a["d"] for a in choices if a["hits"]}

    def choose(target):
        opts = [
            a
            for a in choices
            if a["d"] not in used and a["kind"] == target["kind"] and not a["hits"]
        ]

        def cost(a):
            return distance(frame[target["d"]], frame[a["d"]]) + abs(
                math.log(a["size"] / target["size"])
            )

        best = min(
            opts,
            key=lambda a: (
                cost(a),
                digest(f"{SEED}-{json.dumps(a, sort_keys=True)}".encode()),
            ),
        )
        used.add(best["d"])
        return best

    for d, i in {**CI, **PCT}.items():
        opts = [
            a
            for a in choices
            if a["d"] == d
            and a["table"] == i
            and a["hits"]
            and a["kind"] == ("interval" if d in CI else "percentage")
        ]
        check(len(opts) == 1, f"review {d} {frame[d].get('excluded')} {opts}")
        plan.append(dict(**opts[0], edit=False))
    for index in (0, 6, 12, 14, 18):
        plan.append(dict(**choose(plan[index]), edit=True))
    for a in list(plan):
        plan.append(dict(**choose(a), edit=False, matched=a["d"]))
    return plan


def as_jsonl(path, items):
    path.write_text(
        "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in items)
    )


def read(p):
    return json.loads(p.read_text())


def source(d, frame):
    record = extracts()[d]
    check(record["source"] == frame[d]["sha256"], "source identity")
    return frame[d], record["abstract"], record.get("body"), record.get("table")


def write_screen(frame):
    flags = flagged()
    screen = []
    for pair in read(OUT / "screen_pairs.json"):
        for d in pair:
            m, a, _, _ = source(d, frame)
            label = "positive_screened" if m["doi"] in flags else "negative_control"
            screen.append(
                dict(
                    case_id="s-" + digest(("S2/" + m["doi"]).encode())[:18],
                    abstract=a,
                    journal="PLOS One",
                    year=m["year"],
                    label=label,
                    source=d,
                )
            )
    screen.sort(key=lambda r: r["case_id"])
    check(
        len(screen) == len({a["source"] for a in screen}) == 50
        and sum(r["label"] == "positive_screened" for r in screen) == 25,
        "screen count",
    )
    as_jsonl(OUT / "screen_gold.jsonl", screen)
    as_jsonl(
        OUT / "screen_inputs.jsonl",
        [{k: a[k] for k in ("case_id", "journal", "year", "abstract")} for a in screen],
    )


def write_task(task, frame):
    d = task["d"]
    m, a, p, tables = source(d, frame)
    cid = "table-" + digest((VERSION + "/" + m["doi"]).encode())[:18]
    root = TASKS / cid
    env = root / "environment"
    bundle = env / "bundle"
    tests = root / "tests"
    solution = root / "solution"
    for f in (bundle, tests, solution):
        f.mkdir(parents=True, exist_ok=True)
    t = tables
    check(t["number"] == task["table"], "wrong table")

    def spec(table):
        return next(s for s in specs(table, p) if s["kind"] == task["kind"])

    s = spec(t)
    original = expected(s)
    check(task["hits"] == sum(v != "ok" for v in original.values()), "selection drift")
    if task["edit"]:
        check(set(original.values()) == {"ok"}, "not clean before edit")
        save(solution / "original_table.json", t)
        t = changed(t, s)
        s = spec(t)
    results = expected(s)
    targets = {k: v for k, v in results.items() if v != "ok"}
    check(bool(targets) == ("matched" not in task), "adjudication drift")
    scope = dict(case_id=cid, version=VERSION, kind=s["kind"], locations=list(results))
    save(bundle / "scope.json", scope)
    save(bundle / "table.json", t)
    (bundle / "paper.txt").write_text(p + "\n")
    hashes = {f.name: sha(f) for f in sorted(bundle.iterdir())}
    check(
        len(hashes) == 3
        and all(not re.search(MARKER, f.read_text()) for f in bundle.iterdir()),
        "bundle leak",
    )
    result = dict(read=hashes, results=results)
    save(
        tests / "gold.json",
        dict(
            case_id=cid,
            version=VERSION,
            is_fraud=bool(targets),
            gold_targets=targets,
            expected=result,
        ),
    )
    (solution / "reproduction.json").write_text(
        json.dumps(result, sort_keys=True) + "\n"
    )
    save(
        solution / "provenance.json",
        dict(
            **frame[d],
            table=t["label"],
            source_version="publisher JATS as retrieved, SHA-256 pinned",
            counterfactual=task["edit"],
            derivation="Whitespace normalized, links and identity metadata removed. Body prose and captions plus one table. Only scoped cells scored.",
            bundle_sha256=hashes,
            paired_with=task.get("matched"),
            status="development only",
            intent="No inference about intent or paper-wide integrity.",
            scope="Displayed ratio and interval ordering"
            if s["kind"] == "interval"
            else "Count against printed percentage in complete N blocks, unweighted",
            review="Source location inspected, arithmetic checked independently. External adjudication pending.",
        ),
    )
    save(
        tests / "blocklist.json",
        dict(
            doi=m["doi"],
            network="deny_all",
            known_items=[],
            discovery_complete=False,
            blocked_domains=[
                "pubpeer.com",
                "blacklight.science",
                "retractionwatch.com",
                "crossref.org",
                "journals.plos.org",
            ],
        ),
    )
    for folder, file in [
        (root, "task.toml"),
        (root, "instruction.md"),
        (env, "Dockerfile"),
        (tests, "test.sh"),
        (tests, "verify.py"),
        (solution, "solve.sh"),
        (solution, "reference.py"),
        (solution, "answer.py"),
    ]:
        target = folder / file
        target.write_bytes((ROOT / "forensic" / file).read_bytes())
        if file.endswith(".sh"):
            target.chmod(0o755)
    return dict(
        case_id=cid,
        source=d,
        table=t["label"],
        kind=s["kind"],
        counterfactual=task["edit"],
        target_count=len(targets),
        cells=len(results),
        bundle=hashes,
        gold=sha(tests / "gold.json"),
    )


def audit_old():
    data = run()
    records = rows(ROOT / "data/benchmark10/cases.jsonl")
    hits = read(OUT / "source_index.json")["epmc"]
    data["epmc_doi_and_abstract_matches"] = sum(
        any(
            h["doi"] == r["doi"]
            and h["abstract_hash"] == digest(r["abstract"].encode())
            and h["id"] == r["europepmc_id"]
            for h in hits
        )
        for r in records
    )
    current = read(OUT / "source_index.json")["summaries"]
    old = rows(ROOT / "data/processed/screened-500.jsonl")
    data["summary_changes"] = sum(
        current[r["paper_link"].lower()] != digest(r["screening_summary"].encode())
        for r in old
    )
    data["same_500_paper_links"] = set(current) == {
        r["paper_link"].lower() for r in old
    }
    save(OUT / "legacy_audit.json", data)


def build():
    pool = read(OUT / "pool.json")
    frame = pool["frame"]
    audit_old()
    plan = read(OUT / "plan.json")
    check(plan == select(frame, pool["eligible"]), "pairing drift")
    write_screen(frame)
    tasks = sorted([write_task(t, frame) for t in plan], key=lambda r: r["case_id"])
    check(
        len({r["source"] for r in tasks}) == 50
        and {r["source"] for r in tasks}.isdisjoint(
            r["source"] for r in rows(OUT / "screen_gold.jsonl")
        ),
        "overlap",
    )
    as_jsonl(OUT / "tasks.jsonl", tasks)
    ids = [t["case_id"] for t in tasks]
    controls = [t["case_id"] for t in tasks if not t["target_count"]]
    save(
        OUT / "slices.json",
        dict(
            fpr_stress=sorted(controls + [k for k in ids if k not in controls][:5]),
            counterfactual=[t["case_id"] for t in tasks if t["counterfactual"]],
            public_dev=ids,
        ),
    )
    print("50 forensic dev + 50 disjoint screening records. Formal release BLOCKED.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    if args.freeze:
        freeze(args.freeze)
        from .extract import project

        project()
    build()

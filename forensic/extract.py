"""Derive the redistributable inputs from a local cache of pinned source bytes."""

import csv
import io
import json
import xml.etree.ElementTree as ET

from .build import OUT, RAW, check, digest, entry, pack, read, save, text, unpack


def project():
    pool = read(OUT / "pool.json")
    frame = pool["frame"]

    def load(name, receipt):
        data = unpack(RAW / (name + ".gz"))
        check(digest(data) == receipt["sha256"], "source drift " + name)
        return data

    for name, m in pool["queries"].items():
        load(name, m)
    chosen = {x["d"]: x["table"] for x in read(OUT / "plan.json")}
    pmc = read(OUT / "pmc_sources.json")
    out = {}
    for d in sorted(
        set(chosen) | {d for pair in read(OUT / "screen_pairs.json") for d in pair}
    ):
        xml = load(d + ".xml", frame[d])
        m, a, p, t = entry(xml)
        check(all(frame[d][k] == v for k, v in m.items()), "metadata drift")
        authors = [
            text(c)
            for c in ET.fromstring(xml).findall(
                "./front/article-meta/contrib-group/contrib/name"
            )
        ]
        record = dict(credit=authors, abstract=a, source=frame[d]["sha256"])
        if d in chosen:
            table = t[chosen[d] - 1]
            other = ET.fromstring(load("pmc" + d + ".xml", pmc[d]))
            check(
                text(other.find('.//article-id[@pub-id-type="doi"]')).lower()
                == m["doi"],
                "PMC DOI",
            )
            tab = next(
                v
                for v in other.findall(".//table-wrap")
                if text(v.find("label")).strip(".") == table["label"]
            )
            record.update(
                body=p,
                table=table,
                pmc_hash=pmc[d]["sha256"],
                pmc=ET.tostring(tab, encoding="unicode"),
            )
        out[d] = record
    b = json.dumps(out, sort_keys=True, ensure_ascii=False).encode()
    pack(OUT / "extracts.json.gz", b)
    legacy = json.loads(unpack(RAW / "legacy.json.gz"))["resultList"]["result"]
    current = {
        r["paper_link"].lower(): digest(r["summary"].encode())
        for r in csv.DictReader(io.StringIO(unpack(RAW / "blacklight.csv.gz").decode()))
    }
    save(
        OUT / "source_index.json",
        dict(
            extracts=digest(b),
            summaries=current,
            epmc=[
                dict(
                    doi=r["doi"],
                    id=r["id"],
                    abstract_hash=digest(r["abstractText"].encode()),
                )
                for r in legacy
            ],
        ),
    )


if __name__ == "__main__":
    project()

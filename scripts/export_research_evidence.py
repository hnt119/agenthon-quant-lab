"""Build the public programme navigation from the evidence record and existing registries."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
RECORD = "research/process/record.json"
DESTINATION = ROOT / "site-export/workflow-research.json"
BASE = "https://github.com/hnt119/agenthon-quant-lab/blob/"
STAGES = ("foundations", "hypothesis", "design", "implementation", "evaluation", "verification",
          "findings", "reproduction")
STATUS = {"completed", "partial", "restricted", "planned", "verified_offline", "unrun", "pending", "ongoing", "blocked"}


def read(relative):
    return json.loads((ROOT / relative).read_bytes())


def index(rows):
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Repeated record identifier")
    return by_id


def links(record, verify_pins):
    refs = {}
    for key, entry in record["references"].items():
        revision = record["revisions"][entry["revision"]]
        path, _, fragment = entry["path"].partition("#")
        if not re.fullmatch(r"[0-9a-f]{40}", revision) or path.startswith("/") or ".." in Path(path).parts:
            raise ValueError(f"Invalid pinned source for {key}")
        if verify_pins:
            subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{revision}:{path}"], check=True)
        elif not (ROOT / path).is_file():
            raise ValueError(f"Missing public evidence for {key}")
        refs[key] = {"label": entry["label"], "url": BASE + revision + "/" + quote(path)}
        if fragment:
            refs[key]["url"] += "#" + quote(fragment)
    return refs


def build(verify_pins=False):
    record = read(RECORD)
    refs = links(record, verify_pins)
    if tuple(index(record["stages"])) != STAGES:
        raise ValueError("Incomplete or unordered research stages")
    publications = index(read(record["paper_registry"])["papers"])
    financial = index(read(record["financial_registry"])["studies"])
    studies = []
    for entry in record["studies"]:
        row = {k: entry[k] for k in ("id", "title", "state", "question", "finding", "evidence_kind")}
        if "programme_id" in entry:
            financial_record = financial[entry["programme_id"]]
            if financial_record["execution_state"] != row["state"]:
                raise ValueError("Financial status differs from the released programme")
            row.update(question=financial_record["question"], finding=financial_record["finding"] or financial_record["next_action"])
        if set(entry["stages"]) != set(STAGES):
            raise ValueError(f"Missing stage in {row['id']}")
        row["stages"] = []
        for stage in STAGES:
            spec = entry["stages"][stage]
            status = spec.get("status", "completed")
            evidence = [refs[k] for k in spec["evidence"]]
            if status not in STATUS or (status == "completed" and not evidence):
                raise ValueError(f"Invalid stage evidence: {row['id']} / {stage}")
            row["stages"].append(dict(id=stage, status=status, evidence=evidence))
        studies.append(row)
    study_index = index(studies)
    for chapter in record["chapters"]:
        for key in chapter["study_ids"]:
            if key not in study_index:
                raise ValueError(f"Unknown study in {chapter['id']}")
    papers = []
    for item in record["papers"]:
        paper = publications[item["id"]]
        papers.append(dict(id=item["id"], title=paper["title"], area=item["area"], relation=item["relation"],
                           url=paper["url"], case_url=refs[item["case_ref"]]["url"],
                           original_audit_url=refs[item["source_audit_ref"]]["url"]))
    if set(index(papers)) != set(publications):
        raise ValueError("Missing indexed paper")
    registry = read(record["historical_registry"])["experiments"]
    # Each historical entry retains the original evidence and missing fields in the linked public ledger.
    archive = [dict(id=item["id"], title=item["title"], evidence_kind=item["evidence_category"],
                    status=item["status"], record_url=refs["history"]["url"]) for item in registry]
    source_paths = [RECORD, record["paper_registry"], record["financial_registry"], record["historical_registry"]]
    return dict(schema_version=1, stages=record["stages"], chapters=record["chapters"], studies=studies, papers=papers,
                historical_register=archive, historical_stage_fields=record["historical_stage_fields"],
                source_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                                                          for p in source_paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the existing public export")
    parser.add_argument("--verify-pins", action="store_true", help="Verify every linked path at its exact Git commit")
    args = parser.parse_args()
    encoded = (json.dumps(build(args.verify_pins), indent=2, ensure_ascii=False) + "\n").encode()
    if args.check:
        if DESTINATION.read_bytes() != encoded:
            parser.exit(1, "Public research projection differs. Regenerate it from research/process/record.json.\n")
    else:
        DESTINATION.write_bytes(encoded)
    print(hashlib.sha256(encoded).hexdigest(), DESTINATION.name)


if __name__ == "__main__":
    main()

"""Validate the example files against their schemas and against each other.

Run from the repo root:  python3 scripts/validate_examples.py
Needs: pyyaml, jsonschema.

This is the seed of the hard checks in docs/architecture.md section 6. It covers
schema validity, fact/role/skill ID resolution, metric preservation in rephrases,
skill display names, and summary citations.
"""
import json
import sys
from pathlib import Path

import yaml
try:
    from jsonschema import Draft202012Validator as Validator
except ImportError:  # jsonschema < 4: the schemas use only keywords Draft 7 also understands
    from jsonschema import Draft7Validator as Validator

ROOT = Path(__file__).resolve().parent.parent


def load_schema(name: str) -> dict:
    return json.loads((ROOT / "schemas" / name).read_text())


def schema_errors(instance, schema) -> list[str]:
    return [
        f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}"
        for e in Validator(schema).iter_errors(instance)
    ]


def cross_check(sel: dict, fs: dict) -> list[str]:
    errors = []
    roles = {r["id"]: r for r in fs["roles"]}
    projects = {p["id"]: p for p in fs.get("projects", [])}
    skills = {s["id"]: s for s in fs["skills"]}
    all_facts = {
        f["id"]: f
        for group in list(roles.values()) + list(projects.values())
        for f in group["facts"]
    }

    if sel["fact_sheet_version"] != fs["version"]:
        errors.append("fact_sheet_version does not match the fact sheet")

    def check_bullets(owner_kind, owner_id, owner, bullets):
        own = {f["id"]: f for f in owner["facts"]}
        for b in bullets:
            fact = own.get(b["fact_id"])
            if fact is None:
                errors.append(f"{owner_kind} {owner_id}: fact {b['fact_id']} is not under it")
                continue
            for metric in fact.get("metrics", []) if "rephrase" in b else []:
                if metric not in b["rephrase"]:
                    errors.append(f"fact {fact['id']}: rephrase drops metric {metric!r}")

    for r in sel["roles"]:
        if r["role_id"] not in roles:
            errors.append(f"unknown role {r['role_id']}")
        else:
            check_bullets("role", r["role_id"], roles[r["role_id"]], r["bullets"])
    for p in sel.get("projects", []):
        if p["project_id"] not in projects:
            errors.append(f"unknown project {p['project_id']}")
        else:
            check_bullets("project", p["project_id"], projects[p["project_id"]], p["bullets"])

    for s in sel["skills"]:
        skill = skills.get(s["skill_id"])
        if skill is None:
            errors.append(f"unknown skill {s['skill_id']}")
        elif "display_as" in s and s["display_as"] not in [skill["name"], *skill.get("aliases", [])]:
            errors.append(f"skill {s['skill_id']}: display_as {s['display_as']!r} is not its name or an alias")

    for i, sentence in enumerate(sel["summary"]):
        for fid in sentence["fact_ids"]:
            if fid not in all_facts:
                errors.append(f"summary[{i}] cites unknown fact {fid}")

    known_edu = {e["id"] for e in fs.get("education", [])}
    known_cert = {c["id"] for c in fs.get("certifications", [])}
    errors += [f"unknown education {e}" for e in sel.get("education_ids", []) if e not in known_edu]
    errors += [f"unknown certification {c}" for c in sel.get("certification_ids", []) if c not in known_cert]

    # Every fact's skills must exist
    for fact in all_facts.values():
        errors += [f"fact {fact['id']}: unknown skill {s}" for s in fact["skills"] if s not in skills]
    return errors


def main() -> int:
    fs = yaml.safe_load((ROOT / "data" / "fact_sheet.example.yaml").read_text())
    sel = json.loads((ROOT / "templates" / "resume_selection.example.json").read_text())
    json.loads((ROOT / "templates" / "resume.example.json").read_text())
    yaml.safe_load((ROOT / "data" / "profile.example.yaml").read_text())
    for name in ("fact_sheet", "resume_selection", "manifest"):
        Validator.check_schema(load_schema(f"{name}.schema.json"))

    problems = {
        "fact sheet vs schema": schema_errors(fs, load_schema("fact_sheet.schema.json")),
        "selection vs schema": schema_errors(sel, load_schema("resume_selection.schema.json")),
        "selection vs fact sheet": cross_check(sel, fs),
    }
    failed = False
    for label, errs in problems.items():
        print(f"{'FAIL' if errs else 'ok  '}  {label}")
        for e in errs:
            failed = True
            print(f"        {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

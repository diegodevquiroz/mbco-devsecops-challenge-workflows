#!/usr/bin/env python3
"""Verifica seguridad, contratos y referencias de la plataforma (complementa a actionlint).

- Acciones de terceros fijadas por SHA de 40 caracteres; las de esta plataforma, por tag.
- Composite actions propias: existen, reciben solo inputs declarados y todos los requeridos.
- Reusable workflows: `permissions: {}` arriba, `timeout-minutes` en cada job,
  sin `secrets: inherit`, `write-all` ni `pull_request_target`.
- Sin `${{ inputs|secrets|github.event }}` interpolado en `run:` (inyección): usar `env:`.
- Referencias: toda composite action se usa en algún workflow y cada workflow/action,
  con sus inputs, secrets y outputs, está documentado en docs/reference.md.

Uso: python3 scripts/check-contracts.py   (requiere PyYAML). Salida 0 = OK.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SELF = "mbco-devsecops-challenge-workflows"
SHA_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
SELF_ACTION_RE = re.compile(rf"^[^/\s]+/{SELF}/actions/([^@]+)@\S+$")
UNSAFE_RUN_RE = re.compile(r"\$\{\{\s*(inputs\.|secrets\.|github\.event\.|github\.head_ref)")

errors: list[str] = []


def err(path: Path, msg: str) -> None:
    errors.append(f"{path.relative_to(ROOT)}: {msg}")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


workflows = {p: load(p) for p in sorted((ROOT / ".github/workflows").glob("*.yml"))}
actions = {p.parent.name: load(p) for p in sorted((ROOT / "actions").glob("*/action.yml"))}
used_actions: set[str] = set()


def check_steps(path: Path, ctx: str, steps: list) -> None:
    for step in steps or []:
        uses = step.get("uses", "")
        if "run" in step and UNSAFE_RUN_RE.search(str(step["run"])):
            err(path, f"{ctx}: interpolación insegura en run (step '{step.get('name')}'); usar env:")
        if not uses or uses.startswith("./"):
            continue
        own = SELF_ACTION_RE.match(uses)
        if own:
            name = own.group(1)
            used_actions.add(name)
            spec = actions.get(name)
            if spec is None:
                err(path, f"{ctx}: la composite action '{name}' no existe")
                continue
            declared = spec.get("inputs") or {}
            given = step.get("with") or {}
            for key in given:
                if key not in declared:
                    err(path, f"{ctx}: input no declarado '{key}' para actions/{name}")
            for key, s in declared.items():
                if (s or {}).get("required") and "default" not in (s or {}) and key not in given:
                    err(path, f"{ctx}: falta el input requerido '{key}' de actions/{name}")
        elif not SHA_RE.match(uses):
            err(path, f"{ctx}: '{uses}' debe fijarse a un SHA de 40 caracteres")


for path, doc in workflows.items():
    on = doc.get("on", doc.get(True)) or {}
    reusable = isinstance(on, dict) and "workflow_call" in on
    if "pull_request_target" in (on if isinstance(on, dict) else {}):
        err(path, "pull_request_target prohibido")
    if doc.get("permissions") == "write-all":
        err(path, "permissions: write-all prohibido")
    if reusable and doc.get("permissions") != {}:
        err(path, "los reusable workflows deben declarar 'permissions: {}' arriba")
    for job_id, job in (doc.get("jobs") or {}).items():
        if job.get("secrets") == "inherit":
            err(path, f"job '{job_id}': secrets: inherit prohibido")
        if "uses" not in job and "timeout-minutes" not in job:
            err(path, f"job '{job_id}': falta timeout-minutes")
        check_steps(path, f"job '{job_id}'", job.get("steps"))

for name, doc in actions.items():
    path = ROOT / "actions" / name / "action.yml"
    for step in (doc.get("runs") or {}).get("steps") or []:
        if "run" in step and "shell" not in step:
            err(path, f"step '{step.get('name')}' sin shell")
    check_steps(path, "composite", (doc.get("runs") or {}).get("steps"))

for name in sorted(set(actions) - used_actions):
    err(ROOT / "actions" / name / "action.yml", "no la usa ningún workflow: elimínela o úsela")

reference = ROOT / "docs/reference.md"
text = reference.read_text(encoding="utf-8") if reference.exists() else ""
for path, doc in workflows.items():
    call = (doc.get("on", doc.get(True)) or {}).get("workflow_call") if isinstance(doc.get("on", doc.get(True)), dict) else None
    if call is None:
        continue
    if f"## {path.stem}" not in text:
        err(reference, f"no documenta {path.name}")
        continue
    for kind in ("inputs", "secrets", "outputs"):
        for key in call.get(kind) or {}:
            if f"`{key}`" not in text:
                err(reference, f"{path.name}: '{key}' no documentado")
for name, doc in actions.items():
    if f"## {name}" not in text:
        err(reference, f"no documenta actions/{name}")
    for key in doc.get("inputs") or {}:
        if f"`{key}`" not in text:
            err(reference, f"actions/{name}: '{key}' no documentado")

for e in errors:
    print(f"  ✗ {e}")
print(f"Workflows: {len(workflows)} | composite actions: {len(actions)} | contratos: {'OK' if not errors else f'{len(errors)} error(es)'}")
sys.exit(1 if errors else 0)

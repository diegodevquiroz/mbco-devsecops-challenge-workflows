#!/usr/bin/env python3
"""Verifica seguridad, contratos y referencias de la plataforma (complementa a actionlint).

- Acciones de terceros fijadas por SHA de 40 caracteres; las propias (actions/ y reusable workflows), por tag.
- Composite actions y reusable workflows propios: existen, reciben solo inputs declarados y todos los requeridos.
- Secrets: nunca `secrets: inherit`; solo los declarados por el reusable, pasados uno a uno (Azure siempre por OIDC).
- Workflows: `permissions: {}` arriba en los reusables, `timeout-minutes` en cada job,
  sin `secrets: inherit`, `write-all` ni `pull_request_target`.
- Sin `${{ inputs|secrets|github.event }}` interpolado en `run:` (inyección): usar `env:`.
- Referencias: toda composite action la usa algún workflow, todo reusable workflow lo usa alguna
  plantilla de workflows-template/, y cada workflow/action con sus inputs y outputs está en README.md.

Uso: python3 scripts/check-contracts.py   (requiere PyYAML). Salida 0 = OK.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SELF = "mbco-devsecops-challenge-workflows"
SHA_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
OWN_ACTION_RE = re.compile(rf"^[^/\s]+/{SELF}/actions/([^@]+)@(?:v\d+|main)$")
OWN_WORKFLOW_RE = re.compile(rf"^[^/\s]+/{SELF}/\.github/workflows/([^@]+)\.yml@(?:v\d+|main)$")
UNSAFE_RUN_RE = re.compile(r"\$\{\{\s*(inputs\.|secrets\.|github\.event\.|github\.head_ref)")

errors: list[str] = []


def err(path: Path, msg: str) -> None:
    errors.append(f"{path.relative_to(ROOT)}: {msg}")


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def triggers(doc: dict) -> dict:
    on = doc.get("on", doc.get(True)) or {}
    return on if isinstance(on, dict) else {k: None for k in ([on] if isinstance(on, str) else on)}


workflows = {p: load(p) for p in sorted((ROOT / ".github/workflows").glob("*.yml"))}
templates = {p: load(p) for p in sorted((ROOT / "workflows-template").glob("*.yml"))}
actions = {p.parent.name: load(p) for p in sorted((ROOT / "actions").glob("*/action.yml"))}
reusables = {p.stem: (triggers(d).get("workflow_call") or {}) for p, d in workflows.items() if "workflow_call" in triggers(d)}
used_actions: set[str] = set()
used_reusables: set[str] = set()


def check_contract(path: Path, ctx: str, kind: str, name: str, declared: dict, given: dict) -> None:
    for key in given:
        if key not in declared:
            err(path, f"{ctx}: input no declarado '{key}' para {kind} {name}")
    for key, spec in declared.items():
        spec = spec or {}
        if spec.get("required") and "default" not in spec and key not in given:
            err(path, f"{ctx}: falta el input requerido '{key}' de {kind} {name}")


def check_steps(path: Path, ctx: str, steps: list) -> None:
    for step in steps or []:
        uses = step.get("uses", "")
        if "run" in step and UNSAFE_RUN_RE.search(str(step["run"])):
            err(path, f"{ctx}: interpolación insegura en run (step '{step.get('name')}'); usar env:")
        if not uses:
            continue
        own = OWN_ACTION_RE.match(uses)
        if own:
            name = own.group(1)
            used_actions.add(name)
            if name not in actions:
                err(path, f"{ctx}: la composite action '{name}' no existe")
            else:
                check_contract(path, ctx, "actions/", name, actions[name].get("inputs") or {}, step.get("with") or {})
        elif not SHA_RE.match(uses):
            err(path, f"{ctx}: '{uses}' debe fijarse a un SHA de 40 caracteres (o a vN/main si es propia)")


def check_workflow(path: Path, doc: dict) -> None:
    on = triggers(doc)
    if "pull_request_target" in on:
        err(path, "pull_request_target prohibido")
    if doc.get("permissions") == "write-all":
        err(path, "permissions: write-all prohibido")
    if "workflow_call" in on and doc.get("permissions") != {}:
        err(path, "los reusable workflows deben declarar 'permissions: {}' arriba")
    for job_id, job in (doc.get("jobs") or {}).items():
        ctx = f"job '{job_id}'"
        if job.get("secrets") == "inherit":
            err(path, f"{ctx}: 'secrets: inherit' prohibido: pase solo los secrets declarados por el reusable")
        if "uses" in job:
            own = OWN_WORKFLOW_RE.match(job["uses"])
            if not own:
                err(path, f"{ctx}: '{job['uses']}' debe ser un reusable de la plataforma fijado a vN o main")
                continue
            name = own.group(1)
            used_reusables.add(name)
            if name not in reusables:
                err(path, f"{ctx}: el reusable '{name}' no existe")
            else:
                check_contract(path, ctx, "workflow", name, reusables[name].get("inputs") or {}, job.get("with") or {})
                given = job.get("secrets") if isinstance(job.get("secrets"), dict) else {}
                check_contract(path, ctx, "workflow (secret)", name, reusables[name].get("secrets") or {}, given)
            if "permissions" not in job:
                err(path, f"{ctx}: declare los permisos mínimos del reusable")
        elif "timeout-minutes" not in job:
            err(path, f"{ctx}: falta timeout-minutes")
        check_steps(path, ctx, job.get("steps"))


for path, doc in {**workflows, **templates}.items():
    check_workflow(path, doc)

for name, doc in actions.items():
    path = ROOT / "actions" / name / "action.yml"
    for step in (doc.get("runs") or {}).get("steps") or []:
        if "run" in step and "shell" not in step:
            err(path, f"step '{step.get('name')}' sin shell")
    check_steps(path, "composite", (doc.get("runs") or {}).get("steps"))

for name in sorted(set(actions) - used_actions):
    err(ROOT / "actions" / name / "action.yml", "no la usa ningún workflow: elimínela o úsela")
for name in sorted(set(reusables) - used_reusables):
    err(ROOT / ".github/workflows" / f"{name}.yml", "ninguna plantilla de workflows-template/ lo usa")

readme = ROOT / "README.md"
text = readme.read_text(encoding="utf-8")
documented = [(f"{n}.yml", c) for n, c in reusables.items()] + [(f"actions/{n}", d) for n, d in actions.items()]
for title, contract in documented:
    if not re.search(rf"^#+ `?{re.escape(title)}`?\s*$", text, re.M):
        err(readme, f"no documenta {title}")
        continue
    for kind in ("inputs", "outputs", "secrets"):
        for key in contract.get(kind) or {}:
            if f"`{key}`" not in text:
                err(readme, f"{title}: '{key}' no documentado")

for e in errors:
    print(f"  ✗ {e}")
print(f"Reusables: {len(reusables)} | plantillas: {len(templates)} | actions: {len(actions)} | "
      f"contratos: {'OK' if not errors else f'{len(errors)} error(es)'}")
sys.exit(1 if errors else 0)

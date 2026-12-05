#!/usr/bin/env python3
"""Verifica contratos, seguridad y documentación de la plataforma DevSecOps.

Comprobaciones:
  - Llamadas a reusable workflows (locales y remotos a este repo): inputs/secrets
    declarados, requeridos presentes y tipos literales coherentes.
  - Uso de composite actions de este repo: inputs declarados y requeridos.
  - Outputs de workflows/actions que referencian jobs/steps existentes.
  - Seguridad: acciones de terceros fijadas por SHA, sin `secrets: inherit`,
    sin `write-all`, sin `pull_request_target`, sin `${{ inputs|secrets|github.event }}`
    interpolado en `run:`, permisos explícitos en reusable workflows y `shell` en composites.
  - Documentación: cada workflow/action y cada input/secret aparece en su doc;
    los enlaces Markdown relativos resuelven.

Uso: python3 scripts/check-contracts.py   (requiere PyYAML)
Salida: 0 sin errores, 1 con errores.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML no está instalado: python3 -m pip install pyyaml")

ROOT = Path(__file__).resolve().parent.parent
REPO_NAME = "mbco-devsecops-challenge-workflows"
WF_DIR = ROOT / ".github" / "workflows"
ACTIONS_DIR = ROOT / "actions"

SHA_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")
REMOTE_WF_RE = re.compile(rf"^[^/\s]+/{REPO_NAME}/\.github/workflows/([^@]+)@\S+$")
REMOTE_ACTION_RE = re.compile(rf"^[^/\s]+/{REPO_NAME}/actions/([^@]+)@\S+$")
UNSAFE_RUN_RE = re.compile(r"\$\{\{\s*(inputs\.|secrets\.|github\.event\.|github\.head_ref)")
EXPR_RE = re.compile(r"^\s*\$\{\{.*\}\}\s*$", re.S)
JOB_OUT_RE = re.compile(r"\$\{\{\s*jobs\.([\w-]+)\.outputs\.([\w-]+)\s*\}\}")
STEP_OUT_RE = re.compile(r"\$\{\{\s*steps\.([\w-]+)\.outputs\.")

errors: list[str] = []
warnings: list[str] = []


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def err(where: Path | str, msg: str) -> None:
    errors.append(f"{rel(where) if isinstance(where, Path) else where}: {msg}")


def load(p: Path) -> dict:
    with p.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return data if isinstance(data, dict) else {}


def triggers(doc: dict) -> dict:
    # PyYAML interpreta la clave `on` como booleano True.
    on = doc.get("on", doc.get(True, {}))
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {k: None for k in on}
    return on or {}


# --------------------------------------------------------------------------- carga
reusable: dict[str, dict] = {}
for wf in sorted(WF_DIR.glob("*.y*ml")):
    doc = load(wf)
    on = triggers(doc)
    if "workflow_call" in on:
        call = on.get("workflow_call") or {}
        reusable[wf.name] = {
            "path": wf,
            "doc": doc,
            "inputs": call.get("inputs") or {},
            "secrets": call.get("secrets") or {},
            "outputs": call.get("outputs") or {},
        }

actions: dict[str, dict] = {}
for af in sorted(ACTIONS_DIR.glob("*/action.yml")):
    doc = load(af)
    actions[af.parent.name] = {"path": af, "doc": doc, "inputs": doc.get("inputs") or {}}

workflow_files = sorted(WF_DIR.glob("*.y*ml"))
template_files = sorted((ROOT / "workflow-templates").glob("*.yml"))
example_files = sorted((ROOT / "examples").glob("*/.github/workflows/*.y*ml"))


# ------------------------------------------------------------------ comprobaciones
def check_literal_type(where: Path, ctx: str, name: str, value, spec: dict) -> None:
    if isinstance(value, str) and EXPR_RE.match(value):
        return  # expresión: no verificable estáticamente
    expected = (spec or {}).get("type", "string")
    if expected == "boolean" and not isinstance(value, bool):
        err(where, f"{ctx}: input '{name}' espera boolean, recibe {value!r}")
    elif expected == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
        err(where, f"{ctx}: input '{name}' espera number, recibe {value!r}")


def check_workflow_call(where: Path, job_id: str, job: dict, target: str) -> None:
    ctx = f"job '{job_id}' -> {target}"
    contract = reusable.get(target)
    if contract is None:
        err(where, f"{ctx}: el workflow no existe o no declara workflow_call")
        return
    given = job.get("with") or {}
    for name, value in given.items():
        if name not in contract["inputs"]:
            err(where, f"{ctx}: input no declarado '{name}'")
        else:
            check_literal_type(where, ctx, name, value, contract["inputs"][name])
    for name, spec in contract["inputs"].items():
        spec = spec or {}
        if spec.get("required") and "default" not in spec and name not in given:
            err(where, f"{ctx}: falta input requerido '{name}'")
    secrets = job.get("secrets")
    if secrets == "inherit":
        err(where, f"{ctx}: 'secrets: inherit' prohibido; pase secretos explícitos")
        return
    secrets = secrets or {}
    for name in secrets:
        if name not in contract["secrets"]:
            err(where, f"{ctx}: secret no declarado '{name}'")
    for name, spec in contract["secrets"].items():
        if (spec or {}).get("required") and name not in secrets:
            err(where, f"{ctx}: falta secret requerido '{name}'")


def check_action_use(where: Path, ctx: str, step: dict, action: str) -> None:
    contract = actions.get(action)
    if contract is None:
        err(where, f"{ctx}: la composite action '{action}' no existe")
        return
    given = step.get("with") or {}
    for name in given:
        if name not in contract["inputs"]:
            err(where, f"{ctx}: input no declarado '{name}' para actions/{action}")
    for name, spec in contract["inputs"].items():
        spec = spec or {}
        if spec.get("required") and "default" not in spec and name not in given:
            err(where, f"{ctx}: falta input requerido '{name}' para actions/{action}")


def check_uses_pinning(where: Path, ctx: str, uses: str) -> None:
    if uses.startswith("./") or uses.startswith("docker://"):
        return
    if REMOTE_WF_RE.match(uses) or REMOTE_ACTION_RE.match(uses):
        return  # referencias a esta plataforma: se versionan con tags (docs/versioning.md)
    if not SHA_RE.match(uses):
        err(where, f"{ctx}: acción de terceros sin fijar a SHA de 40 caracteres: {uses}")


def check_steps(where: Path, ctx: str, steps: list, composite: bool) -> set[str]:
    ids: set[str] = set()
    for i, step in enumerate(steps or []):
        sctx = f"{ctx} step[{i}] '{step.get('name', step.get('id', '?'))}'"
        if "id" in step:
            ids.add(step["id"])
        uses = step.get("uses")
        if uses:
            check_uses_pinning(where, sctx, uses)
            m = REMOTE_ACTION_RE.match(uses)
            local = re.match(r"^\./actions/([^/]+)$", uses)
            if m or (local and not composite):
                check_action_use(where, sctx, step, (m or local).group(1))
            if composite and uses.startswith("./"):
                err(where, f"{sctx}: './' en una composite action se resuelve contra el workspace del consumidor")
        run = step.get("run")
        if run is not None:
            if composite and "shell" not in step:
                err(where, f"{sctx}: los steps 'run' de una composite action requieren 'shell'")
            if UNSAFE_RUN_RE.search(str(run)):
                err(where, f"{sctx}: interpolación insegura en 'run' (use env:)")
    return ids


def check_workflow_file(path: Path, kind: str) -> None:
    doc = load(path)
    on = triggers(doc)
    if "pull_request_target" in on:
        err(path, "pull_request_target prohibido (ejecuta código no confiable con permisos privilegiados)")
    if doc.get("permissions") == "write-all":
        err(path, "permissions: write-all prohibido")
    is_reusable = "workflow_call" in on
    if is_reusable and "permissions" not in doc:
        err(path, "reusable workflow sin 'permissions' de nivel superior (use permissions: {})")
    jobs = doc.get("jobs") or {}
    for job_id, job in jobs.items():
        job = job or {}
        if job.get("permissions") == "write-all":
            err(path, f"job '{job_id}': permissions: write-all prohibido")
        if is_reusable and "permissions" not in job:
            err(path, f"job '{job_id}': declare 'permissions' explícitos")
        uses = job.get("uses")
        if uses:
            local = re.match(r"^\./\.github/workflows/([^@]+)$", uses)
            remote = REMOTE_WF_RE.match(uses)
            if local and kind == "workflow":
                check_workflow_call(path, job_id, job, local.group(1))
            elif remote:
                check_workflow_call(path, job_id, job, remote.group(1))
            elif local:
                err(path, f"job '{job_id}': un consumidor no puede usar './.github/workflows' de la plataforma; use owner/{REPO_NAME}/...@ref")
            else:
                check_uses_pinning(path, f"job '{job_id}'", uses)
        else:
            check_steps(path, f"job '{job_id}'", job.get("steps"), composite=False)
    if is_reusable:
        outputs = (triggers(doc).get("workflow_call") or {}).get("outputs") or {}
        for out, spec in outputs.items():
            for j, o in JOB_OUT_RE.findall(str((spec or {}).get("value", ""))):
                job = jobs.get(j)
                if job is None:
                    err(path, f"output '{out}': job '{j}' inexistente")
                elif "uses" in job:
                    target = re.sub(r"^\./\.github/workflows/", "", job["uses"])
                    if target in reusable and o not in reusable[target]["outputs"]:
                        err(path, f"output '{out}': {target} no expone '{o}'")
                elif o not in (job.get("outputs") or {}):
                    err(path, f"output '{out}': job '{j}' no expone '{o}'")


def check_action_file(name: str, info: dict) -> None:
    path, doc = info["path"], info["doc"]
    runs = doc.get("runs") or {}
    if runs.get("using") != "composite":
        err(path, "runs.using debe ser 'composite'")
    for key in ("name", "description"):
        if not doc.get(key):
            err(path, f"falta '{key}'")
    for inp, spec in info["inputs"].items():
        if not (spec or {}).get("description"):
            err(path, f"input '{inp}' sin description")
    ids = check_steps(path, f"actions/{name}", runs.get("steps"), composite=True)
    for out, spec in (doc.get("outputs") or {}).items():
        for sid in STEP_OUT_RE.findall(str((spec or {}).get("value", ""))):
            if sid not in ids:
                err(path, f"output '{out}' referencia step inexistente '{sid}'")


def check_docs() -> None:
    wf_doc = ROOT / "docs" / "reusable-workflows.md"
    ac_doc = ROOT / "docs" / "composite-actions.md"
    if wf_doc.exists():
        text = wf_doc.read_text(encoding="utf-8")
        for name, c in reusable.items():
            if name not in text:
                err(wf_doc, f"no documenta {name}")
            for key in list(c["inputs"]) + list(c["secrets"]) + list(c["outputs"]):
                if f"`{key}`" not in text:
                    err(wf_doc, f"{name}: '{key}' no aparece documentado")
    if ac_doc.exists():
        text = ac_doc.read_text(encoding="utf-8")
        for name, c in actions.items():
            if f"actions/{name}" not in text:
                err(ac_doc, f"no documenta actions/{name}")
            outs = (c["doc"].get("outputs") or {})
            for key in list(c["inputs"]) + list(outs):
                if f"`{key}`" not in text:
                    err(ac_doc, f"actions/{name}: '{key}' no aparece documentado")
    link_re = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
    for md in ROOT.rglob("*.md"):
        if ".git" in md.parts:
            continue
        for target in link_re.findall(md.read_text(encoding="utf-8")):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            file_part = target.split("#", 1)[0]
            if file_part and not (md.parent / file_part).exists():
                err(md, f"enlace roto: {target}")


# ---------------------------------------------------------------------- ejecución
for f in workflow_files:
    check_workflow_file(f, "workflow")
for f in template_files + example_files:
    check_workflow_file(f, "consumer")
for n, info in actions.items():
    check_action_file(n, info)
check_docs()

print(f"Reusable workflows: {len(reusable)} | composite actions: {len(actions)} | "
      f"templates: {len(template_files)} | ejemplos: {len(example_files)}")
for w in warnings:
    print(f"  ! {w}")
for e in errors:
    print(f"  ✗ {e}")
if errors:
    print(f"Contratos: {len(errors)} error(es)")
    sys.exit(1)
print("Contratos: OK")

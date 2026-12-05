#!/usr/bin/env bash
# Validación integral de la plataforma DevSecOps.
#
# Uso: scripts/validate.sh [--strict]
#   --strict  Las herramientas opcionales ausentes (actionlint) cuentan como fallo. Se usa en CI.
#
# No instala dependencias. Si falta una herramienta, indica cómo instalarla y marca el check como SKIP.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2

STRICT=false
[[ "${1:-}" == "--strict" ]] && STRICT=true

declare -a RESULTS=()
failed=0
record() { RESULTS+=("$(printf '%-6s %s' "$1" "$2")"); [[ "$1" == "FAIL" ]] && failed=$((failed + 1)); return 0; }
have() { command -v "$1" >/dev/null 2>&1; }
section() { printf '\n== %s ==\n' "$1"; }

section "Dependencias"
python_ok=false
if have python3 && python3 -c 'import yaml' 2>/dev/null; then python_ok=true; echo "python3 + PyYAML: OK"
else echo "python3/PyYAML no disponible -> python3 -m pip install pyyaml"; fi
have jq && echo "jq: OK" || echo "jq no disponible -> brew install jq | apt-get install jq"
have actionlint && echo "actionlint: $(actionlint -version | head -n1)" || echo "actionlint no disponible -> brew install actionlint | https://github.com/rhysd/actionlint"
have shellcheck && echo "shellcheck: OK (actionlint lo usa para los bloques run:)" || echo "shellcheck no disponible (opcional) -> brew install shellcheck"

section "Estructura"
if ./scripts/validate-structure.sh; then record PASS "estructura"; else record FAIL "estructura"; fi

section "YAML"
if $python_ok; then
  if python3 - <<'PY'
import sys, yaml, pathlib
bad = 0
for p in sorted(pathlib.Path('.').rglob('*.y*ml')):
    if '.git' in p.parts:
        continue
    try:
        list(yaml.safe_load_all(p.read_text(encoding='utf-8')))
    except yaml.YAMLError as e:
        bad += 1
        print(f"  ✗ {p}: {e}")
print(f"YAML: {'OK' if not bad else str(bad) + ' error(es)'}")
sys.exit(1 if bad else 0)
PY
  then record PASS "yaml"; else record FAIL "yaml"; fi
else record SKIP "yaml (falta python3/PyYAML)"; fi

section "JSON"
if have jq; then
  json_bad=0
  while IFS= read -r -d '' f; do
    jq empty "$f" >/dev/null 2>&1 || { echo "  ✗ $f"; json_bad=$((json_bad + 1)); }
  done < <(find . -path ./.git -prune -o -name '*.json' -type f -print0)
  if (( json_bad == 0 )); then echo "JSON: OK"; record PASS "json"; else record FAIL "json"; fi
  # Campos obligatorios de las plantillas.
  tpl_bad=0
  for p in workflow-templates/*.properties.json; do
    jq -e '(.name|type=="string") and (.description|type=="string") and (.categories|type=="array")' "$p" >/dev/null \
      || { echo "  ✗ $p: requiere name, description y categories"; tpl_bad=1; }
  done
  if (( tpl_bad == 0 )); then record PASS "template properties"; else record FAIL "template properties"; fi
else record SKIP "json (falta jq)"; fi

section "actionlint"
if have actionlint; then
  # Compatible con bash 3.2 (macOS): sin mapfile.
  shopt -s nullglob
  lint_files=(.github/workflows/*.yml workflow-templates/*.yml examples/*/.github/workflows/*.yml)
  shopt -u nullglob
  if actionlint "${lint_files[@]}"; then echo "actionlint: OK (${#lint_files[@]} archivos)"; record PASS "actionlint"; else record FAIL "actionlint"; fi
elif $STRICT; then record FAIL "actionlint (no instalado, --strict)"
else record SKIP "actionlint (no instalado)"; fi

section "shellcheck (scripts/)"
if have shellcheck; then
  if shellcheck scripts/*.sh; then echo "shellcheck: OK"; record PASS "shellcheck scripts"; else record FAIL "shellcheck scripts"; fi
else record SKIP "shellcheck scripts (no instalado)"; fi

section "Contratos, seguridad y documentación"
if $python_ok; then
  if python3 scripts/check-contracts.py; then record PASS "contratos/seguridad/docs"; else record FAIL "contratos/seguridad/docs"; fi
else record SKIP "contratos (falta python3/PyYAML)"; fi

section "Resumen"
printf '%s\n' "${RESULTS[@]}"
if (( failed > 0 )); then echo "Resultado: FALLÓ (${failed})"; exit 1; fi
echo "Resultado: OK (los SKIP no se ejecutaron)"

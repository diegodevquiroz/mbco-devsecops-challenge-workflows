#!/usr/bin/env bash
# Verifica la estructura del repositorio de la plataforma DevSecOps.
# Uso: scripts/validate-structure.sh   (desde cualquier directorio)
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 2

errors=0
fail() { echo "  ✗ $*"; errors=$((errors + 1)); }
ok()   { echo "  ✓ $*"; }

# Workflows ejecutables del repo central (no reutilizables). Todo lo demás debe ser workflow_call.
EXECUTABLE_WORKFLOWS=("platform-ci.yml")

echo "• Directorios y archivos obligatorios"
for d in .github/workflows actions workflow-templates docs examples scripts .claude/rules .claude/agents .claude/skills; do
  if [[ -d "$d" ]]; then ok "$d/"; else fail "falta el directorio $d/"; fi
done
for f in README.md CLAUDE.md CONTRIBUTING.md CHANGELOG.md .gitignore \
         docs/architecture.md docs/reusable-workflows.md docs/composite-actions.md \
         docs/workflow-templates.md docs/security.md docs/azure-oidc.md docs/versioning.md \
         docs/onboarding.md docs/troubleshooting.md docs/standards.md; do
  [[ -f "$f" ]] || fail "falta el archivo $f"
done

echo "• Ubicación de workflows"
for legacy in workflows .github/workflows/reusable .github/workflow-templates; do
  [[ -e "$legacy" ]] && fail "ruta obsoleta o inválida presente: $legacy"
done
if [[ -n "$(find .github/workflows -mindepth 1 -type d)" ]]; then
  fail "GitHub no admite subdirectorios en .github/workflows/"
fi
for wf in .github/workflows/*.yml; do
  name="$(basename "$wf")"
  if grep -qx "$name" <<<"$(printf '%s\n' "${EXECUTABLE_WORKFLOWS[@]}")"; then
    grep -q "workflow_call:" "$wf" && fail "$name está marcado como ejecutable pero declara workflow_call"
  else
    grep -q "^  workflow_call:" "$wf" || fail "$name no declara on.workflow_call (¿debe ir en EXECUTABLE_WORKFLOWS?)"
  fi
done
ok "$(find .github/workflows -maxdepth 1 -name '*.yml' | wc -l | tr -d ' ') workflow(s) revisados"

echo "• Workflow templates"
for t in workflow-templates/*.yml; do
  [[ -f "${t%.yml}.properties.json" ]] || fail "$(basename "$t") no tiene .properties.json"
done
for p in workflow-templates/*.properties.json; do
  [[ -f "${p%.properties.json}.yml" ]] || fail "$(basename "$p") no tiene plantilla .yml"
done

echo "• Composite actions"
for d in actions/*/; do
  a="${d%/}"
  if [[ ! -f "$a/action.yml" ]]; then fail "$a no contiene action.yml"; continue; fi
  grep -Eq "^  using: ['\"]?composite['\"]?$" "$a/action.yml" || fail "$a/action.yml no usa runs.using: composite"
done
ok "$(find actions -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ') action(s) revisadas"

echo "• Archivos vacíos"
empty="$(find . -path ./.git -prune -o -type f -empty -print)"
if [[ -n "$empty" ]]; then while IFS= read -r f; do fail "archivo vacío: $f"; done <<< "$empty"; else ok "ninguno"; fi

echo "• Referencias locales (uses: ./...)"
while IFS= read -r line; do
  file="${line%%:*}"; ref="$(sed -E 's/.*uses:[[:space:]]*//; s/[[:space:]]*(#.*)?$//' <<< "${line#*:}")"
  ref="${ref#./}"
  if [[ "$file" == examples/* ]]; then base="$(cut -d/ -f1-2 <<< "$file")"; else base="."; fi
  [[ -e "$base/$ref" || -e "$base/$ref/action.yml" ]] || fail "$file referencia inexistente: ./$ref"
done < <(grep -rEn --include='*.yml' 'uses:[[:space:]]*\./' .github actions workflow-templates examples 2>/dev/null | sed -E 's/^([^:]+):[0-9]+:/\1:/')

echo
if (( errors > 0 )); then echo "Estructura: ${errors} error(es)"; exit 1; fi
echo "Estructura: OK"

#!/usr/bin/env bash
# Validación local y en CI de la plataforma: actionlint (incluye shellcheck de los run:), shellcheck y contratos.
# Uso: ./scripts/validate.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 2

failed=0
run() { echo "== $1"; shift; if "$@"; then echo "OK"; else echo "FALLÓ"; failed=1; fi; }

for tool in actionlint shellcheck python3; do
  command -v "$tool" >/dev/null || { echo "Falta $tool (brew install actionlint shellcheck)"; exit 2; }
done

run "actionlint (workflows y plantillas)" actionlint .github/workflows/*.yml workflows-template/*.yml
run "shellcheck scripts/" shellcheck scripts/*.sh
run "contratos y referencias" python3 scripts/check-contracts.py

exit "$failed"

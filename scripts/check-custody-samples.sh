#!/usr/bin/env bash
# Holds the Python sample of agent-custody/references/on-chain-custody-signing.md to
# custody-core's test vectors. Run after any change to that reference:
#   scripts/check-custody-samples.sh
# Needs Python 3.11+ with `cryptography==51.0.1` (PYTHON names the interpreter) and
# custody-core's vectors (VECTORS; by default the sibling checkout of shared-tee-helpers).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
VECTORS="${VECTORS:-$ROOT/../shared-tee-helpers/custody-core/vectors}"
REFERENCE="$ROOT/agent-custody/references/on-chain-custody-signing.md"

[[ -f "$VECTORS/messages.json" ]] || { echo "FAIL  no vectors at $VECTORS (set VECTORS)" >&2; exit 1; }
have="$("$PYTHON" -c 'import cryptography; print(cryptography.__version__)' 2>/dev/null || true)"
[[ "$have" == "51.0.1" ]] || { echo "FAIL  $PYTHON has cryptography '${have:-none}', the sample is pinned to 51.0.1 (set PYTHON)" >&2; exit 1; }

"$PYTHON" "$ROOT/scripts/check_custody_samples.py" "$REFERENCE" "$VECTORS"

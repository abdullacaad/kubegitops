#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <dev|staging|prod> <image_tag>" >&2
  exit 1
fi

ENV_NAME="$1"
IMAGE_TAG="$2"
OVERLAY_FILE="k8s/overlays/${ENV_NAME}/kustomization.yaml"

case "${ENV_NAME}" in
  dev|staging|prod) ;;
  *)
    echo "Invalid environment: ${ENV_NAME} (expected dev, staging, or prod)" >&2
    exit 1
    ;;
esac

if [[ ! -f "${OVERLAY_FILE}" ]]; then
  echo "Overlay file not found: ${OVERLAY_FILE}" >&2
  exit 1
fi

python3 - "${OVERLAY_FILE}" "${IMAGE_TAG}" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
tag = sys.argv[2]
content = path.read_text(encoding="utf-8")
updated = re.sub(r'(newTag:\s*)("?[^"\s]+"?)', rf'\g<1>"{tag}"', content)
if updated == content:
    sys.exit("No newTag entries updated")
path.write_text(updated, encoding="utf-8")
PY

git diff -- "${OVERLAY_FILE}"

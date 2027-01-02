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

# Docker tag grammar: word char first, then word chars, dots and dashes,
# 128 chars max. Reject anything else before it reaches an overlay.
if [[ ! "${IMAGE_TAG}" =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]; then
  echo "Invalid image tag: ${IMAGE_TAG}" >&2
  exit 1
fi

if [[ ! -f "${OVERLAY_FILE}" ]]; then
  echo "Overlay file not found: ${OVERLAY_FILE}" >&2
  exit 1
fi

# Prod gate: only a tag already promoted to staging may go to prod, so prod
# never runs an image that staging has not run first.
if [[ "${ENV_NAME}" == "prod" ]]; then
  STAGING_FILE="k8s/overlays/staging/kustomization.yaml"
  if ! grep -Eq "newTag:[[:space:]]*\"?${IMAGE_TAG}\"?[[:space:]]*$" "${STAGING_FILE}"; then
    echo "Refusing prod promotion: tag ${IMAGE_TAG} is not in staging overlay" >&2
    exit 1
  fi
fi

python3 - "${OVERLAY_FILE}" "${IMAGE_TAG}" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
tag = sys.argv[2]
content = path.read_text(encoding="utf-8")
updated, count = re.subn(r'(newTag:\s*)("?[^"\s]+"?)', rf'\g<1>"{tag}"', content)
if count == 0:
    sys.exit("No newTag entries found")
if updated == content:
    # Idempotent: re-promoting the current tag is a successful no-op,
    # so workflow retries do not fail.
    print(f"{path} already at {tag} ({count} images), nothing to do")
    sys.exit(0)
path.write_text(updated, encoding="utf-8")
print(f"Promoted {count} images in {path} to {tag}")
PY

git diff -- "${OVERLAY_FILE}" || true

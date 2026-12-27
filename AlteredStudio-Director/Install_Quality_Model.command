#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec bash install_optional.sh video

#!/usr/bin/env bash
# macOS의 도커에서 Windows x64 설치 파일과 무설치 ZIP을 만들어 dist/에 저장합니다.
# 사용법: ./scripts/build-windows.sh
set -euo pipefail
cd "$(dirname "$0")/.."
# colima를 껐다 켜면 도커의 기본 연결이 바뀔 수 있어 직접 지정합니다.
export DOCKER_CONTEXT=colima
docker info >/dev/null || { echo "오류: 도커를 먼저 켜세요. (colima start)" >&2; exit 1; }

docker build --quiet --tag carrydeck-windows windows >/dev/null
docker run --rm -v "$PWD:/work" -w /work carrydeck-windows python packaging/windows.py
ls -lh dist/CarryDeck-Setup-x64.exe dist/CarryDeck-Windows-x64.zip

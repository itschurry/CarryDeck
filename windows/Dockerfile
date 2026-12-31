# Windows 설치 파일을 만드는 환경입니다. scripts/build-windows.sh가 사용합니다.
FROM python:3.12-slim-trixie
RUN apt-get update \
  && apt-get install -y --no-install-recommends git nsis \
  && rm -rf /var/lib/apt/lists/* \
  && git config --system safe.directory '*'
RUN pip install --no-cache-dir --root-user-action=ignore ziglang==0.15.2 pillow

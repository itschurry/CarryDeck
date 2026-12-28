#!/usr/bin/env bash
# develop의 변경을 버전 커밋으로 묶고 두 브랜치와 주석 태그를 함께 푸시합니다.
set -euo pipefail
cd "$(dirname "$0")/.."
fail() { echo "오류: $*" >&2; exit 1; }

[[ $# == 1 ]] || fail "사용법: $0 0.1.0"
version=$1
tag="v$version"
python=${PYTHON:-.venv/bin/python}
[[ -x "$python" ]] || python=${PYTHON:-python3}
[[ "$(git branch --show-current)" == develop ]] || fail "develop에서 실행하세요."
[[ -z "$(git status --porcelain)" ]] || fail "커밋하지 않은 변경이 있습니다."
[[ "$(git rev-parse --is-shallow-repository)" == false ]] || fail "전체 커밋 이력을 먼저 받으세요."

git fetch --quiet --tags origin
for branch in origin/develop origin/main main; do
  if git rev-parse --verify --quiet "$branch^{commit}" >/dev/null; then
    git merge-base --is-ancestor "$branch" HEAD || fail "$branch에 develop이 포함하지 않은 커밋이 있습니다."
  fi
done
if git show-ref --verify --quiet "refs/tags/$tag"; then fail "$tag 태그가 이미 있습니다."; fi

last=$("$python" - "$version" <<'PY'
import sys
from app_version import RELEASE, ROOT, git_version

requested = sys.argv[1]
if not RELEASE.fullmatch(requested):
    sys.exit("버전은 0.1.0과 같이 입력하세요.")
previous = git_version()
base = (ROOT / "VERSION").read_text(encoding="ascii").strip()
if previous and previous[0] != "v" + base:
    sys.exit("VERSION이 마지막 배포 태그와 다릅니다.")
if tuple(map(int, requested.split("."))) <= tuple(map(int, base.split("."))):
    sys.exit(f"{base}보다 높은 버전을 입력하세요.")
if previous:
    print(previous[0])
PY
)
# 최초 배포에서는 이전 형식의 빌드 태그 대신 현재 main을 기준으로 변경 사항을 모읍니다.
start=${last:-origin/main}
changes=$(git log --no-merges --reverse --format='- %s' "$start..HEAD")
[[ -n "$changes" ]] || fail "$start 뒤에 새 커밋이 없습니다."
printf '%s → %s\n%s\n' "$start" "$tag" "$changes"
read -r -p "검사 후 develop, main, 태그 $tag 항목을 origin에 푸시할까요? [y/N] " answer || answer=""
[[ "$answer" == [yY] ]] || { echo "취소했습니다."; exit 1; }

trap 'git restore --staged --worktree -- VERSION' EXIT
printf '%s\n' "$version" > VERSION
"$python" -m unittest discover tests
git commit --quiet -m "chore(release): $version" -- VERSION
trap - EXIT
git tag -a "$tag" -m "CarryDeck $version" -m "$changes"
[[ "$("$python" app_version.py)" == "$version" ]] || fail "빌드 버전과 태그가 다릅니다."
if ! git push --atomic origin develop develop:main "refs/tags/$tag"; then
  fail "로컬 커밋과 태그를 보존했습니다. 원인을 해결한 뒤 git push --atomic origin develop develop:main refs/tags/$tag 로 재시도하세요."
fi
git fetch --quiet . develop:main || echo "원격 배포가 끝났지만 로컬 main은 이동하지 못했습니다." >&2
echo "$tag 푸시 완료. 이 태그에서 설치 파일을 빌드하고 GitHub Releases에 올리세요."

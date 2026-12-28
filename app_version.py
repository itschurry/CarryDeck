"""CarryDeck 버전. 패키지에는 빌드 시 계산한 값을 VERSION에 담습니다."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NUMBER = r"(?:0|[1-9][0-9]*)"
RELEASE = re.compile(rf"{NUMBER}\.{NUMBER}\.{NUMBER}")


def git_version(root=ROOT):
    """현재 커밋에서 가장 가까운 정식 주석 태그와 그 뒤의 커밋 수를 반환합니다."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True,
                                       stderr=subprocess.DEVNULL, timeout=5).strip()

    tags = git("for-each-ref", "--format=%(objecttype) %(refname:strip=2)", "--merged=HEAD", "refs/tags/v*")
    matches = []
    for line in tags.splitlines():
        kind, tag = line.split(" ", 1)
        if kind == "tag" and RELEASE.fullmatch(tag[1:]):
            matches.append("--match=" + tag)
    if not matches:
        return None
    tag, count, _ = git("describe", "--long", *matches).rsplit("-", 2)
    return tag, int(count)


def app_version(root=ROOT):
    if (root / ".git").exists():
        try:
            info = git_version(root)
        except (OSError, subprocess.SubprocessError):
            info = None
        if info:
            tag, count = info
            return tag[1:] + (f"+{count}" if count else "")
    return (root / "VERSION").read_text(encoding="ascii").strip()


if __name__ == "__main__":
    print(app_version())

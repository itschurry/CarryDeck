import re
import shlex
import subprocess

import server

ACTION_OPTIONS = [
    ("app", "앱 열기"),
    ("url", "웹사이트 열기"),
    ("key", "단축키 입력"),
    ("system", "시스템 제어"),
    ("shell", "명령 실행"),
    ("output", "명령 실행 (결과 표시)"),
]
ACTION_BADGE = {
    "app": "앱",
    "url": "웹",
    "key": "단축키",
    "system": "시스템",
    "shell": "명령",
    "output": "출력",
}

SYSTEM_OPTIONS = [
    ("browser", "기본 브라우저 열기"),
    ("mute", "음소거 토글"),
    ("playpause", "재생 / 정지"),
    ("screenshot", "화면 캡처"),
    ("lock", "화면 잠금"),
]
SYSTEM_LABELS = dict(SYSTEM_OPTIONS)

COLOR_OPTIONS = [
    ("blue", "파랑", "#204e72"),
    ("green", "초록", "#225737"),
    ("amber", "주황", "#884805"),
    ("red", "빨강", "#9c2b18"),
    ("gray", "회색", "#3c3935"),
]
COLOR_HEX = {code: hex_color for code, _, hex_color in COLOR_OPTIONS}

ICON_OPTIONS = [
    ("key", "기본 키"),
    ("spark", "스파크 (Claude 스타일)"),
    ("star", "별 (Gemini 스타일)"),
    ("rise", "아치 (Antigravity 스타일)"),
    ("chat", "말풍선 / 채팅"),
    ("terminal", "터미널"),
    ("globe", "브라우저"),
    ("video", "동영상"),
    ("at", "스레드 (@)"),
    ("branch", "Git / 브랜치"),
    ("code", "코드 / 개발"),
    ("server", "서버"),
    ("panes", "창 분할"),
    ("box", "상자 / 문서"),
    ("chip", "칩 / 연산"),
    ("mute", "음소거"),
    ("play", "재생 / 정지"),
    ("capture", "화면 캡처"),
    ("lock", "화면 잠금"),
]

# web/index.html의 기본 단색 레전드 버튼과 연동됩니다.
BUILTIN_IDS = {
    "claude", "gemini", "antigravity", "chatgpt",
    "terminal", "browser", "youtube", "threads", "github",
}


def make_button_id(label, used, fallback="btn"):
    """서버 규칙(영문/숫자/-)에 맞는 고유한 버튼 ID를 만듭니다."""
    slug = re.sub(r"[^a-z0-9-]+", "-", (label or "").lower().strip())
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug or not slug.replace("-", "").isalnum():
        slug = fallback
    if slug not in used:
        return slug
    index = 2
    while f"{slug}-{index}" in used:
        index += 1
    return f"{slug}-{index}"

def shell_defaults():
    return ("cmd.exe", "/c") if server.WINDOWS else ("/bin/zsh", "-lc")


def split_shell_value(value):
    if not isinstance(value, list) or not value:
        return True, "", *shell_defaults()
    if len(value) == 3 and (
        (value[0] in ("/bin/zsh", "/bin/bash", "zsh", "bash") and value[1] in ("-lc", "-c"))
        or (server.WINDOWS and value[0].lower() in ("cmd", "cmd.exe") and value[1].lower() == "/c")
    ):
        return True, value[2], value[0], value[1]
    join = subprocess.list2cmdline if server.WINDOWS else shlex.join
    return False, join(value), *shell_defaults()


def split_windows_args(text):
    """list2cmdline의 인용 규칙을 따르며 경로 구분자와 빈 인자를 보존합니다."""
    args = []
    i = 0
    while i < len(text):
        if text[i] in " \t":
            i += 1
            continue
        arg = []
        quoted = False
        while i < len(text) and (quoted or text[i] not in " \t"):
            start = i
            while i < len(text) and text[i] == "\\":
                i += 1
            count = i - start
            if i < len(text) and text[i] == '"':
                arg.append("\\" * (count // 2))
                if count % 2:
                    arg.append('"')
                else:
                    quoted = not quoted
            else:
                arg.append("\\" * count)
                if i == len(text) or (not quoted and text[i] in " \t"):
                    break
                arg.append(text[i])
            i += 1
        if quoted:
            raise ValueError("닫히지 않은 따옴표")
        args.append("".join(arg))
    return args


def build_shell_value(text, use_shell, shell_bin=None, shell_flag=None):
    if not text.strip():
        return []
    if use_shell:
        if shell_bin is None:
            shell_bin, shell_flag = shell_defaults()
        return [shell_bin, shell_flag, text]
    return split_windows_args(text.strip()) if server.WINDOWS else shlex.split(text)


def normalize_url(text):
    cleaned = text.strip()
    if cleaned and "://" not in cleaned:
        return "https://" + cleaned
    return cleaned


def button_summary(b):
    kind = b.get("type", "app")
    val = b.get("value", "")
    badge = ACTION_BADGE.get(kind, kind)
    if kind == "system":
        detail = SYSTEM_LABELS.get(val, str(val))
    elif kind in ("shell", "output"):
        _, cmd, _, _ = split_shell_value(val if isinstance(val, list) else [])
        detail = cmd or "(명령 비어 있음)"
    elif kind == "url":
        detail = re.sub(r"^https?://(www\.)?", "", str(val)).rstrip("/") or "(주소 비어 있음)"
    else:
        detail = str(val) or "(값 비어 있음)"
    if len(detail) > 26:
        detail = detail[:25] + "…"
    tags = [b["folder"]] if b.get("folder") else []
    if b.get("newRow"):
        tags.append("새 줄")
    if b.get("confirm"):
        tags.append("확인")
    suffix = f"  [{', '.join(tags)}]" if tags else ""
    return f"{badge} · {detail}{suffix}"

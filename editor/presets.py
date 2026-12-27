import server


def build_presets(windows=None):
    """앱별 기본 단축키 프리셋 목록을 반환합니다."""
    win = server.WINDOWS if windows is None else bool(windows)
    mod = "ctrl" if win else "cmd"
    alt = "alt" if win else "opt"

    def item(label, combo, icon="key", color="blue", confirm=False):
        entry = {
            "label": label,
            "type": "key",
            "value": combo,
            "icon": icon,
            "color": color,
        }
        if confirm:
            entry["confirm"] = True
        return entry

    return [
        ("CATIA", [
            item("트리 표시/숨김", "f3", "panes", "blue"),
            item("트리 포커스", "shift+f3", "panes", "blue"),
            item("속성", f"{alt}+return", "box", "blue"),
            item("검색", "ctrl+f", "key", "blue"),
            item("실행 취소", "ctrl+z", "key", "gray"),
            item("다시 실행", "ctrl+y", "key", "gray"),
            item("저장", "ctrl+s", "box", "green"),
            item("새 문서", "ctrl+n", "key", "blue"),
            item("열기", "ctrl+o", "box", "blue"),
            item("창 전환", "ctrl+tab", "panes", "gray"),
            item("전체 화면", "f11", "capture", "amber"),
        ]),
        ("SolidWorks", [
            item("화면 맞춤 (Fit)", "f", "capture", "blue"),
            item("단축키 바 (S)", "s", "key", "blue"),
            item("뷰 방향", "space", "box", "blue"),
            item("수직 보기", "ctrl+8", "panes", "blue"),
            item("등각 보기", "ctrl+7", "box", "blue"),
            item("정면 보기", "ctrl+1", "box", "blue"),
            item("윗면 보기", "ctrl+5", "box", "blue"),
            item("재생성", "ctrl+b", "chip", "green"),
            item("강제 재생성", "ctrl+q", "chip", "amber"),
            item("이전 뷰", "ctrl+shift+z", "key", "gray"),
            item("선 그리기", "l", "code", "blue"),
            item("저장", "ctrl+s", "box", "green"),
            item("실행 취소", "ctrl+z", "key", "gray"),
        ]),
        ("FreeCAD", [
            item("숨김/표시", "space", "panes", "blue"),
            item("등각 보기", "0", "box", "blue"),
            item("정면 보기", "1", "box", "blue"),
            item("윗면 보기", "2", "box", "blue"),
            item("우측면 보기", "3", "box", "blue"),
            item("후면 보기", "4", "box", "blue"),
            item("밑면 보기", "5", "box", "blue"),
            item("좌측면 보기", "6", "box", "blue"),
            item("재계산", "f5", "chip", "green"),
            item("전체 화면", "f11", "capture", "amber"),
            item("저장", f"{mod}+s", "box", "green"),
            item("실행 취소", f"{mod}+z", "key", "gray"),
            item("다시 실행", "ctrl+y" if win else "cmd+shift+z", "key", "gray"),
        ]),
        ("Outlook", [
            item("새 메일", f"{mod}+n", "chat", "blue"),
            item("답장", f"{mod}+r", "chat", "blue"),
            item("전체 답장", f"{mod}+shift+r", "chat", "blue"),
            item("전달", "ctrl+f" if win else "cmd+j", "chat", "blue"),
            item("메일 보내기", f"{mod}+return", "play", "amber", confirm=True),
            item("메일 검색", "ctrl+e" if win else "cmd+opt+f", "globe", "blue"),
            item("읽음 표시", "ctrl+q" if win else "cmd+t", "key", "gray"),
            item("안 읽음 표시", "ctrl+u" if win else "cmd+shift+t", "key", "gray"),
            item("메일 삭제", "delete", "key", "red"),
            item("보내기/받기", "f9" if win else "cmd+k", "server", "green"),
        ]),
        ("Word", [
            item("저장", f"{mod}+s", "box", "green"),
            item("실행 취소", f"{mod}+z", "key", "gray"),
            item("다시 실행", f"{mod}+y", "key", "gray"),
            item("굵게", f"{mod}+b", "key", "blue"),
            item("기울임", f"{mod}+i", "key", "blue"),
            item("밑줄", f"{mod}+u", "key", "blue"),
            item("찾기", f"{mod}+f", "key", "blue"),
            item("찾기 및 바꾸기", "ctrl+h" if win else "cmd+shift+h", "code", "blue"),
            item("가운데 정렬", f"{mod}+e", "panes", "gray"),
            item("왼쪽 정렬", f"{mod}+l", "panes", "gray"),
            item("페이지 나누기", f"{mod}+return", "panes", "gray"),
            item("글꼴 크게", f"{mod}+shift+.", "rise", "blue"),
            item("글꼴 작게", f"{mod}+shift+,", "key", "blue"),
            item("인쇄", f"{mod}+p", "box", "gray"),
        ]),
        ("Excel", [
            item("저장", f"{mod}+s", "box", "green"),
            item("실행 취소", f"{mod}+z", "key", "gray"),
            item("다시 실행", f"{mod}+y", "key", "gray"),
            item("셀 편집", "f2", "code", "green"),
            item("자동 합계", "alt+=" if win else "cmd+shift+t", "chip", "green"),
            item("필터 토글", f"{mod}+shift+l", "panes", "green"),
            item("셀 서식", f"{mod}+1", "panes", "green"),
            item("선택 붙여넣기", "ctrl+alt+v" if win else "ctrl+cmd+v", "box", "green"),
            item("오늘 날짜", "ctrl+;", "key", "green"),
            item("현재 시간", "ctrl+shift+;" if win else "cmd+;", "key", "green"),
            item("표 만들기", f"{mod}+t", "panes", "green"),
            item("굵게", f"{mod}+b", "key", "green"),
            item("찾기", f"{mod}+f", "key", "gray"),
            item("인쇄", f"{mod}+p", "box", "gray"),
        ]),
        ("공통 단축키", [
            item("복사", f"{mod}+c", "key", "gray"),
            item("붙여넣기", f"{mod}+v", "key", "gray"),
            item("잘라내기", f"{mod}+x", "key", "gray"),
            item("실행 취소", f"{mod}+z", "key", "gray"),
            item("전체 선택", f"{mod}+a", "key", "gray"),
            item("저장", f"{mod}+s", "box", "green"),
            item("새 탭", f"{mod}+t", "globe", "blue"),
            item("탭 닫기", f"{mod}+w", "key", "gray"),
        ]),
    ]

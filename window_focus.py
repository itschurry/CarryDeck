"""로컬에서만 실행할 창을 찾습니다. 찾은 창을 활성화하지 못해도 중복 실행하지 않습니다."""
import ctypes
import json
import ntpath
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit


def supports(kind, value):
    return kind in ("app", "url") or (kind == "system" and value == "browser")


def activate(target, website, title, windows):
    if website:
        try:
            url = urlsplit(target)
            if url.scheme not in ("http", "https") or not url.hostname:
                return False
        except ValueError:
            return False
    if not windows:
        return _mac_activate(target, website)
    windows_list = _windows()
    if website:
        handle = _browser_tab(windows_list, url, title)
    else:
        if target.lower().endswith(".lnk"):
            resolved = _powershell(_SHORTCUT, target)
            if not resolved or not resolved.lower().endswith(".exe"):
                return False
            target = resolved
        handle = next((hwnd for hwnd, path, cls, _ in windows_list if _matches_app(target, path, cls)), None)
    if not handle:
        return False
    _foreground(handle)
    return True


def _matches_app(target, path, cls):
    target = ntpath.normcase(ntpath.normpath(target))
    path = ntpath.normcase(ntpath.normpath(path))
    name = ntpath.basename(target)
    if not name.endswith(".exe"):
        name += ".exe"
    if name == "explorer.exe" and cls not in ("CabinetWClass", "ExploreWClass"):
        return False  # explorer.exe의 작업 표시줄과 바탕 화면은 폴더 창이 아닙니다.
    if ntpath.dirname(target):
        return path == target
    exe = ntpath.basename(path)
    return exe == name or (name == "carryshell.exe" and exe == "carryshell-desktop.exe")


def _windows():
    """포그라운드에 가까운 순서로 사용자 창과 해당 실행 파일을 가져옵니다."""
    from ctypes import wintypes as w
    user, kernel = ctypes.windll.user32, ctypes.windll.kernel32
    callback = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    user.EnumWindows.argtypes = (callback, w.LPARAM)
    user.IsWindowVisible.argtypes = (w.HWND,)
    user.GetWindowThreadProcessId.argtypes = (w.HWND, ctypes.POINTER(w.DWORD))
    user.GetClassNameW.argtypes = user.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, ctypes.c_int)
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    handles = []

    @callback
    def collect(hwnd, _):
        if user.IsWindowVisible(hwnd):
            handles.append(hwnd)
        return True

    user.EnumWindows(collect, 0)
    result = []
    paths = {}
    for hwnd in handles:
        title = ctypes.create_unicode_buffer(1024)
        cls = ctypes.create_unicode_buffer(256)
        if not user.GetWindowTextW(hwnd, title, len(title)):
            continue
        user.GetClassNameW(hwnd, cls, len(cls))
        pid = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in paths:
            handle = kernel.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                continue
            try:
                buf = ctypes.create_unicode_buffer(32768)
                size = w.DWORD(len(buf))
                if not kernel.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                    continue
                paths[pid.value] = buf.value
            finally:
                kernel.CloseHandle(handle)
        result.append((hwnd, paths[pid.value], cls.value, title.value))
    return result


def _foreground(handle):
    user = ctypes.windll.user32
    hwnd = ctypes.c_void_p(handle)
    user.GetForegroundWindow.restype = ctypes.c_void_p
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
        for _ in range(20):
            if not user.IsIconic(hwnd):
                break
            time.sleep(0.015)
    if user.GetForegroundWindow() != handle and not user.SetForegroundWindow(hwnd):
        if user.GetForegroundWindow() != handle:
            raise OSError("창을 찾았지만 Windows가 전환을 제한했습니다. 작업 표시줄을 확인하세요.")


_BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "vivaldi.exe", "opera.exe"}
_SITES = {"youtube.com": "YouTube", "github.com": "GitHub", "threads.com": "Threads",
          "gemini.google.com": "Gemini", "chatgpt.com": "ChatGPT", "claude.ai": "Claude"}


def _browser_tab(windows, url, title):
    # 홈 링크만 사이트 전체로 확장합니다. 동영상·문서 링크는 다른 페이지와 섞지 않습니다.
    home = url.path in ("", "/") and not url.query and not url.fragment and ":" not in url.netloc
    host = url.hostname.removeprefix("www.")
    hint = title.strip()
    site = _SITES.get(host, host) if home else ""
    if not site and not hint:
        return None
    handles = []
    for hwnd, path, _, caption in windows:
        if ntpath.basename(path).lower() not in _BROWSERS:
            continue
        handles.append(hwnd)
        if hint:
            match = hint.casefold() in caption.casefold()
        else:
            match = re.search(r"(?:^|[-–—·|:]\s*)(?:\(\d+\)\s*)?" + re.escape(site) +
                              r"(?=$|\s+[-–—·|:])", caption, re.I)
        if match:
            return hwnd
    if handles:
        found = _powershell(_SELECT_TAB, {"handles": handles, "site": site, "hint": hint})
        if found.isdecimal() and int(found) in handles:
            return int(found)
    return None


def _powershell(script, data):
    # 실행 코드는 고정하고 사용자 입력은 JSON으로만 넘깁니다.
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        proc = subprocess.run(
            [str(exe), "-NoProfile", "-NonInteractive", "-Command", script],
            input=json.dumps(data, ensure_ascii=True).encode("ascii"), capture_output=True,
            timeout=5, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return proc.stdout.decode("utf-8-sig", errors="replace").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


_SHORTCUT = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$path = [Console]::In.ReadToEnd() | ConvertFrom-Json
(New-Object -ComObject WScript.Shell).CreateShortcut($path).TargetPath
"""

# 브라우저의 탭만 선택합니다. 문서 안의 ARIA 탭 등은 건드리지 않습니다.
_SELECT_TAB = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$data = [Console]::In.ReadToEnd() | ConvertFrom-Json
$condition = [Windows.Automation.PropertyCondition]::new(
  [Windows.Automation.AutomationElement]::ControlTypeProperty, [Windows.Automation.ControlType]::TabItem)
$walker = [Windows.Automation.TreeWalker]::ControlViewWalker
$pattern = '(?:^|[-–—·|:]\s*)(?:\(\d+\)\s*)?' + [Regex]::Escape($data.site) + '(?=$|\s+[-–—·|:]|,)'
foreach ($id in $data.handles) {
  try {
    $root = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]$id)
    $tabs = $root.FindAll([Windows.Automation.TreeScope]::Descendants, $condition)
    foreach ($tab in $tabs) {
      $name = $tab.Current.Name
      if ($data.hint) {
        if ($name.IndexOf($data.hint, [StringComparison]::OrdinalIgnoreCase) -lt 0) { continue }
      } elseif ($name -notmatch $pattern) { continue }
      $parent = $walker.GetParent($tab)
      while ($parent -and !$parent.Equals($root)) {
        if ($parent.Current.ControlType -eq [Windows.Automation.ControlType]::Document) { break }
        $parent = $walker.GetParent($parent)
      }
      if (!$parent -or !$parent.Equals($root)) { continue }
      $tab.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select()
      [Console]::WriteLine($id)
      exit 0
    }
  } catch { continue }
}
"""


def _mac_activate(target, website):
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", _MAC_SCRIPT, "--",
             "url" if website else "app", target],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=8, check=True)
    except (OSError, subprocess.SubprocessError):
        return False
    state = result.stdout.strip()
    if state == b"blocked":
        raise OSError("기존 창을 찾았지만 전환하지 못했습니다. macOS 자동화 권한을 확인하세요.")
    return state == b"focused"


_MAC_SCRIPT = r"""
ObjC.import('AppKit');

// 홈 주소는 같은 호스트의 다른 경로도 허용하지만 문서와 영상은 지정한 주소만 찾습니다.
function matches(target, candidate) {
  function parse(value) {
    const m = /^https?:\/\/(?:www\.)?([^\/?#]+)(.*)$/i.exec(value);
    return m && [m[1].toLowerCase(), m[2] || '/'];
  }
  const a = parse(target), b = parse(candidate);
  return !!(a && b && a[0] === b[0] && (a[1] === '/' || a[1] === b[1]));
}

function selectTab(browser, safari, url) {
  for (const win of browser.windows()) {
    let tabs;
    try { tabs = win.tabs(); } catch (_) { continue; }
    for (let i = 0; i < tabs.length; i++) {
      let candidate;
      try { candidate = tabs[i].url(); } catch (_) { continue; }
      if (!matches(url, candidate)) continue;
      try {
        if (safari) win.currentTab = tabs[i];
        else win.activeTabIndex = i + 1;
        try { if (safari) win.miniaturized = false; else win.minimized = false; } catch (_) {}
        win.index = 1;
        browser.activate();
        return 'focused';
      } catch (_) { return 'blocked'; }
    }
  }
  return '';
}

function run(args) {
  const kind = args[0], target = args[1];
  const browsers = ['com.apple.Safari', 'com.google.Chrome', 'com.microsoft.edgemac',
                    'com.brave.Browser', 'org.chromium.Chromium'];
  const ws = $.NSWorkspace.sharedWorkspace;
  const running = ws.runningApplications;
  const apps = [];
  for (let i = 0; i < running.count; i++) {
    const proc = running.objectAtIndex(i);
    if (Number(proc.activationPolicy) !== 0) continue;
    if (kind === 'app') {
      const path = ObjC.unwrap(proc.bundleURL.path) || '';
      const name = ObjC.unwrap(proc.localizedName) || '';
      const key = target.toLowerCase().replace(/\.app$/i, '');
      if (key !== name.toLowerCase() && key !== path.split('/').pop().replace(/\.app$/i, '').toLowerCase()
          && target !== path) continue;
      if (proc.hidden) proc.unhide;
      return proc.activateWithOptions(3) ? 'focused' : 'blocked';
    }
    const id = ObjC.unwrap(proc.bundleIdentifier);
    if (browsers.indexOf(id) >= 0) apps.push(id);
  }
  if (kind !== 'url') return '';
  const preferred = ws.URLForApplicationToOpenURL($.NSURL.URLWithString($(target)));
  if (preferred && !preferred.isNil()) {
    const id = ObjC.unwrap($.NSBundle.bundleWithURL(preferred).bundleIdentifier);
    if (apps.indexOf(id) > 0) apps.unshift(apps.splice(apps.indexOf(id), 1)[0]);
  }
  for (const id of apps) {
    try {
      const state = selectTab(Application(id), id === 'com.apple.Safari', target);
      if (state) return state;
    } catch (_) {} // 브라우저 자동화가 허용되지 않으면 다음 브라우저를 확인합니다.
  }
  return '';
}
"""

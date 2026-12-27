"""Build the Windows x64 installer and portable app, including on macOS. Run from the repo root."""
import hashlib
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

from PIL import Image

cache = Path("build/windows")
cache.mkdir(exist_ok=True, parents=True)
dist = Path("dist")
dist.mkdir(exist_ok=True)
folder = cache / "iPad Deck"
runtime = folder / "runtime"
if folder.exists():
    shutil.rmtree(folder)
runtime.mkdir(parents=True)
embed = cache / "python-3.12.10-embed-amd64.zip"
if not embed.exists():
    urllib.request.urlretrieve("https://www.python.org/ftp/python/3.12.10/" + embed.name, embed)
if hashlib.sha256(embed.read_bytes()).hexdigest() != "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3":
    raise ValueError("Unexpected Python runtime checksum")
with zipfile.ZipFile(embed) as z:
    z.extractall(runtime, [p for p in z.namelist() if not p.endswith(".exe")])
(runtime / "python312._pth").write_text("python312.zip\n.\n", encoding="ascii")

wheels = cache / "wheels"
if wheels.exists():
    shutil.rmtree(wheels)
subprocess.run([sys.executable, "-m", "pip", "download", "-r", "requirements.txt",
                "--only-binary=:all:", "--platform", "win_amd64", "--python-version", "312",
                "--implementation", "cp", "--dest", str(wheels)], check=True)
modules = ("Core", "Gui", "Network", "Widgets")
qt = {"pyside6.abi3.dll", "plugins/platforms/qwindows.dll", "plugins/styles/qmodernwindowsstyle.dll"}
qt.update(f"Qt6{m}.dll" for m in modules)
qt.update(f"Qt{m}.pyd" for m in modules)
for wheel in wheels.glob("*.whl"):
    with zipfile.ZipFile(wheel) as z:
        for path in z.namelist():
            package, _, name = path.partition("/")
            if package == "PySide6" and name not in qt and not (
                "/" not in name and (name.endswith(".py") or
                name.startswith(("msvcp", "vcruntime", "concrt")))):
                continue
            z.extract(path, runtime)
for filename in ("desktop.py", "server.py", "windows_actions.py", "config.windows.json"):
    shutil.copy(filename, runtime)
shutil.copytree("editor", runtime / "editor", ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
shutil.copytree("web", runtime / "web", ignore=shutil.ignore_patterns(".DS_Store"))
Image.open("web/icon.png").save(cache / "deck.ico")
# Write the small Win32 icon resource table directly, without a Windows SDK.
def resource(kind, index, data):
    header = struct.pack("<IIHHHHIHHII", len(data), 32, 0xffff, kind, 0xffff,
                         index, 0, 0x1030 if kind else 0, 0, 0, 0)
    return header + data + bytes(-len(data) % 4)


ico = (cache / "deck.ico").read_bytes()
group = ico[:6]
with (cache / "app.res").open("wb") as out:
    out.write(resource(0, 0, b""))
    for i in range(int.from_bytes(ico[4:6], "little")):
        entry = ico[6 + 16*i:22 + 16*i]
        size, start = struct.unpack_from("<II", entry, 8)
        out.write(resource(3, i+1, ico[start:start+size]))
        group += entry[:12] + struct.pack("<H", i+1)
    out.write(resource(14, 1, group))

zig = [sys.executable, "-m", "ziglang"]
subprocess.run([*zig, "cc", "-target", "x86_64-windows-gnu", "-Wl,--subsystem,windows",
                "-Os", "-s", "packaging/launcher.c", str(cache / "app.res"),
                "-o", str(folder / "iPad Deck.exe")], check=True)
shutil.make_archive(str(dist / "iPad-Deck-Windows-x64"), "zip", cache, folder.name)

# Uninstall only files shipped with the app, keeping user-created files intact.
with (cache / "remove-files.nsh").open("w", encoding="utf-8") as manifest:
    for path in sorted(folder.rglob("*"), reverse=True):
        command = "RMDir" if path.is_dir() else "Delete"
        relative = str(path.relative_to(folder)).replace("/", "\\").replace("$", "$$")
        print(f'{command} "$INSTDIR\\{relative}"', file=manifest)

subprocess.run(["makensis", "packaging/setup.nsi"], check=True)

# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH).parent
stamp = root / 'build/mac/VERSION'
version = stamp.read_text(encoding='ascii').strip()
base = version.split('+')[0]
icon = str(root / 'web/icon.png')

a = Analysis([str(root / 'desktop.py')], datas=[
    (str(root / 'web'), 'web'), (str(root / 'config.json'), '.'), (str(stamp), '.'),
])
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name='CarryDeck', console=False, icon=icon)
coll = COLLECT(exe, a.binaries, a.datas, name='CarryDeck')
app = BUNDLE(coll, name='CarryDeck.app', icon=icon, bundle_identifier='com.itschurry.carrydeck.desktop',
             version=base, info_plist={'CFBundleVersion': base, 'CarryDeckVersion': version,
             'NSAppleEventsUsageDescription': '열려 있는 웹사이트 탭을 찾아 앞으로 가져옵니다.'})

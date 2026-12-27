# PyInstaller recipe, used by Build_App.sh on a Mac.
import os
import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

HERE = Path(SPECPATH)
ROOT = HERE.parent
VERSION = re.search(r'^VERSION = "(.+?)"', (HERE / 'dexmac' / 'app.py').read_text(encoding='utf-8'), re.M).group(1)

datas = [(str(ROOT / 'LICENSE-autofisch.txt'), '.'), (str(ROOT / 'LICENSE.txt'), '.'), (str(ROOT / 'assets'), 'assets')]
ctk_datas, binaries, hidden = collect_all('customtkinter')
ours = ['autofisch.' + f.stem for f in (ROOT / 'autofisch').glob('*.py') if f.stem != '__init__']
ours += ['dexmac.' + f.stem for f in (HERE / 'dexmac').glob('*.py') if f.stem != '__init__']
apple = ['objc', 'AppKit', 'Foundation', 'Quartz', 'ApplicationServices', 'CoreMedia', 'ScreenCaptureKit', 'Vision']

a = Analysis(
    [str(HERE / 'dexterity_mac.py')],
    pathex=[str(HERE), str(ROOT)],
    binaries=binaries,
    datas=datas + ctk_datas,
    hiddenimports=hidden + ours + apple + ['fisch_macro', 'mss', 'mss.darwin'],
)
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name='Dexterity', console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name='Dexterity', upx=False)
app = BUNDLE(
    coll,
    name='Dexterity.app',
    bundle_identifier='com.elderclock.dexterity.mac',
    version=VERSION,
    info_plist={'NSHighResolutionCapable': True, 'LSMinimumSystemVersion': os.environ.get('DEX_MIN_MACOS', '12.3')},
)

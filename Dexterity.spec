# PyInstaller recipe, used by Build_EXE.bat.
# The program's code goes into _internal as ordinary files and nothing is packed into the exe:
# antivirus scanners guess "malware" when most of an exe is one compressed block they can't read.
from PyInstaller.utils.hooks import collect_all, collect_submodules

datas = [('LICENSE-autofisch.txt', '.'), ('LICENSE.txt', '.'), ('assets', 'assets')]
ctk_datas, binaries, hidden = collect_all('customtkinter')

a = Analysis(
    ['fisch_macro.py'],
    binaries=binaries,
    datas=datas + ctk_datas,
    hiddenimports=hidden + collect_submodules('autofisch'),
    noarchive=True,             # code as separate files
)
exe = EXE(
    PYZ(a.pure),
    a.scripts,
    exclude_binaries=True,
    append_pkg=False,           # Dexterity.pkg next to the exe instead of inside it
    name='Dexterity',
    console=False,
    upx=False,
    strip=False,
    version='version_info.txt',
)
coll = COLLECT(exe, a.binaries, a.datas, name='Dexterity', upx=False, strip=False)

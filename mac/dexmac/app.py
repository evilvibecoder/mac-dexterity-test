"""The normal Dexterity window with the few things that differ on a Mac."""
import subprocess
from pathlib import Path
from types import SimpleNamespace

from . import access, keys

HOME = Path.home() / "Library" / "Application Support" / "Dexterity"


def prepare(home=HOME):
    """Import the shared program and point its files at a folder that a Mac app may write to."""
    from . import layer
    layer.install()
    import fisch_macro as fm
    home.mkdir(parents=True, exist_ok=True)
    fm.IS_WIN = True                          # "the system parts are there": they are, see layer.py
    fm.BASE_DIR = home
    fm.SETTINGS, fm.UI_FILE = home / "fischmacro_settings.json", home / "fischmacro_ui.json"
    fm.DEBUG_DIR, fm.CUSTOM_DIR = home / "fisch_debug" / "v6", home / "theme_images"
    return fm


def make_app(fm):
    class MacApp(fm.App):
        def __init__(self):
            super().__init__()
            self.log("Mac test version. Run the check on the Setup page first.")
            self.root.after(800, self.ask_permissions)

        def ask_permissions(self):
            lack = access.missing()
            if lack:
                self.log("Not allowed yet: " + " and ".join(lack) + ". Turn it on in System Settings > "
                         "Privacy & Security, then close and reopen Dexterity.")
                access.ask_permissions()

        def start(self):
            lack = access.missing()
            if lack:
                fm.messagebox.showwarning(
                    "Permission needed", "macOS doesn't let Dexterity work yet. Allow " + " and ".join(lack) +
                    " in System Settings > Privacy & Security, then close and reopen Dexterity.", parent=self.root)
                return
            super().start()

        def _key_pressed(self, e):
            super()._key_pressed(SimpleNamespace(keycode=keys.from_tk(e.keysym) or -1))

        def build_hud(self):
            super().build_hud()
            try:                              # like a tooltip: never takes the focus away from the game
                self.hud.tk.call("::tk::unsupported::MacWindowStyle", "style", self.hud._w, "help", "noActivates")
            except Exception:
                pass
            try:                              # clicks go through it
                import AppKit
                self.hud.title("DexterityStatus")
                self.hud.update_idletasks()
                for w in AppKit.NSApplication.sharedApplication().windows():
                    if w.title() == "DexterityStatus":
                        w.setIgnoresMouseEvents_(True)
            except Exception:
                pass

        def open_debug(self):
            try:
                fm.DEBUG_DIR.mkdir(parents=True, exist_ok=True)
                subprocess.Popen(["open", str(fm.DEBUG_DIR)])
            except Exception as e:
                self.log(f"Could not open folder: {e}")
    return MacApp

"""The normal Dexterity window with the few things that differ on a Mac."""
import subprocess
import threading
from pathlib import Path
from types import SimpleNamespace

from . import access, keys

VERSION = "1"                             # the Mac version counts for itself: shown as "v1"
HOME = Path.home() / "Library" / "Application Support" / "Dexterity"


def prepare(home=HOME):
    """Import the shared program and point its files at a folder that a Mac app may write to."""
    from . import layer
    layer.install()
    import fisch_macro as fm
    home.mkdir(parents=True, exist_ok=True)
    fm.IS_WIN = True                          # "the system parts are there": they are, see layer.py
    fm.VERSION = VERSION
    fm.BASE_DIR = home
    fm.SETTINGS, fm.UI_FILE = home / "fischmacro_settings.json", home / "fischmacro_ui.json"
    fm.DEBUG_DIR, fm.CUSTOM_DIR = home / "fisch_debug" / "v6", home / "theme_images"
    return fm


def show_folder(path):
    subprocess.Popen(["open", str(path)])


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

        def run_setup_check(self):
            """The normal check, and a folder with details that a tester can send."""
            super().run_setup_check()
            if getattr(self, "_looking", False):
                return
            self._looking = True
            self.log("Writing a report, this takes some seconds...")

            def work():
                from . import check, layer
                out, lines = fm.BASE_DIR / "Dexterity_check", []
                try:
                    check.look(lines.append, layer.install(), out)
                    (out / "report.txt").write_text("\n".join(lines), encoding="utf-8")
                    said = "Report saved. Its pictures show your game and Roblox name: look at them before you send them."
                    show_folder(out)
                except Exception as e:
                    said = f"Report failed: {e}"
                self._looking = False
                self.root.after(0, lambda: self.log(said))
            threading.Thread(target=work, daemon=True).start()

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
                show_folder(fm.DEBUG_DIR)
            except Exception as e:
                self.log(f"Could not open folder: {e}")
    return MacApp

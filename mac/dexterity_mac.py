"""Starts Dexterity on a Mac (use Start_Dexterity.sh, or the app made by Build_App.sh)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if not getattr(sys, "frozen", False):
    sys.path[:0] = [str(HERE), str(HERE.parent)]


def main():
    if sys.platform != "darwin":
        sys.exit("This is the Mac version. On Windows use Dexterity.exe.")
    if sys.argv[1:2] == ["--selftest"]:           # used by the build on GitHub
        from dexmac import selftest
        sys.exit(selftest.main(Path(sys.argv[2])))
    from dexmac import access, app
    access.stay_awake(False)
    app.make_app(app.prepare())().run()


if __name__ == "__main__":
    main()

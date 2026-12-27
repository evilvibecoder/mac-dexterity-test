Dexterity for Mac v1  -  first test version
===========================================

This has NOT run on a real Mac yet. You are the first one to try it, so expect things to go wrong.
You need macOS 12.3 or newer (13 or newer is better), the Roblox app, and about 15 minutes.


1. Install
  - Install Python 3.13 from https://www.python.org/downloads/macos/
    (the "macOS 64-bit universal2 installer").
  - Unzip the Dexterity folder, for example into Documents. Keep everything in it together.


2. Run the check first (it doesn't fish, click or type)
  - Open Fisch in Roblox. Use a normal window, not full screen, as big as you like.
  - Open Terminal (Cmd+Space, type Terminal, press Return).
  - Type  bash  and a space, drag the file  mac/Check_Mac.sh  into the window, press Return.
    The first time it installs what it needs into mac/.venv. That takes a few minutes.
  - macOS asks for two permissions. Allow both for Terminal in
    System Settings > Privacy & Security:
        Screen Recording   so it can see the game
        Accessibility      so it can click and press keys
  - Quit Terminal completely (Cmd+Q), open it again and run the check once more.
  - Follow the questions. The results are in the folder  mac/Dexterity_check.

  Did the check say that F7 was NOT seen? Allow Terminal under "Input Monitoring" too and try again.
  Don't go on before F7 works: it is the key that stops everything.
  On a MacBook hold fn while you press F6 or F7.


3. Try Dexterity
  - Same way as the check, with the file  mac/Start_Dexterity.sh
  - Setup page > Run setup check. Everything should be green.
  - Stand at the water with a cheap rod in slot 1, turn Auto-equip off, pick "Auto / any rod".
  - Press F6. Watch it, and stop it with F7 after a few fish.
  If F7 ever doesn't stop it: press Cmd+Tab to go to Dexterity and press Cmd+Q.

  Try these in this order and write down what happens:
    a. Does it cast?
    b. Does it press through the shake?
    c. Does the bar stay on the fish? How many of 5 fish does it catch?
    d. Do F6 and F7 work while Roblox is in front?
    e. Auto-equip with a rod you own.
    f. Perfect cast.
    g. Roblox in full screen.
  Leave Auto Appraise alone: every roll costs C$, and it is not tested on a Mac at all.


4. What to send back
  - Mac model, macOS version, and your notes for a to g.
  - From mac/Dexterity_check: report.txt, game.png, game_srgb.png, text_read.txt
  - If something looked wrong: a screenshot of Dexterity with its log.
  Look at the pictures and text_read.txt first: they show your Roblox name and chat.
  Never send fischmacro_ui.json, it can hold your webhook address.


5. When you are done
  - Turn Screen Recording, Accessibility (and Input Monitoring) off again for Terminal: otherwise
    everything that you ever start in Terminal may see your screen and control your Mac.
  - To remove Dexterity, delete its folder and  Library/Application Support/Dexterity  in your home
    folder (settings and debug pictures).


Making a real app (optional, only on a Mac)
  - Same way as the check, with the file  mac/Build_App.sh. You get mac/dist/Dexterity.app.
  - It needs the two permissions for itself, and again after every new build.
  - The app is not signed by Apple. Use it on the Mac that built it; don't pass it on.


Known differences from Windows
  - Letters look different: a Mac doesn't have the Windows fonts.
  - "Windows' own text reader" in the texts means Apple's text reader here.
  - Pause is F15 and Insert is Help on a Mac keyboard.
  - If pictures of the screen don't work, start it like this in Terminal and tell us if that helps:
        DEXTERITY_CAPTURE=mss bash (drag the file here)


For whoever works on the code
  - The Windows files are used as they are. dexmac/layer.py runs autofisch/win32_utils.py on top of
    dexmac/user32.py, and swaps the text reader (dexmac/text.py) and the screen pictures
    (dexmac/capture.py). dexmac/app.py is the normal window with a few changes.
  - After a new Windows version, run on Windows:
        py mac/tests/test_mac.py
        py mac/tests/run_shared.py test_engine
    The first one tells you if the Windows code started to use something the Mac side doesn't have.

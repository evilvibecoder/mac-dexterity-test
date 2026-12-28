Dexterity for Mac v1  -  first test version
===========================================

The app starts on real Macs, and its mouse, keys, screen pictures and text reading were tried there.
It has NOT fished in Roblox on a Mac yet: you are the first one to try that. Expect problems.

You need macOS 14 or newer and the Roblox app. Nothing else: Python and the rest are inside.


1. Install
  - Apple menu > About This Mac. "Chip: Apple ..." = take the AppleSilicon zip.
    "Processor: Intel ..." = take the Intel zip.
  - Open the zip and drag Dexterity into your Applications folder. Do this before you open it.
  - Open it. macOS says that it can't check it, because the app isn't signed by Apple. Click Done.
  - Only if you got it from elderclock's page: System Settings > Privacy & Security, scroll down
    to the line about Dexterity, click Open Anyway.


2. Two permissions
  - Dexterity asks for them when it opens. Turn both on for Dexterity in
    System Settings > Privacy & Security:
        Screen Recording   so it can see the game
        Accessibility      so it can click and press keys
  - Close Dexterity (Cmd+Q) and open it again.


3. Run the check first (it doesn't fish, click or type)
  - Open Fisch in Roblox. Use a normal window, not full screen, next to Dexterity.
  - Dexterity > Setup page > Run setup check. Everything about permissions should be green.
  - After some seconds a folder opens with a report and pictures for step 5.


4. Try it
  - Stand at the water with a cheap rod in slot 1, turn Auto-equip off, pick "Auto / any rod".
  - Test the stop key first: press F6, click into Roblox, press F7 right away. It must stop.
    On a MacBook hold fn while you press F6 or F7.
    If F7 does nothing: Cmd+Tab to Dexterity, Cmd+Q. Then turn on Dexterity under "Input Monitoring"
    in Privacy & Security and test again. Don't fish before F7 works.

  Try these in this order and write down what happens:
    a. Does it cast?
    b. Does it press through the shake?
    c. Does the bar stay on the fish? How many of 5 fish does it catch?
    d. Do F6 and F7 work while Roblox is in front?
    e. Auto-equip with a rod you own.
    f. Perfect cast.
    g. Roblox in full screen.
  Leave Auto Appraise alone: every roll costs C$, and it is not tested on a Mac at all.


5. What to send back
  - Mac model, macOS version, and your notes for a to g.
  - From the folder that the setup check opened: report.txt, game.png, game_srgb.png, text_read.txt
    (it is Library/Application Support/Dexterity/Dexterity_check in your home folder).
  - If something looked wrong: a screenshot of Dexterity with its log.
  Look at the pictures and text_read.txt first: they show your Roblox name and chat.
  Never send fischmacro_ui.json, it can hold your webhook address.


6. When you are done
  - Move Dexterity to the Trash and remove it from Screen Recording, Accessibility and Input Monitoring.
  - Your settings and debug pictures are in Library/Application Support/Dexterity in your home folder.
  A new version of the app needs the permissions again: remove the old entry first, then allow the new one.


Known differences from Windows
  - Letters look different: a Mac doesn't have the Windows fonts.
  - "Windows' own text reader" in the texts means Apple's text reader here.
  - Pause is F15 and Insert is Help on a Mac keyboard.


For whoever works on the code
  - GitHub builds the app by itself after every push (github-build.yml is .github/workflows/mac.yml there).
    push_test_repo.sh sends the last commit there.
  - Without the app, on a Mac with Python 3.13 from python.org:  bash mac/Start_Dexterity.sh
    bash mac/Check_Mac.sh is the check in Terminal, bash mac/Build_App.sh builds the app.
    Started like that, the permissions belong to Terminal: turn them off again when you are done.
  - DEXTERITY_CAPTURE=mss in front of the command uses the old way to take pictures.
  - The Windows files are used as they are. dexmac/layer.py runs autofisch/win32_utils.py on top of
    dexmac/user32.py, and swaps the text reader (dexmac/text.py) and the screen pictures
    (dexmac/capture.py). dexmac/app.py is the normal window with a few changes.
  - After a new Windows version, run on Windows:
        py mac/tests/test_mac.py
        py mac/tests/run_shared.py test_engine
    The first one tells you if the Windows code started to use something the Mac side doesn't have.

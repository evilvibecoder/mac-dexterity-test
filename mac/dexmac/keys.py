"""Windows key numbers (used all over Dexterity) -> Mac key numbers (places on the keyboard)."""
from typing import Optional

_LETTERS = dict(zip("ASDFHGZXCV", range(10)))
_LETTERS.update(B=11, Q=12, W=13, E=14, R=15, Y=16, T=17, O=31, U=32, I=34, P=35, L=37, J=38, K=40, N=45, M=46)
_DIGITS = {"1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26, "8": 28, "9": 25, "0": 29}
_FKEYS = (122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111)            # F1 .. F12
_PAD = (82, 83, 84, 85, 86, 87, 88, 89, 91, 92)                              # number pad 0 .. 9

VK_SHIFT = 0x10
MAC = {ord(c): n for c, n in {**_LETTERS, **_DIGITS}.items()}
MAC.update({0x70 + i: n for i, n in enumerate(_FKEYS)})
MAC.update({0x60 + i: n for i, n in enumerate(_PAD)})
MAC.update({
    0x08: 51, 0x09: 48, 0x0D: 36, 0x1B: 53, 0x20: 49, VK_SHIFT: 56,
    0x13: 113,                                                  # Pause: F15 is in its place on a Mac
    0x2D: 114, 0x2E: 117, 0x24: 115, 0x23: 119, 0x21: 116, 0x22: 121,       # Insert (Help), Delete ... Page Down
    0x25: 123, 0x26: 126, 0x27: 124, 0x28: 125,                 # arrows
    0x6A: 67, 0x6B: 69, 0x6D: 78, 0x6E: 65, 0x6F: 75,           # number pad * + - . /
    0xBA: 41, 0xBB: 24, 0xBC: 43, 0xBD: 27, 0xBE: 47, 0xBF: 44, 0xC0: 50,   # ; = , - . / `
    0xDB: 33, 0xDC: 42, 0xDD: 30, 0xDE: 39,                     # [ \ ] '
})

# What a key types, so that it is right on a non-US keyboard too.
CHAR = {ord(c): c.lower() for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}
CHAR.update({0x20: " ", 0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/", 0xC0: "`",
             0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'"})

FN_KEYS = {vk for vk in MAC if 0x70 <= vk <= 0x7B or 0x21 <= vk <= 0x28 or vk in (0x2D, 0x2E)}

# Tk names of the keys that can be picked on the Keybinds page
_NAMES = {**{f"F{i}": 0x6F + i for i in range(1, 13)}, "Escape": 0x1B, "Help": 0x2D, "Insert": 0x2D,
          "Delete": 0x2E, "Home": 0x24, "End": 0x23, "Prior": 0x21, "Next": 0x22, "Pause": 0x13, "F15": 0x13,
          **{f"KP_{i}": 0x60 + i for i in range(10)}, "KP_Multiply": 0x6A, "KP_Add": 0x6B,
          "KP_Subtract": 0x6D, "KP_Decimal": 0x6E, "KP_Divide": 0x6F}


def from_tk(keysym: str) -> Optional[int]:
    """The Windows number of a key pressed in one of our windows (Tk's own number differs on a Mac)."""
    return _NAMES.get(keysym)

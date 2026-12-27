"""Test-only focus transition, without changing input state on any desktop."""
from pathlib import Path

src = Path("race.cpp").read_text()
src = src.replace("if (active != current.active", """// Inject a different GUI-thread focus reading at the final check.
        if (getenv("RACE") && *getenv("RACE") == '5')
            current.focused = focused ? nullptr : HWND_MESSAGE;
        if (active != current.active""").replace("else if (!SendMessageW(hwnd, WM_APP", "else if (*mode != '5' && !SendMessageW(hwnd, WM_APP")
Path("race.cpp").write_text(src)
p = Path("race.cmd")
p.write_text(p.read_text().replace("(1 2 3 4)", "(1 2 3 4 5)"))
p = Path("race.mjs")
p.write_text(p.read_text().replace('"cancel"]', '"cancel", "focus"]'))

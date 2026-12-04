"""Calea unui argument de comandă, cum o înțelege shell-ul: `~` extins și, pe Windows, forma Git Bash `/c/Users/...`
citită ca `C:/Users/...` (altfel `Path(cwd, "/c/...")` păstrează discul din cwd și dă `C:/c/...`)."""
import os
import re

_DISC_MSYS = re.compile(r"^/([A-Za-z])(?:/|$)")


def expanda(x):
    x = os.path.expanduser(x)
    if os.name == "nt":
        # `/c` singur e `C:/` (rădăcina), nu `C:` (cwd-ul de pe disc); copie în invatare/hook_repetare.py:cale_msys
        x = _DISC_MSYS.sub(lambda m: m.group(1).upper() + ":/", x)
    return x

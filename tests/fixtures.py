"""Wrapper falso y desechable para los tests (no toca ningún wrapper real)."""
from pathlib import Path

USER_REG = r'''WINE REGISTRY Version 2
;; All keys relative to REGISTRY\\User\\S-1-5-21-0-0-0-1000

#arch=win64

[Software\\Wine\\DllOverrides] 1798163620
#time=1dd9412c3cb956e
"atl100"="native,builtin"
"d3d11"="builtin"

[Volatile Environment] 1798163624
#time=1dd9412c65f91ae
"USERNAME"="jugadora"
'''


def make_wrapper(base, name="SteamSikarugir", reg=USER_REG, users=("Public", "Sikarugir", "jugadora")):
    wrapper = Path(base) / (name + ".app")
    prefix = wrapper / "Contents" / "SharedSupport" / "prefix"
    for user in users:
        (prefix / "drive_c" / "users" / user).mkdir(parents=True, exist_ok=True)
    (prefix / "user.reg").write_bytes(reg.encode("latin-1"))
    macos = wrapper / "Contents" / "MacOS"
    macos.mkdir(parents=True, exist_ok=True)
    (macos / "Sikarugir").write_text("#!/bin/sh\n")
    (macos / "Sikarugir").chmod(0o755)
    return wrapper

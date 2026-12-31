"""The environment a Session's processes start with: Core's own is never read."""

import os
import pwd
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from core.config import Config

# The unit's `PATH` (deploy/robot-core.service): these under the home, then the rest.
HOME_BIN_DIRS = (".local/bin", ".npm-global/bin")
SYSTEM_PATH = "/usr/local/bin:/usr/bin:/bin"


def session_environment(config: Config, extra: Mapping[str, str]) -> dict[str, str]:
    """Build the environment a Session's processes start with.

    The user database's entry for Core's user and two constants, then
    `config.session_env`, then `extra`; a later one wins.
    """
    user = pwd.getpwuid(os.getuid())
    home_bins = (f"{user.pw_dir}/{directory}" for directory in HOME_BIN_DIRS)
    return {
        "HOME": user.pw_dir,
        "USER": user.pw_name,
        "LOGNAME": user.pw_name,
        "SHELL": user.pw_shell,
        "PATH": ":".join([*home_bins, SYSTEM_PATH]),
        "LANG": "C.UTF-8",
        **config.session_env,
        **extra,
    }

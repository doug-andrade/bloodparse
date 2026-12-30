"""The command ``bloodparse``: the program itself.

Imports nothing else of this package. Python would take several times as long to load that as the program takes to read
a short document.
"""

import os
import sys


def main() -> None:
    # as PROGRAM in _engine.py
    program = os.path.join(os.path.dirname(__file__), "engine", "bloodparse")
    os.execv(program, ["bloodparse", *sys.argv[1:]])


if __name__ == "__main__":
    main()

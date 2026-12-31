"""Marks the wheel as one for the system it is built on, with the glibc or the macOS that the program in it needs."""

import platform
import re
import subprocess
import sys
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        engine = Path(self.root, "bloodparse", "engine")
        mac = sys.platform == "darwin"
        files = [engine / name for name in ("bloodparse", "libpdfium.dylib" if mac else "libpdfium.so")]
        for file in files:
            if not file.exists():
                raise FileNotFoundError(f"{file} is missing: run scripts/build_packages.sh")
        if mac:
            commands = "".join(subprocess.check_output(["otool", "-l", file], text=True) for file in files)
            system = max(int(major) for major in re.findall(r"^ *minos (\d+)\.", commands, re.M))
            system_tag = f"macosx_{system}_0_arm64"
        else:
            glibc = max(int(minor) for file in files for minor in re.findall(rb"GLIBC_2\.(\d+)", file.read_bytes()))
            # packed relocations, which no name of a function shows: a program with them doesn't start before glibc 2.36
            if any(b"GLIBC_ABI_DT_RELR" in file.read_bytes() for file in files):
                glibc = max(glibc, 36)
            system_tag = f"manylinux_2_{glibc}_{platform.machine()}"
        build_data["pure_python"] = False
        build_data["tag"] = f"py3-none-{system_tag}"

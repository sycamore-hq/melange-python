# SPDX-License-Identifier: MIT
"""Validate every build, including sdists with cached PKG-INFO metadata."""
from pathlib import Path
import runpy

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        helper = runpy.run_path(str(Path(self.root) / 'build_version.py'))
        actual = helper['read_version']()
        if actual != self.metadata.version:
            raise SystemExit(f'build metadata version mismatch: runtime {actual}, '
                             f'metadata {self.metadata.version}')

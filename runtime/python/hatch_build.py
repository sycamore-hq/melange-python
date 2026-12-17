# SPDX-License-Identifier: MIT
"""Validate every build, including sdists with cached PKG-INFO metadata."""
from email.parser import BytesParser
from pathlib import Path
import runpy

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version, build_data):
        helper = runpy.run_path(str(Path(self.root) / 'build_version.py'))
        actual = helper['read_version']()
        cached = Path(self.root) / 'PKG-INFO'
        if cached.exists():
            raw = cached.read_bytes()
            values = BytesParser().parsebytes(raw, headersonly=True).get_all('Version', [])
            headers = raw.replace(b'\r\n', b'\n').split(b'\n\n', 1)[0].split(b'\n')
            lines = [line.partition(b':')[2] for line in headers
                     if line.partition(b':')[0].lower() == b'version']
            if values != [actual] or lines != [b' ' + actual.encode('ascii')]:
                raise SystemExit(f'build metadata version mismatch: runtime {actual}, '
                                 f'raw PKG-INFO Version headers {values!r}')
        # Hatch uses normalized version for filenames and original_version
        # verbatim in metadata/spec.py's Version header constructors.
        if actual != self.metadata.version or actual != self.metadata.original_version:
            raise SystemExit(f'build metadata version mismatch: runtime {actual}, '
                             f'metadata {self.metadata.version}, '
                             f'serialized {self.metadata.original_version}')

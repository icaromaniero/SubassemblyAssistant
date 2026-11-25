"""Bounded ZIP snapshots, safe extraction and non-overwriting publication."""
from copy import copy
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from types import MappingProxyType
from zipfile import ZipFile, BadZipFile

from .errors import EngineError


@dataclass(frozen=True)
class Limits:
    max_archive_bytes: int = 256 * 1024 * 1024
    max_members: int = 2048
    max_member_bytes: int = 64 * 1024 * 1024
    max_total_bytes: int = 256 * 1024 * 1024
    max_ratio: float = 1000


def safe_name(name):
    """Portable paths; deliberately reject names unsafe on Windows too."""
    parts = name.rstrip('/').split('/')
    if not name or '\\' in name or name.startswith('/'):
        raise EngineError(f'Unsafe member path: {name!r}')
    for part in parts:
        if (part in ('', '.', '..') or part.endswith((' ', '.'))
                or re.search(r'[<>:"|?*\x00-\x1f]', part)
                or re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?', part)):
            raise EngineError(f'Unsafe member path: {name!r}')
    return '/'.join(parts).casefold()


class Package:
    """Read-only member bytes. Metadata is kept private for lossless reuse."""

    @classmethod
    def read(cls, path, limits=None):
        limits = limits or Limits()
        source = Path(path).resolve()
        try:
            with source.open('rb') as f:
                raw = f.read(limits.max_archive_bytes + 1)
            if len(raw) > limits.max_archive_bytes:
                raise EngineError('Archive size limit exceeded')
            obj = cls()
            obj.source = source
            obj.source_sha256 = sha256(raw).hexdigest()
            obj.limits = limits
            with ZipFile(BytesIO(raw)) as z:
                infos = z.infolist()
                if len(infos) > limits.max_members:
                    raise EngineError('Member count limit exceeded')
                paths, total = {}, 0
                for info in infos:
                    safe_name(info.orig_filename)
                    key = safe_name(info.filename)
                    if key in paths:
                        raise EngineError(f'Duplicate/colliding member: {info.filename}')
                    paths[key] = info.is_dir()
                    if stat.S_ISLNK(info.external_attr >> 16):
                        raise EngineError(f'Symlink member: {info.filename}')
                    if info.flag_bits & 1:
                        raise EngineError('Encrypted members are unsupported')
                    total += info.file_size
                    if (info.file_size > limits.max_member_bytes or total > limits.max_total_bytes
                            or info.file_size / max(info.compress_size, 1) > limits.max_ratio):
                        raise EngineError(f'Decompression limit exceeded: {info.filename}')
                for key in paths:
                    parts = key.split('/')
                    for i in range(1, len(parts)):
                        parent = '/'.join(parts[:i])
                        if parent in paths and not paths[parent]:
                            raise EngineError(f'File/directory collision: {key}')
                obj._infos = tuple(copy(i) for i in infos)
                obj.comment = z.comment
                obj.entries = MappingProxyType({i.filename: z.read(i) for i in infos})
            return obj
        except (OSError, BadZipFile, RuntimeError, NotImplementedError, EOFError) as exc:
            raise EngineError(f'Cannot read PKT: {exc}') from exc

    def repack(self, output, replacements=None):
        """Preserve uncompressed member bytes. No output may already exist."""
        output = Path(output).absolute()
        replacements = dict(replacements or {})
        if output.exists() or output.is_symlink() or output.resolve() == self.source:
            raise EngineError('Output already exists or aliases the source')
        if set(replacements) - self.entries.keys():
            raise EngineError('Replacement member does not exist')
        if any(not isinstance(b, bytes) for b in replacements.values()):
            raise EngineError('Replacement payload must be bytes')
        total = sum(len(replacements.get(n, b)) for n, b in self.entries.items())
        if total > self.limits.max_total_bytes or any(
                len(b) > self.limits.max_member_bytes for b in replacements.values()):
            raise EngineError('Replacement size limit exceeded')
        temp = None
        try:
            fd, name = tempfile.mkstemp(prefix='.pkt-', suffix='.tmp', dir=output.parent)
            os.close(fd)
            temp = Path(name)
            with ZipFile(temp, 'w') as z:
                z.comment = self.comment
                for info in self._infos:
                    written = copy(info)
                    z.writestr(written, replacements.get(info.filename, self.entries[info.filename]))
                    written.external_attr = info.external_attr
            check = Package.read(temp, self.limits)
            if list(check.entries) != list(self.entries) or any(
                    check.entries[n] != replacements.get(n, b) for n, b in self.entries.items()):
                raise EngineError('Round-trip verification failed')
            # Hard-link publication is atomic and fails if output exists, unlike replace().
            os.link(temp, output)
        except OSError as exc:
            raise EngineError(f'Cannot publish PKT: {exc}') from exc
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return output

    def extract(self, output):
        """Extract into a newly created directory, never into existing content."""
        output = Path(output).absolute()
        if output.exists() or output.is_symlink():
            raise EngineError('Extraction destination already exists')
        created = False
        try:
            output.mkdir()
            created = True
            for name, data in self.entries.items():
                target = output.joinpath(*name.rstrip('/').split('/'))
                if name.endswith('/'):
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as f:
                        f.write(data)
        except OSError as exc:
            if created:
                shutil.rmtree(output)
            raise EngineError(f'Cannot extract PKT: {exc}') from exc
        return output

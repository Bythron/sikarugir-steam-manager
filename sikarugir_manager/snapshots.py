"""Puntos de control con nombre de user.reg, guardados fuera del wrapper."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

from . import core

_WATCHED = (("Avalon.Graphics", core.AVALON), ("DllOverrides", core.OVERRIDES))


@dataclass
class Snapshot:
    id: str
    name: str
    created: float
    path: Path
    while_running: bool = False

    def label(self) -> str:
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(self.created))
        note = "  (tomado con wineserver activo)" if self.while_running else ""
        return "{}  ·  {}{}".format(when, self.name, note)


class SnapshotStore:
    def __init__(self, config=None):
        self.root = Path(config or core.config_dir()) / "snapshots"

    def folder(self, wrapper: core.Wrapper) -> Path:
        digest = hashlib.sha1(str(wrapper.path).encode("utf-8")).hexdigest()[:8]
        return self.root / "{}-{}".format(wrapper.path.stem, digest)

    def create(self, wrapper: core.Wrapper, name: str, now=None, state=None) -> Snapshot:
        wrapper.require()
        content = wrapper.user_reg.read_bytes()
        if not content.startswith(b"WINE REGISTRY"):
            raise core.ManagerError("user.reg está vacío o dañado: no se guarda un snapshot inservible.")
        state = core.wine_state(wrapper) if state is None else state
        now = time.time() if now is None else now
        name = " ".join(name.split()) or "sin nombre"
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "snapshot"
        stem = "{}-{}".format(time.strftime("%Y%m%d-%H%M%S", time.localtime(now)), slug)
        core.private_dir(self.root)
        folder = core.private_dir(self.folder(wrapper))
        identifier, counter = stem, 1
        while (folder / (identifier + ".reg")).exists():
            counter += 1
            identifier = "{}-{}".format(stem, counter)
        path = folder / (identifier + ".reg")
        core.atomic_write(path, content)
        meta = {"name": name, "created": now, "while_running": state.running}
        core.atomic_write(path.with_suffix(".json"), json.dumps(meta, ensure_ascii=False).encode("utf-8"))
        return Snapshot(identifier, name, now, path, state.running)

    def list(self, wrapper: core.Wrapper) -> list:
        found = []
        for path in self.folder(wrapper).glob("*.reg"):
            try:
                meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                found.append(Snapshot(path.stem, str(meta["name"]), float(meta["created"]), path,
                                      bool(meta.get("while_running"))))
            except (OSError, ValueError, KeyError, TypeError):
                found.append(Snapshot(path.stem, path.stem, path.stat().st_mtime, path))
        return sorted(found, key=lambda s: (s.created, s.id), reverse=True)

    def diff(self, wrapper: core.Wrapper, snapshot: Snapshot) -> list:
        """Cambios «snapshot → actual» en las claves que gestiona la app."""
        old_text = snapshot.path.read_bytes().decode(core.ENCODING)
        new_text = wrapper.read_reg()
        lines = []
        for title, section in _WATCHED:
            old, new = core.section_values(old_text, section), core.section_values(new_text, section)
            for key in sorted(set(old) | set(new)):
                before, after = old.get(key), new.get(key)
                if before and after and before[1] == after[1]:
                    continue
                lines.append("{} · {}: {} → {}".format(
                    title, (after or before)[0],
                    before[1] if before else "(no estaba)",
                    after[1] if after else "(no está)",
                ))
        return lines

    def restore(self, wrapper: core.Wrapper, snapshot: Snapshot, state=None) -> bool:
        """Sustituye user.reg completo por el del snapshot; deja el actual en user.reg.bak."""
        text = snapshot.path.read_bytes().decode(core.ENCODING)
        return core.write_registry(wrapper, text, state, repair=True)

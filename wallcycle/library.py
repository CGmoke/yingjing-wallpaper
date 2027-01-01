"""Ordered, non-destructive wallpaper selection and persistent settings."""

import json
import os
import random
import tempfile
from dataclasses import dataclass, field
from pathlib import Path


def config_home():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8",
                                     delete=False) as output:
        try:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
            output.close()
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


@dataclass
class Library:
    paths: list[str] = field(default_factory=list)
    chosen: set[str] = field(default_factory=set)
    current: str = ""
    amount: int = 30
    unit: int = 0
    shuffle: bool = False
    original: dict = field(default_factory=dict)

    @property
    def seconds(self):
        return self.amount * (1, 60, 3600)[self.unit]

    @property
    def playlist(self):
        return [p for p in self.paths if p in self.chosen]

    def add(self, paths):
        # Keep a deliberately restricted selection when adding more files.
        all_selected = len(self.chosen) == len(self.paths)
        known = set(self.paths)
        new = []
        for path in paths:
            if path not in known:
                known.add(path)
                new.append(path)
        self.paths.extend(new)
        if all_selected:
            self.chosen.update(new)
        return new

    def remove(self, paths):
        removed = set(paths)
        self.paths = [p for p in self.paths if p not in removed]
        self.chosen.difference_update(removed)
        if self.current in removed:
            self.current = ""

    def set_count(self, count):
        count = max(0, min(count, len(self.paths)))
        if count < len(self.chosen):
            self.chosen = set(self.playlist[:count])
        else:
            for path in self.paths:
                if len(self.chosen) == count:
                    break
                self.chosen.add(path)

    def move(self, source, target):
        self.paths.insert(target, self.paths.pop(source))

    @classmethod
    def load(cls, path):
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("paths"), list):
            raise ValueError("无效的壁纸库")
        paths = list(dict.fromkeys(p for p in data["paths"] if isinstance(p, str)
                                   and os.path.isabs(p) and "\0" not in p))
        chosen = set(paths).intersection(data.get("chosen", paths))
        original = data.get("original", {})
        if not isinstance(original, dict) or not all(isinstance(v, str) for v in original.values()):
            original = {}
        return cls(paths, chosen, data.get("current") if data.get("current") in paths else "",
                   max(1, min(999, int(data.get("amount", 30)))),
                   max(0, min(2, int(data.get("unit", 0)))),
                   data.get("shuffle") is True, original)

    def save(self, path):
        data = dict(paths=self.paths, chosen=self.playlist, current=self.current,
                    amount=self.amount, unit=self.unit, shuffle=self.shuffle,
                    original=self.original)
        atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


class Sequence:
    """A shuffled round visits each available image once. Back retraces history."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.deck = []
        self.history = []
        self.forward = []
        self.started = False

    def step(self, choices, current, direction, shuffle):
        if not choices:
            return ""
        if current not in choices:
            self.reset()
            return random.choice(choices) if shuffle else choices[0]
        if not shuffle or len(choices) == 1:
            return choices[(choices.index(current) + direction) % len(choices)]
        if direction < 0:
            self.forward.append(current)
            if self.history:
                return self.history.pop()
            return random.choice([p for p in choices if p != current])
        self.history.append(current)
        self.history = self.history[-256:]
        if self.forward:
            return self.forward.pop()
        if not self.deck:
            self.deck = list(choices)
            if not self.started:
                self.deck.remove(current)
            random.shuffle(self.deck)
            if self.deck[-1] == current:
                self.deck[0], self.deck[-1] = self.deck[-1], self.deck[0]
            self.started = True
        return self.deck.pop()

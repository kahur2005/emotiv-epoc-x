"""Swappable sample sources. A Source yields parsed Sample objects on demand."""
from __future__ import annotations

from emotiv_reader.packet import Sample


class Source:
    """Interface: open() -> read_sample() (blocking, returns Sample or None) -> close()."""

    name = "base"

    def open(self) -> "Source":
        return self

    def read_sample(self) -> Sample | None:
        raise NotImplementedError

    def close(self) -> None:
        pass

    def __enter__(self) -> "Source":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

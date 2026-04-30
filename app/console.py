from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Console:
    use_rich: bool = False
    _rich_console: Any = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        if self.use_rich:
            try:
                from rich.console import Console as RichConsole  # type: ignore
            except ImportError:
                self.use_rich = False
            else:
                self._rich_console = RichConsole()

    def print(self, message: str) -> None:
        if self._rich_console is not None:
            self._rich_console.print(message)
        else:
            print(message)

"""Record device states whose meaning has not been established."""

import logging
from collections.abc import Callable, Container, Mapping
from typing import Final, NamedTuple

REPORT_LIMIT: Final = 10
_INT32_LIMIT: Final = 2**31
_CONTEXT: Final = (
    "device_status",
    "alarm_state",
    "filter_status",
    "heat_exchanger_temp",
)
_MISSING: Final = object()
_LOGGER = logging.getLogger(__name__)


class StatusReader(NamedTuple):
    """How an entity parses a property and the values it recognizes."""

    parse: Callable[[object], int | None]
    known: Container[int | None]


def _describe(value: object) -> str:
    """Describe a value without copying text or large numbers from the cloud."""
    if value is _MISSING:
        return "missing"
    if value is None:
        return "null"
    if type(value) is not int:
        return "non-integer"
    return str(value) if -_INT32_LIMIT <= value < _INT32_LIMIT else "out of range"


class StatusReport:
    """Log each unrecognized state once for one client."""

    def __init__(self, readers: Mapping[str, StatusReader]) -> None:
        self._readers = readers
        self._seen: set[str] = set()
        self._reported: dict[str, set[str]] = {name: set() for name in readers}

    def record(self, properties: list[object]) -> None:
        """Compare one accepted cloud snapshot with the recognized values."""
        values: dict[str, object] = {}
        for item in properties:
            if isinstance(item, dict) and item.get("name") in _CONTEXT:
                values.setdefault(item["name"], item.get("value"))
        for name, reader in self._readers.items():
            value = values.get(name, _MISSING)
            if value is _MISSING and name not in self._seen:
                continue
            self._seen.add(name)
            if not self._recognized(value, reader):
                self._report(name, _describe(value), values)

    @staticmethod
    def _recognized(value: object, reader: StatusReader) -> bool:
        if value is _MISSING:
            return False
        try:
            parsed = reader.parse(value)
        except Exception:  # noqa: BLE001 - invalid values are reported by category
            return False
        return parsed is not None and parsed in reader.known

    def _report(self, name: str, label: str, values: dict[str, object]) -> None:
        reported = self._reported[name]
        if label in reported or len(reported) >= REPORT_LIMIT:
            return
        reported.add(label)
        context = ", ".join(
            f"{key}={_describe(values.get(key, _MISSING))}" for key in _CONTEXT
        )
        _LOGGER.warning("Unrecognized DeLonghi %s: %s (%s)", name, label, context)

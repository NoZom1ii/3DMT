from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


SUPPORTED_BLOCK_COMPONENTS = {
    "Full_Impedance": frozenset({"ZXX", "ZXY", "ZYX", "ZYY"}),
    "Full_Vertical_Components": frozenset({"TX", "TY"}),
}


class DatParseError(ValueError):
    """Raised when a .dat file violates the supported parser contract."""


@dataclass(frozen=True, slots=True)
class Station:
    name: str
    latitude_deg: float
    longitude_deg: float
    local_northing_m: float
    local_easting_m: float
    local_z_m: float

    def summary(self) -> dict[str, float | str]:
        return {
            "name": self.name,
            "latitude_deg": self.latitude_deg,
            "longitude_deg": self.longitude_deg,
            "local_northing_m": self.local_northing_m,
            "local_easting_m": self.local_easting_m,
            "local_z_m": self.local_z_m,
        }


@dataclass(frozen=True, slots=True)
class DatBlock:
    data_type: str
    sign_convention: str
    units: str
    rotation_deg: float
    declared_origin_latitude_deg: float
    declared_origin_longitude_deg: float
    declared_period_count: int
    declared_station_count: int
    record_count: int
    periods_s: tuple[float, ...]
    station_names: tuple[str, ...]
    components: tuple[str, ...]

    def summary(self) -> dict[str, Any]:
        return {
            "data_type": self.data_type,
            "sign_convention": self.sign_convention,
            "units": self.units,
            "rotation_deg": self.rotation_deg,
            "declared_origin": [
                self.declared_origin_latitude_deg,
                self.declared_origin_longitude_deg,
            ],
            "period_count": len(self.periods_s),
            "station_count": len(self.station_names),
            "record_count": self.record_count,
            "components": list(self.components),
        }


@dataclass(frozen=True, slots=True)
class ModemData:
    source_path: Path
    title: str
    stations: tuple[Station, ...]
    blocks: tuple[DatBlock, ...]
    periods_s: tuple[float, ...]
    components: tuple[str, ...]
    record_count: int

    def summary(self) -> dict[str, Any]:
        latitudes = np.array([station.latitude_deg for station in self.stations])
        longitudes = np.array([station.longitude_deg for station in self.stations])
        northings = np.array([station.local_northing_m for station in self.stations])
        eastings = np.array([station.local_easting_m for station in self.stations])
        elevations = np.array([station.local_z_m for station in self.stations])
        return {
            "status": "ok",
            "source_path": str(self.source_path),
            "title": self.title,
            "station_count": len(self.stations),
            "period_count": len(self.periods_s),
            "record_count": self.record_count,
            "components": list(self.components),
            "block_count": len(self.blocks),
            "blocks": [block.summary() for block in self.blocks],
            "latitude_range_deg": [float(latitudes.min()), float(latitudes.max())],
            "longitude_range_deg": [float(longitudes.min()), float(longitudes.max())],
            "local_northing_range_m": [float(northings.min()), float(northings.max())],
            "local_easting_range_m": [float(eastings.min()), float(eastings.max())],
            "local_z_range_m": [float(elevations.min()), float(elevations.max())],
        }


class _BlockBuilder:
    def __init__(self, data_type: str) -> None:
        self.data_type = data_type
        self.headers: list[str] = []
        self.record_count = 0
        self.periods: set[float] = set()
        self.station_names: set[str] = set()
        self.components: set[str] = set()

    @property
    def header_complete(self) -> bool:
        return len(self.headers) == 5

    def add_header(self, value: str) -> None:
        if self.header_complete:
            raise DatParseError(f"unexpected block header line: {value!r}")
        self.headers.append(value)

    def add_record(self, period_s: float, station_name: str, component: str) -> None:
        if not self.header_complete:
            raise DatParseError(f"data records started before {self.data_type} header completed")
        expected = SUPPORTED_BLOCK_COMPONENTS[self.data_type]
        if component not in expected:
            raise DatParseError(
                f"component {component!r} is invalid for block {self.data_type!r}"
            )
        self.record_count += 1
        self.periods.add(period_s)
        self.station_names.add(station_name)
        self.components.add(component)

    def finish(self) -> DatBlock:
        if not self.header_complete:
            raise DatParseError(f"incomplete header for block {self.data_type!r}")
        sign_convention, units, rotation_text, origin_text, counts_text = self.headers
        try:
            rotation_deg = float(rotation_text)
            origin_values = [float(value) for value in origin_text.split()]
            count_values = [int(value) for value in counts_text.split()]
        except ValueError as error:
            raise DatParseError(f"invalid header values in block {self.data_type!r}") from error
        if len(origin_values) != 2 or len(count_values) != 2:
            raise DatParseError(f"invalid origin/count header in block {self.data_type!r}")
        if not np.all(np.isfinite([rotation_deg, *origin_values])):
            raise DatParseError(f"non-finite header values in block {self.data_type!r}")
        declared_period_count, declared_station_count = count_values
        if declared_period_count <= 0 or declared_station_count <= 0:
            raise DatParseError(f"non-positive declared counts in block {self.data_type!r}")
        if len(self.periods) != declared_period_count:
            raise DatParseError(
                f"block {self.data_type!r} declares {declared_period_count} periods "
                f"but contains {len(self.periods)}"
            )
        if len(self.station_names) != declared_station_count:
            raise DatParseError(
                f"block {self.data_type!r} declares {declared_station_count} stations "
                f"but contains {len(self.station_names)}"
            )
        return DatBlock(
            data_type=self.data_type,
            sign_convention=sign_convention,
            units=units,
            rotation_deg=rotation_deg,
            declared_origin_latitude_deg=origin_values[0],
            declared_origin_longitude_deg=origin_values[1],
            declared_period_count=declared_period_count,
            declared_station_count=declared_station_count,
            record_count=self.record_count,
            periods_s=tuple(sorted(self.periods)),
            station_names=tuple(sorted(self.station_names)),
            components=tuple(sorted(self.components)),
        )


def _parse_record(line: str, line_number: int) -> tuple[float, Station, str]:
    fields = line.split()
    if len(fields) < 11:
        raise DatParseError(f"line {line_number}: expected at least 11 fields")
    try:
        period_s = float(fields[0])
        station = Station(
            name=fields[1],
            latitude_deg=float(fields[2]),
            longitude_deg=float(fields[3]),
            local_northing_m=float(fields[4]),
            local_easting_m=float(fields[5]),
            local_z_m=float(fields[6]),
        )
        numeric_tail = np.array([float(value) for value in fields[8:]], dtype=np.float64)
    except ValueError as error:
        raise DatParseError(f"line {line_number}: invalid numeric field") from error
    component = fields[7].upper()
    numeric_values = np.array(
        [
            period_s,
            station.latitude_deg,
            station.longitude_deg,
            station.local_northing_m,
            station.local_easting_m,
            station.local_z_m,
            *numeric_tail,
        ],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(numeric_values)):
        raise DatParseError(f"line {line_number}: non-finite numeric field")
    if period_s <= 0.0:
        raise DatParseError(f"line {line_number}: period must be positive")
    if not -90.0 <= station.latitude_deg <= 90.0:
        raise DatParseError(f"line {line_number}: invalid latitude")
    if not -180.0 <= station.longitude_deg <= 180.0:
        raise DatParseError(f"line {line_number}: invalid longitude")
    return period_s, station, component


def _same_station(left: Station, right: Station) -> bool:
    return (
        left.name == right.name
        and abs(left.latitude_deg - right.latitude_deg) <= 1e-8
        and abs(left.longitude_deg - right.longitude_deg) <= 1e-8
        and abs(left.local_northing_m - right.local_northing_m) <= 1e-3
        and abs(left.local_easting_m - right.local_easting_m) <= 1e-3
        and abs(left.local_z_m - right.local_z_m) <= 1e-3
    )


def parse_dat(path: str | Path) -> ModemData:
    """Parse the confirmed two-block ModEM list-format .dat sample."""

    source_path = Path(path).expanduser().resolve()
    lines = source_path.read_text(encoding="utf-8").splitlines()
    title = next(
        (line.lstrip("# ").strip() for line in lines if line.lstrip().startswith("#")),
        "",
    )
    station_by_name: dict[str, Station] = {}
    station_order: list[str] = []
    builders: list[_BlockBuilder] = []
    current: _BlockBuilder | None = None
    all_periods: set[float] = set()
    all_components: set[str] = set()
    record_count = 0

    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith(">"):
            payload = stripped[1:].strip()
            if payload in SUPPORTED_BLOCK_COMPONENTS:
                current = _BlockBuilder(payload)
                builders.append(current)
            elif current is None:
                raise DatParseError(f"line {line_number}: block metadata before data type")
            else:
                current.add_header(payload)
            continue
        if current is None:
            raise DatParseError(f"line {line_number}: record outside a supported data block")
        period_s, station, component = _parse_record(stripped, line_number)
        previous = station_by_name.get(station.name)
        if previous is None:
            station_by_name[station.name] = station
            station_order.append(station.name)
        elif not _same_station(previous, station):
            raise DatParseError(
                f"line {line_number}: station {station.name!r} has inconsistent coordinates"
            )
        current.add_record(period_s, station.name, component)
        all_periods.add(period_s)
        all_components.add(component)
        record_count += 1

    if not builders:
        raise DatParseError("file does not contain a supported ModEM data block")
    blocks = tuple(builder.finish() for builder in builders)
    if not station_order:
        raise DatParseError("file does not contain data records")
    return ModemData(
        source_path=source_path,
        title=title,
        stations=tuple(station_by_name[name] for name in station_order),
        blocks=blocks,
        periods_s=tuple(sorted(all_periods)),
        components=tuple(sorted(all_components)),
        record_count=record_count,
    )

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from mt3d_backend.georeference import GeoreferenceError
from mt3d_backend.model_analysis import ModelAnalysisError
from mt3d_backend.pair_validation import validate_rho_dat
from mt3d_backend.parsers.dat import DatParseError, parse_dat
from mt3d_backend.parsers.rho import RhoParseError, parse_rho
from mt3d_backend.validation import XyzValidationError, validate_rho_against_xyz


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mt3d",
        description="MT 3D GIS backend validation tools",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_rho = subparsers.add_parser(
        "inspect-rho",
        help="Parse a supported .rho file and print a validated summary",
    )
    inspect_rho.add_argument("path", type=Path, help="Path to a .rho model file")

    inspect_dat = subparsers.add_parser(
        "inspect-dat",
        help="Parse a supported .dat file and print station/block metadata",
    )
    inspect_dat.add_argument("path", type=Path, help="Path to a ModEM .dat file")

    validate_xyz = subparsers.add_parser(
        "validate-rho-xyz",
        help="Compare parsed rho values with MATLAB-derived XYZ third columns",
    )
    validate_xyz.add_argument("rho_path", type=Path, help="Path to a .rho model")
    validate_xyz.add_argument("xyz_directory", type=Path, help="Directory of XYZ layers")

    validate_pair = subparsers.add_parser(
        "validate-rho-dat",
        help="Validate model/station alignment and derive a WGS84 georeference",
    )
    validate_pair.add_argument("rho_path", type=Path, help="Path to a .rho model")
    validate_pair.add_argument("dat_path", type=Path, help="Path to a ModEM .dat file")
    validate_pair.add_argument(
        "--geojson-output",
        type=Path,
        help="Optional output path for WGS84 station/core preview GeoJSON",
    )
    validate_pair.add_argument(
        "--without-layer-statistics",
        action="store_true",
        help="Omit the per-layer change table from JSON stdout",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "inspect-rho":
        try:
            model = parse_rho(args.path)
        except (OSError, RhoParseError) as error:
            print(
                json.dumps(
                    {"status": "error", "message": str(error)},
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2

        print(json.dumps(model.summary(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "inspect-dat":
        try:
            data = parse_dat(args.path)
        except (OSError, DatParseError) as error:
            print(
                json.dumps(
                    {"status": "error", "message": str(error)},
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2

        print(json.dumps(data.summary(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "validate-rho-xyz":
        try:
            model = parse_rho(args.rho_path)
            result = validate_rho_against_xyz(model, args.xyz_directory)
        except (OSError, RhoParseError, XyzValidationError) as error:
            print(
                json.dumps(
                    {"status": "error", "message": str(error)},
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2

        print(json.dumps(result.summary(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "validate-rho-dat":
        try:
            model = parse_rho(args.rho_path)
            data = parse_dat(args.dat_path)
            result = validate_rho_dat(model, data)
            summary = result.summary(
                include_layer_statistics=not args.without_layer_statistics
            )
            if args.geojson_output is not None:
                output_path = result.write_geojson(args.geojson_output)
                summary["geojson_output"] = str(output_path)
        except (
            OSError,
            DatParseError,
            GeoreferenceError,
            ModelAnalysisError,
            RhoParseError,
        ) as error:
            print(
                json.dumps(
                    {"status": "error", "message": str(error)},
                    ensure_ascii=False,
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 2

        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    return 2

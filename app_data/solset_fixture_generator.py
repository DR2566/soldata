"""
Generate JSONL seed fixtures for the `solset` model.

Each output line is one record:

    {"metadata": {...spase, snapshots, ccmm fields...}, "files": {"enabled": false}}

All enum values and vocabulary items (observatories, instruments) are spread
proportionally over the records: with 1000 records and 5 values, every value
is used 200 times (a remainder is spread one-by-one). Every field is shuffled
independently (seeded), so the spread is even but values are not correlated.

Usage
-----
    python solset_fixture_generator.py -n 1000 -s 1000 -o solset.jsonl
"""
import argparse
import json
import random
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

# --------------------------------------------------------------------------
# Vocabularies (ids only - they are what a record references)
# --------------------------------------------------------------------------
OBSERVATORIES = [
    "spase://OND/Observatory/Ondrejov",
    "spase://ASU/Observatory/Klet",
    "spase://FZU/Observatory/LomnickyStit",
    "spase://CUNI/Observatory/PanskaVes",
    "spase://ASU/Observatory/Pruhonice",
    "spase://ASU/Observatory/Upice",
    "spase://MUNI/Observatory/Brno",
    "spase://VSE/Observatory/Modra",
    "spase://SAV/Observatory/SkalnatePleso",
    "spase://SAV/Observatory/Hurbanovo",
    "spase://GFU/Observatory/Budkov",
]

INSTRUMENTS = [
    "spase://OND/Instrument/Ondrejov/HASN",
    "spase://OND/Instrument/Ondrejov/HAWave",
    "spase://OND/Instrument/Ondrejov/RS400",
    "spase://OND/Instrument/Ondrejov/RS800",
    "spase://OND/Instrument/Ondrejov/RS2000",
    "spase://OND/Instrument/Ondrejov/PZT",
    "spase://OND/Instrument/Ondrejov/D2M",
    "spase://OND/Instrument/Ondrejov/SAO",
    "spase://OND/Instrument/Ondrejov/ORFEES",
    "spase://OND/Instrument/Ondrejov/AIST",
    "spase://OND/Instrument/Ondrejov/MeteorRadar",
]

# --------------------------------------------------------------------------
# Enums from metadata.yaml
# --------------------------------------------------------------------------
MEASUREMENT_TYPES = ["ImageIntensity", "Spectrum"]
PHENOMENON_TYPES = ["SolarFlare", "ActiveRegion"]
PROCESSING_LEVELS = ["Level 0", "Level 1", "Level 2"]
KEYWORDS = ["Full Disc", "Detail"]

# NOTE: copied exactly as defined in metadata.yaml. In that file the unit enums
# look swapped (WavelengthUnit = MHz/GHz, FrequencyUnit = nm/Angstrom). If you
# fix the schema, swap these two lists.
WAVELENGTH_UNITS = ["MHz", "GHz"]  # WavelengthUnit -> used by WavelengthRange
FREQUENCY_UNITS = ["nm", "Angstrom"]  # FrequencyUnit  -> used by FrequencyRange

# SpaseWave is polymorphic (discriminator WaveQuantity): (variant, unit) pairs
WAVE_VARIANTS = ([("Wavelength", u) for u in WAVELENGTH_UNITS]
                 + [("Frequency", u) for u in FREQUENCY_UNITS])

# Plausible numeric ranges per unit (low, high)
UNIT_RANGES = {"nm": (400, 700), "Angstrom": (4000, 7000),
               "MHz": (100, 1000), "GHz": (1, 10)}

# --------------------------------------------------------------------------
# CCMM (implicit) fields, as in the original solset.yaml sample
# --------------------------------------------------------------------------
CCMM_PUBLISHER = "Czech Academy of Sciences"
CCMM_VERSION = "1.0.0"
CREATORS = [("Jan", "Novák"), ("Petra", "Svobodová"), ("Tomáš", "Dvořák"),
            ("Eva", "Černá"), ("Martin", "Procházka"), ("Lucie", "Kučerová")]

ISO = "%Y-%m-%dT%H:%M:%SZ"
MB = 1024 * 1024


def balanced(values, count, rng):
    """`count` items using `values` as evenly as possible, in random order."""
    values = list(values)
    rng.shuffle(values)  # so a remainder does not always favour the first values
    items = [values[i % len(values)] for i in range(count)]
    rng.shuffle(items)
    return items


def fmt(dt):
    return dt.strftime(ISO)


def make_wave(quantity, unit, rng):
    lo, hi = UNIT_RANGES[unit]
    span = hi - lo
    low = round(rng.uniform(lo, lo + span * 0.4), 1)
    high = round(rng.uniform(low + span * 0.2, hi), 1)
    return {
        "WaveQuantity": quantity,
        f"{quantity}Range": {"Low": low, "High": high, "Units": unit},
    }


def make_snapshots(rec_no, n, start, stop, rng):
    """Returns (snapshots, total_size_in_bytes)."""
    snapshots, total = [], 0
    for j in range(n):
        dt = start if n == 1 else start + (stop - start) * j / (n - 1)
        # helioprojective Cartesian coordinates (integers, arcsec-like)
        x1, y1 = rng.randint(-1200, 1000), rng.randint(-1200, 1000)
        x2, y2 = rng.randint(x1 + 100, 1200), rng.randint(y1 + 100, 1200)
        base = f"https://example.com/data/solset-{rec_no:06d}"
        snapshots.append({
            "datetime": fmt(dt),
            "data_url": f"{base}/file{j + 1:04d}.fits",
            "preview_url": f"{base}/preview{j + 1:04d}.png",
            "field_of_view": {
                "bottom_left": {"x": x1, "y": y1},
                "top_right": {"x": x2, "y": y2},
            },
        })
        total += rng.randint(5 * MB, 50 * MB)
    return snapshots, total


def make_record(rec_no, picks, n_snapshots, rng, vocab_as_string):
    start = (datetime(2026, 1, 1, tzinfo=timezone.utc)
             + timedelta(minutes=rng.randrange(0, 365 * 24 * 60)))
    stop = start + timedelta(hours=rng.randint(1, 6))

    quantity, unit = picks["wave"]
    given, family = CREATORS[(rec_no - 1) % len(CREATORS)]
    snapshots, total_size = make_snapshots(rec_no, n_snapshots, start, stop, rng)

    def vocab(value):  # NRP vocabulary values are {"id": ...}
        return value if vocab_as_string else {"id": value}

    metadata = {
        "spase": {
            "Observatory": vocab(picks["Observatory"]),
            "MeasurementType": picks["MeasurementType"],
            "Instrument": vocab(picks["Instrument"]),
            "PhenomenonType": picks["PhenomenonType"],
            "ProviderProcessingLevel": picks["ProviderProcessingLevel"],
            "Keyword": picks["Keyword"],
            "Parameter": {"Wave": make_wave(quantity, unit, rng)},
            "StartDate": fmt(start),
            "StopDate": fmt(stop),
        },
        "preview_movie": f"https://example.com/solset-{rec_no:06d}-preview.mp4",
        "file_count": n_snapshots,
        "total_size": total_size,
        "snapshots": snapshots,
        # ---- CCMM fields (merged into Metadata by the ccmm preset) ----
        "publication_date": stop.strftime("%Y-%m-%d"),
        "version": CCMM_VERSION,
        "title": f"Solar observations dataset {rec_no}",
        "description": {
            "en": "Daily granularity solar images from Ondřejov observatory.",
            "cs": "Solární snímky s denní granularitou z observatoře Ondřejov.",
        },
        "publisher": CCMM_PUBLISHER,
        "creators": [{
            "person_or_org": {
                "name": f"{given} {family}",
                "type": "personal",
                "given_name": given,
                "family_name": family,
            }
        }],
        "resource_type": {"id": "dataset"},
        "languages": [{"id": "eng"}, {"id": "ces"}],
    }
    return {"metadata": metadata, "files": {"enabled": False}}

def make_report(args, out, columns):
    output = []
    output.append(f"Wrote {args.count} records to {out}")
    for name, col in columns.items():
        output.append(f"  {name}: {dict(sorted(Counter(col).items(), key=str))}")

    with open("generator_report.txt", "w") as log_file:
        log_file.write("\n".join(output))

def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-n", "--count", type=int, required=True, help="number of records")
    ap.add_argument("-s", "--snapshots", type=int, required=True,
                    help="number of items in the snapshots array of every record")
    ap.add_argument("-o", "--output", default="solset.jsonl", help="output .jsonl file")
    ap.add_argument("--seed", type=int, default=42, help="random seed (reproducible output)")
    ap.add_argument("--vocab-as-string", action="store_true",
                    help='write Observatory/Instrument as plain strings instead of {"id": ...}')
    args = ap.parse_args()

    if args.count < 1:
        sys.exit("--count must be >= 1")
    if args.snapshots < 0:
        sys.exit("--snapshots must be >= 0")

    rng = random.Random(args.seed)

    # One balanced, independently shuffled column per enum / vocabulary field
    columns = {
        "Observatory": balanced(OBSERVATORIES, args.count, rng),
        "Instrument": balanced(INSTRUMENTS, args.count, rng),
        "MeasurementType": balanced(MEASUREMENT_TYPES, args.count, rng),
        "PhenomenonType": balanced(PHENOMENON_TYPES, args.count, rng),
        "ProviderProcessingLevel": balanced(PROCESSING_LEVELS, args.count, rng),
        "Keyword": balanced(KEYWORDS, args.count, rng),
        "wave": balanced(WAVE_VARIANTS, args.count, rng),
    }

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as fh:
        for i in range(args.count):
            picks = {name: col[i] for name, col in columns.items()}
            rec = make_record(i + 1, picks, args.snapshots, rng, args.vocab_as_string)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


    make_report(args, out, columns)


if __name__ == "__main__":
    main()

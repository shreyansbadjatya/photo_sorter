#!/usr/bin/env python3
import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PRIMARY_EXIF_FIELDS = [
    "DateTimeOriginal",
    "CreateDate",
    "MediaCreateDate",
    "TrackCreateDate",
]

SECONDARY_EXIF_FIELDS = [
    "FileModifyDate",
]

FILENAME_RULES = [
    {
        "name": "yyyymmdd",
        "pattern": r'(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)',
        "order": ["year", "month", "day"],
    },
    {
        "name": "yyyy-mm-dd_or_yyyy_mm_dd",
        "pattern": r'(?<!\d)(20\d{2})[-_](\d{2})[-_](\d{2})(?!\d)',
        "order": ["year", "month", "day"],
    },
    {
        "name": "ddmmyyyy",
        "pattern": r'(?<!\d)(\d{2})(\d{2})(20\d{2})(?!\d)',
        "order": ["day", "month", "year"],
    },
    {
        "name": "dd-mm-yyyy_or_dd_mm_yyyy",
        "pattern": r'(?<!\d)(\d{2})[-_](\d{2})[-_](20\d{2})(?!\d)',
        "order": ["day", "month", "year"],
    },
    {
        "name": "ddmmyyyyhhmm",
        "pattern": r'(?<!\d)(\d{2})(\d{2})(20\d{2})(\d{2})(\d{2})(?!\d)',
        "order": ["day", "month", "year", "hour", "minute"],
    },
    {
        "name": "wp_yyyymmdd_seq",
        "pattern": r'WP_(20\d{2})(\d{2})(\d{2})_\d+',
        "order": ["year", "month", "day"],
    },
]

SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".heic", ".gif", ".bmp", ".tif", ".tiff",
    ".mp4", ".mov", ".avi", ".m4v", ".3gp", ".mts", ".mpg", ".mpeg"
}


def valid_full_date(year, month, day):
    try:
        y = int(year)
        m = int(month)
        d = int(day)
        return 1900 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31
    except Exception:
        return False


def make_dt(year, month, day, hour=0, minute=0, second=0):
    try:
        return datetime(int(year), int(month), int(day), int(hour), int(minute), int(second))
    except Exception:
        return None


def unique_destination(dest_file: Path):
    if not dest_file.exists():
        return dest_file, False

    original_name = dest_file.name
    candidate = dest_file.parent / f"duplicate_{original_name}"
    if not candidate.exists():
        return candidate, True

    counter = 2
    while True:
        candidate = dest_file.parent / f"duplicate_{counter}_{original_name}"
        if not candidate.exists():
            return candidate, True
        counter += 1


def exiftool_available():
    return shutil.which("exiftool") is not None


def run_exiftool_json(file_path: str):
    try:
        output = subprocess.check_output(
            ["exiftool", "-j", file_path],
            stderr=subprocess.DEVNULL,
            text=True,
        )
        import json
        data = json.loads(output)
        return data[0] if data else {}
    except Exception:
        return {}


def parse_exif_datetime(value):
    if not value:
        return None

    m = re.search(r'(\d{4})[:\-](\d{2})[:\-](\d{2})(?:\s+(\d{2}):(\d{2}):(\d{2}))?', str(value))
    if not m:
        return None

    year, month, day, hour, minute, second = m.groups()
    return make_dt(year, month, day, hour or 0, minute or 0, second or 0)


def extract_primary_exif_date(file_path: str):
    meta = run_exiftool_json(file_path)
    if not meta:
        return None

    candidates = []
    for field in PRIMARY_EXIF_FIELDS:
        dt = parse_exif_datetime(meta.get(field))
        if dt:
            candidates.append(dt)

    if not candidates:
        return None

    return min(candidates), "exif"


def extract_secondary_exif_date(file_path: str):
    meta = run_exiftool_json(file_path)
    if not meta:
        return None

    for field in SECONDARY_EXIF_FIELDS:
        dt = parse_exif_datetime(meta.get(field))
        if dt:
            return dt, "exif-filemodify"

    return None


def extract_date_from_filename(filename: str):
    stem = Path(filename).stem

    for rule in FILENAME_RULES:
        match = re.search(rule["pattern"], stem)
        if not match:
            continue

        parts = dict(zip(rule["order"], match.groups()))
        year = parts.get("year")
        month = parts.get("month")
        day = parts.get("day", "01")
        hour = parts.get("hour", 0)
        minute = parts.get("minute", 0)

        if valid_full_date(year, month, day):
            dt = make_dt(year, month, day, hour, minute, 0)
            if dt:
                return dt, f"filename:{rule['name']}"

    return None


def extract_date_from_mtime(file_path: Path):
    try:
        dt = datetime.fromtimestamp(file_path.stat().st_mtime)
        return dt, "mtime"
    except Exception:
        return None


def choose_date(file_path: Path):
    primary_exif = extract_primary_exif_date(str(file_path))
    if primary_exif:
        return primary_exif

    filename_result = extract_date_from_filename(file_path.name)
    if filename_result:
        return filename_result

    secondary_exif = extract_secondary_exif_date(str(file_path))
    if secondary_exif:
        return secondary_exif

    mtime_result = extract_date_from_mtime(file_path)
    if mtime_result:
        return mtime_result

    return None


def should_process(file_path: Path, include_all: bool) -> bool:
    if include_all:
        return file_path.is_file()
    return file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS


def sort_photos(source_dir: str, target_dir: str, move_files: bool, dry_run: bool, include_all: bool, skip_duplicates: bool):
    source = Path(source_dir)
    target = Path(target_dir)
    undefined_dir = target / "undefined"

    if not source.exists() or not source.is_dir():
        raise ValueError(f"Source folder does not exist or is not a directory: {source}")

    target.mkdir(parents=True, exist_ok=True)
    undefined_dir.mkdir(parents=True, exist_ok=True)

    total = 0
    sorted_by_exif = 0
    sorted_by_filename = 0
    sorted_by_exif_filemodify = 0
    sorted_by_mtime = 0
    moved_to_undefined = 0
    duplicate_count = 0
    skipped = 0
    skipped_duplicates = 0

    for root, _, files in os.walk(source):
        for name in files:
            file_path = Path(root) / name

            if not should_process(file_path, include_all):
                skipped += 1
                continue

            total += 1
            result = choose_date(file_path)

            if result is not None:
                chosen_dt, source_name = result
                dest_dir = target / f"{chosen_dt.year:04d}" / f"{chosen_dt.month:02d}"
            else:
                source_name = "undefined"
                dest_dir = undefined_dir

            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_file, is_duplicate = unique_destination(dest_dir / name)

            if is_duplicate and skip_duplicates:
                skipped_duplicates += 1
                print(f"SKIP DUPLICATE: {file_path} -> {dest_file} [{source_name}]")
                continue

            if is_duplicate:
                duplicate_count += 1

            action = "MOVE" if move_files else "COPY"
            print(f"{action}: {file_path} -> {dest_file} [{source_name}]")

            if not dry_run:
                if move_files:
                    shutil.move(str(file_path), str(dest_file))
                else:
                    shutil.copy2(str(file_path), str(dest_file))

            if source_name == "exif":
                sorted_by_exif += 1
            elif source_name.startswith("filename:"):
                sorted_by_filename += 1
            elif source_name == "exif-filemodify":
                sorted_by_exif_filemodify += 1
            elif source_name == "mtime":
                sorted_by_mtime += 1
            else:
                moved_to_undefined += 1

    print("\nSummary")
    print(f"Processed: {total}")
    print(f"Sorted by EXIF capture/create date: {sorted_by_exif}")
    print(f"Sorted by filename: {sorted_by_filename}")
    print(f"Sorted by EXIF file modify date: {sorted_by_exif_filemodify}")
    print(f"Sorted by filesystem modified time: {sorted_by_mtime}")
    print(f"Moved to undefined: {moved_to_undefined}")
    print(f"Duplicates renamed: {duplicate_count}")
    print(f"Duplicates skipped: {skipped_duplicates}")
    print(f"Skipped: {skipped}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Sort photos/videos using EXIF capture/create date first, then filename, then EXIF file modify date, then filesystem modified time."
    )
    parser.add_argument("source_dir", help="Folder containing unsorted files")
    parser.add_argument("target_dir", help="Folder where sorted files should be placed")
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Copy files instead of moving them"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would happen without moving/copying files"
    )
    parser.add_argument(
        "--include-all",
        action="store_true",
        help="Process all file types instead of common photo/video extensions only"
    )
    parser.add_argument(
        "--skip-duplicates",
        action="store_true",
        help="Do not create duplicate_ files; skip those files instead"
    )

    args = parser.parse_args()

    if not exiftool_available():
        print("WARNING: exiftool is not installed or not in PATH.")
        print("The script will still work, using filename and filesystem modified time.\n")

    try:
        sort_photos(
            source_dir=args.source_dir,
            target_dir=args.target_dir,
            move_files=not args.copy,
            dry_run=args.dry_run,
            include_all=args.include_all,
            skip_duplicates=args.skip_duplicates,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

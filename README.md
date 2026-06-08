# Photo Sorter

Photo Sorter is a small Python command-line tool for organizing photos and videos into `YYYY/MM` folders using the best date it can find from metadata, filenames, or file timestamps.

## What it does

For each file, the script tries these date sources in order:

1. EXIF capture/create date
2. Filename-based date patterns
3. EXIF file modify date
4. Filesystem modified time
5. `undefined/` when no usable date is found

This makes it useful for messy recovery folders, mixed photo/video dumps, and older backups where metadata is incomplete.

## Features

- Sort files into `year/month` folders
- Move files by default, or copy with `--copy`
- Preview actions with `--dry-run`
- Optionally process all file types with `--include-all`
- Rename duplicate destinations automatically
- Skip duplicates instead with `--skip-duplicates`
- Use `exiftool` when available for better results

## Repository structure

```text
photo_sorter/
├── .gitignore
├── LICENSE
├── README.md
├── pyproject.toml
└── src/
    └── photo_sorter/
        ├── __init__.py
        └── sort_photos.py
```

## Requirements

- Python 3.8 or newer
- Optional: `exiftool`

Install `exiftool` on Ubuntu/Debian:

```bash
sudo apt install libimage-exiftool-perl
```

## Quick start

Clone the repository:

```bash
git clone https://github.com/<your-username>/photo-sorter.git
cd photo-sorter
```

Run directly:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target
```

Or install locally:

```bash
pip install .
photo-sorter /path/to/source /path/to/target
```

## Usage

Basic usage:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target
```

Copy instead of move:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target --copy
```

Dry run:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target --dry-run
```

Include all file types:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target --include-all
```

Skip duplicates instead of renaming:

```bash
python3 src/photo_sorter/sort_photos.py /path/to/source /path/to/target --skip-duplicates
```

## Output layout

Sorted files are placed into:

```text
TARGET/YYYY/MM/
```

If no usable date can be found, they are placed into:

```text
TARGET/undefined/
```

## Recommended workflow

1. Start with `--dry-run`
2. Check how duplicates are handled
3. Use `--copy` first for important archives
4. Switch to move mode only after reviewing results

## Possible future improvements

- Automated tests for filename parsing rules
- Sample input/output examples
- GitHub Actions for linting and tests
- Optional recursive ignore patterns
- Better duplicate detection by checksum

## License

MIT

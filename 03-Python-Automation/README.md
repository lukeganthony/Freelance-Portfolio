# File Organiser (Python portfolio project)

Sorts a folder of mixed files into folders by type, **by copying them**. Your originals are
never deleted, moved, renamed or changed. All sample files are fictional.

![Before and after](screenshots/3_before_and_after.png)

## Setup

1. Install Python 3.8 or newer from python.org.
2. Open a terminal (PowerShell on Windows) in this folder.

The organiser and its tests need no extra packages. Only `make_screenshots.py` needs Pillow.

## Use it

On Windows type `py`; on macOS or Linux type `python3`.

```
py organise_files.py sample_files organised --dry-run    # 1. preview, writes nothing
py organise_files.py sample_files organised              # 2. copy the files
```

To use your own folder, replace `sample_files` with its path, in quotes if it has spaces.
The destination must be a separate folder, not inside the source (or the other way round).
You need enough free space for a second copy of your files.

## What you get

```
organised/
    Documents/  Images/  Spreadsheets/  Code/  ...
    _reports/report_YYYYMMDD_HHMMSS.csv
```

The report has one row per file: where it came from, where it went, its extension,
whether its name is used more than once, whether an earlier file had the same contents,
and its status:

| Status | Meaning |
|---|---|
| copied | Copied and checked against the original |
| would copy | Dry run only |
| skipped | Already in the destination, or a shortcut that was not followed |
| failed | Not copied; see the `details` column |

A file name starting with `=`, `+`, `-` or `@` gets a leading `'` in the report, so a
spreadsheet does not run it as a formula.

## How files are kept safe

- Existing files are never overwritten. A clash becomes `report (2).txt`.
- Each copy is compared with its original. A bad or half-finished copy is removed
  (only the new copy, never the original).
- One failed file does not stop the others.
- Running it again skips files already copied.
- Shortcuts (symlinks) are not followed.

## Errors

| You see | What to do |
|---|---|
| `Source folder not found` | Check the path and quotes |
| `must be separate folders` | Choose a destination outside the source |
| `[FAILED]` on a file | Read the reason, close any program using the file, run again |

Exit codes: `0` success, `1` some files failed, `2` could not start, `130` stopped with Ctrl+C.

## Change the categories

Edit `CATEGORIES` near the top of `organise_files.py`.

## Sample files and tests

```
py make_sample_files.py                   # restores any missing sample files
py -m unittest discover -s tests -v       # runs the tests
```

`song.mp3` and `backup.zip` are text placeholders, not real audio or archives.

## Limits

- Files are sorted by extension, not by inspecting their contents.
- Folder structure is flattened inside each category; the report records where each came from.
- Tested on Linux only. Not yet run on Windows or macOS.

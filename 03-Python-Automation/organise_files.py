"""File organiser: copies files into folders by type. Your originals are never touched.

    python organise_files.py sample_files organised --dry-run    # preview only
    python organise_files.py sample_files organised              # do it
"""
import argparse
import csv
import hashlib
import os
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

# Folder name -> extensions that belong in it. Edit this to suit your own files.
CATEGORIES = {
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".rtf", ".odt", ".pptx"},
    "Spreadsheets": {".csv", ".xls", ".xlsx", ".ods"},
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp"},
    "Audio": {".mp3", ".wav", ".flac", ".m4a"},
    "Video": {".mp4", ".mov", ".avi", ".mkv"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code": {".py", ".js", ".html", ".css", ".json", ".ps1"},
}
REPORT_COLUMNS = ["source", "destination", "extension", "category", "status",
                  "duplicate_name", "same_content_as", "details"]


def category_for(path):
    """Return the folder name for a file, based on its extension (case ignored)."""
    extension = path.suffix.lower()
    if not extension:
        return "No extension"
    for folder, extensions in CATEGORIES.items():
        if extension in extensions:
            return folder
    return "Other"


def file_hash(path):
    """A fingerprint of the file's contents. Equal fingerprints mean equal contents."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_files(source):
    """Return (files, problems). Shortcuts (symlinks) are reported, not followed."""
    files, problems = [], []

    def unreadable(error):
        problems.append((Path(error.filename), "failed", f"Could not open folder: {error.strerror}"))

    for folder, subfolders, names in os.walk(source, onerror=unreadable):
        subfolders.sort()
        for name in subfolders:
            if (Path(folder) / name).is_symlink():
                problems.append((Path(folder) / name, "skipped", "Linked folder not followed"))
        for name in sorted(names):
            path = Path(folder) / name
            if path.is_symlink():
                problems.append((path, "skipped", "Shortcut (symlink) not followed"))
            elif not path.is_file():
                problems.append((path, "skipped", "Not a regular file"))
            else:
                files.append(path)
    return files, problems


def numbered_names(name):
    """report.txt, report (2).txt, report (3).txt, ..."""
    yield name
    stem, suffix = Path(name).stem, Path(name).suffix
    number = 2
    while True:
        yield f"{stem} ({number}){suffix}"
        number += 1


def choose_target(folder, name, fingerprint, claimed):
    """Pick a destination that will not overwrite anything.

    Returns (path, already_there). Names are compared ignoring case, as Windows does.
    """
    for candidate in numbered_names(name):
        target = folder / candidate
        key = str(target).casefold()
        if key in claimed:
            continue
        if target.exists() or target.is_symlink():
            if target.is_file() and not target.is_symlink() and file_hash(target) == fingerprint:
                claimed.add(key)
                return target, True
            continue
        claimed.add(key)
        return target, False


def safe_copy(source, target, fingerprint):
    """Copy without ever overwriting, then check the copy. Remove only our own bad copy."""
    target.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with open(source, "rb") as reader, open(target, "xb") as writer:  # "x" = must be new
            created = True
            shutil.copyfileobj(reader, writer)
        if file_hash(target) != fingerprint:
            raise OSError("Copy does not match the original")
    except BaseException:  # includes Ctrl+C, so no half-written files are left behind
        if created:
            target.unlink(missing_ok=True)
        raise
    try:
        shutil.copystat(source, target)  # keep the modified date where the system allows it
    except OSError:
        pass


def csv_safe(value):
    """Stop a spreadsheet treating an odd file name as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@")) else value


def open_report(destination):
    """Create a new report file. Earlier reports are never overwritten."""
    folder = destination / "_reports"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for name in numbered_names(f"report_{stamp}.csv"):
        try:
            return open(folder / name, "x", newline="", encoding="utf-8-sig", errors="replace")
        except FileExistsError:
            continue


def organise(source, destination, dry_run=False, out=print):
    """Organise `source` into `destination`. Returns (rows, report_path)."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if not source.is_dir():
        raise ValueError(f"Source folder not found: {source}")
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError("Source and destination must be separate folders, neither inside the other.")
    if destination.exists() and not destination.is_dir():
        raise ValueError(f"Destination is a file, not a folder: {destination}")

    files, problems = find_files(source)
    name_counts = Counter(path.name.casefold() for path in files)
    claimed, first_with_content, rows = set(), {}, []

    report = None if dry_run else open_report(destination)  # if this fails, nothing is copied
    try:
        if report:
            writer = csv.DictWriter(report, fieldnames=REPORT_COLUMNS)
            writer.writeheader()

        def record(**values):
            row = {column: values.get(column, "") for column in REPORT_COLUMNS}
            rows.append(row)
            if report:  # written one at a time, so an interrupted run still has a record
                writer.writerow({key: csv_safe(value) for key, value in row.items()})
                report.flush()
            arrow = f" -> {row['destination']}" if row["destination"] else ""
            note = f"  ({row['details']})" if row["details"] else ""
            out(f"[{row['status'].upper():^13}] {row['source']}{arrow}{note}")

        for path, status, details in problems:
            record(source=os.path.relpath(path, source), status=status, details=details)

        for path in files:
            relative = path.relative_to(source).as_posix()
            category = category_for(path)
            row = {"source": relative, "extension": path.suffix.lower(), "category": category,
                   "duplicate_name": "yes" if name_counts[path.name.casefold()] > 1 else "no"}
            try:
                fingerprint = file_hash(path)
                row["same_content_as"] = first_with_content.get(fingerprint, "")
                first_with_content.setdefault(fingerprint, relative)
                folder = destination / category
                if folder.is_symlink():
                    raise OSError(f"{category} in the destination is a link; refusing to write through it")
                if folder.exists() and not folder.is_dir():
                    raise OSError(f"A file called '{category}' is where a folder needs to go. Rename it and run again")
                target, already_there = choose_target(folder, path.name, fingerprint, claimed)
                row["destination"] = target.relative_to(destination).as_posix()
                if target.name != path.name:
                    row["details"] = "Renamed to avoid overwriting"
                if already_there:
                    row["status"], row["details"] = "skipped", "Identical copy already there"
                elif dry_run:
                    row["status"] = "would copy"
                else:
                    safe_copy(path, target, fingerprint)
                    row["status"] = "copied"
            except OSError as error:  # one bad file must not stop the rest
                row["status"], row["details"] = "failed", str(error)
            record(**row)
    finally:
        if report:
            report.close()
    return rows, Path(report.name) if report else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Copy files into folders by type. Originals are never changed.")
    parser.add_argument("source", help="folder containing the files to organise")
    parser.add_argument("destination", help="separate folder for the organised copies")
    parser.add_argument("--dry-run", action="store_true", help="show what would happen; write nothing")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # odd characters must not crash the Windows console
    try:
        rows, report = organise(args.source, args.destination, args.dry_run)
    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped. Originals are unchanged; run again to finish.", file=sys.stderr)
        return 130

    counts = Counter(row["status"] for row in rows)
    print("\nSummary: " + (", ".join(f"{n} {status}" for status, n in sorted(counts.items())) or "no files found"))
    if args.dry_run:
        print("Dry run: nothing was written.")
    else:
        print(f"Report: {report}")
    return 1 if counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())

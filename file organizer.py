#!/usr/bin/env python3
"""Safely organize files in one directory by extension (non-recursive by default)."""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

CATEGORIES: dict[str, set[str]] = {
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".tex", ".xls", ".xlsx", ".ods", ".csv", ".ppt", ".pptx", ".odp"},
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".svg", ".ico", ".raw"},
    "Videos": {".mp4", ".m4v", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm", ".mpeg", ".mpg", ".3gp"},
    "Archives": {".zip", ".7z", ".rar", ".tar", ".gz", ".bz2", ".xz", ".tgz", ".iso"},
    "Code": {".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".h", ".cpp", ".cc", ".cs", ".go", ".rs", ".php", ".rb", ".swift", ".kt", ".html", ".htm", ".css", ".scss", ".json", ".xml", ".yaml", ".yml", ".toml", ".sql", ".sh", ".ps1"},
}


def category_for(path: Path) -> str:
    extension = path.suffix.lower()
    return next((name for name, extensions in CATEGORIES.items() if extension in extensions), "Other")


def collision_safe_path(destination: Path) -> Path:
    """Return destination if free, otherwise append a numbered suffix without overwriting."""
    if not destination.exists():
        return destination
    stem, suffix = destination.stem, destination.suffix
    number = 1
    while True:
        candidate = destination.with_name(f"{stem} ({number}){suffix}")
        if not candidate.exists():
            return candidate
        number += 1


def organize(folder: Path, *, apply: bool, recursive: bool = False) -> tuple[int, int]:
    """Organize files; return (moved-or-planned, errors)."""
    if not folder.exists() or not folder.is_dir():
        raise ValueError(f"Not a directory: {folder}")
    logger = logging.getLogger("organizer")
    files = folder.rglob("*") if recursive else folder.iterdir()
    candidates = sorted((p for p in files if p.is_file() and not p.is_symlink()), key=lambda p: str(p).casefold())
    count = errors = 0
    for source in candidates:
        try:
            category = category_for(source)
            target_dir = source.parent / category if recursive else folder / category
            # Do not move a file already in its destination category.
            if source.parent.resolve() == target_dir.resolve():
                continue
            target = collision_safe_path(target_dir / source.name)
            if apply:
                target_dir.mkdir(exist_ok=True)
                # Recheck immediately before moving to avoid replacing a file created since planning.
                target = collision_safe_path(target_dir / source.name)
                shutil.move(str(source), str(target))
                logger.info("Moved %s -> %s", source, target)
            else:
                logger.info("Would move %s -> %s", source, target)
            count += 1
        except (PermissionError, OSError) as exc:
            errors += 1
            logger.error("Could not organize %s: %s", source, exc)
    return count, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sort files into extension-based category folders.")
    parser.add_argument("folder", nargs="?", default=str(Path.home() / "Downloads"), help="Folder to organize (default: ~/Downloads)")
    parser.add_argument("--apply", action="store_true", help="Perform moves. Without this flag, show a dry run.")
    parser.add_argument("--recursive", action="store_true", help="Also process nested directories (default: top-level only).")
    parser.add_argument("--log-file", help="Append detailed logs to this file.")
    args = parser.parse_args(argv)
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if args.log_file:
        try:
            handlers.append(logging.FileHandler(args.log_file, encoding="utf-8"))
        except OSError as exc:
            print(f"Cannot open log file: {exc}", file=sys.stderr)
            return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers, force=True)
    try:
        count, errors = organize(Path(args.folder).expanduser().resolve(), apply=args.apply, recursive=args.recursive)
    except (ValueError, OSError) as exc:
        logging.error("%s", exc)
        return 2
    verb = "Moved" if args.apply else "Would move"
    logging.info("%s %d file(s); %d error(s).", verb, count, errors)
    if not args.apply:
        logging.info("Dry run only. Add --apply to perform these moves.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

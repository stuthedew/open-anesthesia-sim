"""Write a user's file to disk atomically: the steps that every such store shares.

Two stores keep a file in the user's data directory: the Workspaces
(`layout/store.py`) and the preferences (`app/preferences.py`). Both write a
file the same way. They write the whole text to a temporary file beside the
target and `fsync` it, replace the target with `os.replace`, and then make a
best effort to `fsync` the directory. `layout/store.py` gives the reasons for
each step (`PL-SSQW`).

This module holds the steps that the two stores share, so that they write and
flush a file the same way (`PL-93B3`). `contents_if_present` reads the file.
Before a save, `would_overwrite_a_change` says whether something else has
changed it since, and `changed_file_refusal` words the refusal (`PL-MTBY`).
`write_synced` writes and `fsync`s the temporary file, `sync_directory_quietly`
flushes the directory, and `remove_quietly` removes the temporary file after a
failed save. Each store calls `os.replace` itself. The Workspaces store copies
its previous generation between the write and the replace, and reports a failure
at each step by name, so a change to how the file is replaced is made in both
stores (`PL-PKP4`).

**What is not covered.** The file is not locked, so nothing separates two
copies of the application whose saves fall within the same few milliseconds.
Both can pass the check, and both write the same temporary file, so the file
then holds one copy's document and the other copy's save is lost. One person
works in both windows, so two saves that close together are not expected, and
Qt's `QLockFile` is not used because `layout/` imports no Qt.

Nothing here imports Qt or chooses a directory. Each store takes its directory
from its caller.
"""

from __future__ import annotations

import os
from pathlib import Path

__all__ = [
    "changed_file_refusal",
    "contents_if_present",
    "remove_quietly",
    "sync_directory_quietly",
    "would_overwrite_a_change",
    "write_synced",
]


def contents_if_present(path: Path) -> bytes | None:
    """Return the file's contents, or `None` where there is no file.

    Raises:
        OSError: there is a file, and it could not be read. Or a file stands
            where one of the path's directories should be.
    """

    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def would_overwrite_a_change(path: Path, last_seen: bytes | None, to_write: bytes) -> bool:
    """Whether writing `to_write` to `path` would lose something its store has never seen.

    A second open copy of the application may have saved the file since, or a
    newer version may have written it. Saving over it would lose that work with
    nothing said (`PL-MTBY`). Two files hold no work to lose: one that has been
    removed since, and one that already holds exactly `to_write`, which two
    copies that convert the same older file would both write.

    Args:
        path: The store's file.
        last_seen: What the store last read from the file or wrote to it, or
            `None` where it found no file.
        to_write: What the store is about to write.

    Raises:
        OSError: there is a file, and it could not be read.
    """

    now = contents_if_present(path)

    return now is not None and now != last_seen and now != to_write


def changed_file_refusal(path: Path, again: str) -> str:
    """Return what the user is told when a save would lose a change made to the file since.

    It gives both ways out: taking the file as it is, and keeping what this
    window holds. It names a newer version of the application as well as
    another copy, because this version cannot use a file that a newer one
    saved, so a restart of this version would not bring that file back.

    Args:
        path: The store's file.
        again: What the user does to save once the file is out of the way, such
            as "save again". It has to be something that the window always
            offers. A removed price, for one, cannot be removed again.
    """

    return (
        f"{path} has changed since the application last read or saved it, and saving now would "
        "lose that change. Another open copy of the application, or a newer version of it, may "
        "have made it. To use the file as it is now, restart the application, or open the newer "
        "version if that is what saved it. To keep what this window has instead, move the file "
        f"out of its folder, then {again}"
    )


def write_synced(path: Path, text: str) -> None:
    """Write `text` to `path` and `fsync` it, so it is on the disk before anything points at it."""

    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def sync_directory_quietly(directory: Path) -> None:
    """Flush the directory's own entries where the platform lets a directory be opened.

    This is a best effort. The file is already on the disk and the directory
    already names it, so a filesystem that refuses to `fsync` a directory has
    not failed the save.
    """

    flag = getattr(os, "O_DIRECTORY", None)

    if flag is None:
        return

    try:
        descriptor = os.open(directory, os.O_RDONLY | flag)
    except OSError:
        return

    try:
        os.fsync(descriptor)
    except OSError:
        return
    finally:
        os.close(descriptor)


def remove_quietly(path: Path) -> None:
    """Remove `path` if it can be removed, and do nothing if it cannot.

    A store calls this to clear a temporary file after a failed save. The save
    has already failed and says why, so a second error here would only hide
    the first.
    """

    try:
        path.unlink()
    except OSError:
        return

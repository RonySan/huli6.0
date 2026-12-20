"""Cópia consistente com a HULI em uso. Inclui a tabela de consumo."""

import argparse
import os
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from dotenv import load_dotenv


def snapshot(source, directory, keep=14):
    if not source.is_file() or keep < 1:
        raise ValueError("Confira o banco de origem e a retenção mínima de uma cópia.")
    directory.mkdir(exist_ok=True, parents=True)
    date = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    target = directory / f"huli-{date}.sqlite3"
    with NamedTemporaryFile(dir=directory, delete=False) as fh:
        tmp = Path(fh.name)
    try:
        uri = source.resolve().as_uri() + "?mode=ro"
        with (
            closing(sqlite3.connect(uri, uri=True)) as src,
            closing(sqlite3.connect(tmp)) as dest,
        ):
            src.backup(dest, pages=128)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Cópia inconsistente. Confira o disco de destino.")
            dest.execute("PRAGMA journal_mode=DELETE")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    for old in sorted(directory.glob("huli-????????T????????????Z.sqlite3"), reverse=True)[keep:]:
        old.unlink()
    return target


if __name__ == "__main__":
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--manter", type=int, default=14)
    args = parser.parse_args()
    print(snapshot(Path(os.getenv("HULI_DB", "data/huli.sqlite3")), args.destino, args.manter))

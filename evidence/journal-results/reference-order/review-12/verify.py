"""Check the release from aggregate inputs, without writing to the original files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import shutil

import duckdb

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_files():
    for line in (ROOT / 'review.sha256').read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ', 1)
        if expected != digest(ROOT / name):
            raise ValueError(f'Checksum failed for {name}')


def run_sql(folder, script):
    os.chdir(folder)
    with duckdb.connect() as db:
        db.execute("SET threads=2; SET memory_limit='4GB'")
        db.execute(Path(script).read_text(encoding='utf-8'))
    print(f'Passed {folder.name}/{script}')


def check_summaries(copy):
    shutil.copytree(ROOT / 'placebo', copy / 'review-12/pooled')
    shutil.copytree(ROOT.parent / 'results/matching', copy / 'results/matching')
    run_sql(copy / 'review-12/pooled', 'summary.sql')
    if digest(Path('summary.csv')) != digest(ROOT / 'placebo/summary.csv'):
        raise ValueError('Placebo summary differs from the seed counts')


def check_release():
    verify_files()
    run_sql(ROOT.parent, 'verify.sql')
    for section in ('bch', 'histories', 'sensitivity'):
        run_sql(ROOT / section, 'verify.sql')


if __name__ == '__main__':
    initial = Path.cwd()
    check_release()
    with TemporaryDirectory() as scratch:
        try:
            check_summaries(Path(scratch))
        finally:
            os.chdir(initial)
    print('All public checks passed')

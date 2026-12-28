"""Record an accepted solution on its practice branch."""

import argparse
import json
import re
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

TRACKS = {
    'dsa': ('DSA', 'blind75'),
    'sql': ('SQL', 'sql50'),
    'data-engineering': ('Data Engineering', 'data-engineering'),
}
LOG_DIR = 'practice-log'


def today_ist():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def iso_date(value):
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError('use a date in YYYY-MM-DD format')
    return parsed


def git(root, *args):
    result = subprocess.run(
        ['git', '-C', str(root), *args], capture_output=True, check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode('utf-8', errors='replace').strip())
    return result.stdout.decode('utf-8')


def validate(entry, track):
    fields = ('date', 'track', 'problem_id', 'title', 'problem_url', 'solution_path')
    if not isinstance(entry, dict) or set(entry) != set(fields) or any(
        not isinstance(entry[field], str) or not entry[field].strip()
        or any(ord(character) < 32 for character in entry[field])
        for field in fields
    ):
        raise ValueError('invalid or missing practice log fields')
    iso_date(entry['date'])
    if entry['track'] != track:
        raise ValueError(f'expected track {track}')
    pattern = r'[0-9]+|DE-[0-9]+' if track == 'data-engineering' else r'[0-9]+'
    if not re.fullmatch(pattern, entry['problem_id']):
        raise ValueError(f'invalid problem ID for {track}: {entry["problem_id"]}')
    url = urlsplit(entry['problem_url'])
    if url.scheme not in ('http', 'https') or not url.hostname or any(
        character.isspace() for character in entry['problem_url']
    ):
        raise ValueError('problem URL must be an HTTP or HTTPS URL')
    solution = PurePosixPath(entry['solution_path'])
    if solution.is_absolute() or '..' in solution.parts or '\\' in entry['solution_path']:
        raise ValueError('solution path must be relative to the repository')


def log_path(entry):
    return f'{LOG_DIR}/{entry["date"]}/{entry["problem_id"]}.json'


def write_if_changed(path, content):
    if path.exists() and path.read_bytes() == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix='.calendar-', delete=False) as output:
        temporary = Path(output.name)
        output.write(content)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', choices=TRACKS)
    parser.add_argument('problem_id', help='platform number or a Data Engineering ID such as DE-001')
    parser.add_argument('title')
    parser.add_argument('problem_url')
    parser.add_argument('solution_path', type=Path, help='path from your current directory')
    parser.add_argument('--date', default=today_ist().isoformat(), help='practice date in IST (YYYY-MM-DD)')
    args = parser.parse_args()
    try:
        root = Path(git(Path.cwd(), 'rev-parse', '--show-toplevel').strip()).resolve()
        branch = TRACKS[args.track][1]
        if git(root, 'branch', '--show-current').strip() != branch:
            raise ValueError(f'switch to {branch} before logging this track')
        path = args.solution_path.resolve(strict=True)
        if not path.is_file():
            raise ValueError('solution path must point to a file')
        problem_id = args.problem_id.strip().upper()
        if re.fullmatch(r'[0-9]+', problem_id):
            problem_id = problem_id.lstrip('0') or '0'
        entry = dict(
            date=args.date, track=args.track, problem_id=problem_id,
            title=args.title.strip(), problem_url=args.problem_url.strip(),
            solution_path=path.relative_to(root).as_posix(),
        )
        validate(entry, args.track)
        destination = log_path(entry)
        content = json.dumps(entry, ensure_ascii=False, indent=2) + '\n'
        changed = write_if_changed(root / destination, content.encode('utf-8'))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f'{"Recorded" if changed else "Already recorded"} {destination}')


if __name__ == '__main__':
    main()

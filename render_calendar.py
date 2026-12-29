"""Generate repository and practice-branch calendars from committed logs."""

import argparse
import calendar
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from log_solution import LOG_DIR, TRACKS, git, iso_date, log_path, today_ist, validate, write_if_changed

YEAR = 2027
ARCHIVE_START = date(2026, 12, 1)
FIRST_DAY = date(2026, 12, 15)
LAST_DAY = date(YEAR, 12, 31)
START = '<!-- BEGIN GENERATED CALENDARS -->'
END = '<!-- END GENERATED CALENDARS -->'
DEFAULT_REPOSITORY = 'TanishkaParekh/CalendarCoding27'
DOTS = ('🔵', '🟡', '🟢', '🟢')


def read_entries(root, ref_prefix, through):
    entries = defaultdict(lambda: defaultdict(list))
    for track, (_, branch) in TRACKS.items():
        commit = git(root, 'rev-parse', '--verify', f'{ref_prefix}{branch}^{{commit}}').strip()
        files = set(git(root, 'ls-tree', '-r', '--name-only', '-z', commit).split('\0'))
        for path in sorted(files):
            if not path.startswith((f'{LOG_DIR}/{ARCHIVE_START:%Y-%m}-', f'{LOG_DIR}/{YEAR}-')) or not path.endswith('.json'):
                continue
            try:
                entry = json.loads(git(root, 'show', f'{commit}:{path}'))
                validate(entry, track)
                if log_path(entry) != path:
                    raise ValueError('date and problem ID must match the log filename')
                day = iso_date(entry['date'])
                if not ARCHIVE_START <= day <= through:
                    continue
                for solution in [entry['solution_path'], *entry.get('variants', [])]:
                    if solution not in files:
                        raise ValueError(f'solution missing from {branch}: {solution}')
            except ValueError as error:
                raise ValueError(f'{branch}/{path}: {error}') from error
            entries[day][track].append(entry)
    for tracks in entries.values():
        for problems in tracks.values():
            problems.sort(key=lambda item: (not item['problem_id'].isdigit(), len(item['problem_id']), item['problem_id']))
    return entries


def solution_url(repository, track, path, *, folder=False):
    route = 'tree' if folder else 'blob'
    target = str(PurePosixPath(path).parent) if folder else path
    return f'https://github.com/{repository}/{route}/{TRACKS[track][1]}/{quote(target)}'


def day_cell(repository, day, day_entries, through, track):
    number = f'**{day.day}**'
    dot = DOTS[len(day_entries)]
    if track is None:
        indicator = f'[{dot}](daily/{day.isoformat()}.md)' if day <= through else dot
        return f'{number} {indicator}'

    problems = day_entries.get(track, [])
    if not problems:
        return f'{number} {dot}'
    links = []
    for index, entry in enumerate(problems, start=1):
        data_engineering = track == 'data-engineering'
        label = (f'Work {index}' if len(problems) > 1 else 'Work') if data_engineering else entry['problem_id']
        url = solution_url(repository, track, entry['solution_path'], folder=data_engineering)
        label = f'{dot} {label}' if index == 1 else label
        links.append(f'[{label}]({url})')
    return f'{number} ' + '<br>'.join(links)


def render_calendars(repository, entries, through, track=None):
    lines = ['## Practice Calendar', '']
    last_month = max(2, through.month) if through.year == YEAR else 2
    months = [(2026, 12), *((YEAR, month) for month in range(1, last_month + 1))]
    active = max((through.year, through.month), months[0])
    for year, month in months:
        title = f'{calendar.month_name[month]} {year}'
        disclosure = '<details open>' if (year, month) == active else '<details>'
        lines.extend([
            disclosure, f'<summary>{title}</summary>', '',
            '| Sunday | Monday | Tuesday | Wednesday | Thursday | Friday | Saturday |',
            '| --- | --- | --- | --- | --- | --- | --- |',
        ])
        for week in calendar.Calendar(calendar.SUNDAY).monthdatescalendar(year, month):
            cells = [
                day_cell(repository, day, entries.get(day, {}), through, track)
                if day.month == month and day >= FIRST_DAY else ''
                for day in week
            ]
            if any(cells):
                lines.append('| ' + ' | '.join(cells) + ' |')
        lines.extend(['', '</details>', ''])
    lines.extend(['🔵 0 tracks completed · 🟡 1 track completed · 🟢 2 or 3 tracks completed', ''])
    return '\n'.join(lines)


def render_day(repository, day, tracks):
    lines = [f'# {day.isoformat()}', '']
    if not tracks:
        return '\n'.join(lines + ['No problems logged', ''])
    for track, (label, _) in TRACKS.items():
        if track not in tracks:
            continue
        lines.extend([f'## {label}', ''])
        for entry in tracks[track]:
            title = re.sub(r'([\\`*_{}\[\]<>|~!&])', r'\\\1', entry['title'])
            problem = quote(entry['problem_url'], safe=':/?#@!$&\'*,;=%+[]')
            solution = solution_url(repository, track, entry['solution_path'], folder=track == 'data-engineering')
            label = 'Work' if track == 'data-engineering' else 'Solution'
            links = [f'[{label}]({solution})']
            for index, path in enumerate(entry.get('variants', []), start=1):
                links.append(f'[Variant {index}]({solution_url(repository, track, path)})')
            lines.append(f'- {entry["problem_id"]}. [{title}]({problem}) · ' + ' · '.join(links))
        lines.append('')
    return '\n'.join(lines)


def update_readme(readme, calendars):
    original = readme.read_text(encoding='utf-8')
    if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
        raise ValueError(f'{readme}: expected one pair of calendar markers in order')
    before = original.split(START, 1)[0]
    after = original.split(END, 1)[1]
    return f'{before}{START}\n\n{calendars}\n{END}{after}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', default=today_ist().isoformat(), help='last practice date to render (YYYY-MM-DD)')
    parser.add_argument('--ref-prefix', default='refs/remotes/origin/', help='use refs/heads/ for local branch commits')
    parser.add_argument('--repository', default=DEFAULT_REPOSITORY, help='GitHub owner/repository for solution links')
    parser.add_argument('--worktrees', type=Path, help='directory containing a checkout named for each practice branch')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        through = min(iso_date(args.through), LAST_DAY)
        if not re.fullmatch(r'[\w.-]+/[\w.-]+', args.repository, re.ASCII):
            raise ValueError('repository must be in owner/repository format')
        entries = read_entries(root, args.ref_prefix, through) if through >= ARCHIVE_START else {}
        readmes = {None: root / 'README.md'}
        if args.worktrees:
            for track, (_, branch) in TRACKS.items():
                readmes[track] = args.worktrees / branch / 'README.md'
        outputs = {
            readme: update_readme(readme, render_calendars(args.repository, entries, through, track))
            for track, readme in readmes.items()
        }
        days = set(entries) | {FIRST_DAY + timedelta(days=offset) for offset in range((through - FIRST_DAY).days + 1)}
        for day in sorted(days):
            outputs[root / 'daily' / f'{day.isoformat()}.md'] = render_day(args.repository, day, entries.get(day, {}))
        changed = sum(write_if_changed(path, content.encode('utf-8')) for path, content in outputs.items())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print(f'Updated {changed} generated file(s).')


if __name__ == '__main__':
    main()

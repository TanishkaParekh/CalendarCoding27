"""Generate the 2027 calendars and daily pages from committed practice logs."""

import argparse
import calendar
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

from log_solution import LOG_DIR, TRACKS, git, iso_date, log_path, today_ist, validate, write_if_changed

YEAR = 2027
FIRST_DAY = date(YEAR, 1, 1)
LAST_DAY = date(YEAR, 12, 31)
DECEMBER_START = date(2026, 12, 20)
DECEMBER_END = date(2026, 12, 31)
START = '<!-- BEGIN GENERATED CALENDARS -->'
END = '<!-- END GENERATED CALENDARS -->'
DEFAULT_REPOSITORY = 'TanishkaParekh/CalendarCoding27'


def read_entries(root, ref_prefix, through):
    entries = defaultdict(lambda: defaultdict(list))
    for track, (_, branch) in TRACKS.items():
        commit = git(root, 'rev-parse', '--verify', f'{ref_prefix}{branch}^{{commit}}').strip()
        files = set(git(root, 'ls-tree', '-r', '--name-only', '-z', commit).split('\0'))
        for path in sorted(files):
            if not path.startswith((f'{LOG_DIR}/2026-12-', f'{LOG_DIR}/{YEAR}-')) or not path.endswith('.json'):
                continue
            try:
                entry = json.loads(git(root, 'show', f'{commit}:{path}'))
                validate(entry, track)
                if log_path(entry) != path:
                    raise ValueError('date and problem ID must match the log filename')
                day = iso_date(entry['date'])
                if not DECEMBER_START <= day <= through:
                    continue
                if entry['solution_path'] not in files:
                    raise ValueError(f'solution missing from {branch}: {entry["solution_path"]}')
            except ValueError as error:
                raise ValueError(f'{branch}/{path}: {error}') from error
            entries[day][track].append(entry)
    for tracks in entries.values():
        for problems in tracks.values():
            problems.sort(key=lambda item: (not item['problem_id'].isdigit(), len(item['problem_id']), item['problem_id']))
    return entries


def solution_url(repository, track, entry):
    return f'https://github.com/{repository}/blob/{TRACKS[track][1]}/{quote(entry["solution_path"])}'


def problem_links(repository, track, problems):
    return '<br>'.join(
        f'[{entry["problem_id"]}]({solution_url(repository, track, entry)})'
        for entry in problems
    )


def render_december(repository, entries):
    lines = [
        '## December 20–31, 2026', '',
        'December 24 uses the original solution commit dates in IST. '
        'The [2026 archive](archive/2026/README.md) includes earlier practice and solution variants.', '',
        '| December | DSA | SQL | Data Engineering |',
        '| --- | --- | --- | --- |',
    ]
    for number in range(DECEMBER_START.day, DECEMBER_END.day + 1):
        day = DECEMBER_START.replace(day=number)
        tracks = entries.get(day, {})
        cells = [f'{day.day} {calendar.day_abbr[day.weekday()]}']
        cells.extend(problem_links(repository, track, tracks.get(track, [])) for track in TRACKS)
        lines.append('| ' + ' | '.join(cells) + ' |')
    return lines + ['']


def render_calendars(repository, entries):
    lines = render_december(repository, entries)
    for track, (label, _) in TRACKS.items():
        lines.extend([f'## {label}', ''])
        for month in range(1, 13):
            lines.extend([
                f'### {calendar.month_name[month]}', '',
                '| Mon | Tue | Wed | Thu | Fri | Sat | Sun |',
                '| --- | --- | --- | --- | --- | --- | --- |',
            ])
            for week in calendar.Calendar().monthdatescalendar(YEAR, month):
                dates = [f'**{day.day}**' if day.month == month else '' for day in week]
                problems = []
                for day in week:
                    day_entries = entries.get(day, {}).get(track, []) if day.month == month else []
                    problems.append(problem_links(repository, track, day_entries))
                lines.extend(['| ' + ' | '.join(dates) + ' |', '| ' + ' | '.join(problems) + ' |'])
            lines.append('')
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
            solution = solution_url(repository, track, entry)
            lines.append(f'- {entry["problem_id"]}. [{title}]({problem}) · [Solution]({solution})')
        lines.append('')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through', default=today_ist().isoformat(), help='last practice date to render (YYYY-MM-DD)')
    parser.add_argument('--ref-prefix', default='refs/remotes/origin/', help='use refs/heads/ for local branch commits')
    parser.add_argument('--repository', default=DEFAULT_REPOSITORY, help='GitHub owner/repository for solution links')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        through = min(iso_date(args.through), LAST_DAY)
        if not re.fullmatch(r'[\w.-]+/[\w.-]+', args.repository, re.ASCII):
            raise ValueError('repository must be in owner/repository format')
        entries = read_entries(root, args.ref_prefix, through) if through >= DECEMBER_START else {}
        readme = root / 'README.md'
        original = readme.read_text(encoding='utf-8')
        if original.count(START) != 1 or original.count(END) != 1 or original.index(START) > original.index(END):
            raise ValueError('README must contain one pair of calendar markers in order')
        before = original.split(START, 1)[0]
        after = original.split(END, 1)[1]
        updated = f'{before}{START}\n\n{render_calendars(args.repository, entries)}\n{END}{after}'
        changed = int(write_if_changed(readme, updated.encode('utf-8')))
        day = FIRST_DAY
        while day <= through:
            daily = root / 'daily' / f'{day.isoformat()}.md'
            changed += write_if_changed(daily, render_day(args.repository, day, entries.get(day, {})).encode('utf-8'))
            day += timedelta(days=1)
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print(f'Updated {changed} generated file(s).')


if __name__ == '__main__':
    main()

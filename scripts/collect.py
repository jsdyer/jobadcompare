"""Validate complete English Job Bank files, then replace one minimized snapshot."""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
FREQUENCIES = ['Hour', 'Year', 'Week', 'Bi-weekly', 'Month', 'Day', 'NA']
TYPES = ['Full time', 'Part time', 'Part time leading to full time', 'NA']
SHIFTS = ['Weekend', 'Evening', 'Night', 'Overtime', 'Oncall', 'Flex', 'Day', 'Morning',
          'Early', 'Shift', 'Telework', 'Dental', 'Pension']
FIELDS = ['Employment Term ' + k for k in SHIFTS[:-2]] + ['Salary Condition Dental', 'Salary Condition Pension']
KEYS = ['WIC Job Location Snapshot ID', 'Job Title', 'NOC21 Code', 'NOC21 Code Name',
        'External Indicator', 'First Posting Date', 'Province/Territory', 'Economic  Region',
        'Employment Type', 'Salary Per', 'Salary Minimum', 'Salary Maximum', *FIELDS]
PREFIX = 'https://open.canada.ca/data/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072/resource/'


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def load(spec, cache):
    url = spec['url']
    require(url.startswith(PREFIX) and url.endswith('.csv'), 'Expected an official Job Bank CSV')
    path = cache / url.split('/')[-1]
    if not path.exists():
        with urlopen(url, timeout=120) as source, path.with_suffix('.part').open('wb') as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)
                require(output.tell() < 200_000_000, 'Review unexpected archive size')
        path.with_suffix('.part').replace(path)
    with path.open('rb') as data:
        digest = sha256()
        while chunk := data.read(1024 * 1024):
            digest.update(chunk)
    require(digest.hexdigest() == spec['sha256'], 'Changed input, check file before accepting ' + spec['month'])
    return path


def cents(raw):
    if raw in ('NA', ''):
        return 0
    n = Decimal(raw) * 100
    require(n.is_finite() and n == int(n), 'Check pay precision')
    return max(0, int(n))


def parse(file, spec, provinces, seen, names, titles, output, ix):
    records = csv.reader(file, delimiter='\t', quoting=csv.QUOTE_NONE)
    header = next(records)
    require(len(set(header)) == len(header) and set(KEYS).issubset(header), 'Review source schema')
    indices = [header.index(k) for k in KEYS]
    totals = Counter(direct=0, external=0, regionUnknown=0, noPay=0)
    yes = [0] * len(SHIFTS)
    for values in records:
        require(len(values) == len(header), 'Incomplete source row')
        key, title, code, label, ext, first, prov, region, kind, unit, low, high, *flags = (values[i].strip() for i in indices)
        require(first[:7].replace('/', '-') == spec['month'], 'First posting outside selected month')
        require(key.isdigit() and key not in seen, 'Missing or duplicate posting-location identifier')
        seen.add(key)
        require(ext in ('0', '1'), 'Review external indicator')
        if ext == '1':
            totals['external'] += 1
            continue
        require(re.fullmatch('[0-9]{5}', code) and label and label != 'NA', 'Missing NOC 2021 field')
        require(names.setdefault(code, label) == label, 'Inconsistent NOC names')
        require(all(v in ('Yes', 'No') for v in flags), 'Check availability of shift flags')
        if title and title != 'NA':
            titles[code][title.lower()] += 1
        zone = provinces[prov]
        exact = None if region == 'NA' else zone['regions'][region]
        if exact is None:
            totals['regionUnknown'] += 1
        a, b = cents(low), cents(high)
        if not a or a > b or unit == 'NA':
            a = b = 0
            totals['noPay'] += 1
        bits = 0
        for j, v in enumerate(flags):
            if v == 'Yes':
                yes[j] += 1
                bits |= 1 << j
        row = (ix, exact or zone['code'], FREQUENCIES.index(unit), TYPES.index(kind), a, b, bits)
        output[code][row] += 1
        totals['direct'] += 1
    require(totals['direct'] > 0, 'No direct postings')
    require(not any(yes[-3:]), 'Telework, dental or pension flags changed. Review comparison coverage')
    return {**spec, **totals, 'yes': yes}


def collect(config, cache):
    seen, names, titles, output = set(), {}, defaultdict(Counter), defaultdict(Counter)
    places = {'CA': ['Canada', 'CA', 'ER00']}
    for name, p in config['provinces'].items():
        places[p['code']] = [name, p['code'], p['wage']]
        for title, rid in p['regions'].items():
            if rid:
                require(rid not in places, 'Ambiguous region code')
                places[rid] = [title.removesuffix(' Region'), p['code'], rid]
    editions = []
    for i, spec in enumerate(config['editions']):
        require(not editions or spec['month'] > editions[-1]['month'], 'Put months in chronological order')
        with load(spec, cache).open(encoding='utf-16', newline='') as handle:
            editions.append(parse(handle, spec, config['provinces'], seen, names, titles, output, i))
    aliases = {code: list(dict.fromkeys(config['aliases'].get(code, []) +
                [t for t, n in ts.most_common(8) if n >= 3])) for code, ts in titles.items()}
    return dict(schema=1, prepared=datetime.now(timezone.utc).date().isoformat(), editions=editions,
                places=places, names=names, aliases=aliases, shifts=SHIFTS, units=FREQUENCIES,
                kinds=TYPES, rows={code: [[*k, n] for k, n in sorted(series.items())]
                                  for code, series in sorted(output.items())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, help='Reuse verified files from this directory')
    args = parser.parse_args()
    config = json.loads((ROOT / 'scripts/config.json').read_text())
    with tempfile.TemporaryDirectory() as d:
        cache = args.cache or Path(d)
        cache.mkdir(exist_ok=True)
        data = collect(config, cache)
    from pages import main_page
    main_page('', data, config)
    path = ROOT / 'web/edition.json'
    path.with_suffix('.tmp').write_text(json.dumps(data, separators=(',', ':'), ensure_ascii=False) + '\n', encoding='utf-8')
    path.with_suffix('.tmp').replace(path)
    print(len(data['names']), 'occupations,', sum(x['direct'] for x in data['editions']), 'direct rows')


if __name__ == '__main__':
    main()

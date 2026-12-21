"""Check the source contract, the reduced edition and crawlable job tables."""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import build
from collect import parse, collect, KEYS, SHIFTS, PREFIX
from pages import inspect, measures

CONFIG = json.loads((ROOT / 'scripts/config.json').read_text())


def row(key='1', location='Halifax Region', unit='Hour', direct=True):
    return [key, 'Test job', '01001', 'New occupation', '0' if direct else '1',
            '2027/02/01', 'Nova Scotia', location, 'Full time', unit, '15.01', '16',
            'Yes', *(['No'] * (len(SHIFTS)-1))]


def source(rows):
    return ''.join('\t'.join(r) + '\n' for r in [KEYS, *rows])


def parse_sample(rows):
    return parse(io.StringIO(source(rows)), {'month': '2027-02'}, CONFIG['provinces'],
                 set(), {}, defaultdict(Counter), defaultdict(Counter), 0)


class SourceTest(unittest.TestCase):
    def test_extension_keeps_posting_location_counts_and_exclusions(self):
        config = deepcopy(CONFIG)
        config['aliases']['01001'] = ['new test alias']
        # Match the published declaration rather than infer an area from a city.
        area = next(k for k, v in config['provinces']['Nova Scotia']['regions'].items() if v == 'ER1250')
        records = [row('1', area), row('2', area), row('3', 'NA'),
                   row('4', area, 'NA'), row('5', direct=False)]
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'extra.csv'
            file.write_text(source(records), encoding='utf-16')
            spec = dict(month='2027-02', revised='2027-03-01', url=PREFIX+'test/download/extra.csv',
                        sha256=sha256(file.read_bytes()).hexdigest())
            config['editions'] = [spec]
            data = collect(config, Path(d))
            inspect(data)
            edition = data['editions'][0]
            self.assertEqual([edition[k] for k in ('direct', 'external', 'regionUnknown', 'noPay')], [4, 1, 1, 1])
            self.assertEqual(edition['yes'][0], 4)
            self.assertEqual(data['aliases']['01001'], ['new test alias', 'test job'])
            self.assertIn([0, 'ER1250', 0, 0, 1501, 1600, 1, 2], data['rows']['01001'])
            file.write_bytes(b'changed file')
            with self.assertRaisesRegex(ValueError, 'Changed input'):
                collect(config, Path(d))

    def test_fail_closed_on_schema_and_semantic_drift(self):
        for rows, message in [([row(location='NA')]*2, 'duplicate'), ([row()[:-1]], 'Incomplete'),
                              ([row(location='NA')[:-1]+['Yes']], 'pension'), ([row(direct=False)], 'No direct')]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                parse_sample(rows)

    def test_half_cent_is_rounded_up(self):
        self.assertEqual(measures([[0, 'NS', 0, 0, 1700, 1900, 0, 1], [0, 'NS', 0, 0, 1701, 1901, 3, 1]]),
                         (2, '$17.01', '$19.01', 1, 1))

    def test_checked_in_data_matches_source_declarations(self):
        data = json.loads((ROOT / 'web/edition.json').read_text())
        inspect(data)
        self.assertEqual(len(CONFIG['editions']), len(data['editions']))
        for i, spec in enumerate(CONFIG['editions']):
            edition = data['editions'][i]
            self.assertEqual({k: edition[k] for k in spec}, spec)
            records = [r for group in data['rows'].values() for r in group if r[0] == i]
            self.assertEqual(edition['noPay'], sum(r[-1] for r in records if not r[4]))
            self.assertEqual(edition['regionUnknown'], sum(r[-1] for r in records if not r[1].startswith('ER')))
            self.assertEqual(edition['yes'], [sum(r[-1] for r in records if r[6] & (1 << j)) for j in range(len(SHIFTS))])
        data['editions'][0]['direct'] += 1
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            inspect(data)

    def test_built_profiles_share_an_edition_and_sitemap(self):
        with tempfile.TemporaryDirectory() as d:
            import shutil
            root = Path(d)
            shutil.copytree(ROOT / 'web', root / 'web')
            for name in ('README.md', 'tool.json'):
                shutil.copy(ROOT / name, root / name)
            build(root)
            out = root / 'dist'
            data = json.loads((out / 'edition.json').read_text())
            html = (out / 'index.html').read_text()
            graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[1])['@graph']
            dataset = next(v for v in graph if v['@type']=='Dataset')
            self.assertEqual(dataset['dateCreated'], data['prepared'])
            self.assertTrue(dataset['temporalCoverage'].startswith(data['editions'][0]['month']))
            paths = [e.text for e in ElementTree.parse(out/'sitemap.xml').findall('.//{*}loc')]
            expected = {'https://coolcode.ca/jobadcompare/'+p.parent.relative_to(out).as_posix()+'/'
                        for p in (out / 'occupations').rglob('index.html')}
            expected.add('https://coolcode.ca/jobadcompare/')
            self.assertEqual(set(paths), expected)
            self.assertEqual(len(paths), len(expected))
            for path in (out / 'occupations').rglob('index.html'):
                markup = path.read_text()
                page = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', markup, re.S)[1])
                is_index = path.parent.name == 'occupations'
                self.assertEqual(page['@type'], 'CollectionPage' if is_index else 'WebPage')
                self.assertEqual(page['isBasedOn']['@id'], dataset['@id'])
                trail = page['breadcrumb']['itemListElement']
                self.assertEqual(len(trail), 3 if is_index else 4)
                self.assertEqual(trail[-1]['item'], page['url'])
                self.assertIn(page['url'], expected)
                self.assertIn(f'rel="canonical" href="{page["url"]}"', markup)
            example = (out / 'occupations/63200/index.html').read_text()
            self.assertIn('https://coolcode.ca/jobadcompare/occupations/63200/', example)
            self.assertIn('tool-finder.js', example)
            self.assertIn('noc=63200&amp;region=CA', example)
            self.assertIn(measures([r for r in data['rows']['63200'] if r[2] == 0 and r[4]])[1], example)

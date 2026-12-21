"""Build reproducible national job profiles from the same public facts as the app."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from html import escape
import json
from statistics import median
from urllib.parse import urlencode


PORTAL = 'https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072'
LICENCE = 'https://open.canada.ca/en/open-government-licence-canada'
PUBLISHER = 'Employment and Social Development Canada'


def month_name(s):
    return date.fromisoformat(s + '-01').strftime('%B %Y')


def period(data):
    return ' to '.join(dict.fromkeys([month_name(data['editions'][0]['month']), month_name(data['editions'][-1]['month'])]))


def dataset(data, tool):
    link = 'https://coolcode.ca' + tool['url']
    end = date.fromisoformat(data['editions'][-1]['month'] + '-01')
    end = (end + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return {'@type': 'Dataset', '@id': link + '#dataset', 'url': link + '#sources',
            'name': 'Direct Job Bank ads by occupation, region, pay period and shift',
            'description': f'{period(data)}. Counts of matching posting-location records, reported pay endpoints in Canadian cents, employment type and shift flags. External feeds excluded.',
            'creator': {'@type': 'Person', 'name': 'Jeffrey Dyer'},
            'isBasedOn': {'@type': 'Dataset', 'name': "Job Postings Advertised on Canada’s National Job Bank Website",
                          'url': PORTAL, 'creator': {'@type': 'Organization', 'name': PUBLISHER}},
            'dateCreated': data['prepared'], 'spatialCoverage': 'Canada', 'license': LICENCE,
            'temporalCoverage': data['editions'][0]['month'] + '-01/' + end.isoformat(),
            'distribution': {'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': link + 'edition.json'}}


def cash(cents):
    return '$' + format((Decimal(cents) / 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP), ',.2f')


def measures(rows):
    a = [x[4] for x in rows for _ in range(x[-1])]
    b = [x[5] for x in rows for _ in range(x[-1])]
    weekend = sum(x[-1] for x in rows if x[6] & 1)
    evening = sum(x[-1] for x in rows if x[6] & 2)
    return (len(a), cash(median(a)), cash(median(b)), weekend, evening)


def inspect(data):
    if data['schema'] != 1 or data['shifts'][:2] != ['Weekend','Evening'] or data['units'][0]!='Hour':
        raise ValueError('Unexpected edition schema')
    if data['shifts'][-3:] != ['Telework', 'Dental', 'Pension'] or any(any(e['yes'][-3:]) for e in data['editions']):
        raise ValueError('Review published description of unobserved benefits')
    if data['names'].keys() != data['rows'].keys():
        raise ValueError('NOC names differ from statistics')
    counts=[0]*len(data['editions'])
    for code, records in data['rows'].items():
        if not (code.isdigit() and len(code)==5):
            raise ValueError('Expected a five-digit NOC')
        for m,loc,u,t,a,b,flag,n in records:
            if (not 0<=m<len(counts) or loc not in data['places'] or not 0<=u<len(data['units']) or
                not 0<=t<len(data['kinds']) or not 0<=a<=b or not 0<=flag<2**len(data['shifts']) or n<1):
                raise ValueError('Invalid comparison record')
            counts[m]+=n
    if counts!=[e['direct'] for e in data['editions']]:
        raise ValueError('Incomplete comparison records')


def main_page(template, data, config):
    inspect(data)
    if config['profilesMinimum'] < 5:
        raise ValueError('Hourly profiles require a minimum of five records')
    declarations = [{k:e[k] for k in ('month','url','revised','sha256')} for e in data['editions']]
    if declarations != config['editions']:
        raise ValueError('Refresh the comparison data after editing source declarations')
    example = config['example']
    a = example['region']
    b = example['other']
    occupation = example['noc']
    rows = data['rows'][occupation]
    samples = []
    for key in (a,b):
        eligible = [r for r in rows if r[1]==key and data['units'][r[2]]==example['unit'] and r[4]]
        if sum(row[-1] for row in eligible) < 5:
            raise ValueError('Choose example areas with at least five comparable records each')
        n, first, last, wk, ev = measures(eligible)
        name = escape(data['places'][key][0])
        samples.append(f'<strong>{name}</strong> · {wk:,} of {n:,} marked weekend work. The median starting figure was {first}.')
    sources = ''.join(f'<li><a href="{escape(e["url"])}">{month_name(e["month"])} CSV</a> · updated {e["revised"]} · {e["direct"]:,} direct rows</li>' for e in data['editions'])
    count = sum(e['direct'] for e in data['editions'])
    outside = sum(e['external'] for e in data['editions'])
    missing = sum(e['regionUnknown'] for e in data['editions'])
    values = {'MIN': str(config['profilesMinimum']), 'DATES': period(data), 'PREPARED':data['prepared'], 'CATALOGUE': PORTAL, 'LICENSE':LICENCE,
              'PUBLISHER':PUBLISHER, 'FILES': sources, 'COUNT':f'{count:,}', 'EXCLUDED': f'{outside:,}', 'UNKNOWN':f'{missing:,}',
              'GROUPS':str(len(data['names'])), 'DEFAULTS':escape(json.dumps(example),quote=True),
              'FINDING':f'{escape(data["names"][occupation])} · NOC {occupation} · {example["unit"].lower()}ly, all employment types. '+' '.join(samples)}
    for k,v in values.items():
        template=template.replace('<!-- '+k+' -->',v)
    return template


def profile_metadata(home, target, title, description, name):
    """Describe a published statistical page and its visible navigation."""
    directory = home + 'occupations/'
    trail = [('CoolCode', 'https://coolcode.ca/'), ('Job Ad Compare', home),
             ('Occupations', directory)]
    if name:
        trail.append((name, target))
    page = {
        '@context': 'https://schema.org',
        '@type': 'WebPage' if name else 'CollectionPage',
        'name': title, 'description': description, 'url': target,
        'inLanguage': 'en-CA', 'isAccessibleForFree': True,
        'isBasedOn': {'@id': home + '#dataset'},
        'breadcrumb': {'@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': i, 'name': label, 'item': url}
            for i, (label, url) in enumerate(trail, 1)]},
    }
    encoded = json.dumps(page, ensure_ascii=False).replace('<', r'\u003c')
    return (f'<meta property="og:type" content="website"><meta property="og:url" content="{escape(target)}">'
            f'<script type="application/ld+json">{encoded}</script>')


def profiles(stage, data, tool, config, live):
    root=tool['url']
    domain='https://coolcode.ca' if live else ''
    routes=[]
    links=[]
    locations=data['places']
    dates=period(data)

    def save(code,title,description,body):
        path='occupations/'+(code+'/' if code else '')
        routes.append(root+path)
        folder=stage/path
        folder.mkdir(parents=True,exist_ok=True)
        prefix='../../' if code else '../'
        target=domain+root+path
        canonical=f'<link rel="canonical" href="{target}">' if live else ''
        if live:
            canonical += profile_metadata(domain+root, target, title, description,
                                          data['names'].get(code))
        crumbs=f'<a href="{prefix}">Job Ad Compare</a>' + (' / <a href="../">Occupations</a>' if code else '')
        markup=f'''<!doctype html>
<html lang="en-CA"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · CoolCode</title><meta name="description" content="{escape(description)}">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{escape(description)}">
{canonical}<link rel="icon" href="{prefix}mark.svg"><link rel="stylesheet" href="{prefix}style.css"></head>
<body class="profile">
<header><nav class="wrap"><a href="https://coolcode.ca/">← CoolCode.ca</a><span>{crumbs}</span></nav></header>
<main class="wrap">{body}
<footer><h2>Check the data</h2><p>These are job-location records posted directly to Job Bank. Each counts once regardless of vacancies. Reposted ads and multiple work locations can appear more than once. Advertised pay can differ from actual earnings. Empty or unmarked shift fields do not rule out a shift.</p>
<p><a href="{prefix}#sources">Method and files</a> · <a href="{PORTAL}">Job Bank open data</a> from {PUBLISHER} · <a href="{LICENCE}">Open Government Licence – Canada</a> · By Jeffrey Dyer</p></footer></main>
</body></html>'''
        (folder/'index.html').write_text(markup, encoding='utf-8')

    def compare(code, loc='CA', other='CA'):
        params=urlencode(dict(noc=code,region=loc,other=other,unit='Hour'))
        return '../../?'+escape(params)+'#compare'

    for code,name in sorted(data['names'].items(),key=lambda pair:pair[1].casefold()):
        src=data['rows'][code]
        rows=[r for r in src if r[2]==0 and r[4]>0]
        if sum(r[-1] for r in rows)<config['profilesMinimum']:
            continue
        n, low, high, wk, ev=measures(rows)
        skipped=sum(r[-1] for r in src)-n
        by=defaultdict(list)
        months=defaultdict(list)
        for r in rows:
            by[locations[r[1]][1]].append(r)
            months[r[0]].append(r)
        top=sorted(by,key=lambda k:sum(x[-1] for x in by[k]),reverse=True)
        main=top[0]
        place=escape(locations[main][0])
        detail=f'<p class="eyebrow">NOC {code} · Canada · {dates}</p><h1>{escape(name)}</h1>'
        detail+=f'<p class="stand">{n:,} hourly records. {wk:,} marked weekends ({wk/n:.1%}) and {ev:,} marked evenings ({ev/n:.1%}).</p>'
        detail+=f'<div class="callout"><strong>{low} per hour</strong> median advertised minimum · <strong>{high}</strong> median maximum. These are separate statistics. No individual ad needs to offer this exact range.</div>'
        detail+=f'<p><a class="button" href="{compare(code,"CA",main)}">Compare Canada and {place} →</a> <a href="https://coolcode.ca/wagewindow/?noc={code}&amp;region=ER00&amp;other={locations[main][2]}#wage-compare">Check wage estimates</a></p>'
        detail+=f'<h2>Which locations advertised these jobs?</h2><p>The largest sample is in {place}, with {sum(r[-1] for r in by[main]):,} hourly records. Open a row to change regions or enter your own pay range.</p>'
        def table(groups):
            cells=''
            for label, series in groups:
                nn, lo, hi, weekend, evening=measures(series)
                if nn<5:
                    cells+=f'<tr><th scope="row">{label}</th><td>{nn}</td><td colspan="4">Fewer than five records</td></tr>'
                else:
                    cells+=f'<tr><th scope="row">{label}</th><td>{nn:,}</td><td>{lo}</td><td>{hi}</td><td>{weekend:,} ({weekend/nn:.0%})</td><td>{evening:,} ({evening/nn:.0%})</td></tr>'
            return f'<div class="scroll" tabindex="0"><table><thead><tr><th>Sample</th><th>Rows</th><th>Median low</th><th>Median high</th><th>Weekend</th><th>Evening</th></tr></thead><tbody>{cells}</tbody></table></div>'
        detail+=table([(f'<a href="{compare(code,z)}">{escape(locations[z][0])}</a>',by[z])for z in top])
        detail+='<h2>By first posting month</h2>'
        detail+=table([(month_name(data['editions'][m]['month']),months[m]) for m in sorted(months)])
        detail+=f'<p>Hourly base amounts in Canadian dollars, all employment types. Of {n+skipped:,} direct rows for NOC {code}, {skipped:,} had another pay period or no usable range. Tables include only places and months with hourly observations. Groups under 20 are particularly sensitive to individual ads.</p>'
        detail+=f'<p><a href="../">Browse other occupations</a> · <a href="{compare(code,main)}">Compare a pasted ad</a></p>'
        links.append(f'<li><a href="./{code}/">{escape(name)}</a> <span>{code} · {n:,} hourly records</span></li>')
        save(code, f'{name} in Canada · advertised pay and shifts, NOC {code}',
             f'{dates}. See {n:,} hourly Job Bank records by month and province. {wk:,} marked weekend work. Median advertised minimum {low} per hour.', detail)

    intro=f'''<p class="eyebrow">Job Ad Compare · {dates}</p><h1>Hourly offers by occupation</h1>
<p class="stand">Explore {len(links)} occupations with at least {config["profilesMinimum"]} direct hourly records each. Compare advertised pay and weekend or evening work across provinces.</p>
<p><a class="button" href="../#compare">Search all {len(data["names"])} occupations →</a></p>
<ul class="directory">{"".join(links)}</ul>'''
    save('', 'Canadian Job Bank wage and shift profiles by occupation',f'{dates}. Canadian hourly pay ranges and shifts by occupation, province and first posting month.',intro)
    if live:
        xml=''.join(f'<url><loc>{domain}{path}</loc></url>\n' for path in [root,*routes])
        (stage/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+xml+'</urlset>\n',encoding='utf-8')

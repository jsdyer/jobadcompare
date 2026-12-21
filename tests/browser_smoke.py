"""Exercise the built tool under its project prefix without external requests."""
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / 'browser-checks'


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def screen(page, name):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=SHOTS / (name + '.png'), full_page=True)


def exercise(page, url):
    errors, requests = [], []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda req: requests.append(req.url))
    page.set_default_timeout(5000)
    page.goto(url)
    expect(page.locator('#results')).to_be_visible()
    assert page.inner_text('#title') == 'Cooks'
    expect(page.locator('#samples strong')).to_have_count(2)
    assert 'illustrative' in page.inner_text('#state')
    assert page.get_attribute('#wages','href') == 'https://coolcode.ca/wagewindow/?noc=63200&region=ER1250&other=ER5920#wage-compare'
    screen(page, 'desktop')
    requests.clear()
    page.click('#clip summary')
    page.fill('#ad','Line cook. $22.13 to $24.79 hourly. No weekends. Dental. <img src=x onerror=alert(1)>')
    page.click('#read')
    assert page.input_value('#ad') == ''
    assert page.is_hidden('#results')
    assert page.input_value('#noc') == '63200'
    assert page.input_value('#unit') == 'Hour'
    assert page.input_value('#low') == '22.13'
    assert page.input_value('#high') == '24.79'
    assert page.input_value('#shift') == ''
    assert 'Weekends' in page.inner_text('#verify') and 'Dental' in page.inner_text('#verify')
    assert not page.locator('img').count()
    page.fill('#high','21')
    page.click('#run')
    assert page.is_hidden('#results')
    assert page.locator('#high').evaluate('e=>!e.checkValidity()')
    page.fill('#high','24.79')
    page.click('#swap')
    page.click('#run')
    assert '$22.13' in page.inner_text('#offers')
    assert 'Lower Mainland' in page.inner_text('#samples .a')
    assert not requests, requests
    page.click('#more')
    expect(page.locator('.shift')).to_have_count(10)
    page.click('#audit summary')
    assert 'remain' in page.inner_text('#counts')
    share = page.get_attribute('#share','href')
    assert parse_qs(urlsplit(share).query) == dict(noc=['63200'], region=['ER5920'], other=['ER1250'], unit=['Hour'])
    with page.expect_download() as download:
        page.click('#export')
    with download.value.path().open() as stream:
        rows = list(csv.reader(stream))
    assert len(rows)==3 and len(set(map(len,rows)))==1
    assert '22.13' not in rows[1] and '24.79' not in rows[2]
    assert page.evaluate('localStorage.length + sessionStorage.length') == 0
    page.emulate_media(media='print')
    assert page.is_hidden('#form') and page.is_visible('#samples')
    page.emulate_media(media='screen')
    page.goto(share)
    expect(page.locator('#results')).to_be_visible()
    assert page.input_value('#low') == '' and page.is_hidden('#offers')
    page.click('#profile')
    assert page.url.endswith('/occupations/63200/')
    assert page.locator('table').count()==2
    page.locator('table a').first.click()
    expect(page.locator('#results')).to_be_visible()
    assert page.input_value('#other')=='CA'
    page.goto(url+'?noc=99999&region=INVALID&low=10')
    expect(page.locator('#state')).to_contain_text('unavailable')
    assert page.is_hidden('#results') and page.input_value('#low')==''
    page.goto(url+'?noc=21232&region=CA&other=ON&unit=Year')
    expect(page.locator('#results')).to_be_visible()
    assert 'Software developers' in page.inner_text('#title')
    assert page.get_attribute('#federal','href').endswith('/federalcompetitions/?class=IT-02')
    page.goto(url+'?noc=13110&region=ON&other=BC&unit=Hour')
    expect(page.locator('#results')).to_be_visible()
    assert page.get_attribute('#federal','href').endswith('/federalcompetitions/?class=AS-02')
    page.set_viewport_size({'width':375,'height':812})
    page.goto(url)
    expect(page.locator('#results')).to_be_visible()
    assert page.locator('#clip').bounding_box()['y']<812
    screen(page, 'mobile')
    page.click('#jump')
    page.click('#reading .jump')
    page.click('#clear')
    assert page.input_value('#low')=='' and page.is_hidden('#results')
    page.fill('#search','qwerty123')
    assert page.is_disabled('#run')
    page.fill('#search','73300')
    page.select_option('#shift','Weekend')
    page.select_option('#month',index=1)
    page.click('#run')
    assert page.input_value('#noc')=='73300'
    assert 'Weekends flagged' in page.inner_text('#scope')
    page.click('[data-example="software"]')
    assert page.input_value('#unit')=='Year'
    assert page.evaluate('document.activeElement.id')=='reading'
    screen(page, 'software')
    page.click('#clip summary')
    page.fill('#ad','Admin assistant · $25.75')
    page.click('#run')
    assert page.input_value('#unit')==''
    page.select_option('#unit','Hour')
    assert page.input_value('#low')=='25.75'
    page.click('#run')
    assert page.is_visible('#offers')
    page.set_viewport_size({'width':320,'height':780})
    page.click('[data-example="driver"]')
    page.select_option('#unit','Bi-weekly')
    page.select_option('#other','NU')
    page.click('#run')
    assert 'No matches' in page.inner_text('#samples') or 'Fewer than five' in page.inner_text('#samples')
    screen(page, 'small')
    page.goto(url+'occupations/63200/')
    screen(page,'profile')
    assert not errors, errors


def main():
    SHOTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT / 'dist', Path(temporary) / 'jobadcompare')
        assets = Path(temporary) / 'assets'
        assets.mkdir()
        for name in ('tool-finder.js','tool-metrics.js'):
            (assets / name).touch()
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=temporary))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None)
                page=browser.new_page(viewport={'width':1280,'height':1000})
                exercise(page,f'http://127.0.0.1:{server.server_port}/jobadcompare/')
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    print('Job Ad Compare passed desktop, mobile, link, privacy and export checks.')


if __name__ == '__main__':
    main()

"""Opens the leaking valve demo in a browser and uses it. Run: python3 check_page.py [folder with the npm packages]
The page loads KaTeX and its fonts from the web. Without a connection, install katex@0.16.9 with npm and give the folder."""
import functools, http.server, os, re, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
NPM = sys.argv[1] if len(sys.argv) > 1 else None
failed = []


def check(name, ok, info=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + str(info) if info != '' else ''))
    if not ok:
        failed.append(name)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d' % server.server_address[1]
errors = []


def local(route):
    """serves KaTeX from the npm folder and leaves the fonts out"""
    m = re.search(r'KaTeX/[\d.]+/(.+?)(\?|$)', route.request.url)
    f = NPM and m and os.path.join(NPM, 'katex', 'dist', m.group(1))
    route.fulfill(path=f) if f and os.path.exists(f) else route.fulfill(status=200, content_type='text/css', body='')


def open_page(browser, w, h, **k):
    c = browser.new_context(viewport=dict(width=w, height=h), **k)
    p = c.new_page()
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
    if NPM:
        p.route(re.compile('cdnjs|googleapis|gstatic'), local)
    p.goto(BASE + '/leaking-valve/')
    p.wait_for_function('window.__lv && window.__lv.R')
    return p


def at(p, t):
    """stops the clock at time t (s)"""
    p.evaluate('t => { window.__hold = true; const s = document.getElementById("scrub"); s.value = t; s.dispatchEvent(new Event("input", { bubbles: true })); }', t)
    return p.inner_text('#sayB')


def slide(p, id_, v):
    p.evaluate('([i, v]) => { const s = document.getElementById(i); s.value = v; s.dispatchEvent(new Event("input", { bubbles: true })); }', [id_, v])
    p.wait_for_timeout(250)


T = lambda p, s: p.inner_text(s)
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = open_page(b, 1440, 900)

    print('== Example line, as in the paper and the video')
    check('Opens with the example line', T(p, '#oGap') == '40%' and T(p, '#oLeak') == '6.0 L/s' and p.get_attribute('#cases button >> nth=0', 'aria-pressed') == 'true', T(p, '#cases').replace('\n', ' | '))
    t0 = T(p, '#clock')
    p.wait_for_timeout(1200)
    check('The clock runs', T(p, '#clock') != t0, t0 + ' to ' + T(p, '#clock'))
    check('Growth 26.0 - 8.0 = 18.0 per 1,000 s, doubles in 0:38', '26.0 − 8.0 = 18.0' in T(p, '#lv3') and '0:38' in T(p, '#lv3'), T(p, '#lv3'))
    check('Limit without friction 1.87 x static, 9.1 bar', '1.87 × static, 9.1 bar' in T(p, '#lv4'), T(p, '#lv4'))
    check('Bypass needed 2.0 L/s', '2.0 L/s' in T(p, '#lv5'), T(p, '#lv5'))
    check('Reaches 1.5 x static at 2:08', T(p, '#r15') in ('2:08', '2:09'), T(p, '#r15'))
    a = at(p, 120)
    check('The swing is growing at 2:00', a == 'The swing is growing', a)
    a = at(p, 540)
    check('Growth has stopped at 9:00', a == 'Growth has stopped', a)
    check('Highest pressure 8.7 bar, 1.77 x static', T(p, '#rH') == '8.7 bar, 1.77 ×', T(p, '#rH'))
    if p.evaluate('!!window.katex'):
        check('The equations are typeset', p.locator('.eq .katex').count() == 6, '%d equations' % p.locator('.eq .katex').count())
    else:
        print('INFO  KaTeX did not load, equations not checked')

    print('\n== Settings')
    pts = lambda: p.locator('#trace circle[r="3.6"]').count()
    check('No recorded points with the example line', pts() == 0)
    p.click('#cases button >> nth=1')
    check('Near Bersimis: 36%, 9 L/s, 40 recorded points and the legend', T(p, '#oGap') == '36%' and T(p, '#oLeak') == '9.0 L/s' and pts() == 41, pts())
    check('Near Bersimis: growth 5.5 per 1,000 s, as in the paper', '= 5.5 per' in T(p, '#lv3'), T(p, '#lv3'))
    p.click('#rec button >> nth=1')
    check('The recording can be switched off', pts() == 0)
    p.click('#cases button >> nth=0')
    p.click('#fric button >> nth=1')
    at(p, 540)
    check('Without friction the swing reaches 1.87 x static', '1.87' in T(p, '#rH'), T(p, '#rH'))
    p.click('#fric button >> nth=0')
    slide(p, 'gap', 30)
    a = at(p, 300)
    check('At 30% closed the swing dies out', a in ('The swing is dying out', 'The line is steady') and 'cannot grow' in T(p, '#lv2'), a + ', ' + T(p, '#lv2'))
    slide(p, 'gap', 40)

    print('\n== Fixes')
    at(p, 280)
    p.click('#fix button >> nth=1')
    check('Bypass opens at the time on the clock', 'Opened at 4:40' in T(p, '#fixNote'), T(p, '#fixNote'))
    a = at(p, 330)
    check('Bypass of 3 L/s: the swing dies out', a == 'The swing is dying out', a)
    a = at(p, 540)
    check('Bypass of 3 L/s: the line is steady at 9:00', a == 'The line is steady', a)
    slide(p, 'byp', 1)
    at(p, 540)
    s = p.evaluate('window.__lv.range(520, 540).amp')
    check('Bypass of 1 L/s is too small: a swing of about 50% is left', .4 < s < .6, '%.0f%%' % (s * 100))
    p.click('#fix button >> nth=0')
    at(p, 280)
    p.click('#fix button >> nth=2')
    a = at(p, 540)
    check('Accumulator with a throttle: the swing dies out', a in ('The swing is dying out', 'The line is steady'), a)
    slide(p, 'thr', 0)
    check('Accumulator without a throttle: the note says so', 'Without a throttle' in T(p, '#fixNote'), T(p, '#fixNote'))
    slide(p, 'thr', 100)
    p.click('#fix button >> nth=0')

    print('\n== Largest settings')
    slide(p, 'gap', 45)
    slide(p, 'leak', 10)
    e = p.evaluate('[window.__lv.R.stop, window.__lv.R.end]')
    at(p, 540)
    check('45% and 10 L/s: the page reports the end of the run or stays inside its limits', (e[0] is None) or 'run stops' in T(p, '#sayT'), '%s, %s, %s' % (e[0], T(p, '#sayB'), T(p, '#rH')))
    for g in (20, 33, 34, 45):
        for q in (1, 10):
            slide(p, 'gap', g)
            slide(p, 'leak', q)
            t = p.inner_text('.side') + p.inner_text('.eqs')
            if 'NaN' in t or 'undefined' in t or 'Infinity' in t:
                check('Numbers at %d%%, %d L/s' % (g, q), False, t)
    check('No missing numbers at the ends of the sliders', True)
    p.click('#cases button >> nth=0')

    print('\n== Keyboard, links and screens')
    p.evaluate('window.__hold = false')
    p.click('#again')
    p.evaluate('document.activeElement.blur()')
    p.keyboard.press('Space')
    check('Space stops the clock', p.get_attribute('#play', 'aria-label') == 'Play')
    p.focus('#gap')
    p.keyboard.press('ArrowRight')
    p.wait_for_timeout(200)
    check('Arrow keys move a slider', T(p, '#oGap') == '41%', T(p, '#oGap'))
    for h in sorted(set(p.eval_on_selector_all('a[href^="../"]', 'a => a.map(x => x.href)'))):
        r = p.request.get(h)
        check('Link works: ' + h.replace(BASE, ''), r.ok, r.headers.get('content-type'))
    for w, hh in ((360, 740), (390, 844), (768, 1024), (1024, 768), (1280, 720), (1440, 900), (1920, 1080)):
        q = open_page(b, w, hh)
        q.wait_for_timeout(200)
        sw = q.evaluate('document.documentElement.scrollWidth')
        wide = q.evaluate('[...document.querySelectorAll(".tex")].filter(e => e.scrollWidth > e.clientWidth + 1).length')
        check('%d px wide: nothing wider than the screen' % w, sw <= w and wide == 0, '%d px, %d equations too wide' % (sw, wide))
        q.context.close()
    q = open_page(b, 1440, 900, reduced_motion='reduce')
    a = T(q, '#clock')
    q.wait_for_timeout(700)
    check('With reduced motion the clock waits', T(q, '#clock') == a, a)
    check('No errors in the page', not errors, '; '.join(errors[:3]))
    b.close()

print('\n' + ('ALL PASS' if not failed else '%d FAILED: %s' % (len(failed), '; '.join(failed))))
sys.exit(bool(failed))

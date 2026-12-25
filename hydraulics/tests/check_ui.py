"""Drives the real page in Chromium: builds, edits, saves, opens, undoes, groups, prints; every step must leave no script error."""
import json, os, sys, random, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); PAGE = 'file://' + os.path.join(HERE, '..', 'index.html'); bad = []
def ok(name, cond, info=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (f'   {info}' if info != '' else ''));  bad.append(name) if not cond else None

def with_page(p, w, h, **k):
    b = p.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None); c = b.new_context(viewport={'width': w, 'height': h}, accept_downloads=True, **k); pg = c.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'ERR_' not in m.text and 'Failed to load' not in m.text else None)
    pg.route(re.compile('fonts.g'), lambda r: r.abort()); pg.goto(PAGE); pg.wait_for_timeout(200); return b, pg, errs
LOAD = "()=>{ S=example(); S.auto=true; sel=null; buildCaseSel(); changed(true); fit(); showNotice(); }"

with sync_playwright() as p:
    b, pg, errs = with_page(p, 1280, 680)
    ev = pg.evaluate
    ok('starts with an empty diagram', ev('S.nodes.length') == 0 and 'Add a Source' in pg.inner_text('#dbody'))
    ok('version shown', 'v1.2' in pg.inner_text('header .sub') and 'v1.2' in pg.inner_text('#panel .about'))
    for t in ('Source', 'Pipe segment', 'Pump', 'Pipe segment', 'Control valve', 'Sink'): pg.click(f'.pitem:has-text("{t}")')
    ok('six clicks build a connected line', ev('S.nodes.length===6 && S.links.length===5'))
    ok('entrance reminder with a fix button', ev("R.checks.some(c=>c.act==='addEntr')"))
    pg.click('#tabChecks'); pg.click('[data-act="addEntr"]'); ok('the button adds the entrance loss', ev("S.nodes.filter(n=>n.type==='segment').some(n=>n.p.entr==='square') && !R.checks.some(c=>c.act==='addEntr')"))
    # temperature
    ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.type==='source').id}; renderPanel(); markSel(); }")
    pg.fill('#f-T', '60'); s = ev("S.nodes.find(n=>n.type==='source').p"); ok('typing 60 °C changes the water properties', abs(s['rho'] - 983.2) < .1 and abs(s['Pv'] - 19.95) < .05 and s['fluid'] == 'watT' and pg.input_value('#f-rho') == '983.2', s['rho'])
    pg.fill('#f-T', '130'); ok('130 °C water is refused', ev("!R.ok && R.checks.some(c=>/0 to 100/.test(c.msg))")); pg.fill('#f-T', '20')
    pg.fill('#f-rho', '870'); ok('typing a density makes the fluid custom', ev("S.nodes.find(n=>n.type==='source').p.fluid") == 'custom' and 'label only' in pg.inner_text('#tnote'))
    pg.fill('#f-Q', ''); ok('a blank flow is asked for', ev("!R.ok && R.checks.some(c=>/Enter the flow rate/.test(c.msg))")); pg.fill('#f-Q', '30'); ok('and solves again', ev('R.ok'))
    pg.click('#bUndo'); pg.click('#bRedo'); ok('undo and redo', ev("S.nodes.find(n=>n.type==='source').p.Q===30 && R.ok"))
    # the example: same answers as v1.0
    ev(LOAD); r = ev("Object.fromEntries(S.nodes.map(n=>[n.name,R.res[n.id]]))")
    ok('example, design case, equals v1.0 and v1.1', abs(r['Transfer pump']['H'] - 10.303) < .001 and abs(r['Flow control A']['Cv'] - 45.76) < .01 and abs(r['Transfer pump']['NPSHa'] - 12.03) < .01, round(r['Transfer pump']['H'], 4))
    box = ev("()=>{ fit(); const r=svg.getBoundingClientRect(); return [...document.querySelectorAll('.node')].every(n=>{ const b=n.getBoundingClientRect(); return b.left>=r.left-1&&b.right<=r.right+1&&b.top>=r.top-1&&b.bottom<=r.bottom+1; }); }"); ok('Fit shows every unit at 1280 x 680', box)
    # cases: close a line in one case only
    pg.select_option('#caseSel', '1'); ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.name==='Line to B').id}; renderPanel(); markSel(); }"); pg.select_option('#f-st', 'closed')
    ok('closing Line to B stops its flow', ev("R.ok && R.res[S.nodes.find(n=>n.name==='Line to B').id].shut===true && Math.abs(R.res[S.nodes.find(n=>n.name==='Line to A').id].Q-24)<1e-6"), ev('R.status'))
    pg.select_option('#caseSel', '0'); ok('it stays open in the other case', ev("S.nodes.find(n=>n.name==='Line to B').p.st==='open' && R.ok")); pg.select_option('#caseSel', '1'); ok('and closed in this one', ev("S.nodes.find(n=>n.name==='Line to B').p.st==='closed'"))
    pg.click('#bRunAll'); ok('case comparison', 'Transfer pump NPSH available' in pg.inner_text('#dbody')); ev("()=>{ S.nodes.find(n=>n.name==='Line to B').p.st='open'; changed(true); }")
    # system curve passes through the operating point
    ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.type==='pump').id}; renderPanel(); markSel(); }"); ok('system curve drawn', pg.locator('#panel .cplot .sys').count() == 1)
    ok('system curve meets the pump curve at the operating point', ev("()=>{ const n=findSel(), r=R.res[n.id], c=systemCurve(S,S.set,n.id,[r.Q*0.5,r.Q,r.Q*1.2]); return Math.abs(c[1].H-r.H); }") < 1e-4)
    # groups
    pg.keyboard.press('Escape'); pg.mouse.click(700, 520); pg.keyboard.press('Control+a'); ok('Ctrl+A selects all', ev('selIds().length') == ev('S.nodes.length')); n0 = ev('S.nodes.length')
    pg.keyboard.press('Control+c'); pg.keyboard.press('Control+v'); ok('copy and paste keeps the connections', ev('S.nodes.length') == 2 * n0 and ev('S.links.length') == 2 * 14, ev('S.links.length')); ok('no two units share a name', ev('new Set(S.nodes.map(n=>n.name)).size===S.nodes.length'))
    pg.keyboard.press('Delete'); ok('Delete removes the group', ev('S.nodes.length') == n0); pg.keyboard.press('Control+z'); ok('undo brings the group back', ev('S.nodes.length') == 2 * n0); pg.keyboard.press('Control+z'); ok('undo the paste', ev('S.nodes.length') == n0)
    pg.click('#zSel'); bb = pg.locator('#cv').bounding_box(); pg.mouse.move(bb['x'] + 5, bb['y'] + bb['height'] - 5); pg.mouse.down(); pg.mouse.move(bb['x'] + bb['width'] - 5, bb['y'] + 45, steps=4); pg.mouse.up(); ok('box select', ev('selIds().length') == n0, ev('selIds().length'))
    pos = ev('S.nodes.map(n=>[n.x,n.y])'); nb = pg.locator('.node').first.bounding_box(); pg.mouse.move(nb['x'] + nb['width'] / 2, nb['y'] + nb['height'] * .75); pg.mouse.down(); pg.mouse.move(nb['x'] + 60, nb['y'] + 60, steps=4); pg.mouse.up(); q = ev('S.nodes.map(n=>[n.x,n.y])'); d = {(a[0] - c[0], a[1] - c[1]) for a, c in zip(q, pos)}; ok('dragging one moves all by the same step', len(d) == 1 and d != {(0, 0)}, d)
    pg.fill('#g-D', '154'); pg.click('#g-go'); ok('one ID for all segments', ev("S.nodes.filter(n=>n.type==='segment').every(n=>n.p.D===154)")); pg.keyboard.press('Control+z')
    # save, change, open
    ev(LOAD); pg.click('#bSave'); pg.fill('#svName', 'My line: test #1')
    with pg.expect_download() as d: pg.click('#svGo')
    f = d.value; path = '/tmp/lhb_saved.json'; f.save_as(path); ok('Save downloads a .json file', f.suggested_filename == 'My-line-test-1.json', f.suggested_filename); before = ev("JSON.stringify([S.nodes,S.links,S.cases])")
    pg.click('#bClear'); ok('cleared', ev('S.nodes.length') == 0); pg.click('#bOpen'); pg.set_input_files('#iFile', path); pg.wait_for_timeout(300); ok('Open loads the same diagram', ev("JSON.stringify([S.nodes,S.links,S.cases])") == before)
    open('/tmp/lhb_bad.json', 'w').write('{"a":1}'); pg.click('#bOpen'); pg.set_input_files('#iFile', '/tmp/lhb_bad.json'); pg.wait_for_timeout(200); ok('a wrong file is refused with a message', 'not a diagram' in pg.inner_text('#iMsg')); pg.click('#mClose')
    evil = json.load(open(path)); evil['nodes'][0]['id'] = '"><img src=x onerror="window.HACK=1">'; evil['nodes'][1]['name'] = '<img src=x onerror="window.HACK=1">'; evil['nodes'][1]['p']['D'] = '"><img src=x onerror="window.HACK=1">'; evil['links'][3]['split'] = '"><img src=x onerror="window.HACK=1">'; evil['set']['C'] = '"><img src=x onerror="window.HACK=1">'; evil['set']['rep'] = {'title': '<img src=x onerror="window.HACK=1">'}; evil['cases'][0]['name'] = '<img src=x onerror="window.HACK=1">'
    pg.evaluate('t=>loadText(t,"")', json.dumps(evil)); [ev(f"()=>{{ sel={{kind:'node',id:S.nodes[{i}].id}}; renderPanel(); setTab('checks'); }}") for i in range(4)]; ev("()=>{sel=null;renderPanel();}"); pg.wait_for_timeout(200); ok('text in a file cannot run as code', ev('window.HACK===undefined'))
    # older diagram
    old = json.load(open(path)); old.pop('app', None); [n['p'].pop(k, None) for n in old['nodes'] for k in ('bt', 'st', 'effx', 'NPSHrx', 'Hso', 'Pr', 'hp', 'hpx')]; [v.pop('st', None) for c in old['cases'] for v in c['vals']['n'].values()]
    pg.evaluate('t=>loadText(t,"old.json")', json.dumps(old)); ok('a v1.0 diagram opens, solves and shows the notice', ev('R.ok') and pg.locator('#notice.on').count() == 1); pg.click('#noticeL'); ok('the change log opens', 'Results that can change' in pg.inner_text('#mBody')); pg.click('#mClose'); pg.click('#noticeX')
    # units
    ref = ev('JSON.stringify(R.solved.map(s=>s.v))')
    for u in ('bar', 'us', 'si'): ev(f"()=>{{ S.set.units=presetUnits('{u}'); changed(true); }}")
    ok('unit changes leave the results alone', ev('JSON.stringify(R.solved.map(s=>s.v))') == ref); ev("()=>{ S.set.units=Object.assign(presetUnits('si'),{Q:'mld',Cv:'kv'}); changed(true); }"); v = ev("[fu('Q',100,3), UFMT('Cv',11.560992283536566,3)]"); ok('ML/d and Kv', v == ['2.40000 ML/d', 'Kv 10.0000'] or (v[0].startswith('2.400') and v[1].startswith('Kv 10.00')), v)
    ev("()=>{ S.set.units=presetUnits('si'); changed(true); }")
    # report and export
    pg.click('#bPrint'); [pg.fill(a, t) for a, t in (('#r-title', 'Test report'), ('#r-rev', 'B'), ('#r-by', 'A. Author'), ('#r-chk', 'C. Checker'), ('#r-app', 'P. Approver'), ('#r-notes', 'Line one\nLine two'))]; pg.click('#r-go'); t = ev("document.querySelector('#rep .rhost').shadowRoot.querySelector('.paper').innerText")
    ok('report has revision, sign-off and assumptions', all(x in t for x in ('Revision', 'A. Author', 'C. Checker', 'P. Approver', 'Line two', 'v1.2')) and 'undefined' not in t and 'NaN' not in t); pg.click('#repX')
    pg.click('#bExport'); ok('export text', 'Line\t' in pg.input_value('#tT') and 'undefined' not in pg.input_value('#tT'))
    with pg.expect_download() as d: pg.click('#dlT')
    ok('.csv download', d.value.suggested_filename.endswith('-results.csv')); pg.click('#mClose')
    # report length and content
    ev(LOAD); pg.click('#bPrint'); pg.select_option('#r-det', 'short'); pg.click('#r-go'); REP = "document.querySelector('#rep .rhost').shadowRoot.querySelector('.paper')"; t = ev(REP + '.innerText'); pdf = lambda: (pg.emulate_media(media='print'), pg.pdf(prefer_css_page_size=True, print_background=True), pg.emulate_media(media='screen'))[1]; import io; from pypdf import PdfReader; np_ = len(PdfReader(io.BytesIO(pdf())).pages); ok('compact report of two cases: 8 pages or fewer', np_ <= 8, np_)
    ok('compact report: every table is there', all(x in t for x in ('Inputs shared by every case', 'Pipe segments', 'Inputs in this case', 'Line summary', 'Found by Run', 'Results by unit', 'Pumps', 'Control valves', 'Pressures', 'Profiles', 'Case comparison', 'Method and limits')) and not re.search(r'undefined|NaN|\[object', t)); ok('  and it has a profile for each sink in each case', ev(REP + ".querySelectorAll('svg.prof').length") == 4)
    a = [x.strip() for x in re.findall(r'<td>(.*?)</td>', ev(REP + '.innerHTML'))]; ok('  every unit is listed', all(n in t for n in ev('S.nodes.map(n=>n.name)'))); pg.click('#repX'); ok('  the drawing is back as it was', ev('view.k') < .5 and ev('FAR'))
    pg.click('#bPrint'); pg.select_option('#r-det', 'full'); pg.click('#r-go'); t = ev(REP + '.innerText'); ok('report with one card for each unit still works', 'undefined' not in t and 'NaN' not in t and t.count('Transfer pump') >= 4); pg.click('#repX')
    # Arrange
    ev(LOAD); k0 = ev('view.k'); p0 = ev('JSON.stringify(S.nodes.map(n=>[n.x,n.y]))'); v0 = ev('JSON.stringify(R.solved.map(s=>s.v))'); pg.click('#zArr'); k1 = ev('view.k')
    OVER = "S.nodes.some((a,i)=>S.nodes.some((b,j)=>j>i && a.x<b.x+nodeW(b) && b.x<a.x+nodeW(a) && a.y<b.y+lay(b).H && b.y<a.y+lay(a).H))"
    ok('Arrange makes the text larger', k1 > 1.5 * k0, f'zoom {k0:.2f} to {k1:.2f}'); ok('  no units on top of each other', not ev(OVER)); ok('  results unchanged', ev('JSON.stringify(R.solved.map(s=>s.v))') == v0); pg.keyboard.press('Control+z'); ok('  undo brings the layout back', ev('JSON.stringify(S.nodes.map(n=>[n.x,n.y]))') == p0)
    ok('zoomed out: units show the name in larger text', ev("()=>{ fit(); return FAR && document.querySelectorAll('.node .nfar').length===2*S.nodes.length; }"))
    # pressures and profile
    ev("()=>{ switchCase(1); const L=S.nodes.find(n=>n.name==='Discharge header').p; L.hp=9; L.hpx=60; L.Pr=1000; changed(true); setTab('press'); }"); t = pg.inner_text('#dbody'); ok('pressure table has high point, rating and NPSH', all(x in t for x in ('Static P at high point', 'Pipe rating', 'NPSH available', 'Transfer pump', '1,000')) or all(x in t for x in ('Static P at high point', 'Pipe rating', 'NPSH available', 'Transfer pump', '1000')))
    ok('  no colour in the table where Checks has nothing to say', ev("R.checks.length") == 0 and pg.locator('#dbody .cwarn, #dbody .cbad').count() == 0); ev("()=>{ const L=S.nodes.find(n=>n.name==='Discharge header').p; L.hp=15; changed(true); }"); ok('  a high point below atmospheric is coloured', pg.locator('#dbody .cwarn').count() == 1, ev("R.checks.map(c=>c.msg.slice(0,60))")); ev("()=>{ S.nodes.find(n=>n.name==='Discharge header').p.hp=9; changed(true); }")
    prof = ev("()=>{ const l=R.lines[0], d=profData(l.path); let L=0, z=S.nodes.find(n=>n.id===l.from).p.z; l.path.forEach(id=>{ const n=nodeById(id); if(n.type==='segment'){ L+=n.p.L; z+=n.p.dz||0; } }); const a=d.pts[0], b=d.pts[d.pts.length-1]; return {x:b.x-a.x, L, z:b.z, zt:z, n:d.pts.length, Php:R.res[S.nodes.find(n=>n.name==='Discharge header').id].Php, at:d.pts.filter(p=>Math.abs(p.x-a.x-(20+6+60))<1e-6).map(p=>p.P)}; }")
    ok('profile: length and end elevation equal the sums along the line', abs(prof['x'] - prof['L']) < 1e-6 and abs(prof['z'] - prof['zt']) < 1e-6, prof); ok('  pressure at the high point equals the result of the unit', any(abs(x - prof['Php']) < 1e-6 for x in prof['at']), (prof['at'], prof['Php']))
    pg.click('[data-tab="prof"]'); ok('profile chart drawn', pg.locator('svg.prof .hgl').count() == 1); pg.select_option('#pfm', 'P'); ok('  a rating too high for the chart is written in the key', pg.locator('svg.prof .rate').count() == 0 and 'above this chart' in pg.inner_text('.pkey')); ev("()=>{ S.nodes.find(n=>n.name==='Discharge header').p.Pr=200; changed(true); }"); ok('  rating line shown in the pressure view', pg.locator('svg.prof .rate').count() >= 1); bb = pg.locator('svg.prof').bounding_box(); pg.mouse.move(bb['x'] + bb['width'] / 2, bb['y'] + 60); ok('  values shown under the pointer', 'kPa' in pg.inner_text('.ptip')); pg.select_option('#pfm', 'head')
    # pump: curve table, paste, speed
    ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.type==='pump').id}; renderPanel(); markSel(); }"); h0 = ev('R.res[sel.id].H'); pg.select_option('#f-cmode', 'table'); h1 = ev('R.res[sel.id].H'); ok('changing to a table keeps the curve', abs(h1 - h0) < .1, (round(h0, 3), round(h1, 3))); n0 = pg.locator('.tab4 tbody tr').count(); pg.click('text=Add a point'); ok('  a point can be added', pg.locator('.tab4 tbody tr').count() == n0 + 1)
    pg.locator('.tab4 input').first.focus(); ev("()=>{ const d=new DataTransfer(); d.setData('text','0\\t16\\t0\\t2\\n20\\t15\\t55\\t2.2\\n40\\t12,5\\t73\\t2.8\\n60\\t7\\t62\\t4.6'); document.querySelector('.tab4 input').dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true})); }"); ok('  four rows pasted from a spreadsheet', ev("JSON.stringify(tabRows(findSel().p).map(r=>[r.q,r.h,r.e,r.n]))") == '[[0,16,0,2],[20,15,55,2.2],[40,12.5,73,2.8],[60,7,62,4.6]]' and ev('R.ok'), ev("JSON.stringify(findSel().p.tab)"))
    pg.select_option('#f-spMode', 'flow'); pg.fill('#f-Qsp', '45'); ok('speed found for 45 m³/h', abs(ev('R.res[sel.id].Q') - 45) < 1e-6 and ev('R.res[sel.id].speed') > 0, round(ev('R.res[sel.id].speed'), 2)); ok('  the tag on the pump says RPM', ev("[...document.querySelectorAll('.node.sel text')].some(t=>t.textContent==='RPM')") or ev('FAR'))
    # size picker
    ev(LOAD); ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.name==='Discharge header').id}; renderPanel(); markSel(); }"); pg.click('text=Pick a pipe size from the limits'); d0 = ev('findSel().p.D'); k = pg.locator('.size button').count(); pick = ev("document.querySelector('.size tr.pick td').textContent"); pg.locator('.size tr.pick button').click(); r_ = ev('[findSel().p.D, R.res[sel.id].v, S.set.vmax]'); ok('size picker: the suggested size is within the velocity limit', k > 3 and r_[1] <= r_[2], (pick, d0, r_)); pg.keyboard.press('Control+z')
    # tank level
    ev("()=>{ sel={kind:'node',id:S.nodes.find(n=>n.name==='Tank A').id}; renderPanel(); markSel(); }"); a = ev("R.res[S.nodes.find(n=>n.name==='Tank A outlet').id].PinStatic"); pg.fill('#f-lev', '2'); ok('2 m of level adds 19.58 kPa', abs(ev("R.res[S.nodes.find(n=>n.name==='Tank A outlet').id].PinStatic") - a - 998.2 * 9.81 * 2 / 1000) < 1e-6)
    # recent diagrams, two tabs
    ev(LOAD); pg.wait_for_timeout(900); a = ev('S.id'); pg.click('#bClear'); pg.wait_for_timeout(900); pg.click('.pitem:has-text("Source")'); pg.wait_for_timeout(900); ok('Clear starts a new diagram', ev('S.id') != a); pg.click('#bOpen'); ok('the last one is under Open', '15 units' in pg.inner_text('#recw')); pg.locator('[data-ropen]').first.click(); ok('  and opens again', ev('S.nodes.length') == 15 and ev('S.id') == a and ev('R.ok'))
    pg2 = pg.context.new_page(); pg2.route(re.compile('fonts.g'), lambda r: r.abort()); pg2.goto(PAGE); pg2.wait_for_timeout(700); n2 = pg2.evaluate('S.nodes.length'); pg2.evaluate("()=>{ S.nodes=S.nodes.slice(0,1); S.links=[]; changed(true); }"); pg2.wait_for_timeout(900); pg.reload(); pg.wait_for_timeout(500); ok('a second tab does not overwrite the first', n2 in (0, 15) and ev('S.nodes.length') == 15 and pg2.evaluate('S.id') != ev('S.id'), (n2, ev('S.nodes.length'))); pg2.close()
    ev("()=>{ const s=S.nodes[0]; s.name=s.name+' x'; changed(true); }"); ok('a mark shows that the file is not up to date', pg.locator('#bSave.dirty').count() == 1); pg.click('#bSave'); pg.fill('#svName', 'marked')
    with pg.expect_download(): pg.click('#svGo')
    pg.wait_for_timeout(100); ok('  and goes away after Save', pg.locator('#bSave.dirty').count() == 0)
    # a v1.1 diagram
    old = json.load(open(path)); old['app'] = '1.1'; [n['p'].pop(k, None) for n in old['nodes'] for k in ('cmode', 'tab', 'vis', 'rpm', 'stages', 'spMode', 'Qsp', 'Psp', 'lev')]; [old['set'].pop(k, None) for k in ('vsuc', 'dpmax')]; pg.evaluate('t=>loadText(t,"v11.json")', json.dumps(old)); ok('a v1.1 diagram opens with the same answers', ev('R.ok') and abs(ev("R.res[S.nodes.find(n=>n.type==='pump').id].H") - r['Transfer pump']['H']) < 1e-6)
    # random use
    random.seed(7); ev(LOAD); steps = 0
    acts = ["()=>addAfterSelected('%s')" % t for t in ('source', 'segment', 'splitter', 'combiner', 'reducer', 'pump', 'cv', 'orifice', 'fixed', 'userk', 'sink')] + ["()=>{ if(S.nodes.length){ sel={kind:'node',id:S.nodes[Math.floor(Math.random()*S.nodes.length)].id}; renderPanel(); markSel(); } }"] * 6 + ['()=>deleteSel()', '()=>duplicateSel()', '()=>undo()', '()=>undo()', '()=>redo()', '()=>copySel()', '()=>pasteSel()', '()=>switchCase((S.ci+1)%S.cases.length)', '()=>runAll()', "()=>{ setGroup(S.nodes.filter(()=>Math.random()<.3).map(n=>n.id)); renderPanel(); markSel(); }", "()=>{ const k=['si','bar','us'][Math.floor(Math.random()*3)]; S.set.units=presetUnits(k); changed(true); }"]
    for i in range(700):
        if random.random() < .45:
            ins = pg.locator('#panel input:not([disabled]):not([type=file]), #panel select'); k = ins.count()
            if k:
                e = ins.nth(random.randrange(k)); tag = e.evaluate("e=>e.tagName+'|'+e.type")
                try:
                    if tag.startswith('SELECT'): o = e.evaluate('e=>[...e.options].map(o=>o.value)'); e.select_option(random.choice(o), timeout=800)
                    elif 'checkbox' in tag: e.click(timeout=800)
                    elif 'text' in tag: e.fill(random.choice(['Name', 'x' * 60, '<b>&']), timeout=800)
                    else: e.fill(random.choice(['', '0', '-5', '1e6', '12.5', '100', '0.0001', '55']), timeout=800)
                except Exception as x: pass
        else: ev(random.choice(acts))
        steps += 1
        if ev('S.nodes.length') > 45: ev(LOAD)
        if i % 50 == 0: h = pg.inner_text('#dbody') + pg.inner_text('#panel'); (('NaN' in h) or ('undefined' in h)) and bad.append(f'NaN or undefined shown at step {i}')
    ok(f'{steps} random actions, no script errors', not errs, errs[:3]); b.close()
    # phone
    b, pg, errs = with_page(p, 390, 844, has_touch=True, is_mobile=True, device_scale_factor=2); ev = pg.evaluate; ev(LOAD); pg.wait_for_timeout(200)
    ok('phone: page is no wider than the screen', ev('document.documentElement.scrollWidth') <= 390, ev('document.documentElement.scrollWidth')); hgt = ev("document.querySelector('.palette').getBoundingClientRect().height"); ok('phone: unit list is one row', hgt < 70, round(hgt))
    ok('phone: Fit shows every unit', ev("()=>{ fit(); const r=svg.getBoundingClientRect(); return [...document.querySelectorAll('.node')].every(n=>{ const b=n.getBoundingClientRect(); return b.left>=r.left-1&&b.right<=r.right+1; }); }"))
    k0 = ev('view.k'); ev("""()=>{ const r=svg.getBoundingClientRect(), f=(t,id,x,y)=>svg.dispatchEvent(new PointerEvent(t,{pointerId:id,pointerType:'touch',clientX:r.left+x,clientY:r.top+y,bubbles:true,button:0})); f('pointerdown',11,150,60); f('pointerdown',12,250,60); f('pointermove',12,350,60); f('pointerup',11,150,60); f('pointerup',12,350,60); }"""); ok('phone: pinch zooms', abs(ev('view.k') / k0 - 2) < .01, round(ev('view.k') / k0, 3))
    ev('()=>arrange()'); tb = pg.locator('.zoombar').bounding_box(); ok('phone: Arrange keeps the units clear of the buttons', ev("[...document.querySelectorAll('.node')].every(n=>n.getBoundingClientRect().top>=%f)" % (tb['y'] + tb['height'] - 1)), round(ev('view.k'), 2)); [ev(f"()=>setTab('{t}')") for t in ('press', 'prof', 'elems', 'checks')]; ok('phone: still no wider than the screen', ev('document.documentElement.scrollWidth') <= 390)
    ok('phone: no script errors', not errs, errs[:3]); b.close()
print('\nALL PASS' if not bad else f'\n{len(bad)} FAILED: {bad}'); sys.exit(bool(bad))

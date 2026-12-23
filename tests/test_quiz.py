import os, threading, unittest, functools, io, wave
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
HEADER='ML Catalog Number,Common Name,Scientific Name,Recordist,Number of Ratings,Average Community Rating,Format\n'
CSV=HEADER+'101,Bruant chanteur,Melospiza melodia,Alice,2,4,audio\n102,Bruant chanteur,Melospiza melodia,Alice,1,3,audio\n103,Merle d’Amérique,Turdus migratorius,Bob,3,5,audio\n104,Geai bleu,Cyanocitta cristata,Bob,0,,audio\n105,Bruant chanteur,Melospiza melodia,Alice,1,4,audio\n'
ATLAS='code,espece\nBRCH,Bruant chanteur\n'
b=io.BytesIO()
with wave.open(b,'wb') as w:
    w.setparams((1,2,8000,0,'NONE','not compressed')); w.writeframes(b'\0\0'*80000)
AUDIO=b.getvalue()
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path.split('?')[0]=='/atlas_codes.csv':
            self.send_response(200); self.send_header('Content-Type','text/csv'); self.end_headers(); self.wfile.write(ATLAS.encode()); return
        super().do_GET()
class Quiz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT)))
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.url=f'http://127.0.0.1:{cls.server.server_port}/'
        cls.pw=sync_playwright().start(); cls.browser=cls.pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or None,args=['--no-sandbox'])
    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.server.shutdown(); cls.server.server_close()
    def setUp(self):
        self.ctx=self.browser.new_context(service_workers='block'); self.addCleanup(self.ctx.close)
        self.p=self.ctx.new_page(); self.errors=[]; self.p.on('pageerror',lambda e:self.errors.append(str(e)))
        self.p.route('https://**/*',lambda r:r.fulfill(status=200,content_type='audio/wav',body=AUDIO) if '/audio' in r.request.url else r.abort())
        self.p.goto(self.url); self.p.locator('#readingOptions summary').click(); self.p.locator('#dataOptions summary').click()
        expect(self.p.locator('#atlasStatus')).to_have_text('1 code(s).')
    def tearDown(self): self.assertEqual(self.errors,[])
    def upload(self,selector,data):
        self.p.locator(selector).set_input_files({'name':'test.csv','mimeType':'text/csv','buffer':data.encode()})
    def bank(self):
        self.upload('#ebirdCsv',CSV); expect(self.p.locator('#ebirdStatus')).to_contain_text('5 son(s)')
    def start(self):
        self.bank(); self.p.locator('#shuffle').uncheck(); self.p.locator('#playBtn').click(); expect(self.p.locator('#nextBtn')).to_be_enabled()
    def test_defaults_and_preferences(self):
        for k in ['shuffle','uniqueSpecies']: expect(self.p.locator('#'+k)).to_be_checked()
        for k in ['continuous','autoReveal']: expect(self.p.locator('#'+k)).not_to_be_checked()
        expect(self.p.locator('#revealDelay')).to_be_disabled(); expect(self.p.locator('#revealDelay')).to_have_value('0')
        self.p.locator('#autoReveal').check(); self.p.locator('#revealDelay').fill('2,5'); self.p.locator('#autoReveal').uncheck(); self.p.reload(); expect(self.p.locator('#revealDelay')).to_have_value('2,5'); expect(self.p.locator('#revealDelay')).to_be_disabled()
    def test_import_dedup_rating_persistence(self):
        self.bank(); self.upload('#ebirdCsv',HEADER+'101,Bruant chanteur,Melospiza melodia,Alice,4,5,audio\n106,Corneille d’Amérique,Corvus brachyrhynchos,Bob,1,4,audio\n'); expect(self.p.locator('#ebirdStatus')).to_contain_text('6 son(s) · +1, 1 doublon')
        self.p.reload(); expect(self.p.locator('#ebirdStatus')).to_contain_text('6 son(s)'); self.assertEqual(self.p.evaluate("JSON.parse(localStorage.getItem('quizV5_ebird')).find(r=>r.ml==='101').averageRating"),5)
    def test_balanced_sequence(self):
        self.bank(); self.p.locator('#playBtn').click(); ids=self.p.evaluate('sequence.map(r=>r.ml)'); self.assertEqual(set(ids),{'101','102','103','104','105'}); self.assertEqual(len(ids),5); self.assertEqual(len(set(self.p.evaluate('sequence.slice(0,3).map(speciesKey)'))),3)
    def test_manual_reveal_and_next(self):
        self.start(); expect(self.p.locator('#speciesOutput')).to_be_empty(); self.p.locator('#revealBtn').click(); expect(self.p.locator('#speciesOutput')).to_have_text('Bruant chanteur'); expect(self.p.locator('#credit')).to_contain_text('Alice'); self.p.locator('#nextBtn').click(); expect(self.p.locator('#speciesOutput')).to_be_empty()
    def test_atlas_guess_enter(self):
        self.start(); self.p.locator('#guess').fill('BRCH'); self.p.locator('#guess').press('Enter'); expect(self.p.locator('#feedback')).to_contain_text('Bonne réponse'); expect(self.p.locator('#guess')).to_be_disabled()
    def test_wrong_guess_button(self):
        self.start(); self.p.locator('#guess').fill('Hibou'); self.p.locator('#guessConfirm').click(); expect(self.p.locator('#feedback')).to_contain_text('Raté')
    def test_auto_reveal_zero(self):
        self.p.locator('#autoReveal').check(); self.start(); expect(self.p.locator('#speciesOutput')).to_have_text('Bruant chanteur')
    def test_end_sequence(self):
        self.start(); expect(self.p.locator('#playBtn')).to_be_hidden()
        for _ in range(5): self.p.locator('#nextBtn').click()
        expect(self.p.locator('#feedback')).to_contain_text('Fin de la séquence'); expect(self.p.locator('#playBtn')).to_be_visible()
    def test_mobile_dev_hidden(self):
        expect(self.p.locator('#devOption')).to_be_visible()
        ctx=self.browser.new_context(**self.pw.devices['Pixel 7'],service_workers='block'); self.addCleanup(ctx.close); p=ctx.new_page(); p.goto(self.url); p.locator('#readingOptions summary').click(); expect(p.locator('#devOption')).to_be_hidden()
    def test_real_format_fixture(self):
        data=(ROOT/'tests/fixtures/ebird_export.csv').read_text(encoding='utf-8')
        self.upload('#ebirdCsv',data)
        expect(self.p.locator('#ebirdStatus')).to_contain_text('86 son(s)')
        records=self.p.evaluate("JSON.parse(localStorage.getItem('quizV5_ebird'))")
        self.assertEqual(len(records),86)
        self.assertEqual(len({r['scientific'] for r in records}),59)
        self.assertEqual(len({r['ml'] for r in records}),86)
        self.assertEqual(len({r['recordist'] for r in records}),3)
        self.upload('#ebirdCsv',data)
        expect(self.p.locator('#ebirdStatus')).to_contain_text('86 son(s) · +0, 86 doublon')
    def test_local_import(self):
        self.upload('#localCsv','chemin,espece\n/tmp/a.wav,Bruant chanteur\n/tmp/a.wav,Bruant chanteur\n'); expect(self.p.locator('#localStatus')).to_contain_text('1 son(s) · +1, 1 doublon')
if __name__=='__main__': unittest.main(verbosity=2)

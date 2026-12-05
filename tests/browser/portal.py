import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import expect, sync_playwright

with tempfile.TemporaryDirectory() as d:
    proc = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'src.operations.web:app', '--port', '18602', '--log-level', 'error'], env={**os.environ, 'DB_PATH': d + '/ui.db', 'OPERATIONS_PASSWORD': 'test'})
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen('http://127.0.0.1:18602/assets/portal.css')
                break
            except OSError:
                time.sleep(0.1)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=['--no-sandbox'])
            ctx = browser.new_context(http_credentials={'username': 'operator', 'password': 'test'}, java_script_enabled=False)
            p = ctx.new_page()
            base = 'http://127.0.0.1:18602'
            p.goto(base)
            expect(p.get_by_role('heading', name='Operations workspace')).to_be_visible()
            for dept in ('sales', 'dispatch', 'scales', 'freight', 'accounting'):
                p.goto(base + '/apps/' + dept)
                expect(p.get_by_role('button', name='Save revision')).to_be_visible()
            p.goto(base + '/apps/freight')
            expect(p.get_by_role('heading', name='LSK Freight Audit')).to_be_visible()
            p.get_by_label('Billed freight (USD)').fill('820.00')
            p.get_by_role('button', name='Save revision').click()
            expect(p.locator('.metrics')).to_contain_text('$20.00')
            p.goto(base + '/apps/scales')
            other = ctx.new_page()
            other.goto(p.url)
            p.get_by_label('Gross weight (kg)').fill('100')
            p.get_by_role('button', name='Save revision').click()
            expect(p.get_by_role('alert')).to_contain_text('Gross weight must exceed tare')
            p.get_by_label('Gross weight (kg)').fill('35000')
            p.get_by_role('button', name='Save revision').click()
            expect(p.get_by_role('status')).to_have_text('Saved revision 2.')
            other.get_by_role('button', name='Save revision').click()
            expect(other.get_by_role('alert')).to_contain_text('Another edit was saved')
            p.locator('summary').first.click()
            expect(p.locator('dd').filter(has_text='35000').first).to_be_visible()
            p.set_viewport_size({'width': 390, 'height': 844})
            p.goto(base + '/apps/accounting')
            p.get_by_label('Shipment ID').fill('TEST-902')
            p.get_by_role('button', name='Open or create').click()
            expect(p.get_by_role('heading', name='TEST-902')).to_be_visible()
            p.get_by_label('Review note').fill('Manual review complete')
            p.get_by_role('button', name='Save revision').click()
            expect(p.get_by_role('status')).to_have_text('Saved revision 1.')
            assert p.locator('body').bounding_box()['width'] <= 390
            browser.close()
            print('Browser pass: five registers, validation, save, history, stale edit, mobile creation; JavaScript disabled.')
    finally:
        proc.terminate()
        proc.wait()

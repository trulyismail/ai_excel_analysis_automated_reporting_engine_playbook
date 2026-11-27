"""Run against isolated services with external providers disabled; see docs/README.md."""
import os, re
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]

def main():
    # The caller supplies isolated DATA_DIR/UPLOAD_DIR and disables providers.
    assert os.environ.get('LEDGER_BROWSER_TEST') == '1'
    assert os.environ.get('GROQ_API_KEY') == ''
    assert os.environ.get('GMAIL_ADDRESS') == ''
    from tools.create_sample import create
    sample = ROOT/'.tmp/frontend-test/sample.xlsx'
    sample.parent.mkdir(parents=True, exist_ok=True)
    create(sample)
    worker = subprocess.Popen([str(ROOT/'.venv/Scripts/python.exe'), '-m', 'app.worker'], cwd=ROOT)
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True,channel=os.getenv('PLAYWRIGHT_CHANNEL') or None)
            page = browser.new_page(viewport={'width':1440,'height':1000},locale='en-US')
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('http://127.0.0.1:3100/login')
            page.wait_for_load_state('networkidle')
            expect(page.get_by_role('heading', name='Sign in to your workspace.')).to_be_visible()
            page.screenshot(path=str(sample.parent/'login-desktop.png'), full_page=True)
            if not page.get_by_label('Username').is_visible():
                page.get_by_text('Administrator password sign-in',exact=True).click()
            page.get_by_label('Username').fill('admin')
            page.get_by_label('Password', exact=True).fill('test-password')
            page.get_by_role('button',name='Sign in').click()
            expect(page.get_by_role('heading',name='From rows to revelations.')).to_be_visible()
            page.locator('#workbook').set_input_files(str(sample))
            page.get_by_role('button',name='Create report').click()
            expect(page.get_by_role('heading',name='sample.xlsx')).to_be_visible()
            expect(page.get_by_role('link',name='Open full report')).to_be_visible(timeout=60000)
            expect(page.get_by_text(re.compile(r'^430[.,]00$')).first).to_be_visible()
            report_url = page.url
            page.screenshot(path=str(sample.parent/'report-desktop.png'),full_page=True)
            with page.expect_popup() as popup:
                page.get_by_role('link',name='Open full report').click()
            email = popup.value
            email.wait_for_load_state()
            expect(email.get_by_role('heading',name='Sales performance report')).to_be_visible()
            email.screenshot(path=str(sample.parent/'email-desktop.png'),full_page=True)
            email.set_viewport_size({'width':390,'height':844})
            email.screenshot(path=str(sample.parent/'email-mobile.png'),full_page=True)
            assert email.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            email.close()
            for route, title in [('/usage','Intelligence, accounted for.'),('/operations','Everything in working order.'),('/','From rows to revelations.')]:
                page.goto('http://127.0.0.1:3100'+route)
                expect(page.get_by_role('heading',name=title)).to_be_visible()
            page.screenshot(path=str(sample.parent/'dashboard-desktop.png'),full_page=True)
            for route in ['/', '/usage', '/operations', report_url]:
                page.set_viewport_size({'width':390,'height':844})
                page.goto(route if route.startswith('http') else 'http://127.0.0.1:3100'+route)
                page.wait_for_load_state('networkidle')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), route
            page.screenshot(path=str(sample.parent/'report-mobile.png'),full_page=True)
            page.get_by_role('button',name='Sign out',exact=True).filter(visible=True).click()
            expect(page.get_by_role('heading',name='Sign in to your workspace.')).to_be_visible()
            page.goto(report_url)
            expect(page.get_by_role('heading',name='Sign in to your workspace.')).to_be_visible()
            assert not errors, errors
            browser.close()
            print('Browser checks passed: login, upload, processing, report, email preview, usage, operations, mobile layout, logout and protected routes.')
    finally:
        worker.terminate()
        worker.wait(timeout=15)

if __name__ == '__main__':
    main()


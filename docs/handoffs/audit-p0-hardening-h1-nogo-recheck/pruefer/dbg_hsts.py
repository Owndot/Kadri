from playwright.sync_api import sync_playwright
import tempfile
with sync_playwright() as p:
    b = p.chromium.launch_persistent_context(tempfile.mkdtemp(), headless=False, executable_path='/opt/pw-browsers/chromium')
    q = b.new_page(); q.goto('chrome://net-internals/#hsts')
    print(q.evaluate("() => Array.from(document.querySelectorAll('input,button')).map(e => e.id + ':' + e.type).join(' ')"))
    print(q.evaluate("() => document.body.innerText.slice(0, 600)"))
    b.close()

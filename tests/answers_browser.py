"""Exercise Monday's board through actual WebSocket messages with synthetic data."""
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:9770/'
ARTIFACT = {
    'id': 'test-checklist', 'kind': 'checklist', 'title': 'pack for the shoot',
    'summary': 'Three things to do before you leave.',
    'rows': [{'label': 'Charge both batteries', 'detail': 'Leave one in the camera and one in the bag.'},
             {'label': 'Check the memory cards', 'detail': 'Bring an empty card and a spare.'},
             {'label': 'Pack the tripod', 'detail': 'Attach the quick-release plate.'}],
}
PURCHASES = {
    'state': 'ready', 'asOf': '2026-12-06T18:00:00Z', 'message': '',
    'rows': [{'date': '2026-12-06', 'merchant': 'Sample bookstore', 'amount': 25.50, 'currency': 'USD'},
             {'date': '2026-12-05', 'merchant': 'Sample grocery', 'amount': 64.81, 'currency': 'USD'},
             {'date': '2026-12-04', 'merchant': 'Sample coffee', 'amount': 5.10, 'currency': 'USD'}],
}


def check(browser, width, height, shots=None):
    context = browser.new_context(viewport={'width': width, 'height': height})
    context.route('**/*', lambda route: route.abort())
    context.route(BASE, lambda route: route.fulfill(path=ROOT / 'TV14-board.html', content_type='text/html'))
    for name in ['card-import.js', 'system-cards.js']:
        context.route(BASE + name, lambda route: route.fulfill(
            path=ROOT / route.request.url.rsplit('/', 1)[-1], content_type='text/javascript'))
    context.route(BASE + 'api/board', lambda route: route.fulfill(json={'updates': []}))
    context.route(BASE + 'api/alarm', lambda route: route.fulfill(json={'enabled': False}))
    context.route(BASE + 'api/217pm-bookings', lambda route: route.fulfill(json={'state': 'unavailable'}))
    sockets = []
    received = []

    def connect(socket):
        sockets.append(socket)
        socket.on_message(lambda message: received.append(json.loads(message)))

    context.route_web_socket('**/ws', connect)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE)
    expect(page.locator('#mText')).to_have_text('Checking microphone')

    def event(message):
        sockets[-1].send(json.dumps(message))

    def panel(name, data):
        event({'type': 'panel', 'name': name, 'data': data})

    def shot(name):
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(shots / f'{name}-{width}.png'), animations='disabled')

    event({'type': 'mic', 'ok': True})
    expect(page.locator('#mHint')).to_contain_text('Hey Monday')
    page.evaluate('''renderBoard({systems:[{name:'power',state:'down',detail:'ON BATTERY 72%, charger is out'},
        {name:'claude_auth',state:'attention',detail:'expired'}], connections:{rows:[
        {key:'claude_cli',state:'stale'}],age_s:60},alerts:[{kind:'school',severity:'history',
        text:'School deadlines need a fresh check',side:'Canvas · Oct 28'}]})''')
    expect(page.locator('#needMid')).to_have_text('Plug in the MacBook')
    expect(page.locator('#needSub')).to_have_text('Battery at 72%.')
    expect(page.locator('#sysGrid')).to_contain_text('Current login unverified')
    expect(page.locator('#alertRows .dim')).to_contain_text('Canvas · Oct 28')
    expect(page.locator('#time')).not_to_be_empty()
    shot('idle')
    event({'type': 'transcript', 'text': 'Hey Monday, make a packing checklist.'})
    event({'type': 'state', 'value': 'thinking'})
    panel('artifact', ARTIFACT)
    event({'type': 'reply', 'text': 'Your checklist is on screen.'})
    event({'type': 'state', 'value': 'listening'})
    expect(page.locator('#artifactTitle')).to_have_text('pack for the shoot')
    expect(page.locator('#wReply')).to_be_hidden()
    page.get_by_role('checkbox').first.check()
    expect(page.locator('#artifactCount')).to_have_text('1 of 3 done')
    shot('checklist')
    event({'type': 'transcript', 'text': 'check off step two'})
    event({'type': 'state', 'value': 'thinking'})
    panel('artifact_step', {'step': 2, 'done': True})
    expect(page.locator('#artifactCount')).to_have_text('2 of 3 done')
    expect(page.get_by_role('checkbox').nth(1)).to_be_checked()
    event({'type': 'state', 'value': 'idle'})
    expect(page.locator('#wState')).to_have_text('on screen')
    page.wait_for_timeout(2700)
    expect(page.locator('#artifactTitle')).to_be_visible()
    event({'type': 'dismiss'})
    expect(page.locator('#artifactView')).to_be_hidden()
    page.reload()
    page.get_by_role('button', name='Saved', exact=True).click()
    page.get_by_role('button', name='pack for the shoot').click()
    expect(page.get_by_role('checkbox').first).to_be_checked()
    page.keyboard.press('Escape')
    expect(page.locator('#veil')).to_be_hidden()
    # A deliberate new question should be accepted immediately after dismissal.
    page.get_by_role('button', name='Ask Monday').click()
    page.get_by_role('button', name='Show recent card purchases').click()
    expect(page.locator('#wState')).to_have_text('thinking')
    assert any(m == {'type': 'simulate', 'utterance': 'Hey Monday, Show my recent credit card purchases'}
               for m in received)
    panel('purchases', PURCHASES)
    event({'type': 'reply', 'text': 'Here are the recent purchases.'})
    event({'type': 'state', 'value': 'listening'})
    expect(page.locator('#purchaseList li')).to_have_count(3)
    expect(page.locator('#purchaseTotal')).to_contain_text('$95.41')
    expect(page.locator('#cardImport')).to_be_visible()
    shot('purchases')
    assert page.locator('#purchaseList').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    assert page.locator('#wake').evaluate('el => el.getBoundingClientRect().right <= innerWidth')
    assert 'Sample grocery' not in page.evaluate('JSON.stringify(localStorage)')
    panel('purchases', dict(PURCHASES, state='stale', message='These are from an older card export.'))
    expect(page.locator('#purchaseSource')).to_contain_text('Saved export')
    expect(page.locator('#purchaseTotal')).to_be_empty()
    panel('purchases', {'state': 'unavailable', 'message': 'Import a card export to see purchases.',
                        'asOf': None, 'rows': []})
    expect(page.locator('#purchaseList')).to_be_empty()
    expect(page.locator('#purchaseMessage')).to_contain_text('Import a card export')
    expect(page.locator('#cardImport')).to_be_visible()
    shot('no-source')
    page.get_by_role('button', name='Import card CSV').click()
    expect(page.get_by_role('dialog', name='import card activity')).to_be_visible()
    page.evaluate('expireAnswer()')
    assert page.locator('#veil').is_visible()
    page.get_by_role('button', name='Cancel', exact=True).click()
    expect(page.locator('#purchaseMessage')).to_be_visible()
    page.evaluate("document.body.classList.add('privacy')")
    panel('purchases', PURCHASES)
    expect(page.locator('#purchaseList')).to_be_hidden()
    expect(page.locator('#cardImport')).to_be_hidden()
    event({'type': 'dismiss'})
    panel('recall', {})
    expect(page.locator('.visual-private')).to_be_visible()
    expect(page.locator('#artifactTitle')).to_be_hidden()
    event({'type': 'dismiss'})
    page.evaluate("document.body.classList.remove('privacy')")
    panel('recall', {})
    expect(page.locator('#artifactTitle')).to_have_text(ARTIFACT['title'])
    event({'type': 'dismiss'})
    event({'type': 'transcript', 'text': 'What is a prime number?'})
    event({'type': 'reply', 'text': 'A whole number greater than one with exactly two positive divisors.'})
    event({'type': 'state', 'value': 'listening'})
    expect(page.locator('#wReply')).to_be_visible()
    expect(page.locator('#wReply')).to_contain_text('two positive divisors')
    event({'type': 'transcript', 'text': 'Compare two cameras'})
    panel('artifact', {**ARTIFACT, 'id': 'comparison-test', 'title': 'camera choices', 'kind': 'comparison'})
    expect(page.locator('#artifactRows.comparison > li')).to_have_count(3)
    event({'type': 'transcript', 'text': 'Check off step three'})
    panel('artifact_step', {'step': 3, 'done': True})
    expect(page.locator('#wReply')).to_have_text('Open a saved checklist to check off a step.')
    event({'type': 'dismiss'})
    event({'type': 'transcript', 'text': 'What came into Gmail?'})
    panel('artifact', {**ARTIFACT, 'id': 'private-test', 'private': True,
                       'source': 'Gmail', 'title': 'Private inbox result'})
    expect(page.locator('#artifactKind')).to_contain_text('Gmail')
    expect(page.locator('#artifactTitle')).to_have_text('Private inbox result')
    page.get_by_role('checkbox').first.check()
    assert 'Private inbox result' not in page.evaluate('JSON.stringify(localStorage)')
    event({'type': 'reply', 'text': 'Private inbox content'})
    expect(page.locator('#mText')).not_to_contain_text('Private inbox content')
    event({'type': 'dismiss'})
    expect(page.locator('#wReply')).to_be_empty()
    expect(page.locator('#wHeard')).to_have_text('go ahead')
    page.evaluate("document.body.classList.add('privacy')")
    event({'type': 'transcript', 'text': 'Private question'})
    panel('artifact', {**ARTIFACT, 'id': 'other-private', 'private': True, 'title': 'Hidden inbox result'})
    event({'type': 'reply', 'text': 'Another private answer'})
    expect(page.locator('#wReply')).to_be_hidden()
    expect(page.locator('#wHeard')).to_be_hidden()
    expect(page.locator('.visual-private')).to_be_visible()
    assert 'Hidden inbox result' not in page.evaluate('JSON.stringify(localStorage)')
    assert not errors, errors
    context.close()


if __name__ == '__main__':
    with sync_playwright() as drivers:
        for engine in (drivers.chromium, drivers.webkit):
            browser = engine.launch(channel='chrome') if engine.name == 'chromium' else engine.launch()
            for width, height in [(1920, 1080), (1280, 720), (390, 844)]:
                directory = os.getenv('MONDAY_ANSWER_SHOTS') if engine.name == 'chromium' else None
                check(browser, width, height, Path(directory) if directory else None)
                print(f'{engine.name} {width}x{height} passed', flush=True)
            browser.close()

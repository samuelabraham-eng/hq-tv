"""Check the local room UI with isolated WebKit, synthetic events and mocked decisions."""
import argparse
import base64
import json
from pathlib import Path
import time

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:9770/'
DECISION = 'http://127.0.0.1:8765/api/codex-decision'
MODEL = 'Example model'
PREVIEW = 'http://127.0.0.1:8765/api/room-preview/' + '01' * 16
SYNTHETIC_TOKEN = 'ab' * 32


def check(browser, width, height, native, shots):
    context = browser.new_context(viewport={'width': width, 'height': height}, reduced_motion='reduce')
    if native:
        context.add_init_script("Object.defineProperty(window,'samuelHQRoomToken',{value:" +
                                json.dumps(SYNTHETIC_TOKEN) + "});")
    else:
        # Old cosmetic markers must grant no capability.
        context.add_init_script('window.samuelHQNativeRoom = true')
    context.route('**/*', lambda r: r.abort())
    context.route(BASE, lambda r: r.fulfill(path=ROOT/'TV14-board.html', content_type='text/html'))
    context.route(BASE+'*.js', lambda r: r.fulfill(path=ROOT/r.request.url.rsplit('/', 1)[-1],
                                                   content_type='text/javascript'))
    context.route(BASE+'api/board', lambda r: r.fulfill(json={'updates': []}))
    context.route(BASE+'api/alarm', lambda r: r.fulfill(json={'enabled': False}))
    context.route(BASE+'api/217pm-bookings', lambda r: r.fulfill(json={'state': 'unavailable'}))
    writes, sockets, commands, errors = [], [], [], []
    http_status = [200]

    def decision(route):
        headers = {'Access-Control-Allow-Origin': BASE.rstrip('/'), 'Access-Control-Allow-Methods': 'POST',
                   'Access-Control-Allow-Headers': 'Content-Type, X-Monday-Room-Token'}
        if route.request.method == 'OPTIONS':
            route.fulfill(status=204, headers=headers)
            return
        assert route.request.method == 'POST'
        assert route.request.headers.get('x-monday-room-token') == SYNTHETIC_TOKEN
        assert route.request.headers.get('origin') == BASE.rstrip('/')
        writes.append(route.request.post_data_json)
        route.fulfill(status=http_status[0], json={'accepted': http_status[0] == 200}, headers=headers)

    def connect(socket):
        sockets.append(socket)
        socket.on_message(lambda msg: commands.append(json.loads(msg)))

    context.route(DECISION, decision)
    context.route_web_socket('**/ws', connect)
    page = context.new_page()
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(BASE)

    def event(message):
        sockets[-1].send(json.dumps(message))

    def card(kind, **kwargs):
        event({'type': 'panel', 'name': 'codex_room', 'data': {'kind': kind, 'model': MODEL, **kwargs}})

    def shot(name):
        if not native or not shots:
            return
        shots.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(shots/f'{name}-{width}.png'), animations='disabled')

    def approval(request_id, expires=None):
        card('approval', title='allow access to this project?', summary='Codex requests permission to read the sample project folder.',
             rows=[{'label': 'Requested operation', 'detail': 'Read the sample project brief'}],
             requestId=request_id, expiresAt=expires if expires is not None else time.time()+120)

    expect(page.locator('#mText')).to_have_text('Checking microphone')
    expected_hello = {'type': 'hello', 'roomToken': SYNTHETIC_TOKEN} if native else {'type': 'hello'}
    assert any(msg == expected_hello for msg in commands)
    assert SYNTHETIC_TOKEN not in page.evaluate('JSON.stringify(localStorage) + document.body.innerText')
    event({'type': 'mic', 'ok': True})
    page.get_by_role('button', name='Ask Monday').click()
    page.get_by_role('button', name='Which models can I use?').click()
    expect(page.locator('#wState')).to_have_text('thinking')
    assert any(m.get('utterance') == 'Hey Monday, Which models can I use?' for m in commands)
    card('working', title='checking the room models', summary='Reading the models available to this conversation.')
    expect(page.locator('#sceneWait')).to_be_visible()
    expect(page.get_by_text('checking the room models')).to_have_count(0)
    shot('working')
    card('catalog', title='available models', summary='Models reported for this room.',
         rows=[{'label': f'Model {i}', 'detail': f'Sample model {i}'} for i in range(1, 16)])
    expect(page.locator('#artifactCount')).to_have_text('15 listed')
    size = 6 if width >= 850 else 3
    expect(page.locator('#artifactRows li')).to_have_count(size)
    expect(page.locator('#roomPageLabel')).to_contain_text('Page 1')
    expect(page.locator('#roomPrevious')).to_be_disabled()
    shot('catalog')
    event({'type': 'transcript', 'text': 'Hey Monday, next page.'})
    event({'type': 'panel', 'name': 'codex_page', 'data': {'direction': 'next'}})
    expect(page.locator('#roomPageLabel')).to_contain_text('Page 2')
    expect(page.locator('#artifactRows li strong').first).to_have_text(f'Model {size+1}')
    page.get_by_role('button', name='Previous').click()
    expect(page.locator('#artifactRows li strong').first).to_have_text('Model 1')
    card('answer', tools=['Sample calendar', 'Project notes', 'Project notes'],
         card={'kind': 'checklist', 'title': 'prepare for the shoot', 'summary': 'Three steps before leaving.',
               'rows': [{'label': 'Charge batteries', 'detail': 'Pack the spare.'},
                        {'label': 'Check the shot list', 'detail': 'Confirm the first setup.'},
                        {'label': 'Pack the tripod', 'detail': 'Bring the quick-release plate.'}]})
    expect(page.locator('#artifactTitle')).to_have_text('prepare for the shoot')
    expect(page.locator('#roomTools')).to_be_hidden()
    page.locator('#roomSources summary').click()
    expect(page.locator('#roomTools')).to_have_text('Sample calendar · Project notes')
    page.get_by_role('checkbox').first.check()
    expect(page.locator('#artifactCount')).to_have_text('1 of 3 done')
    event({'type': 'state', 'value': 'listening'})
    shot('answer')
    event({'type': 'transcript', 'text': 'check off step two'})
    event({'type': 'panel', 'name': 'artifact_step', 'data': {'step': 2, 'done': True}})
    expect(page.get_by_role('checkbox').nth(1)).to_be_checked()
    expect(page.locator('#roomTools')).to_contain_text('Project notes')
    expect(page.locator('#artifactKind')).to_contain_text(MODEL)
    assert 'prepare for the shoot' not in page.evaluate('JSON.stringify(localStorage)')
    preview_requests = []
    chart_data = page.evaluate("""() => {
        const c = document.createElement('canvas'); c.width=680; c.height=360;
        const g=c.getContext('2d'); g.fillStyle='#f1ebdf'; g.fillRect(0,0,680,360);
        g.fillStyle='#211b16'; g.font='bold 26px sans-serif'; g.fillText('Editing time by stage',32,51);
        const rows=[['Assembly',75],['Color',40],['Sound',25]];
        g.font='19px sans-serif';
        rows.forEach(([name,value],i) => {
          const y=115+72*i; g.fillStyle='#211b16';g.fillText(name,32,y);
          g.fillStyle='#7b6944';g.fillRect(186,y-18,value*4,22);
          g.fillStyle='#211b16';g.fillText(value+' min',211+value*4,y);
        });
        return c.toDataURL('image/png').split(',')[1];
    }""")
    def preview_response(route):
        assert 'x-monday-room-token' not in route.request.headers
        preview_requests.append(route.request.headers.get('origin'))
        route.fulfill(body=base64.b64decode(chart_data), content_type='image/png',
                      headers={'Access-Control-Allow-Origin': BASE.rstrip('/')})
    context.route(PREVIEW, preview_response)
    image_panel = dict(title='your editing time', summary='Assembly took the most time in this sample.',
                       preview={'kind':'image', 'name':'editing-time.png', 'url':PREVIEW})
    card('answer', **image_panel)
    expect(page.locator('#roomCaption')).to_have_text('editing-time.png')
    page.wait_for_function("document.querySelector('#roomPreview img')?.naturalWidth === 680")
    assert preview_requests == [BASE.rstrip('/')]
    assert page.locator('#roomPreview img').evaluate("""el => getComputedStyle(el).objectFit === 'contain' &&
        el.getBoundingClientRect().right <= innerWidth && el.crossOrigin === 'anonymous'""")
    shot('image')
    page.evaluate("document.body.classList.add('privacy')")
    expect(page.locator('#roomPreview img')).to_have_count(0)
    card('answer', **image_panel)
    expect(page.locator('#roomPreview img')).to_have_count(0)
    page.evaluate("document.body.classList.remove('privacy')")
    for bad in ['https://example.com/photo.png', PREVIEW+'?source=other', PREVIEW.replace('8765','8766')]:
        card('answer', title='unavailable preview', preview={'kind':'image','url':bad,'name':'ignore'})
        expect(page.locator('#roomPreview img')).to_have_count(0)
    assert len(preview_requests) == 1
    approval('operation-one')
    if not native:
        expect(page.locator('#roomDecisionStatus')).to_contain_text('Open Samuel HQ on this Mac')
        expect(page.locator('#roomAllow')).to_be_hidden()
        assert writes == []
        context.close()
        return
    expect(page.locator('#roomAllow')).to_be_visible()
    expect(page.locator('#roomDeny')).to_be_visible()
    assert writes == []
    shot('approval')
    page.get_by_role('button', name='Deny', exact=True).click()
    expect(page.locator('#roomDecisionStatus')).to_have_text('Request denied.')
    assert writes == [{'requestId': 'operation-one', 'allow': False}]
    approval('operation-one')
    expect(page.locator('#roomAllow')).to_be_hidden()
    approval('expired-operation', time.time()-1)
    expect(page.locator('#roomAllow')).to_be_hidden()
    approval('operation-two')
    page.get_by_role('button', name='Allow once').click()
    expect(page.locator('#roomDecisionStatus')).to_have_text('Allowed for this request.')
    assert writes[-1] == {'requestId': 'operation-two', 'allow': True}
    assert len(writes) == 2
    approval('operation-three')
    card('working', title='continuing the conversation')
    expect(page.locator('#roomAllow')).to_be_hidden()
    http_status[0] = 409
    approval('server-expired')
    page.get_by_role('button', name='Allow once').click()
    expect(page.locator('#roomDecisionStatus')).to_have_text('This request is no longer available.')
    expect(page.locator('#roomAllow')).to_be_hidden()
    approval('live-expiry', time.time()+1.25)
    expect(page.locator('#roomAllow')).to_be_visible()
    expect(page.locator('#roomDecisionStatus')).to_contain_text('expired', timeout=4000)
    expect(page.locator('#roomAllow')).to_be_hidden()
    page.evaluate("document.body.classList.add('privacy')")
    approval('private-operation')
    expect(page.locator('.visual-private')).to_be_visible()
    expect(page.locator('#roomAllow')).to_be_hidden()
    expect(page.locator('#artifactTitle')).to_be_empty()
    event({'type': 'dismiss'})
    expect(page.locator('#veil')).to_be_hidden()
    assert len(writes) == 3
    assert all('roomToken' not in msg or msg.get('type') == 'hello' for msg in commands)
    first_socket = sockets[-1]
    first_socket.close()
    page.wait_for_function("document.getElementById('mText').textContent === 'Checking microphone'", timeout=9000)
    assert len(sockets) >= 2 and commands.count(expected_hello) >= 2
    assert not errors, errors
    context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.webkit.launch(headless=True)
        for width, height in [(1920, 1080), (1280, 720), (390, 844)]:
            check(browser, width, height, True, args.shots)
            print(f'WebKit native view {width}x{height} passed', flush=True)
        check(browser, 1280, 720, False, None)
        print('WebKit browser preview kept decisions read-only')
        browser.close()

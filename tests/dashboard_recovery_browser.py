"""No live network, credentials or microphone. Test real TV14 against interrupted feeds."""
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:9770/'
TASK = {'date':'2026-01-08', 'course':'ART', 'item':'Practice exercise',
        'due_at':'2026-01-08T22:30:00-05:00'}
CHECK = {'date':'2026-01-08','checked_at':'2026-01-08T17:00:00-05:00','ready_for_review':[]}
CURRENT = {'generated':'2026-01-08T18:57:00','today':{'school_coverage':'reviewed',
           'school_check':CHECK, 'school_next':[TASK]},'alerts':[
           {'severity':'history','text':'Old mail'}, {'severity':'critical','kind':'mail','text':'Sample reply'}]}


def check(browser, width, height, mode):
    context = browser.new_context(viewport={'width':width,'height':height}, reduced_motion='reduce',
                                  timezone_id='America/Los_Angeles')
    context.add_init_script("window.samuelHQRoomToken='ab'.repeat(32)")
    context.route('**/*', lambda route: route.abort())
    context.route(BASE, lambda r:r.fulfill(path=ROOT/'TV14-board.html', content_type='text/html'))
    context.route(BASE+'*.js', lambda r:r.fulfill(path=ROOT/r.request.url.rsplit('/',1)[-1],
                                                  content_type='text/javascript'))
    context.route(BASE+'api/alarm', lambda r:r.fulfill(json={'enabled':False}))
    context.route(BASE+'api/217pm-bookings', lambda r:r.fulfill(json={'state':'unavailable'}))
    state = dict(CURRENT)
    context.route(BASE+'api/board', lambda r:r.fulfill(json=state) if state else r.abort())
    sockets, commands, errors = [], [], []

    def connect(ws):
        sockets.append(ws)
        ws.on_message(lambda text:commands.append(json.loads(text)['type']))

    context.route_web_socket('**/ws', connect)
    page = context.new_page()
    page.on('pageerror', lambda e:errors.append(str(e)))
    page.clock.install(time='2026-01-08T23:57:00Z')
    page.goto(BASE)
    page.wait_for_function('ws?.readyState === 1')

    def event(kind, **kw):
        sockets[-1].send(json.dumps({'type':kind,**kw}))

    def panel(kind, **kw):
        event('panel',name='codex_room',data={'kind':kind,**kw})

    def refresh():
        page.evaluate('poll()')

    node = page.locator
    if mode == 'board':
        expect(node('#todayRows')).to_contain_text('10:30 PM ET', timeout=2000)
        expect(node('#todayRows')).to_contain_text('5:00 PM ET')
        expect(node('#needMid')).to_have_text('Practice exercise')
        expect(node('#schoolLink')).to_be_visible()
        page.evaluate("document.querySelector('#privBtn').click()")
        for target in ('#alertRows','#schoolLink','#todayRows','#needMid'):
            expect(node(target)).to_be_hidden()
        assert 'Sample reply' not in node('body').inner_text()
        page.evaluate("document.querySelector('#privBtn').click()")
        state.update(today={'school_check':CHECK,'school_coverage':'unverified','school_next':[]})
        refresh()
        expect(node('#todayRows')).to_contain_text('Deadlines not verified')
        expect(node('#needMid')).not_to_have_text('No action reported')
        expect(node('#needSub')).to_contain_text('Alerts')
        expect(node('#alertRows .row').first).to_contain_text('Sample reply')
        state.update(systems=[{'name':'monday','state':'down'}])
        refresh()
        expect(node('#needSub')).to_contain_text('Reload the board')
        state.update(systems=[{'name':'disk','state':'down','detail':'Low space'}])
        refresh()
        expect(node('#needMid')).to_have_text('Free up space on the MacBook')
        state.update(systems=[], alerts=[{'severity':'history','text':'Old mail'}])
        refresh()
        expect(node('#needMid')).to_have_text('No action reported')
        state.clear()
        refresh()
        expect(node('#todayRows')).to_contain_text('unavailable')
        expect(node('#alertRows')).to_contain_text('unavailable')
        expect(node('#schoolLink')).to_be_hidden()
        expect(node('#stamp')).to_have_class('stamp stale')
        state.update(CURRENT)
        refresh()
        expect(node('#todayRows')).to_contain_text('Practice exercise')
        expect(node('#alertRows')).to_contain_text('Sample reply')
        expect(node('#stamp')).not_to_have_class('stamp stale')
        expect(node('#schoolLink')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    else:
        event('transcript',text='Hey Monday, compare sample durations',final=True)
        panel('working',phase='tool',summary='Reviewing sample durations')
        expect(node('#roomProgress')).to_have_text('Codex is using a tool')
        page.clock.fast_forward(15500)
        page.wait_for_timeout(80)
        assert commands.count('ping') == 1, commands
        event('pong')
        page.wait_for_timeout(100)
        page.clock.fast_forward(6500)
        expect(node('#roomQuiet')).to_be_visible()
        assert len(sockets) == 1
        panel('working',phase='answering',liveCard={'summary':'','title':'editing time saved',
              'kind':'comparison','rows':[{'label':'Rough cut','detail':'24 min'}]})
        expect(node('#firstRoomRows')).to_contain_text('24 min')
        expect(node('#roomQuiet')).to_be_hidden()
        page.clock.fast_forward(15500)
        page.wait_for_timeout(100)
        assert commands.count('ping') == 2
        page.clock.fast_forward(5500)
        expect(node('#mText')).to_have_text('Monday is offline',timeout=1700)
        expect(node('#firstRoomView')).to_be_hidden()
        page.clock.fast_forward(5200)
        page.wait_for_function('ws?.readyState === 1')
        assert len(sockets) == 2
        event('room_resume',data={'phase':'working','summary':'Still comparing','active':'Compare samples',
                                  'elapsed':47,'queue':['Include sound']})
        expect(node('#roomElapsed')).to_have_text(re.compile('0:4[789] elapsed'))
        expect(node('#roomQueueText')).to_have_text('1 follow-up queued')
        panel('error',title='Room request interrupted',summary='Waiting requests were cleared.',queueCleared=True)
        expect(node('#artifactTitle')).to_have_text('Room request interrupted')
        expect(node('#roomQueueList')).to_be_empty()
        expect(node('#roomQueue')).to_be_hidden()
        expect(node('#roomElapsed')).to_be_empty()
        assert commands.count('hello') == 2 and not {'simulate','cancel'}.intersection(commands), commands
        page.evaluate("openComposer()")
        node('#askInput').fill('A draft that must stay local')
        sockets[-1].close()
        expect(node('#askNotice')).to_contain_text('offline')
        expect(node('#askInput')).to_have_value('A draft that must stay local')
        page.clock.fast_forward(5200)
        page.wait_for_function('ws?.readyState === 1')
        expect(node('#askNotice')).to_be_empty()
        expect(node('#askInput')).to_have_value('A draft that must stay local')
        assert commands.count('hello') == 3 and not {'simulate','cancel'}.intersection(commands), commands
    assert not errors, errors
    context.close()


if __name__ == '__main__':
    with sync_playwright() as drivers:
        for engine in (drivers.webkit, drivers.chromium):
            browser = engine.launch(channel='chrome') if engine.name == 'chromium' else engine.launch()
            for mode in ('board','socket'):
                for size in [(1280,720),(390,844),(1920,1080)]:
                    check(browser,*size,mode)
                    print(engine.name, mode, *size, 'passed',flush=True)
            browser.close()

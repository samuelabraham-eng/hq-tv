"""Check the opening board in a browser using only intercepted fixture data."""
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


BOARD = Path(__file__).resolve().parents[1] / 'TV14-board.html'
BASE = 'http://127.0.0.1:19770/'
STUDIO = 'https://217pm.org/studio/'
FRESH = {
    'state': 'live', 'checkedAt': '2026-12-07T18:22:00Z',
    'newCount': 2, 'inquiries': [
        {'projectType': 'Portraits', 'createdAt': '2026-12-07T12:00:00Z'},
        {'projectType': 'Commercial', 'createdAt': '2026-12-06T12:00:00Z'},
    ],
    'upcomingCount': 2,
    'shoots': [
        {'title': 'Fixture shoot', 'date': '2026-12-09', 'start': '17:15', 'end': '18:00'},
        {'title': 'Later shoot', 'date': '2026-12-10', 'start': '10:00', 'end': '11:00'},
    ],
}
UPDATE = {'project': 'Example project', 'note': 'The review is ready.', 'time': '2026-12-07 13:25'}


def check(browser, width, height):
    context = browser.new_context(viewport={'width': width, 'height': height},
                                  timezone_id='America/Los_Angeles')
    context.route('**/*', lambda route: route.abort())
    context.route_web_socket('**/*', lambda socket: None)
    context.route(BASE, lambda route: route.fulfill(path=BOARD, content_type='text/html'))
    context.route(BASE + 'api/board', lambda route: route.fulfill(json={'updates': [UPDATE]}))
    context.route(BASE + 'api/alarm', lambda route: route.fulfill(json={'enabled': False}))
    context.route(STUDIO, lambda route: route.fulfill(body='Mock studio'))
    state = dict(FRESH)
    context.route(BASE + 'api/217pm-bookings', lambda route: route.fulfill(json=state))
    opened = []

    def open_workspace(route):
        assert route.request.method == 'POST'
        opened.append(route.request.post_data_json)
        route.fulfill(json={'opened': True})

    context.route(BASE + 'api/open-workspace', open_workspace)
    page = context.new_page()
    failures = []
    page.on('pageerror', lambda error: failures.append(str(error)))
    page.goto(BASE)

    expect(page.locator('#bookingInquiries')).to_have_text('2 to reply to')
    expect(page.locator('#needMid')).to_have_text('Reply to studio inquiries')
    expect(page.locator('#bookingLatest')).to_contain_text('Portraits')
    expect(page.locator('#bookingShoot')).to_have_text('Dec 9 · 5:15 PM ET')
    expect(page.locator('#bookingTitle')).to_have_text('Fixture shoot · +1 more')
    expect(page.locator('#bookingStamp')).to_contain_text('1:22 PM ET')
    expect(page.locator('#updateList')).to_contain_text(UPDATE['note'])
    assert page.locator('#tBookings').bounding_box()['y'] < height / 2
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    for selector in ('#bookingStamp', '#bookingShoot', '#bookingTitle', '#bookingLatest'):
        assert page.locator(selector).evaluate(
            "(el) => el.getBoundingClientRect().bottom <= el.closest('section').getBoundingClientRect().bottom")

    page.locator('#privBtn').click()
    for selector in ('#bookingShoot', '#bookingTitle', '#bookingLatest', '#updateList'):
        expect(page.locator(selector)).to_be_hidden()
    expect(page.locator('#bookingPrivate')).to_have_text('2 confirmed')
    expect(page.locator('#bookingPrivate')).to_be_visible()
    page.reload()
    expect(page.locator('#bookingTitle')).to_be_hidden()
    page.locator('#privBtn').click()

    with page.expect_popup() as opened_studio:
        page.get_by_role('link', name='Open studio').click()
    assert opened_studio.value.url == STUDIO
    assert page.url == BASE

    for label in ('Systems & projects', 'Idea Lab'):
        page.get_by_role('button', name=label).click()
        expect(page.locator('#workspaceNotice')).to_have_text(label + ' opened.')
    assert opened == [{'workspace': 'systems'}, {'workspace': 'ideas'}]
    page.route('**/api/open-workspace', lambda route: route.abort())
    page.get_by_role('button', name='Idea Lab').click()
    expect(page.locator('#workspaceNotice')).to_contain_text('Could not open Idea Lab')

    state['state'] = 'stale'
    page.evaluate('pollBookings()')
    expect(page.locator('#bookingProblem')).to_have_text('Studio update delayed')
    expect(page.locator('#bookingSummary')).to_be_hidden()
    expect(page.locator('#bookingStamp')).to_contain_text('Last verified')
    page.route('**/api/217pm-bookings', lambda route: route.abort())
    page.evaluate('pollBookings()')
    expect(page.locator('#bookingProblem')).to_have_text('Studio feed unavailable')
    expect(page.locator('#bookingSummary')).to_be_hidden()
    page.unroute('**/api/217pm-bookings')

    state.update(state='live', inquiries=[], newCount=0, shoots=[], upcomingCount=0)
    page.evaluate('pollBookings()')
    expect(page.locator('#bookingInquiries')).to_have_text('All caught up')
    expect(page.locator('#bookingShoot')).to_have_text('None scheduled')
    expect(page.locator('#bookingTitle')).to_be_empty()
    page.evaluate("""renderBoard({
        money:{state:'live',spent:1},updates:[],
        systems:[{name:'disk',state:'live',detail:'Healthy'},
                 {name:'power',state:'unknown',detail:'not reported'}],
        today:{school_check:{date:'2026-12-07',ready_for_review:['Fixture review']}}
    })""")
    expect(page.locator('#needMid')).to_have_text('Fixture review')
    expect(page.locator('#needSub')).to_contain_text('Dec 7, 2026')
    expect(page.locator('#todayRows')).to_contain_text('Latest school check')
    expect(page.locator('#schoolLink')).to_be_visible()
    page.unroute('**/api/open-workspace')
    page.locator('#schoolLink').click()
    expect(page.locator('#schoolNotice')).to_have_text('school check opened.')
    assert opened[-1] == {'workspace': 'school'}
    expect(page.locator('#sysGrid .sysrow')).to_have_count(1)
    expect(page.locator('#sysMissingCount')).to_have_text('1 system not reporting')
    expect(page.locator('#sysMissingNames')).to_be_hidden()
    page.locator('#sysMissingCount').click()
    expect(page.locator('#sysMissingNames')).to_have_text('power')
    expect(page.locator('#sysMissingNames')).to_be_visible()
    expect(page.locator('#tSpend')).to_be_visible()
    expect(page.locator('#tMoney')).to_be_visible()
    expect(page.locator('#tWorkspaces')).to_be_hidden()
    expect(page.locator('#tUpdates')).to_be_hidden()
    expect(page.locator('.wb button[data-workspace="systems"]')).to_be_visible()
    assert failures == [], failures
    context.close()


if __name__ == '__main__':
    with sync_playwright() as drivers:
        for engine in [drivers.chromium, drivers.webkit]:
            browser = engine.launch(channel='chrome') if engine.name == 'chromium' else engine.launch()
            for width, height in [(1440, 900), (1280, 720), (390, 844)]:
                check(browser, width, height)
                print(f'{engine.name} {width}x{height} passed')
            browser.close()

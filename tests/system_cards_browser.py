"""Exercise source cards through the room board's real WebSocket handler."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:19770/'
SCHOOL = {'title': 'Submit the sample outline', 'course': 'ENG 101', 'date': '2026-12-11', 'days_left': 5}
TASK = {'text': 'Pack the camera bag', 'area': 'Studio', 'when': 'tonight', 'done': False}
UPDATE = {'when': '2026-12-05 09:30', 'machine': 'Studio Mac', 'project': 'Archive', 'note': 'Backup finished'}


def check(browser, width, height, shots):
    context = browser.new_context(viewport={'width': width, 'height': height})
    context.route('**/*', lambda route: route.abort())
    context.route(BASE, lambda route: route.fulfill(path=ROOT / 'TV14-board.html', content_type='text/html'))
    for filename in ('system-cards.js', 'card-import.js'):
        context.route(BASE + filename, lambda route: route.fulfill(
            path=ROOT / route.request.url.rsplit('/', 1)[-1], content_type='text/javascript'))
    for path in ('api/board', 'api/alarm', 'api/217pm-bookings'):
        context.route(BASE + path, lambda route: route.fulfill(json={}))
    sockets = []
    context.route_web_socket('**/ws', lambda socket: sockets.append(socket))
    page = context.new_page()
    page.goto(BASE)
    page.wait_for_function('typeof showSystemCard === "function" && ws.readyState === 1')

    def send(name, data):
        sockets[0].send(json.dumps({'type':'transcript', 'text':f'Show {name}', 'final': True}))
        sockets[0].send(json.dumps({'type':'panel', 'name':name, 'data':data}))

    for name, data, title, expected in [
        ('mcp', {'checked':'2026-12-06T10:00:00Z', 'rows':[
            {'name':'Sample remote', 'status':'Sign-in required'},
            {'name':'Sample local', 'status':'Local process configured · availability untested'}]},
         'MCP connections', 'Sign-in required'),
        ('todo', {'items':[TASK]}, 'open tasks', 'Pack the camera bag'),
        ('fleet', {'entries':[UPDATE]}, 'project updates', '2026-12-05 09:30'),
        ('school', {'items':[SCHOOL], 'generated':'2026-09-20T04:15:00-04:00'}, 'recorded deadlines', 'Sep 20, 2026'),
        ('brief', {'date':'Sunday, December 6', 'weather':'Cloudy this morning.', 'todos':[TASK],
                   'school':[SCHOOL], 'schoolGenerated':'2026-09-20T04:15:00-04:00', 'fleet':UPDATE},
         'your daily brief', 'Ledger prepared Sep 20, 2026')
    ]:
        send(name, data)
        expect(page.locator('#artifactTitle')).to_have_text(title)
        expect(page.locator('#artifactView')).to_contain_text(expected)
        if shots:
            page.screenshot(path=str(shots / f'{name}-{width}.png'), animations='disabled')
    assert page.evaluate("!JSON.stringify(localStorage).includes('Pack the camera bag')")
    send('school', {'state':'unavailable'})
    expect(page.locator('#artifactSummary')).to_have_text('The school ledger is unavailable.')
    send('fleet', {'entries':[]})
    expect(page.locator('#artifactSummary')).to_have_text('No dated updates in the session log.')
    page.evaluate("document.body.classList.add('privacy')")
    send('todo', {'items':[TASK]})
    expect(page.locator('#artifactView')).to_be_hidden()
    expect(page.locator('#artifactRows')).to_be_empty()
    context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='chrome')
        for width, height in [(1920,1080), (390,844)]:
            check(browser, width, height, args.shots)
        browser.close()
    print('Source card rendering, attribution and privacy passed at both widths.')

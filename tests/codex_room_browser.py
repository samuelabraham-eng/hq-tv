"""Check the local room UI with isolated WebKit, synthetic events and mocked decisions."""
import argparse
import base64
import json
from pathlib import Path
import re
import time

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:9770/'
DECISION = 'http://127.0.0.1:8765/api/codex-decision'
MODEL = 'Example model'
PREVIEW = 'http://127.0.0.1:8765/api/room-preview/' + '01' * 16
HTML_PREVIEW = 'http://127.0.0.1:8765/api/room-preview/' + '02' * 16
SYNTHETIC_TOKEN = 'ab' * 32
SKILLS = [
    ('Animation timing','Motion Toolkit','Tune transitions and stagger sequences. Adjust pacing across a whole sequence and review where each movement begins and ends.'),
    ('Audio cleanup','Sound Desk','Remove room tone and tame loud peaks.'),
    ('Brief builder','user','Turn client notes into a production brief.'),
    ('Caption review','Studio Tools','Review subtitles for clarity and timing.'),
    ('Color match','Studio Tools','Match shots from different cameras. Review highlights, skin tones and neutral areas for matching color across the edit.'),
    ('Contrast review','Design Kit','Check text and controls for readable contrast.'),
    ('Export review','Studio Tools','Verify frame size, color and audio before delivery.'),
    ('Frame notes','Motion Toolkit','Mark exact frames that need changes.'),
    ('Image resize','Studio Tools','Prepare portrait and landscape exports. Confirm the size and crop of the finished images across different delivery formats.'),
    ('Location brief','user','Gather access details and a short shot list.'),
    ('Motion review','Motion Toolkit','Find distracting movement in a draft.'),
    ('Shot list','user','Organize coverage across locations.'),
    ('Storyboard','Design Kit','Lay out a visual sequence.'),
    ('Type proof','Design Kit','Review layout and line breaks.'),
]


def check_live_voice(page, card, event, commands, shot):
    def voice(mode, remaining=0, level=0, partial=''):
        event({'type':'panel','name':'room_voice','data':{
            'mode':mode,'remainingMs':remaining,'level':level,'partial':partial}})

    def selection():
        return [m['surfaceId'] for m in commands if m['type'] == 'room_surface'][-1]

    event({'type':'dismiss'})
    voice('wake')
    expect(page.locator('#boardVoiceMode')).to_have_text('Say “Hey Monday”')
    expect(page.locator('#boardVoiceWords')).to_be_empty()
    board_selection = selection()
    assert re.fullmatch(r'[a-f0-9-]{36}',board_selection)
    for level in [.07,.18,.56,.82,.59,.31,.12,.18,.72,.94,.60,.28,.55,.82,.68,.36,.75]:
        voice('hearing',level=level,partial='Hey Monday, what time is it?')
    expect(page.locator('#boardVoiceWords')).to_have_text('Hey Monday, what time is it?')
    expect(page.locator('#boardVoiceMeter')).to_be_visible()
    expect(page.locator('#boardVoiceMeter i')).to_have_count(17)
    expect(page.locator('#boardVoiceMeter i').last).to_have_attribute('style','--voice-sample: 0.75;')
    expect(page.locator('#boardVoiceMeter i').nth(-2)).to_have_attribute('style','--voice-sample: 0.36;')
    assert page.locator('#boardVoiceWords').evaluate("el => el.getBoundingClientRect().right <= innerWidth")
    if page.viewport_size['width'] >= 1100:
        page.wait_for_function("document.querySelector('.wb').getBoundingClientRect().bottom <= document.querySelector('#monday').getBoundingClientRect().top")
    shot('voice-board-live-words')
    voice('hearing',level=.72,partial='Hey Monday, keep the current result visible while you organize the comparison and show me what changed in the rough cut, color correction, and delivery.')
    expect(page.locator('#boardVoiceWords')).to_contain_text('color correction')
    if page.viewport_size['width'] >= 1100:
        page.wait_for_function("document.querySelector('.wb').getBoundingClientRect().bottom <= document.querySelector('#monday').getBoundingClientRect().top")
    if page.viewport_size['width'] >= 1100 and page.viewport_size['height'] <= 800:
        expect(page.locator('#workspaceMoneyStatus')).to_be_hidden()
        expect(page.locator('#openFinances')).to_be_visible()
        assert page.locator('#openFinances').evaluate(
            "node => node.getBoundingClientRect().bottom <= node.closest('#tWorkspaces').getBoundingClientRect().bottom")
    shot('voice-board-long-words')
    voice('ready',remaining=200)
    expect(page.locator('#boardVoiceMode')).to_have_text('Say “Hey Monday”',timeout=1600)
    expect(page.locator('#boardVoiceWords')).to_be_empty()
    expect(page.locator('#boardVoiceMeter')).to_be_hidden()

    event({'type':'transcript','text':'Hey Monday, what is my name?','final':True})
    event({'type':'reply','text':'Your name is Samuel Abraham.','public':True,'label':'Name'})
    reply = page.locator('#wReply')
    expect(reply).to_be_visible()
    reply_selection = selection()
    assert reply_selection != board_selection
    voice('ready',remaining=47000)
    expect(page.locator('#roomVoiceMode')).to_have_text('Listening')
    expect(page.locator('#roomVoiceTime')).to_have_text(re.compile(r'0:4[67]'))
    expect(reply).to_be_visible()
    shot('voice-reply-listening')
    page.locator('#wakeType').click()
    page.locator('#askInput').fill('Make it larger')
    page.locator('#askInput').press('Enter')
    expect(page.locator('#roomProgress')).to_have_text('Request sent')
    event({'type':'panel','name':'room_transform','data':{
        'op':'larger','target':'primary','surfaceId':board_selection}})
    expect(page.locator('#roomProgress')).to_be_empty()
    expect(reply).to_have_css('zoom','1')
    event({'type':'panel','name':'room_transform','data':{
        'op':'larger','target':'primary','surfaceId':reply_selection}})
    expect(reply).to_have_css('zoom','1.25')

    event({'type':'transcript','text':'Rework that as a quick explanation','final':True})
    card('working',phase='preparing')
    expect(page.locator('#roomProgress')).to_have_text('Preparing Codex')
    voice('hearing',remaining=43000,level=.22,partial='Could you include')
    expect(page.locator('#roomVoiceWords')).to_have_text('Could you include')
    for level in [.12,.40,.85,.92,.46,.18,.55,.82,.51,.20,.54,.82,.96,.52,.28,.49,.82]:
        voice('hearing',remaining=42000,level=level,partial='Could you include one more example?')
    expect(page.locator('#roomVoiceWords')).to_have_text('Could you include one more example?')
    expect(page.locator('#roomVoiceMeter')).to_be_visible()
    expect(page.locator('#roomVoiceMeter i').last).to_have_attribute('style','--voice-sample: 0.82;')
    expect(page.locator('#roomVoiceMeter i').nth(-2)).to_have_attribute('style','--voice-sample: 0.49;')
    expect(reply).to_be_visible()
    event({'type':'panel','name':'room_followup','data':{'status':'queued','position':1,'queue':['One more example']}})
    expect(page.locator('#roomQueueText')).to_have_text('1 follow-up queued')
    shot('voice-busy-live-words')
    voice('transcribing',level=0,partial='Could you include one more example?')
    expect(page.locator('#roomVoiceMode')).to_have_text('Transcribing')
    event({'type':'panel','name':'room_notice','data':{'settled':True,'text':'That rewrite could not finish.'}})
    expect(page.locator('#roomProgress')).to_be_empty()
    expect(page.locator('#roomVoiceNotice')).to_have_text('That rewrite could not finish.')
    expect(reply).to_have_css('zoom','1.25')
    voice('ready',remaining=38000)
    expect(page.locator('#roomVoiceMode')).to_have_text('Listening')
    expect(page.locator('#roomVoiceWords')).to_be_empty()
    shot('voice-rewrite-settled')
    page.emulate_media(reduced_motion='reduce')
    voice('hearing',level=.2,partial='Reduced motion test')
    expect(page.locator('#roomVoiceWords')).to_have_text('Reduced motion test')
    bar = page.locator('#roomVoiceMeter i').first
    expect(bar).to_have_css('transition-duration','0s')
    transform_before = bar.evaluate('node => getComputedStyle(node).transform')
    voice('hearing',level=.9,partial='Reduced motion test still visible')
    expect(page.locator('#roomVoiceWords')).to_contain_text('still visible')
    expect(bar).to_have_css('transform',transform_before)
    shot('voice-reduced-motion')
    page.emulate_media(reduced_motion='no-preference')

    event({'type':'mic','ok':True,'disabled':True})
    voice('hearing',remaining=40000,level=.97,partial='Ignored while muted')
    expect(page.locator('#roomVoiceMode')).to_have_text('Microphone off')
    expect(page.locator('#roomVoiceWords')).to_be_empty()
    expect(page.locator('#roomVoiceMeter')).to_be_hidden()
    event({'type':'mic','ok':True,'disabled':False})
    expect(page.locator('#roomVoiceWords')).to_be_empty()
    voice('hearing',remaining=40000,level=.85,partial='Private fixture words')
    expect(page.locator('#roomVoiceWords')).to_have_text('Private fixture words')
    page.locator('#scenePrivacy').click()
    expect(page.locator('#roomVoiceWords')).to_be_empty()
    voice('hearing',remaining=40000,level=.85,partial='Private fixture words')
    expect(page.locator('#roomVoiceWords')).to_be_empty()
    expect(page.locator('#roomVoiceMeter')).to_be_hidden()
    assert all('fixture words' not in json.dumps(m).lower()
               for m in commands if m['type'] == 'room_surface')
    page.locator('#scenePrivacy').click()
    event({'type':'dismiss'})
    expect(page.locator('#boardVoiceWords')).to_be_empty()
    expect(page.locator('#boardVoiceMeter')).to_be_hidden()


def check_current_display(page, card, event, commands, shot):
    def transform(op, target='primary', **fields):
        event({'type':'panel', 'name':'room_transform', 'data':{'op':op, 'target':target, **fields}})

    def surface():
        return [m['data'] for m in commands if m['type'] == 'room_surface'][-1]

    event({'type':'dismiss'})
    expect(page.locator('#veil')).to_be_hidden()
    assert surface()['kind'] == 'board' and not surface()['summary']
    assert 'Time' in surface()['labels'] and '217PM Bookings' in surface()['labels']
    transform('focus','217PM Bookings')
    expect(page.locator('#tBookings')).to_have_attribute('data-room-focus','')
    transform('reset')
    event({'type':'panel','name':'room_notice','data':{'text':'I hear you.'}})
    expect(page.locator('#boardVoiceNotice')).to_have_text('I hear you.')
    expect(page.locator('#boardVoiceNotice')).to_be_visible()
    shot('current-board-mic')
    transform('larger','Time')
    expect(page.locator('#board .clock')).to_have_css('zoom','1.25')
    transform('undo')
    transform('larger','title')
    expect(page.locator('#board h1')).to_have_css('zoom','1.25')
    transform('undo')
    expect(page.locator('#board h1')).to_have_css('zoom','1')

    event({'type':'transcript','text':'Hey Monday, what is my name?','final':True})
    event({'type':'reply','text':'You’re Samuel.','public':True,'label':'Name'})
    reply = page.locator('#wReply')
    expect(reply).to_have_text('You’re Samuel.')
    assert surface() == {'kind':'reply','labels':['Name'],'title':'Name','summary':'You’re Samuel.'}
    previous = reply.element_handle()
    transform('larger','Name')
    transform('larger','Samuel')
    expect(reply).to_have_css('zoom','1.5')
    assert previous.evaluate("node => node === document.querySelector('#wReply')")
    shot('current-reply-larger')
    baseline_color = reply.evaluate('node => getComputedStyle(node).color')
    baseline_alignment = reply.evaluate('node => getComputedStyle(node).textAlign')
    baseline_weight = reply.evaluate('node => getComputedStyle(node).fontWeight')
    transform('style','all',style={'color':'blue'})
    expect(reply).to_have_css('color','rgb(124, 175, 255)')
    expect(reply).to_have_css('font-weight',baseline_weight)
    expect(reply).to_have_css('text-align',baseline_alignment)
    expect(reply).to_have_text('You’re Samuel.')
    assert previous.evaluate("node => node === document.querySelector('#wReply')")
    shot('native-style-blue')
    transform('undo')
    expect(reply).to_have_css('color',baseline_color)
    expect(reply).to_have_css('zoom','1.5')
    shot('native-style-undo')
    transform('style','all',style={'color':'blue','weight':'normal','align':'center'})
    expect(reply).to_have_css('color','rgb(124, 175, 255)')
    expect(reply).to_have_css('font-weight','400')
    expect(reply).to_have_css('text-align','center')
    transform('undo')
    expect(reply).to_have_css('color',baseline_color)
    expect(reply).to_have_css('font-weight',baseline_weight)
    expect(reply).to_have_css('text-align',baseline_alignment)
    transform('sequence',steps=[
        {'op':'style','target':'all','style':{'color':'teal'}},
        {'op':'larger','target':'primary'}
    ])
    expect(reply).to_have_css('color','rgb(136, 210, 198)')
    expect(reply).to_have_css('zoom','1.75')
    transform('undo')
    expect(reply).to_have_css('color',baseline_color)
    expect(reply).to_have_css('zoom','1.5')
    transform('sequence',steps=[
        {'op':'larger','target':'primary'},
        {'op':'style','target':'all','style':{'color':'url(example.png)'}}
    ])
    expect(page.locator('#roomVoiceNotice')).to_have_text('That display change is unavailable.')
    expect(reply).to_have_css('zoom','1.5')
    expect(reply).to_have_css('color',baseline_color)
    event({'type':'state','value':'listening'})
    expect(reply).to_have_css('zoom','1.5')
    event({'type':'transcript','text':'Hey Monday, compare edit time','final':True})
    card('working',phase='tool',summary='Reviewing sample edit times',model='gpt-6.3-astra',effort='ultra',speed='fast')
    event({'type':'panel','name':'room_followup','data':{'status':'queued','position':1,
        'active':'Compare edit time','queue':['Include the final pass'],'elapsed':52}})
    event({'type':'panel','name':'room_notice','data':{'text':'I hear you. Your request is still running.'}})
    expect(page.locator('#roomVoiceNotice')).to_be_visible()
    expect(page.locator('#roomProgress')).to_have_text('Codex is using a tool')
    expect(reply).to_be_visible()
    transform('undo')
    expect(reply).to_have_css('zoom','1.25')
    shot('current-reply-busy')
    active_settings = page.locator('#workingRoomSettings span')
    next_settings = page.locator('#nextRoomSettings span')
    event({'type':'panel','name':'room_followup','data':{'status':'notice','summary':'Next request · GPT-6.2 Sol · Low · Fast',
         'room_settings':{'model':'gpt-6.2-sol','effort':'low','speed':'fast'}}})
    expect(active_settings).to_have_text(['Model GPT-6.3 Astra','Reasoning Ultra','Speed Fast'])
    expect(next_settings).to_have_text(['GPT-6.2 Sol','Low','Fast'])
    expect(page.locator('#roomLocalNotice')).to_be_empty()
    event({'type':'reply','duringTask':True,'text':'Today is Monday, December 7.'})
    expect(page.locator('#roomVoiceNotice')).to_have_text('Today is Monday, December 7.')
    expect(reply).to_have_text('You’re Samuel.')
    expect(page.locator('#roomCurrentText')).to_have_text('Compare edit time')
    expect(page.locator('#roomQueueList li')).to_have_text(['Include the final pass'])
    expect(page.locator('#roomProgress')).to_have_text('Codex is using a tool')
    expect(page.locator('#roomElapsed')).to_have_text(re.compile(r'0:5[2-9] elapsed'))
    event({'type':'state','value':'speaking'})
    expect(page.locator('#roomVoiceMode')).to_have_text('Audio playing')
    expect(page.locator('#roomProgress')).to_have_text('Codex is using a tool')
    event({'type':'panel','name':'clock','data':{'duringTask':True}})
    expect(page.locator('#roomCompanion')).to_be_visible()
    assert surface()['kind'] == 'clock'
    transform('larger','Time')
    expect(page.locator('#roomCompanion')).to_have_css('zoom','1.25')
    expect(reply).to_have_css('zoom','1.25')
    assert page.locator('#roomCompanion').evaluate(
        "node => node.getBoundingClientRect().bottom <= document.querySelector('#wReply').getBoundingClientRect().top")
    event({'type':'state','value':'listening'})
    for level in [.07,.18,.56,.82,.59,.31,.12,.18,.72,.94,.60,.28,.55,.82,.68,.36,.75]:
        event({'type':'panel','name':'room_voice','data':{'mode':'hearing','remainingMs':110000,
            'level':level,'partial':'Could you show just the final pass?'}})
    expect(page.locator('#roomVoiceMode')).to_have_text('Hearing you')
    expect(page.locator('#roomVoiceWords')).to_have_text('Could you show just the final pass?')
    expect(page.locator('#roomCompanion')).to_be_visible()
    expect(page.locator('#roomVoiceNotice')).to_have_text('Today is Monday, December 7.')
    expect(page.locator('#roomQueueList li')).to_have_text(['Include the final pass'])
    shot('native-busy-local-and-settings')
    event({'type':'panel','name':'room_voice','data':{'mode':'ready','remainingMs':45000}})

    card('answer',title='edit time',summary='Time by step',public=True,
         chart={'unit':'min','points':[{'label':'Rough cut','value':32},{'label':'Color pass','value':18}]},
         rows=[{'label':'Review','detail':'Check the final timing.'}])
    expect(page.locator('#artifactTitle')).to_have_text('edit time')
    expect(page.locator('#roomVoiceNotice')).to_be_empty()
    expect(page.locator('#roomCompanion')).to_be_hidden()
    event({'type':'panel','name':'room_notice','data':{'text':'Next request will use automatic speed.',
        'room_settings':{'model':'gpt-6.2-sol','effort':'medium','speed':'auto'}}})
    expect(next_settings).to_have_text(['GPT-6.2 Sol','Medium','Automatic'])
    expect(page.locator('#artifactTitle')).to_have_text('edit time')
    assert surface()['kind'] == 'answer' and 'Rough cut' in surface()['labels']
    chart = page.locator('#roomChart')
    bar = chart.locator('.room-chart-track').first
    chart_row = chart.locator('.room-chart-row').first
    item = chart_row.element_handle()
    transform('list')
    expect(bar).to_be_hidden()
    transform('focus','Rough cut')
    expect(chart_row).to_have_attribute('data-room-focus','')
    transform('grid')
    expect(chart).to_have_attribute('data-room-layout','grid')
    shot('current-answer-grid')
    transform('chart')
    expect(bar).to_be_visible()
    expect(chart_row).to_have_attribute('data-room-focus','')
    assert item.evaluate("node => node === document.querySelector('#roomChart .room-chart-row')")
    expect(page.locator('#artifactTitle')).to_have_text('edit time')

    page.locator('#wakeType').click()
    expect(page.locator('#artifactTitle')).to_be_visible()
    page.locator('#askInput').fill('Make the title larger')
    page.locator('#askInput').press('Enter')
    expect(page.locator('#roomProgress')).to_have_text('Request sent')
    transform('larger','title')
    expect(page.locator('#artifactTitle')).to_have_css('zoom','1.25')
    expect(page.locator('#roomProgress')).to_be_empty()
    expect(page.locator('#artifactTitle')).to_have_text('edit time')
    transform('reset')
    expect(page.locator('#artifactTitle')).to_have_css('zoom','1')
    expect(chart_row).not_to_have_attribute('data-room-focus','')

    event({'type':'transcript','text':'Hey Monday, what time is it?','final':True})
    event({'type':'panel','name':'clock','data':{}})
    expect(page.locator('#roomClockDigits')).to_be_visible()
    assert surface()['kind'] == 'clock' and re.match(r'\d{1,2}:\d{2}',surface()['summary'])
    transform('larger','primary')
    expect(page.locator('.room-clock')).to_have_css('zoom','1.25')
    shot('current-clock-larger')
    clock_bounds = page.locator('.room-clock').evaluate("node => [node.scrollWidth,node.clientWidth,node.getBoundingClientRect().toJSON()]")
    assert clock_bounds[0] <= clock_bounds[1] + 1, clock_bounds

    card('approval',title='PRIVATE FIXTURE',summary='SECRET HERE',requestId='isolated-edit',
         expiresAt=time.time()+120,public=True)
    expect(page.locator('#roomDecision')).to_be_visible()
    assert surface() == {'kind':'private','labels':[],'title':'','summary':''}
    assert all('PRIVATE FIXTURE' not in json.dumps(m) and 'SECRET HERE' not in json.dumps(m)
               for m in commands if m['type'] == 'room_surface')
    event({'type':'dismiss'})
    expect(page.locator('#veil')).to_be_hidden()


def check_live_visual(page, card, event, commands, shot):
    def panel(name, **data):
        event({'type':'panel', 'name':name, 'data':data})

    def ask(utterance):
        event({'type':'transcript', 'text':utterance, 'final':True})

    ask('Hey Monday, compare time saved in editing')
    card('working', phase='answering', answerLead='{"summary": "raw stream')
    event({'type':'reply', 'text':'{"title":"unfinished', 'partial':True})
    expect(page.locator('#roomProgress')).to_have_text('Answer coming in')
    expect(page.locator('#wReply')).to_be_empty()
    card('answer', title='earlier result', summary='This stays available while the next answer starts.')
    ask('Hey Monday, compare time saved in editing')
    card('working', phase='preparing', firstView={'title':'Your request', 'summary':'Getting the comparison ready.'},
         liveCard={'title':'editing time saved'})
    expect(page.get_by_role('heading',name='earlier result')).to_be_visible()
    expect(page.locator('#firstRoomView')).to_be_hidden()

    first_row = {'label':'Rough cut', 'detail':'The largest time saving came from an improved assembly workflow.'}
    second_row = {'label':'Color grade', 'detail':'The grade took longer while matching the new camera.'}
    summary = 'Where the new workflow gained and lost time compared with the last edit.'
    started = time.monotonic()
    card('working', phase='answering', liveCard={'kind':'comparison', 'title':'editing time saved', 'summary':summary,
                                               'rows':[first_row]})
    expect(page.locator('#firstRoomRows strong')).to_have_text(['Rough cut'], timeout=1500)
    assert time.monotonic() - started < 1.5
    first = page.locator('#firstRoomRows li').first.element_handle()
    card('working', phase='answering', liveCard={'rows':[first_row,second_row]})
    expect(page.locator('#firstRoomRows strong')).to_have_text(['Rough cut','Color grade'])
    assert first.evaluate("node => node === document.querySelector('#firstRoomRows li')")
    assert 'earlier result' not in page.locator('body').inner_text()
    event({'type':'reply', 'text':'{"title":"unfinished', 'partial':True})
    card('working', phase='answering', firstView={'title':'Your request'}, answerLead='{"rows":[')
    expect(page.locator('#firstRoomTitle')).to_have_text('editing time saved')
    expect(page.locator('#firstRoomLead')).to_be_empty()
    expect(page.locator('#wReply')).to_be_empty()
    shot('live-rows')

    panel('room_followup', status='queued', position=1, queue=['Include the audio pass.'])
    panel('room_listening', active=True, summary='Listening for a follow-up')
    expect(page.locator('#roomLocalNotice')).to_have_text('Listening for a follow-up')
    expect(page.locator('#roomQueueList li')).to_have_text(['Include the audio pass.'])
    expect(page.locator('#roomProgress')).to_have_text('Answer coming in')
    expect(page.locator('#firstRoomTitle')).to_be_visible()
    shot('busy-listening')
    panel('room_listening', active=False, summary='')
    expect(page.locator('#roomLocalNotice')).to_be_empty()

    points = [{**first_row, 'value':48.5}, {**second_row, 'value':-15.25},
              {'label':'Audio pass', 'detail':'Same duration as the last edit.', 'value':0}]
    chart = {'unit':'min', 'points':points}
    card('working', phase='answering', liveCard={'chart':{'unit':'min','points':points[:2]},
                                                'rows':[first_row,second_row]})
    expect(page.locator('#firstRoomChart .room-chart-value')).to_have_text(['48.5 min','−15.25 min'])
    expect(page.locator('#firstRoomRows')).to_be_empty()
    shot('live-chart')
    card('working', phase='answering', liveCard={'chart':None,
                                                'rows':[first_row,second_row,{'label':'File size','detail':'8 MB'}]})
    expect(page.locator('#firstRoomChart')).to_be_hidden()
    expect(page.locator('#firstRoomChart ul')).to_be_empty()
    expect(page.locator('#firstRoomRows strong')).to_have_text(['Rough cut','Color grade','File size'])

    answer = {'kind':'comparison','title':'editing time saved','summary':summary,
              'rows':[first_row,second_row,{'label':'Fastest next step','detail':'Start the next edit with the same assembly workflow.'}]}
    panel('room_followup', status='working', position=0, queue=[])
    card('answer', chart=chart, card=answer, history={'index':2,'count':2})
    expect(page.locator('#firstRoomView')).to_be_hidden()
    expect(page.locator('#firstRoomChart ul')).to_be_empty()
    expect(page.locator('#roomChart .room-chart-value')).to_have_text(['48.5 min','−15.25 min','0 min'])
    expect(page.locator('#artifactRows strong')).to_have_text(['Fastest next step'])
    expect(page.locator('#roomHistoryCounter')).to_have_text('2 / 2')
    expect(page.get_by_role('button',name='Next result')).to_be_disabled()
    assert page.locator('#roomChart').evaluate("""figure => {
        const bars = Array.from(figure.querySelectorAll('.room-chart-bar'), bar => bar.getBoundingClientRect());
        return Math.abs(bars[0].left - bars[1].right) < 1 && Math.abs(bars[0].left - bars[2].left) < 1 &&
          Math.abs(bars[0].width / bars[1].width - 48.5 / 15.25) < .03 && bars[2].width === 0 &&
          bars.every(bar => bar.right <= innerWidth);
    }""")
    shot('signed-comparison')

    ask('Hey Monday, show me the previous visual')
    expect(page.locator('#roomProgress')).to_be_empty()
    page.get_by_role('button',name='Previous result').focus()
    page.get_by_role('button',name='Previous result').press('Enter')
    assert {'type':'simulate','utterance':'Hey Monday, previous result'} in commands
    card('answer', title='editing handoff', history={'index':1,'count':2},
         preview={'kind':'html','name':'Visual answer','url':HTML_PREVIEW,'presentation':'visual'})
    expect(page.locator('#roomChart ul')).to_be_empty()
    expect(page.locator('#roomHistoryCounter')).to_have_text('1 / 2')
    expect(page.frame_locator('#roomPreview iframe').get_by_role('heading',name='Editing handoff')).to_be_visible()
    expect(page.get_by_role('button',name='Previous result')).to_be_disabled()
    expect(page.get_by_role('button',name='Next result')).to_be_focused()
    shot('history-html')
    page.get_by_role('button',name='Next result').click()
    assert {'type':'simulate','utterance':'Hey Monday, next result'} in commands
    card('answer', chart=chart, card=answer, history={'index':2,'count':2})
    expect(page.locator('#roomHistoryCounter')).to_have_text('2 / 2')

    card('answer', title='studio changes', chart={'unit':'$', 'points':[
        {'label':'Studio A','detail':'$12.00','value':12},
        {'label':'Studio B','detail':'($8.50)','value':-8.5},
        {'label':'Studio C','detail':'$8,000.00','value':8},
        {'label':'Studio D','detail':'<img src=x>','value':-4}]})
    expect(page.locator('#roomChart .room-chart-value')).to_have_text(['$12.00','($8.50)','$8','−$4'])
    expect(page.locator('#roomChart img')).to_have_count(0)
    expect(page.locator('#roomChart .room-chart-detail')).to_have_text(['','','',''])
    shot('exact-amounts')
    card('answer', title='appointment changes', chart={'unit':'%', 'points':[
        {'label':'Studio A','detail':'−4.75%','value':-4.75},
        {'label':'Studio B','detail':'+7.50 percent','value':7.5}]})
    expect(page.locator('#roomChart .room-chart-value')).to_have_text(['−4.75%','+7.50 percent'])
    card('answer', title='appointment count', chart={'unit':'booking','points':[
        {'label':'Studio A','detail':'24 bookings','value':24}]})
    expect(page.locator('#roomChart .room-chart-value')).to_have_text('24 bookings')

    ask('Hey Monday, compare the same edits again')
    card('working', phase='working', firstView={'title':'same edit comparison','chart':chart})
    expect(page.locator('#firstRoomChart .room-chart-value')).to_have_text(['48.5 min','−15.25 min','0 min'])
    page.get_by_role('button',name='Privacy',exact=True).click()
    expect(page.locator('#firstRoomChart ul')).to_be_empty()
    expect(page.locator('#roomHistoryCounter')).to_be_empty()
    assert {'type':'clear_room_history'} in commands
    panel('room_listening', active=True, summary='A private cue sample')
    expect(page.locator('#roomQueueText')).to_have_text('Listening for a follow-up')
    panel('room_listening', active=False)
    card('working', phase='answering', liveCard={'title':'A private result sample','chart':chart})
    expect(page.locator('#firstRoomTitle')).to_be_empty()
    page.get_by_role('button',name='Privacy',exact=True).click()
    card('working', phase='working', liveCard={'title':'unfinished edit','summary':'Checking edit timings.'})
    expect(page.locator('#firstRoomTitle')).to_have_text('unfinished edit')
    event({'type':'dismiss'})
    expect(page.locator('#firstRoomTitle')).to_be_empty()
    expect(page.locator('#roomHistory')).to_be_hidden()
    storage = page.evaluate('JSON.stringify(localStorage) + JSON.stringify(sessionStorage)')
    for private_text in ('A private result sample','A private cue sample','unfinished edit','editing time saved','earlier result'):
        assert private_text not in storage
    ask('Hey Monday, review the next request')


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

    def update(phase, **kwargs):
        event({'type':'panel','name':'room_update', 'data':{
            'id':'78'*16, 'phase':phase, 'title':'Monday voice update', **kwargs}})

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
    hello = next(msg for msg in commands if msg['type'] == 'hello')
    if native:
        assert re.fullmatch(r'[0-9a-f-]{36}', hello['roomPageId'])
        expected_hello = {'type':'hello', 'roomToken':SYNTHETIC_TOKEN, 'roomPageId':hello['roomPageId']}
    else:
        expected_hello = {'type':'hello'}
    assert any(msg == expected_hello for msg in commands)
    resume = {'type':'room_resume', 'data':{'phase':'working','summary':'Codex received your request.',
              'active':'Look into the studio lighting', 'queue':['Add a backup option.'], 'elapsed':42,
              'listening':True, 'liveCard':{'title':'studio lighting costs','chart':{'unit':'$','points':[
                  {'label':'Lights','detail':'$12.00','value':12},{'label':'Stand','detail':'$4.00','value':4}]}}}}
    if not native:
        event(resume)
        card('answer', title='Unrequested result')
        update('testing', summary='Must stay native.')
        event({'type':'room_reload', 'id':'12'*16})
        page.wait_for_timeout(180)
        expect(page.locator('#veil')).to_be_hidden()
        assert len(sockets) == 1
    assert SYNTHETIC_TOKEN not in page.evaluate('JSON.stringify(localStorage) + document.body.innerText')
    event({'type': 'mic', 'ok': True})
    settings = {'type':'room_settings','data':{'model':'gpt-6.3-astra','effort':'ultra','speed':'auto'}}
    event(settings)
    dashboard = page.get_by_role('group', name='Default Codex room settings', include_hidden=True)
    if native:
        expect(dashboard.locator('span')).to_have_text(['Model GPT-6.3 Astra','Reasoning Ultra','Speed Automatic'])
        expect(dashboard).to_be_visible()
        assert dashboard.evaluate('el => el.getBoundingClientRect().right <= innerWidth')
    else:
        expect(dashboard).to_be_hidden()
        event({'type':'panel','name':'room_voice','data':{
            'mode':'hearing','remainingMs':5000,'level':.8,'partial':'Native cue only'}})
        expect(page.locator('#boardVoiceCue')).to_be_hidden()
        assert not any(m['type'] == 'room_surface' for m in commands)
    shot('runtime-dashboard')
    page.get_by_role('button', name='Ask Monday').click()
    page.get_by_role('button', name='Which models can I use?').click()
    expect(page.locator('#wState')).to_have_text('thinking')
    assert any(m.get('utterance') == 'Hey Monday, Which models can I use?' for m in commands)
    first_view = {'kind':'answer', 'title':'available models',
                  'summary':'Checking the models reported for this room.', 'rows':[
                      {'label':'Model catalog', 'detail':'Reading the models available to this conversation.'}]}
    started = time.monotonic()
    run = {'model':'gpt-6.3-astra','effort':'high','speed':'fast','routed':True}
    continuity = 'Continued in a new chat. The original is open in Codex.'
    card('working', phase='preparing', summary='Preparing the model catalog.', firstView=first_view,
         continuity=continuity, **run)
    expect(page.locator('#sceneWait')).to_be_hidden()
    expect(page.locator('#firstRoomTitle')).to_be_visible(timeout=2000)
    assert time.monotonic() - started < 2
    expect(page.locator('#firstRoomTitle')).to_have_text('available models')
    expect(page.locator('#roomProgress')).to_have_text('Preparing Codex')
    expect(page.locator('#firstRoomRows li')).to_have_count(1)
    working = page.get_by_role('group', name='Current Codex request', include_hidden=True)
    expect(working.locator('span')).to_have_text(['Model GPT-6.3 Astra','Reasoning High','Speed Fast','Auto-selected'])
    expect(working).to_be_visible()
    expect(page.locator('#workingRoomContinuity')).to_have_text(continuity)
    assert working.evaluate('el => el.getBoundingClientRect().right <= innerWidth')
    shot('working')
    provisional = {**first_view,'summary':'An initial thought for the model catalog.', 'provisional':True}
    card('working', phase='working', firstView=provisional)
    expect(page.locator('#firstRoomState')).to_have_text('Preliminary answer')
    card('working', phase='tool', summary='Reading the available models.', tools=['model list'], firstView=first_view)
    expect(page.locator('#roomProgress')).to_have_text('Codex is using a tool')
    expect(page.locator('#roomActivityDetail')).to_have_text('Reading the available models.')
    card('working', phase='answering', firstView=provisional,
         answerLead='The room returned 15 models. The catalog is coming next.')
    expect(page.locator('#firstRoomLead')).to_be_visible()
    expect(page.locator('#firstRoomLead')).to_contain_text('The room returned 15 models.')
    expect(page.locator('#roomProgress')).to_have_text('Answer coming in')
    expect(page.locator('#firstRoomState')).to_be_empty()
    expect(page.locator('#firstRoomSummary')).to_be_empty()
    expect(page.locator('#sceneWait')).to_be_hidden()
    shot('answer-lead')
    page.evaluate("document.body.classList.add('privacy')")
    expect(page.locator('#wReply')).to_be_empty()
    expect(page.locator('#firstRoomLead')).to_be_empty()
    card('working', model='Private preview fixture', phase='tool', summary='Private project lookup',
         firstView=first_view, answerLead='A private result while the catalog is prepared.')
    expect(working).to_be_hidden()
    expect(page.locator('#workingRoomContinuity')).to_be_hidden()
    expect(page.locator('#wReply')).to_be_empty()
    expect(page.locator('#firstRoomTitle')).to_be_empty()
    expect(page.locator('#roomActivityDetail')).to_be_empty()
    page.evaluate("document.body.classList.remove('privacy')")
    card('catalog', title='available models', summary='Models reported for this room.',
         continuity=continuity, **run,
         rows=[{'label': f'Model {i}', 'detail': f'Sample model {i}'} for i in range(1, 16)])
    result = page.get_by_role('group', name='Codex settings for this result', include_hidden=True)
    expect(result.locator('span')).to_have_text(['Model GPT-6.3 Astra','Reasoning High','Speed Fast','Auto-selected'])
    expect(page.locator('#resultRoomContinuity')).to_have_text(continuity)
    expect(page.locator('#workingRoomContinuity')).to_be_empty()
    if native:
        expect(dashboard.locator('span')).to_have_text(['Model GPT-6.3 Astra','Reasoning Ultra','Speed Automatic'])
    expect(page.locator('#wReply')).to_be_empty()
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
    event({'type':'transcript','text':'Show installed skills','final':True})
    card('catalog', catalog='skills', title='installed skills', summary='Skills reported by Codex on this Mac.',
         history={'index':2,'count':2},
         rows=[{'label':f'{group}:{label}' if label == 'Animation timing' else label, 'group':group, 'detail':detail,
                'status':'Disabled' if label == 'Type proof' else 'Enabled'} for label,group,detail in SKILLS])
    expect(page.get_by_role('searchbox', name='Search skills')).to_be_visible()
    expect(page.locator('#artifactRows li')).to_have_count(9 if width >= 1250 and height >= 900 else 6 if width >= 850 else 3)
    expect(page.locator('#roomFilterCount')).to_contain_text('of 14 skills')
    if native:
        expect(page.locator('#roomHistoryCounter')).to_have_text('2 / 2')
    else:
        expect(page.locator('#roomHistory')).to_be_hidden()
    assert page.locator('#roomPages').evaluate('el => el.getBoundingClientRect().bottom <= innerHeight')
    assert page.locator('#artifactRows li').last.evaluate('''el =>
        el.getBoundingClientRect().bottom + 2 <= document.getElementById('roomPages').getBoundingClientRect().top''')
    shot('installed-skills')
    page.get_by_label('Package').select_option('Motion Toolkit')
    expect(page.locator('#artifactRows li')).to_have_count(3)
    page.get_by_role('searchbox').fill('timing transitions')
    expect(page.locator('#artifactRows li')).to_have_count(1)
    expect(page.locator('#artifactRows li strong')).to_have_text('Animation timing')
    expect(page.locator('#artifactRows .artifact-detail')).to_have_attribute('title', SKILLS[0][2])
    page.get_by_role('searchbox').fill('qwerty')
    expect(page.locator('#roomFilterCount')).to_have_text('No matching skills')
    expect(page.locator('#roomNext')).to_be_hidden()
    page.get_by_role('searchbox').fill('')
    page.get_by_label('Package').select_option('')
    page.get_by_label('Status').select_option('Disabled')
    expect(page.locator('#artifactRows li strong')).to_have_text('Type proof')
    assert 'Type proof' not in page.evaluate('JSON.stringify(localStorage)')
    card('answer', tools=['Sample calendar', 'Project notes', 'Project notes'],
         effort='default', speed='unknown',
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
    expect(result.locator('span')).to_have_text([f'Model {MODEL}'])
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
    def html_response(route):
        assert 'referer' not in route.request.headers
        assert 'x-monday-room-token' not in route.request.headers
        route.fulfill(content_type='text/plain; charset=utf-8', headers={'Access-Control-Allow-Origin': BASE.rstrip('/')},
                      body="""<!doctype html><html lang="en"><meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
        <style>body{margin:0;background:#f3f3e8;color:#26392f;font:18px system-ui;padding:30px}h1{font-size:42px;margin:0 0 14px}p{max-width:34em}li{margin:9px 0}section{padding:20px;border-top:1px solid #c6cbbb;margin-top:20px}</style>
        <h1>Editing handoff</h1><p>Sample production notes to review before delivery.</p>
        <section><strong>Deliverables</strong><ul><li>4K master</li><li>Portrait cut</li><li>Caption file</li></ul></section>
        <script>window.ran = true; parent.document.body.dataset.previewEscaped = '1';</script></html>""")
    context.route(HTML_PREVIEW, html_response)
    card('answer', title='your editing handoff', summary='The deliverables are listed in the document.',
         preview={'kind':'html', 'name':'editing-handoff.html', 'url':HTML_PREVIEW})
    preview_frame = page.locator('#roomPreview iframe')
    expect(preview_frame).to_have_attribute('sandbox', '')
    expect(preview_frame).to_have_attribute('referrerpolicy','no-referrer')
    expect(page.frame_locator('#roomPreview iframe').get_by_role('heading', name='Editing handoff')).to_be_visible()
    assert page.frame_locator('#roomPreview iframe').locator('body').evaluate('el => window.ran') is None
    assert not page.locator('body').get_attribute('data-preview-escaped')
    shot('html-preview')
    # A queued edit can start immediately after the document arrives.
    event({'type':'panel','name':'room_followup','data':{'status':'queued','position':1}})
    event({'type':'panel','name':'room_scene','data':{'scene':'answer','phase':'enter'}})
    event({'type':'panel','name':'room_followup','data':{'status':'started','position':0}})
    card('working', phase='working', summary='Codex received your request.',
         firstView={'title':'Your request','summary':'Make the title shorter.'})
    expect(page.locator('#roomActivityDetail')).to_have_text('Codex received your request.')
    expect(page.frame_locator('#roomPreview iframe').get_by_role('heading', name='Editing handoff')).to_be_visible()
    shot('queued-preview')
    card('answer', title='Editing handoff',
         preview={'kind':'html', 'name':'Visual answer', 'url':HTML_PREVIEW, 'presentation':'visual'})
    expect(page.locator('#artifactView')).to_have_class(re.compile(r'\bwith-visual\b'))
    expect(page.locator('#artifactTitle')).to_be_hidden()
    expect(page.locator('#roomCaption')).to_be_hidden()
    expect(preview_frame).to_have_attribute('title', 'Editing handoff')
    expect(page.frame_locator('#roomPreview iframe').get_by_role('heading', name='Editing handoff')).to_be_visible()
    assert preview_frame.evaluate("el => el.getBoundingClientRect().height >= innerHeight * .6 && el.hasAttribute('sandbox')")
    page.evaluate("document.body.classList.add('privacy')")
    expect(preview_frame).to_have_count(0)
    page.evaluate("document.body.classList.remove('privacy')")
    if native:
        check_current_display(page, card, event, commands, shot)
        check_live_voice(page, card, event, commands, shot)
        check_live_visual(page, card, event, commands, shot)
        quick_run = {'model':'gpt-6.2-sol','effort':'low','speed':'fast','routed':True}
        card('working', phase='connected', **quick_run)
        expect(working.locator('span')).to_have_text(['Model GPT-6.2 Sol','Reasoning Low','Speed Fast','Auto-selected'])
        card('answer', title='what is Framer?',
             summary='Framer is a visual website builder. You can design and publish a site without writing code.',
             **quick_run)
        expect(page.get_by_role('heading', name='what is Framer?')).to_be_visible()
        expect(result.locator('span')).to_have_text(['Model GPT-6.2 Sol','Reasoning Low','Speed Fast','Auto-selected'])
        expect(page.locator('#resultRoomContinuity')).to_be_empty()
        shot('runtime-framer')
        card('error', title='Room request interrupted', summary='Codex could not connect. Check the connection and try again.')
        expect(page.get_by_role('heading', name='Room request interrupted')).to_be_visible()
        expect(page.locator('#artifactSummary')).to_contain_text('Check the connection')
        event({'type':'state','value':'listening'})
        expect(page.locator('#wState')).to_have_text('needs attention')
        shot('runtime-interrupted')
        page.get_by_role('button', name='Ask again', exact=True).click()
        expect(page.locator('#askInput')).to_be_focused()
        page.locator('#askInput').fill('Check room access')
        page.locator('#askInput').press('Enter')
        assert {'type':'simulate','utterance':'Hey Monday, Check room access'} in commands
        card('working', phase='connected', **run)
        expect(page.locator('#roomProgress')).to_have_text('Codex connected')
        card('error', title='Room request interrupted', summary='Codex could not finish.')
        page.get_by_role('button', name='Close out', exact=True).click()
        expect(page.locator('#veil')).to_be_hidden()
        assert [m for m in commands if m['type'] != 'room_surface'][-1] == {'type':'cancel'}
        card('answer', title='Late result')
        event({'type':'dismiss','source':'dashboard'})
        event({'type':'state','value':'idle'})
        expect(page.locator('#veil')).to_be_hidden()
        event({'type':'transcript','text':'Hey Monday, check room access','final':True})
        card('working', phase='connected', **run)
        expect(page.locator('#roomProgress')).to_have_text('Codex connected')
    approval('operation-one')
    if not native:
        expect(page.locator('#roomDecisionStatus')).to_contain_text('Open Samuel HQ on this Mac')
        expect(page.locator('#roomAllow')).to_be_hidden()
        assert writes == []
        card('message_draft', draftId='private-fixture', expiresAt=time.time()+120, canSend=True,
             body='This draft is native only.', recipients=[{'label':'Sample person','status':'ready'}])
        expect(page.locator('#roomDraft')).to_be_hidden()
        expect(page.locator('#roomDraftBody')).to_have_value('')
        assert not any(msg['type'].startswith('message_draft_') for msg in commands)
        context.close()
        return
    expect(page.locator('#roomAllow')).to_be_visible()
    expect(page.locator('#roomDeny')).to_be_visible()
    card('working', model='Approval preview fixture', answerLead='A summary must not replace this approval.')
    expect(working).to_be_hidden()
    expect(page.locator('#roomAllow')).to_be_visible()
    expect(page.locator('#wReply')).to_be_empty()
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
    card('working', phase='working', firstView=first_view, summary='Awaiting the approved operation.')
    expect(page.locator('#roomAllow')).to_be_visible()
    card('working', phase='working', firstView=first_view, approvalResolved=True,
         summary='Continuing the room request.')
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
    page.evaluate("document.body.classList.remove('privacy')")
    card('working', answerLead='A late private summary must stay closed.')
    event({'type': 'mic', 'ok': False})
    expect(page.locator('#mText')).to_have_text('Microphone unavailable')
    expect(page.locator('#wReply')).to_be_empty()
    expect(page.locator('#veil')).to_be_hidden()
    assert len(writes) == 3
    assert all('roomToken' not in msg or msg.get('type') == 'hello' for msg in commands)
    first_socket = sockets[-1]
    first_socket.close()
    page.wait_for_function("document.getElementById('mText').textContent === 'Checking microphone'", timeout=9000)
    assert len(sockets) >= 2 and commands.count(expected_hello) >= 2
    event({'type':'state','value':'thinking'})
    event({'type':'mic','ok':True})
    event(settings)
    event(resume)
    expect(page.locator('#roomProgress')).to_have_text('Codex is working')
    expect(page.locator('#roomActivityDetail')).to_have_text('Codex received your request.')
    expect(page.locator('#roomCurrentText')).to_have_text('Look into the studio lighting')
    expect(page.locator('#roomQueueList li')).to_have_text(['Add a backup option.'])
    expect(page.locator('#roomElapsed')).to_have_text(re.compile(r'0:4[2-9] elapsed'))
    expect(page.locator('#roomLocalNotice')).to_have_text('Listening for a follow-up')
    expect(page.locator('#firstRoomChart .room-chart-value')).to_have_text(['$12.00','$4.00'])
    event({'type':'panel','name':'room_listening','data':{'active':False}})
    expect(page.locator('#roomLocalNotice')).to_be_empty()
    update('error', summary='Finish the active request before updating.')
    expect(page.locator('#roomLocalNotice')).to_have_text('Finish the active request before updating.')
    expect(page.locator('#roomProgress')).to_have_text('Codex is working')
    expect(page.locator('#roomQueueList li')).to_have_count(1)
    card('answer', title='Active turn complete', summary='The live answer survived the reload.')
    expect(page.get_by_role('heading', name='Active turn complete')).to_be_visible()
    event({'type':'dismiss'})
    event(resume)
    card('answer', title='Dismissed answer')
    expect(page.locator('#veil')).to_be_hidden()
    event({'type':'transcript','text':'Draft a text message','final':True})
    recipients = [{'label':'Sample Alex','address':'alex@example.invalid','status':'ready'},
                  {'label':'Sample Robin','address':'robin@example.invalid','status':'ready'}]
    card('message_draft', draftId='sample-draft', expiresAt=time.time()+120, canSend=True,
         body='Let’s meet beside the studio at 4:30.', recipientText='Sample Alex and Sample Robin', recipients=recipients)
    expect(page.locator('#roomDraftTitle')).to_be_visible()
    expect(page.locator('#roomDraftRecipients li')).to_have_count(2)
    expect(page.locator('#roomDraftSummary')).to_have_text('Each recipient gets a separate iMessage.')
    expect(page.locator('#roomDraftSend')).to_be_enabled()
    assert {'type':'message_draft_seen', 'draftId':'sample-draft'} in commands
    shot('message-draft')
    page.get_by_role('textbox',name='Message',exact=True).fill('Meet beside the studio at 5.')
    expect(page.locator('#roomDraftSend')).to_be_disabled()
    expect(page.locator('#roomDraftUpdate')).to_be_enabled()
    card('message_draft', draftId='resolved-draft', expiresAt=time.time()+120, canSend=True,
         body='Let’s meet beside the studio at 4:30.', recipientText='Sample Alex and Sample Robin', recipients=recipients)
    expect(page.get_by_role('textbox',name='Message',exact=True)).to_have_value('Meet beside the studio at 5.')
    expect(page.locator('#roomDraftSend')).to_be_disabled()
    assert {'type':'message_draft_seen','draftId':'resolved-draft'} not in commands
    page.get_by_role('button',name='Update draft').click()
    assert {'type':'message_draft_hidden', 'draftId':'sample-draft'} in commands
    assert {'type':'message_draft_edit','draftId':'resolved-draft','body':'Meet beside the studio at 5.',
            'recipientText':'Sample Alex and Sample Robin'} in commands
    card('message_draft', draftId='edited-draft', expiresAt=time.time()+120, canSend=True,
         body='Meet beside the studio at 5.', recipients=recipients)
    expect(page.locator('#roomDraftSend')).to_be_enabled()
    page.get_by_role('button',name='Send message').click()
    expect(page.locator('#roomDraftSend')).to_be_disabled()
    assert {'type':'message_draft_decision','draftId':'edited-draft','decision':'send'} in commands
    card('status', messageReceipt=True, messagePending=True, draftId='edited-draft', title='Sending to Messages')
    expect(page.locator('#roomDraftStatus')).to_have_text('Sending to Messages')
    expect(page.locator('#roomDraftSend')).to_be_disabled()
    card('status', messageReceipt=True, draftId='edited-draft', summary='Sent to both sample recipients.')
    expect(page.locator('#roomDraft')).to_be_hidden()
    expect(page.locator('#wReply')).to_have_text('Sent to both sample recipients.')
    event({'type':'transcript','text':'Draft a text message','final':True})
    card('message_draft', draftId='private-draft', duringTask=True, expiresAt=time.time()+120, canSend=True,
         body='This is a private draft.', recipients=recipients)
    expect(page.locator('#roomDraftSend')).to_be_enabled()
    card('answer', title='codex finished', summary='The prior task finished beneath the message draft.')
    expect(page.locator('#roomDraft')).to_be_visible()
    expect(page.locator('#artifactTitle')).to_be_hidden()
    card('error', messageReceipt=True, draftId='older-draft', summary='Failure for the old private recipient.')
    expect(page.locator('#roomDraft')).to_be_visible()
    expect(page.locator('#roomMessageReceipt')).to_have_text('Check Messages for the send result.')
    assert 'Failure for the old private recipient.' not in page.locator('body').inner_text()
    page.get_by_role('button',name='Privacy',exact=True).click()
    expect(page.locator('#roomDraft')).to_be_hidden()
    expect(page.locator('#roomDraftBody')).to_have_value('')
    expect(page.locator('#roomDraftRecipients')).to_be_empty()
    expect(page.locator('#roomMessageReceipt')).to_be_empty()
    assert {'type':'message_draft_hidden','draftId':'private-draft'} in commands
    assert 'This is a private draft.' not in page.evaluate('JSON.stringify(localStorage)')
    event({'type':'transcript','text':'Draft a text message','final':True})
    expect(page.locator('#roomProgress')).to_have_text('Request accepted')
    card('message_draft', draftId='suppressed', expiresAt=time.time()+120, canSend=True,
         body='Hidden while private.', recipients=recipients)
    expect(page.locator('#roomProgress')).to_be_empty()
    expect(page.locator('#roomDraftBody')).to_have_value('')
    assert {'type':'message_draft_seen','draftId':'suppressed'} not in commands
    event({'type':'transcript','text':'Explain fog','final':True})
    card('working', phase='working')
    card('message_draft', draftId='suppressed-concurrent', duringTask=True, expiresAt=time.time()+120,
         canSend=True, body='Keep working.', recipients=recipients)
    expect(page.locator('#roomProgress')).to_have_text('Codex is working')
    page.reload()
    page.wait_for_function("ws?.readyState === 1")
    assert page.evaluate("document.body.classList.contains('privacy')")
    assert [m for m in commands if m['type'] == 'hello'][-1].get('clearRoomHistory') is True
    event(resume)
    card('answer', title='Should remain private')
    event({'type':'mic','ok':False,'disabled':True})
    expect(page.locator('#mText')).to_have_text('Microphone off')
    expect(page.locator('#veil')).to_be_hidden()
    expect(page.locator('#artifactTitle')).to_be_empty()
    page.locator('#privBtn').click()
    update('testing', summary='Checking sample answers and follow-ups.', elapsed=76)
    expect(page.locator('#roomProgress')).to_have_text('Running checks')
    expect(page.locator('#roomCurrentText')).to_have_text('Monday voice update')
    expect(page.locator('#roomElapsed')).to_have_text(re.compile(r'1:1[6-9] elapsed'))
    shot('update-testing')
    update('restarting', summary='Restarting the local Monday service.', elapsed=78)
    expect(page.locator('#roomProgress')).to_have_text('Restarting Monday')
    reconnect_page_id = [m for m in commands if m['type'] == 'hello'][-1]['roomPageId']
    closed_socket = sockets[-1]
    closed_socket.close()
    expect(page.locator('#roomProgress')).to_have_text('Reconnecting to Monday')
    page.wait_for_function("ws?.readyState === 1", timeout=9000)
    assert sockets[-1] is not closed_socket
    assert [m for m in commands if m['type'] == 'hello'][-1]['roomPageId'] == reconnect_page_id
    update('checking', summary='Back online. Checking the native room.', elapsed=85)
    expect(page.locator('#roomProgress')).to_have_text('Checking the new version')
    reload_event = {'type':'room_reload', 'id':'12'*16}
    with page.expect_navigation():
        event(reload_event)
    page.wait_for_function("ws?.readyState === 1")
    assert [m for m in commands if m['type'] == 'hello'][-1]['roomPageId'] != reconnect_page_id
    reloaded_socket = sockets[-1]
    event(reload_event)
    update('success', summary='The updated Monday room is online.', elapsed=92)
    expect(page.locator('#roomProgress')).to_have_text('Update complete')
    expect(page.locator('#roomElapsed')).to_have_text('1:32 elapsed')
    page.wait_for_timeout(250)
    assert sockets[-1] is reloaded_socket
    shot('update-complete')
    assert 'Monday voice update' not in page.evaluate('JSON.stringify(localStorage) + JSON.stringify(sessionStorage)')
    reloaded_socket.close()
    page.wait_for_function('ws?.readyState !== 1')
    # Privacy was turned on and off while the helper was unreachable. The next
    # authenticated hello clears history before the daemon can resume work.
    page.locator('#privBtn').click()
    page.locator('#privBtn').click()
    page.wait_for_function('ws?.readyState === 1', timeout=9000)
    assert not page.evaluate("document.body.classList.contains('privacy')")
    assert [m for m in commands if m['type'] == 'hello'][-1].get('clearRoomHistory') is True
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

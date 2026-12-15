"""Exercise the voice scene protocol in an isolated WebKit board using source-shaped fixtures."""
import argparse
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from answers_browser import BASE, PURCHASES, ROOT


def check(browser, width, height, shots, reduced=False):
    context = browser.new_context(viewport={"width": width, "height": height},
                                  reduced_motion="reduce" if reduced else "no-preference")
    context.route("**/*", lambda r: r.abort())
    context.route(BASE, lambda r: r.fulfill(path=ROOT / "TV14-board.html", content_type="text/html"))
    context.route(BASE + "*.js", lambda r: r.fulfill(path=ROOT / r.request.url.split("/")[-1],
                                                     content_type="text/javascript"))
    context.route(BASE + "api/board", lambda r: r.fulfill(json={"updates": []}))
    context.route(BASE + "api/alarm", lambda r: r.fulfill(json={"enabled": False}))
    context.route(BASE + "api/217pm-bookings", lambda r: r.fulfill(json={"state": "unavailable"}))
    commands = []
    context.route_web_socket("**/ws", lambda s: s.on_message(lambda m: commands.append(json.loads(m))))
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.wait_for_function("ws?.readyState === 1")

    def frame(message):
        # Dispatch the exact desktop socket message, time the DOM change and first
        # post-render callback separately. No connector latency is simulated here.
        return page.evaluate("""async message => {
          const start = performance.now();
          for (const item of [].concat(message)) {
            ws.dispatchEvent(new MessageEvent('message',{data:JSON.stringify(item)}));
          }
          const updated = performance.now();
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
          return {domMs:Math.round(updated-start),frameMs:Math.round(performance.now()-start)};
        }""", message)

    def panel(name, data):
        return frame({"type": "panel", "name": name, "data": data})

    def shot(name, dashboard=False):
        if shots and not reduced:
            if not dashboard:
                page.wait_for_function("getComputedStyle(document.querySelector('#veil')).opacity === '1'")
            shots.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=str(shots / f"{name}-{width}.png"))

    def enter():
        frame({"type": "transcript", "text": "Hey Monday, show my finances", "final": True})
        return panel("room_scene", {"scene": "finances", "view": "overview", "phase": "enter"})

    frame({"type": "mic", "ok": True})
    clock = page.locator(".clock").element_handle()
    entered = enter()
    frame({"type": "state", "value": "thinking"})
    expect(page.locator("#sceneWait")).to_be_visible()
    expect(page.locator("#askBox")).to_be_hidden()
    assert page.locator("#sceneWait .scene-signal i").first.evaluate(
        "el=>getComputedStyle(el,'::before').animationName") == ("none" if reduced else "room-breathe")
    page.wait_for_timeout(275)
    shot("finance-wait")
    data = {**PURCHASES, "view": "overview", "connectionState": "connected",
            "accountsAsOf": "2026-12-06", "accounts": [
                {"label":"Sample checking","type":"Checking",
                 "balance":{"amount":1200.75,"currency":"USD","asOf":"2026-12-05"}},
                {"label":"Sample rewards","type":"Credit card"}],
            "rows": [*PURCHASES["rows"],
                     {"date":"2026-12-03","merchant":"Sample market","amount":12.07,"currency":"USD"}]}
    ready = panel("purchases", data)
    expect(page.locator("#sceneWait")).to_be_hidden()
    expect(page.locator("button[data-finance-section=overview]")).to_have_attribute("aria-pressed", "true")
    expect(page.locator("#purchaseList li:visible")).to_have_count(3)
    expect(page.locator("#financeAccountsLink")).to_have_text("2 linked accounts  →")
    assert clock.evaluate("el => el === document.querySelector('.clock') && el.getBoundingClientRect().height > 0")
    assert page.locator("#answerBody").evaluate("el => getComputedStyle(el).outlineStyle === 'none'")
    expect(page.locator("#purchaseTotal")).to_contain_text("4 purchases returned")
    shot("finance-overview")
    page.get_by_role("button", name="Activity", exact=True).click()
    expect(page.locator("#purchaseList li:visible")).to_have_count(4)
    page.get_by_role("button", name="Sort by amount").click()
    expect(page.locator(".purchase-merchant").first).to_have_text("Sample grocery")
    shot("finance-activity")
    panel("scene_section", {"section": "accounts"})
    expect(page.locator("#accountList li")).to_have_count(2)
    expect(page.locator("#purchaseList")).to_be_hidden()
    expect(page.get_by_text("Reported balance · Dec 5, 2026")).to_be_visible()
    shot("finance-accounts")
    page.get_by_role("button", name="Privacy", exact=True).click()
    expect(page.locator("#accountList")).to_be_hidden()
    expect(page.locator(".purchase-private")).to_be_visible()
    assert "Sample checking" not in page.locator("body").inner_text()
    assert "Sample checking" not in page.evaluate("JSON.stringify(localStorage)")
    page.get_by_role("button", name="Privacy", exact=True).click()
    entered_again = enter()
    page.get_by_role("button", name="Dashboard", exact=False).click()
    expect(page.locator("#veil")).to_be_hidden()
    assert any(msg == {"type":"cancel"} for msg in commands)
    frame({"type":"dismiss", "source":"dashboard"})
    page.wait_for_timeout(1600)
    panel("purchases", data)
    expect(page.locator("#veil")).to_be_hidden()
    enter()
    panel("purchases", {"source":"Finances","view":"overview","state":"connection_required",
                        "connectionState":"no_linked_accounts","accounts":[],"rows":[],
                        "message":"Finances returned no linked accounts for this view."})
    expect(page.locator("#financeContext")).to_have_text("No linked accounts")
    expect(page.locator("#purchaseTotal")).to_be_empty()
    expect(page.get_by_role("button", name="Refresh finances")).to_be_visible()
    shot("finance-disconnected")
    frame({"type":"dismiss"})
    frame({"type":"transcript", "text":"Hey Monday, prepare for my shoot", "final": True})
    panel("room_scene", {"scene":"answer","phase":"enter"})
    panel("codex_room", {"kind":"working","summary":"Internal diagnostic detail","tools":["example.tool"]})
    expect(page.locator("#sceneWait")).to_be_hidden()
    expect(page.locator("#veil")).to_be_hidden()
    expect(page.locator("#mText")).to_have_text("Codex is working")
    expect(page.locator("#boardDeck > .grid")).to_be_visible()
    assert "diagnostic" not in page.locator("body").inner_text()
    first_view = {"kind":"checklist","title":"prepare for the shoot","summary":"Check the gear before leaving.",
                  "rows":[{"label":"Batteries","detail":"Pack a charged spare."},
                          {"label":"Memory cards","detail":"Bring a clean card and a spare."},
                          {"label":"Tripod","detail":"Bring the quick-release plate."}]}
    progressive = panel("codex_room", {"kind":"working","phase":"tool","firstView":first_view,
                                         "summary":"Reading the shoot notes."})
    assert progressive['frameMs'] < 2000
    expect(page.locator("#roomActivityDetail")).to_have_text("Reading the shoot notes.")
    expect(page.locator("#roomCurrentText")).to_have_text("prepare for my shoot")
    elapsed = page.locator("#roomElapsed")
    expect(elapsed).to_have_text(re.compile(r"0:0[1-9] elapsed"), timeout=2500)
    expect(page.locator("#firstRoomTitle")).to_be_visible()
    assert page.locator("#wakeType").evaluate("el => el.getBoundingClientRect().bottom <= innerHeight")
    shot("room-progress")
    page.get_by_role("button",name="Ask a follow-up",exact=True).click()
    expect(page.locator("#firstRoomTitle")).to_be_visible()
    expect(page.get_by_role("textbox",name="ask a follow-up")).to_be_focused()
    shot("room-follow-up-entry")
    page.keyboard.press("Escape")
    expect(page.locator("#firstRoomTitle")).to_be_visible()
    expect(page.locator("#askBox")).to_be_hidden()
    page.get_by_role("button",name="Ask a follow-up",exact=True).click()
    page.get_by_role("textbox", name="ask a follow-up").fill("Where is the tripod?")
    page.get_by_role("textbox", name="ask a follow-up").press("Enter")
    assert {"type":"simulate","utterance":"Hey Monday, Where is the tripod?"} in commands
    expect(page.locator("#roomQueueText")).to_have_text("Follow-up sent. Waiting for confirmation.")
    frame({"type":"transcript","text":"Where is the tripod?","final":True,"duringTask":True})
    panel("room_followup", {"status":"queued","position":2,"active":"Prepare for the shoot",
                           "queue":["Where is the tripod?","Add a rain plan."]})
    expect(page.locator("#roomQueueText")).to_have_text("2 follow-ups queued")
    expect(page.locator("#roomQueueList li")).to_have_text(["Where is the tripod?", "Add a rain plan."])
    expect(page.locator("#roomCurrentText")).to_have_text("Prepare for the shoot")
    expect(page.locator("#firstRoomTitle")).to_be_visible()
    shot("room-queue")
    # A custom queue limit must also show the newly heard request.
    waiting = [f"Follow-up {i}. Include the equipment checklist and the backup plan for rain." for i in range(1,7)]
    panel("room_followup", {"status":"queued", "position":6, "queue":waiting})
    expect(page.locator("#roomQueueText")).to_have_text("6 follow-ups queued")
    expect(page.locator("#roomQueueList li")).to_have_text(waiting)
    assert page.locator("#roomQueueList").evaluate("l => l.scrollHeight-l.scrollTop-l.clientHeight < 2")
    shot("room-six")
    page.clock.install(time="2026-12-06T10:20:00")
    panel("room_followup", {"status":"notice","position":2,"summary":"Speed set for your next request.",
                           "queue":["Where is the tripod?","Add a rain plan."]})
    expect(page.locator("#roomLocalNotice")).to_have_text("Speed set for your next request.")
    expect(page.locator("#roomQueueList li")).to_have_count(2)
    page.clock.fast_forward(6100)
    expect(page.locator("#roomLocalNotice")).to_be_empty()
    frame({"type":"transcript","text":"What time is it?","final":True,"duringTask":True})
    panel("clock", {"duringTask":True})
    expect(page.locator("#companionClockDigits")).to_have_text("10:20")
    expect(page.locator("#firstRoomTitle")).to_be_visible()
    expect(page.locator("#roomProgress")).to_have_text("Codex is using a tool")
    expect(page.locator("#roomQueueText")).to_have_text("2 follow-ups queued")
    shot("room-clock-companion")
    panel("codex_room", {"kind":"answer","card":{"kind":"checklist","title":"prepare for the shoot",
          "summary":"Three things to do before you leave.","rows":[
              {"label":"Charge both batteries","detail":"Leave one in the camera and one in the bag."},
              {"label":"Check the memory cards","detail":"Pack a clean card and a spare."},
              {"label":"Pack the tripod","detail":"Bring the quick-release plate."}]}})
    expect(page.locator("#sceneWait")).to_be_hidden()
    expect(page.locator("#roomCompanion")).to_be_hidden()
    panel("codex_room", {"kind":"working","summary":"Late progress"})
    expect(page.locator("#sceneWait")).to_be_hidden()
    page.get_by_role("checkbox").first.check()
    shot("room-checklist")
    panel("room_scene", {"scene":"answer","phase":"enter"})
    panel("room_followup", {"status":"started","position":1,"active":"Where is the tripod?",
                           "queue":["Add a rain plan."]})
    expect(page.locator("#roomProgress")).to_have_text("Follow-up accepted")
    expect(page.locator("#roomCurrentText")).to_have_text("Where is the tripod?")
    expect(page.locator("#roomQueueList li")).to_have_text(["Add a rain plan."])
    expect(page.locator("#artifactTitle")).to_be_visible()
    expect(page.get_by_role("checkbox").first).to_be_checked()
    panel("codex_room", {"kind":"working","phase":"preparing",
                         "firstView":{"title":"Your request","summary":"Where is the tripod?"}})
    panel("codex_room", {"kind":"working","phase":"answering","answerLead":"Looking in the case."})
    frame({"type":"reply","text":"The tripod is", "partial":True})
    expect(page.locator("#roomProgress")).to_have_text("Answer coming in")
    expect(page.locator("#firstRoomView")).to_be_hidden()
    expect(page.get_by_role("checkbox").first).to_be_checked()
    shot("room-follow-up")
    page.get_by_role("button", name="Privacy", exact=True).click()
    expect(page.locator("#roomCurrentText")).to_be_empty()
    expect(page.locator("#roomQueueList")).to_be_empty()
    expect(page.locator("#roomQueueText")).to_have_text("1 follow-up queued")
    assert "Add a rain plan." not in page.evaluate("JSON.stringify(localStorage) + JSON.stringify(sessionStorage)")
    page.get_by_role("button", name="Privacy", exact=True).click()
    expect(page.locator("#roomQueueList li")).to_have_text(["Add a rain plan."])
    frame({"type":"reply","text":"The tripod is in the studio case."})
    expect(page.locator("#artifactView")).to_be_hidden()
    expect(page.locator("#wReply")).to_have_text("The tripod is in the studio case.")
    # Reproduce a completed answer and a queued title edit in one paint.
    frame({"type":"transcript","text":"Explain why fog forms.","final":True})
    panel("room_followup", {"status":"queued","position":1,"active":"Explain why fog forms.",
                           "queue":["Make the title shorter."]})
    fog = {"kind":"answer","title":"Why fog forms","summary":"Water vapor condenses into tiny droplets.","rows":[]}
    frame([
        {"type":"panel","name":"codex_room","data":{"kind":"answer","card":fog}},
        {"type":"panel","name":"room_scene","data":{"scene":"answer","phase":"enter"}},
        {"type":"panel","name":"room_followup","data":{"status":"started","position":0,
         "active":"Make the title shorter.","queue":[]}},
        {"type":"panel","name":"codex_room","data":{"kind":"working","phase":"preparing",
         "firstView":{"title":"Your request","summary":"Make the title shorter."}}},
    ])
    expect(page.get_by_role("heading",name="Why fog forms")).to_be_visible()
    expect(page.locator("#roomProgress")).to_have_text("Preparing Codex")
    expect(page.locator("#roomCurrentText")).to_have_text("Make the title shorter.")
    expect(page.locator("#roomQueueList")).to_be_empty()
    shot("queued-edit")
    panel("codex_room", {"kind":"answer","card":{**fog,"title":"Fog"}})
    expect(page.locator("#artifactTitle")).to_have_text("Fog")
    expect(page.locator("#roomProgress")).to_be_empty()
    page.get_by_role("button", name="Ask another").click()
    page.get_by_role("textbox", name="ask Monday").fill("What time is it?")
    page.get_by_role("textbox", name="ask Monday").press("Enter")
    expect(page.locator("#roomProgress")).to_have_text("Request sent")
    page.clock.set_fixed_time("2026-12-06T10:20:00")
    panel("clock", {})
    digits = page.locator("#roomClockDigits")
    expect(digits).to_have_text("10:20")
    expect(page.locator("#roomClockPeriod")).to_have_text("AM")
    expect(page.locator("#wReply")).to_be_hidden()
    assert digits.evaluate("el => parseFloat(getComputedStyle(el).fontSize)") >= min(width * .14, height * .18)
    shot("room-clock")
    page.clock.set_fixed_time("2026-12-06T12:01:00")
    expect(digits).to_have_text("12:01")
    expect(page.locator("#roomClockPeriod")).to_have_text("PM")
    frame({"type":"dismiss"})
    expect(digits).to_have_count(0)
    panel("clock", {})
    expect(digits).to_have_count(0)
    frame({"type":"transcript", "text":"Hey Monday, what is your name?", "final":True})
    frame({"type":"reply", "text":"Monday."})
    expect(page.locator("#wReply")).to_have_text("Monday.")
    expect(page.locator("#wReply")).to_be_visible()
    expect(page.locator("#wState")).not_to_have_text("speaking")
    expect(page.locator("#roomProgress")).to_be_empty()
    shot("room-text")
    frame({"type":"dismiss"})
    frame({"type":"transcript", "text":"Hey Monday, plan a trip", "final": True})
    page.get_by_role("button", name="Close out").click()
    page.clock.fast_forward(1600)
    frame({"type":"dismiss"})
    panel("room_scene", {"scene":"finances", "phase":"enter"})
    panel("codex_room", {"kind":"answer", "title":"Late private result"})
    frame({"type":"reply", "text":"Late text"})
    frame({"type":"state", "value":"speaking"})
    expect(page.locator("#veil")).to_be_hidden()
    expect(page.locator("#wReply")).to_be_empty()
    page.reload()
    page.wait_for_function("ws?.readyState === 1")
    frame({"type":"state", "value":"thinking"})
    panel("codex_room", {"kind":"answer", "title":"Late answer after reload"})
    expect(page.locator("#veil")).to_be_hidden()
    frame({"type":"mic", "ok":True})
    page.get_by_role("button", name="Turn mic off").click()
    expect(page.locator("#mText")).not_to_have_text("Microphone off")
    assert {"type":"mute", "disabled":True} in commands
    frame({"type":"mic", "ok":False, "disabled":True, "muted_until":None})
    frame({"type":"state", "value":"listening"})
    expect(page.locator("#mText")).to_have_text("Microphone off")
    assert page.locator("#mText").evaluate("el => el.scrollWidth <= el.clientWidth")
    shot("room-mic-off", dashboard=True)
    page.get_by_role("button", name="Turn mic on").click()
    expect(page.locator("#mText")).to_have_text("Microphone off")
    assert {"type":"mute", "minutes":0} in commands
    frame({"type":"mic", "ok":True, "disabled":False})
    expect(page.get_by_role("button", name="Turn mic off")).to_be_visible()
    page.get_by_role("button", name="Ask Monday").click()
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Ask Monday").click()
    frame({"type":"dismiss", "source":"dashboard"})
    expect(page.locator("#askBox")).to_be_visible()
    frame({"type":"dismiss", "source":"voice"})
    expect(page.locator("#askBox")).to_be_hidden()
    assert not errors, errors
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    print(json.dumps({"width":width,"reduced":reduced,"recognition":entered,"retry":entered_again,"result":ready,
                      "progressive":progressive}), flush=True)
    context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.webkit.launch()
        for size in ((1920,1080),(1280,720),(390,844)):
            check(browser, *size, args.shots)
        check(browser, 1280, 720, None, reduced=True)
        browser.close()

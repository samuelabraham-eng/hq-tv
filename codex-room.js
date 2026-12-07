/* The daemon owns the conversation. The board displays the current turn only. */
'use strict';

let roomRequest = null, roomCatalog = null;
const endedRoomRequests = new Map();

function roomText(value, limit = 1000) {
  return typeof value === 'string' ? value.trim().slice(0, limit) : '';
}

function codexDecisionPending() {
  return !!roomRequest && Date.now() < roomRequest.expires;
}

function endRoomRequest() {
  if (!roomRequest) return;
  clearTimeout(roomRequest.timer);
  roomRequest.controller?.abort();
  if (endedRoomRequests.size >= 64) endedRoomRequests.delete(endedRoomRequests.keys().next().value);
  endedRoomRequests.set(roomRequest.id, true);
  roomRequest = null;
}

function resetCodexRoom() {
  endRoomRequest();
  roomCatalog = null;
  $('roomPages').hidden = true;
  $('roomPageLabel').textContent = '';
  $('roomTools').textContent = '';
  $('roomSources').open = false;
  $('roomSources').hidden = true;
  clearRoomPreview();
  $('roomDecision').hidden = true;
  $('roomDecisionActions').hidden = true;
  $('roomDecisionStatus').textContent = '';
  $('roomAllow').disabled = $('roomDeny').disabled = false;
}

function clearRoomPreview() {
  const figure = $('roomPreview'), image = figure.querySelector('img');
  if (image) {
    image.onerror = null;
    image.removeAttribute('src');
    image.remove();
  }
  $('roomCaption').textContent = '';
  $('artifactView').classList.remove('with-preview');
  figure.hidden = true;
}

function displayRoomPreview(preview) {
  if (document.body.classList.contains('privacy') || !preview || preview.kind !== 'image' ||
      typeof preview.url !== 'string' || preview.url !== preview.url.trim() ||
      !/^http:\/\/127\.0\.0\.1:8765\/api\/room-preview\/[a-fA-F0-9]{32}$/.test(preview.url)) return;
  const figure = $('roomPreview'), caption = $('roomCaption');
  const image = document.createElement('img');
  image.alt = roomText(preview.name,160) || 'Generated image';
  image.crossOrigin = 'anonymous';
  image.referrerPolicy = 'no-referrer';
  image.onerror = () => {
    if (figure.contains(image)) {
      clearRoomPreview();
      figure.hidden = false;
      caption.textContent = 'Preview unavailable.';
    }
  };
  caption.textContent = roomText(preview.name,160);
  figure.insertBefore(image,caption);
  figure.hidden = false;
  $('artifactView').classList.add('with-preview');
  image.src = preview.url;
}

// Privacy may be toggled from another board control while a turn is visible.
new MutationObserver(() => {
  if (document.body.classList.contains('privacy') && !$('artifactView').hidden) {
    artifactSurface();
  }
}).observe(document.body,{attributes:true,attributeFilter:['class']});

function requestExpiry(value) {
  if (typeof value === 'number') return value < 1e12 ? value * 1000 : value;
  return typeof value === 'string' ? Date.parse(value) : NaN;
}

function requestFinished(message) {
  endRoomRequest();
  $('roomDecisionActions').hidden = true;
  $('roomDecisionStatus').textContent = message;
  $('wState').textContent = 'on screen';
  $('wakeHint').textContent = 'Return to the board with Escape.';
  if (turnState === 'idle') setMonday('idle');
}

function showRoomDecision(data) {
  $('roomDecision').hidden = false;
  const id = roomText(data.requestId, 300);
  const expires = requestExpiry(data.expiresAt);
  if (!id || !Number.isFinite(expires) || Date.now() >= expires || endedRoomRequests.has(id)) {
    requestFinished('This request is no longer available.');
    return;
  }
  const nativeBoard = !!nativeRoomToken();
  roomRequest = {id, expires, nativeBoard, controller:null, timer:null};
  roomRequest.timer = setTimeout(() => requestFinished('This request expired. Ask Codex again.'),expires-Date.now());
  $('roomDecisionStatus').textContent = nativeBoard ? 'Applies to this request only.' :
    'Open Samuel HQ on this Mac to review this request.';
  $('roomDecisionActions').hidden = !nativeBoard;
  $('wState').textContent = 'needs approval';
  $('wakeHint').textContent = nativeBoard ? 'Review the requested operation before deciding.' : 'Press Escape to return to the board.';
}

async function decideRoomRequest(allow) {
  const pending = roomRequest;
  const token = nativeRoomToken();
  if (!token || !pending?.nativeBoard || pending.controller || document.body.classList.contains('privacy') ||
      $('roomDecisionActions').hidden || !ws || ws.readyState !== 1) return;
  if (Date.now() >= pending.expires) { requestFinished('This request expired. Ask Codex again.'); return; }
  $('roomAllow').disabled = $('roomDeny').disabled = true;
  $('roomDecisionStatus').textContent = 'Sending your decision…';
  pending.controller = new AbortController();
  const deadline = setTimeout(() => pending.controller.abort(), 8000);
  try {
    const response = await fetch('http://127.0.0.1:8765/api/codex-decision', {
      method:'POST', headers:{'Content-Type':'application/json','X-Monday-Room-Token':token}, cache:'no-store',
      body:JSON.stringify({requestId:pending.id,allow}), signal:pending.controller.signal
    });
    if (roomRequest !== pending) return;
    if (response.status === 409 || response.status === 410) {
      requestFinished('This request is no longer available.');
    } else if (!response.ok) {
      requestFinished('Codex could not confirm your decision. Check the turn before retrying.');
    } else {
      requestFinished(allow ? 'Allowed for this request.' : 'Request denied.');
    }
  } catch (error) {
    if (roomRequest === pending) requestFinished('Decision unconfirmed. Check the turn before retrying.');
  } finally { clearTimeout(deadline); }
}

$('roomAllow').addEventListener('click', () => decideRoomRequest(true));
$('roomDeny').addEventListener('click', () => decideRoomRequest(false));

function drawRoomRows(rows) {
  const list = $('artifactRows');
  list.replaceChildren();
  rows.forEach(row => {
    const li = appendText(list,'li','artifact-item','');
    const text = appendText(li,'div','','');
    appendText(text,'strong','',roomText(row.label,240));
    appendText(text,'span','artifact-detail',roomText(row.detail,1000));
  });
}

function drawRoomPage() {
  const {rows, page, size} = roomCatalog;
  drawRoomRows(rows.slice(page*size,(page+1)*size));
  const pages = Math.ceil(rows.length/size);
  $('roomPages').hidden = pages <= 1;
  $('roomPageLabel').textContent = 'Page '+(page+1)+' of '+pages;
  $('roomPrevious').disabled = page === 0;
  $('roomNext').disabled = page+1 >= pages;
  $('answerBody').scrollTop = 0;
  roomPageHint(turnState);
}

function roomPageHint(state) {
  if (!roomCatalog || roomCatalog.rows.length <= roomCatalog.size) return;
  $('wakeHint').textContent = micAvailable !== true ? 'Use Previous and Next to browse this list.' :
    (state === 'idle' ? 'Say “Hey Monday, next page” to continue.' : 'Say “next page” or “previous page”.');
}

function keepCatalogForSpeech(text) {
  if (!roomCatalog || document.body.classList.contains('privacy')) return false;
  const command = String(text).toLowerCase().replace(/[.,!?]/g,'').trim();
  return /^(?:(?:hey )?monday )?(?:next|previous) page$/.test(command);
}

function moveRoomPage(direction) {
  if (document.body.classList.contains('privacy') || !['next','previous'].includes(direction)) return;
  if (!roomCatalog) {
    showCodexRoom({kind:'status',title:'open a catalog first',summary:'Ask which models, skills or MCP servers are available.'});
    return;
  }
  const last = Math.ceil(roomCatalog.rows.length/roomCatalog.size)-1;
  roomCatalog.page = Math.max(0,Math.min(last,roomCatalog.page + (direction === 'next' ? 1 : -1)));
  drawRoomPage();
}

$('roomNext').addEventListener('click',() => moveRoomPage('next'));
$('roomPrevious').addEventListener('click',() => moveRoomPage('previous'));

function paintRoomDetails(details, label) {
  $('artifactKind').textContent = ['Codex',details.model,label].filter(Boolean).join(' · ');
  $('roomSources').hidden = !details.tools.length;
  $('roomTools').textContent = details.tools.join(' · ');
  displayRoomPreview(details.preview);
}

function showCodexRoom(data) {
  const states = {working:'Working', catalog:'Catalog', answer:'Answer', approval:'Approval',
    error:'Error', status:'Status'};
  if (!data || !Object.hasOwn(states,data.kind)) return;
  if (data.kind === 'approval' && roomRequest && roomRequest.id === data.requestId) return;
  browsingSaved = false;
  const model = roomText(data.model, 120);
  if (model) {
    $('mModel').textContent = model;
    $('mModel').title = 'Last reported Codex room model';
    $('mModel').hidden = false;
  }
  if (data.kind === 'working') {
    if (roomPhase === 'ready') return;
    if (roomRequest) {
      endRoomRequest();
      $('roomDecision').hidden = true;
      $('roomDecisionActions').hidden = true;
    }
    if (roomPhase !== 'waiting') enterRoomScene({scene:'answer',phase:'enter'});
    return;
  }
  finishRoomWait();
  if (document.body.classList.contains('privacy')) { artifactSurface(); return; }

  // A room answer is transient, even when it has checklist or comparison formatting.
  const card = data.kind === 'answer' && data.card && normalizeArtifact({
    ...data.card, id:roomText(data.turnId,120) || 'room-turn', private:true, source:'Codex'
  });
  const tools = Array.isArray(data.tools) ? [...new Set(data.tools.map(tool => roomText(tool,160)).filter(Boolean))] : [];
  const details = {model,tools,preview:data.kind === 'answer' ? data.preview : null};
  if (card) {
    card.room = details;
    renderArtifact(card);
  } else {
    artifactSurface();
    $('artifactTitle').textContent = roomText(data.title,240) || states[data.kind];
    $('artifactSummary').textContent = roomText(data.summary,2400);
    const list = $('artifactRows');
    list.className = data.kind === 'catalog' ? 'artifact-rows room-catalog' : 'artifact-rows';
    const rows = Array.isArray(data.rows) ? data.rows.filter(row => row && roomText(row.label)) : [];
    if (data.kind === 'catalog' && rows.length) {
      roomCatalog = {rows,page:0,size:window.matchMedia('(min-width:850px)').matches ? 6 : 3};
      $('artifactCount').textContent = rows.length+' listed';
      drawRoomPage();
    } else { drawRoomRows(rows); }
    paintRoomDetails(details,states[data.kind]);
  }
  roomPhase = data.kind === 'approval' ? 'approval' : 'ready';
  if (data.kind === 'approval') showRoomDecision(data);
  else $('wState').textContent = data.kind === 'error' ? 'needs attention' : 'on screen';
}

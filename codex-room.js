/* The daemon owns the conversation. The board displays the current turn only. */
'use strict';

let roomRequest = null, roomCatalog = null, roomPreviewFetch = null, roomLeadVisible = false;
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
  roomLeadVisible = false;
  roomCatalog = null;
  $('roomFilters').hidden = true;
  $('roomSkillSearch').value = '';
  $('roomPackage').replaceChildren();
  $('roomSkillStatus').replaceChildren();
  $('roomFilterCount').textContent = '';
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
  roomPreviewFetch?.abort();
  roomPreviewFetch = null;
  const figure = $('roomPreview'), image = figure.querySelector('img');
  if (image) {
    image.onerror = null;
    image.removeAttribute('src');
    image.remove();
  }
  figure.querySelector('iframe')?.remove();
  $('roomCaption').textContent = '';
  $('artifactView').classList.remove('with-preview','with-document');
  figure.hidden = true;
}

function displayRoomPreview(preview) {
  if (document.body.classList.contains('privacy') || !preview || !['image','html'].includes(preview.kind) ||
      typeof preview.url !== 'string' || preview.url !== preview.url.trim() ||
      !/^http:\/\/127\.0\.0\.1:8765\/api\/room-preview\/[a-fA-F0-9]{32}$/.test(preview.url)) return;
  const figure = $('roomPreview'), caption = $('roomCaption');
  if (preview.kind === 'html') { displayRoomDocument(preview, figure, caption); return; }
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

async function displayRoomDocument(preview, figure, caption) {
  const controller = new AbortController();
  roomPreviewFetch = controller;
  const timeout = setTimeout(() => controller.abort(), 8000);
  const name = roomText(preview.name,160) || 'Generated document';
  figure.hidden = false;
  caption.textContent = 'Opening ' + name + '…';
  try {
    const response = await fetch(preview.url, {signal:controller.signal,cache:'no-store',
      credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
    if (!response.ok || !/^text\/plain(?:;|$)/i.test(response.headers.get('Content-Type') || '')) throw new Error();
    const documentText = await response.text();
    if (roomPreviewFetch !== controller || document.body.classList.contains('privacy')) return;
    const frame = document.createElement('iframe');
    frame.title = name;
    frame.setAttribute('sandbox','');
    frame.referrerPolicy = 'no-referrer';
    frame.srcdoc = documentText;
    figure.insertBefore(frame,caption);
    $('artifactView').classList.add('with-document');
    caption.textContent = name;
  } catch (error) {
    if (roomPreviewFetch === controller) caption.textContent = 'Preview unavailable.';
  } finally {
    clearTimeout(timeout);
    if (roomPreviewFetch === controller) roomPreviewFetch = null;
  }
}

// Privacy may be toggled from another board control while a turn is visible.
new MutationObserver(() => {
  if (!document.body.classList.contains('privacy')) return;
  if (roomLeadVisible) clearAnswer();
  else if (!$('artifactView').hidden) {
    if (answerPending) clearAnswer();
    else artifactSurface();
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
  paintStatus();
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
  paintStatus();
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

function packageLabel(group) {
  const scopes = {user:'Personal',system:'System',repo:'Workspace',admin:'Managed'};
  return Object.hasOwn(scopes,group) ? scopes[group] : group;
}

function drawRoomRows(rows) {
  const list = $('artifactRows');
  list.replaceChildren();
  rows.forEach(row => {
    const li = appendText(list,'li','artifact-item','');
    const text = appendText(li,'div','','');
    let label = roomText(row.label,240);
    const detail = roomText(row.detail,1000);
    if (roomCatalog?.skills) {
      appendText(text,'span','room-skill-group',
        [packageLabel(row.group), row.status === 'Disabled' ? row.status : ''].filter(Boolean).join(' · '));
      if (row.group && label.startsWith(row.group+':')) label = label.slice(row.group.length+1);
    }
    const heading = appendText(text,'strong','',label);
    const description = appendText(text,'span','artifact-detail',detail);
    if (roomCatalog?.skills) {
      heading.title = label;
      if (detail) description.title = detail;
    }
  });
}

function drawRoomPage(scroll = true) {
  const {rows, page, size, skills, total} = roomCatalog;
  drawRoomRows(rows.slice(page*size,(page+1)*size));
  const pages = Math.ceil(rows.length/size);
  $('roomPages').hidden = !skills && pages <= 1;
  $('roomPageLabel').hidden = !!skills;
  $('roomFilterCount').hidden = !skills;
  $('roomPageLabel').textContent = !skills && pages > 1 ? 'Page '+(page+1)+' of '+pages : '';
  $('roomPrevious').hidden = $('roomNext').hidden = pages <= 1;
  $('roomPrevious').disabled = page === 0;
  $('roomNext').disabled = page+1 >= pages;
  if (skills) {
    $('roomFilterCount').textContent = rows.length === 0 ? (total ? 'No matching skills' : 'No skills returned') :
      'Showing '+(page*size+1)+'–'+Math.min((page+1)*size,rows.length)+' of '+rows.length+
      (rows.length === total ? ' skills' : ' matching skills');
  }
  if (scroll) $('answerBody').scrollTop = 0;
  roomPageHint(turnState);
}

function filterRoomSkills() {
  if (!roomCatalog?.skills) return;
  const term = $('roomSkillSearch').value.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
  const group = $('roomPackage').value, status = $('roomSkillStatus').value;
  roomCatalog.rows = roomCatalog.allRows.filter(row =>
    (!group || row.group === group) && (!status || row.status === status) && term.every(word => row.search.includes(word)));
  roomCatalog.page = 0;
  drawRoomPage(false);
}

function showRoomSkills(rows) {
  const allRows = rows.map(row => {
    const label = roomText(row.label,240), detail = roomText(row.detail,1000);
    const group = roomText(row.group,140), status = roomText(row.status,40);
    return {label, detail, group, status,
      search:[label,detail,group,packageLabel(group),status].join(' ').toLocaleLowerCase()};
  });
  const groups = [...new Set(allRows.map(row => row.group).filter(Boolean))]
    .sort((a,b) => packageLabel(a).localeCompare(packageLabel(b)));
  const statuses = [...new Set(allRows.map(row => row.status).filter(Boolean))].sort();
  for (const [id, label, values, optionLabel] of [
    ['roomPackage','All packages',groups,packageLabel], ['roomSkillStatus','All statuses',statuses,value => value]
  ]) {
    const select = $(id);
    select.add(new Option(label,''));
    values.forEach(value => select.add(new Option(optionLabel(value),value)));
  }
  $('roomSkillStatusLabel').hidden = statuses.length < 2;
  $('roomFilters').hidden = !allRows.length;
  const size = window.matchMedia('(min-width:1250px) and (min-height:900px)').matches ? 9 :
    (window.matchMedia('(min-width:850px)').matches ? 6 : 3);
  roomCatalog = {allRows, rows:allRows, page:0, size, skills:true, total:allRows.length};
  drawRoomPage();
}

$('roomSkillSearch').addEventListener('input',filterRoomSkills);
$('roomPackage').addEventListener('change',filterRoomSkills);
$('roomSkillStatus').addEventListener('change',filterRoomSkills);

function roomPageHint(state) {
  if (!roomCatalog) return;
  if (roomCatalog.rows.length <= roomCatalog.size) {
    $('wakeHint').textContent = 'Press Escape to return to the board.';
    return;
  }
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
    if (roomPhase === 'ready' || roomPhase === 'waiting') return;
    const lead = roomText(data.answerLead,600);
    if (lead && roomRequest) return;
    if (roomRequest) {
      endRoomRequest();
      $('roomDecision').hidden = true;
      $('roomDecisionActions').hidden = true;
    }
    showAnswerPending();
    if (lead && !document.body.classList.contains('privacy') &&
        (!roomLeadVisible || $('wReply').textContent !== lead)) {
      showRoomReply(lead,true);
      roomLeadVisible = true;
    }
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
    if (data.kind === 'catalog' && data.catalog === 'skills') {
      list.classList.add('room-skills');
      showRoomSkills(rows);
    } else if (data.kind === 'catalog' && rows.length) {
      roomCatalog = {rows,page:0,size:window.matchMedia('(min-width:850px)').matches ? 6 : 3};
      $('artifactCount').textContent = rows.length+' listed';
      drawRoomPage();
    } else { drawRoomRows(rows); }
    paintRoomDetails(details,states[data.kind]);
  }
  roomPhase = data.kind === 'approval' ? 'approval' : 'ready';
  if (data.kind === 'approval') showRoomDecision(data);
  else {
    if (turnState === 'idle') setMonday('idle');
    $('wState').textContent = data.kind === 'error' ? 'needs attention' : 'on screen';
  }
}

/* The daemon owns the conversation and result history. The board holds the displayed result. */
'use strict';

let roomRequest = null, roomCatalog = null, roomPreviewFetch = null, roomLeadVisible = false;
let liveRoomCard = null, roomHistory = null, roomDraft = null;
const endedRoomRequests = new Map();
const roomEffortLabels = {none:'None', minimal:'Minimal', low:'Low', medium:'Medium', high:'High',
  xhigh:'Extra high', 'extra high':'Extra high', max:'Max', ultra:'Ultra', persistent:'Persistent'};
const roomSpeedLabels = {standard:'Standard', fast:'Fast'};

function paintCodexSettings(id, data) {
  const group = $(id), defaults = id === 'dashboardRoomSettings';
  const model = roomText(data?.model,120).replace(/^gpt-(\d+(?:\.\d+)?)-(astra|sol|terra)$/i,
    (_, version, name) => 'GPT-'+version+' '+name[0].toUpperCase()+name.slice(1).toLowerCase());
  const effort = roomText(data?.effort,30).toLowerCase().replace(/[-_]/g,' ');
  const speed = roomText(data?.speed,30).toLowerCase();
  const effortLabel = Object.hasOwn(roomEffortLabels,effort) ? roomEffortLabels[effort] :
    (defaults && effort === 'default' ? 'Default' : '');
  const speedLabel = Object.hasOwn(roomSpeedLabels,speed) ? roomSpeedLabels[speed] :
    (defaults && ['auto','automatic'].includes(speed) ? 'Automatic' : '');
  const routed = !defaults && data?.routed === true;
  const fields = [['Model', model, 'room-model'], ['Reasoning', effortLabel, ''], ['Speed', speedLabel, '']];
  const key = JSON.stringify([model,effortLabel,speedLabel,routed]);
  if (group.dataset.values === key) return;
  group.dataset.values = key;
  group.replaceChildren();
  for (const [label, value, cls] of fields) {
    if (value) appendText(appendText(group,'span',cls,label+' '),'b','',value);
  }
  if (routed) appendText(group,'span','','Auto-selected');
  group.hidden = !group.childElementCount;
}

function clearWorkingCodexSettings() {
  paintCodexSettings('workingRoomSettings',null);
  changeRoomText('workingRoomContinuity','');
}

function codexDecisionPending() {
  return !!roomRequest && Date.now() < roomRequest.expires;
}

function roomDecisionPending() {
  return codexDecisionPending() || !!roomDraft;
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
  delete $('artifactView').dataset.roomError;
  paintCodexSettings('resultRoomSettings',null);
  changeRoomText('resultRoomContinuity','');
  roomLeadVisible = false;
  liveRoomCard = null;
  $('firstRoomView').hidden = true;
  $('wake').classList.remove('has-first-view');
  for (const id of ['firstRoomState','firstRoomTitle','firstRoomSummary','firstRoomLead','firstRoomRows']) $(id).replaceChildren();
  paintRoomChart('firstRoomChart',null);
  paintRoomChart('roomChart',null);
  paintRoomHistory(null);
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
  $('artifactView').classList.remove('with-preview','with-document','with-visual','with-skills-visual');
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
    const visual = preview.presentation === 'visual';
    const skills = visual && documentText.includes('<div class="skill-view">');
    frame.title = visual ? $('artifactTitle').textContent || name : name;
    frame.tabIndex = 0;
    if (skills) frame.setAttribute('aria-describedby', 'roomCaption');
    frame.setAttribute('sandbox','');
    frame.referrerPolicy = 'no-referrer';
    frame.srcdoc = documentText;
    figure.insertBefore(frame,caption);
    $('artifactView').classList.add('with-document');
    if (visual) $('artifactView').classList.add('with-visual');
    if (skills) $('artifactView').classList.add('with-skills-visual');
    caption.textContent = skills ? 'Scroll inside if more skills are below.' : name;
  } catch (error) {
    if (roomPreviewFetch === controller) caption.textContent = 'Preview unavailable.';
  } finally {
    clearTimeout(timeout);
    if (roomPreviewFetch === controller) roomPreviewFetch = null;
  }
}

// Privacy may be toggled from another board control while a turn is visible.
new MutationObserver(() => {
  paintStatus();
  if (!document.body.classList.contains('privacy')) return;
  closeRoomDraft();
  paintRoomHistory(null);
  roomActivityDetail = '';
  roomMessageReceipt = '';
  paintStatus();
  if (roomLeadVisible || !$('firstRoomView').hidden) clearAnswer();
  else if (!$('artifactView').hidden) {
    if (answerPending) clearAnswer();
    else artifactSurface();
  }
}).observe(document.body,{attributes:true,attributeFilter:['class']});

function requestExpiry(value) {
  if (typeof value === 'number') return value < 1e12 ? value * 1000 : value;
  return typeof value === 'string' ? Date.parse(value) : NaN;
}

function changeDraftVisibility(draft, visible) {
  if (draft.seen === visible) return;
  if (sendMonday({type:visible ? 'message_draft_seen' : 'message_draft_hidden', draftId:draft.id})) {
    draft.seen = visible;
  }
}

function closeRoomDraft() {
  if (!roomDraft) return;
  const draft = roomDraft;
  roomDraft = null;
  clearTimeout(draft.timer);
  changeDraftVisibility(draft,false);
  $('roomDraft').hidden = true;
  $('wake').classList.remove('has-message-draft');
  $('roomDraftTo').value = $('roomDraftBody').value = '';
  $('roomDraftRecipients').replaceChildren();
  $('roomDraftStatus').textContent = '';
  paintStatus();
}

function draftEdited(draft) {
  return $('roomDraftTo').value !== draft.to || $('roomDraftBody').value !== draft.body;
}

function paintDraftControls() {
  if (!roomDraft) return;
  const draft = roomDraft;
  const dirty = draftEdited(draft);
  const visible = !document.hidden && !document.body.classList.contains('privacy') &&
    $('veil').classList.contains('show') && !$('roomDraft').hidden && !composing;
  if (!visible || dirty) changeDraftVisibility(draft,false);
  $('roomDraftSend').hidden = !draft.canSend;
  $('roomDraftSend').disabled = !draft.seen || !visible || draft.busy || dirty;
  $('roomDraftUpdate').disabled = !dirty || draft.busy || !$('roomDraftTo').value.trim() || !$('roomDraftBody').value.trim();
  $('roomDraftDiscard').disabled = draft.busy;
  $('roomDraftTo').readOnly = $('roomDraftBody').readOnly = draft.busy;
  if (visible && !dirty && !draft.seen && !draft.busy && !draft.painting) {
    draft.painting = true;
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (roomDraft !== draft) return;
      draft.painting = false;
      if (document.hidden || document.body.classList.contains('privacy') || draftEdited(draft) ||
          !$('roomDraft').getClientRects().length || !$('veil').classList.contains('show') || Date.now() >= draft.expires) return;
      changeDraftVisibility(draft,true);
      $('roomDraftSend').disabled = !draft.seen || draft.busy;
    }));
  }
}

function showMessageDraft(data) {
  if (!nativeRoomToken()) return;
  if (document.body.classList.contains('privacy')) {
    if (data.duringTask !== true) finishRoomWait();
    return;
  }
  const id = roomText(data.draftId,160), expires = requestExpiry(data.expiresAt);
  if (!id || !Number.isFinite(expires) || Date.now() >= expires || roomDraft?.id === id) return;
  const recipients = Array.isArray(data.recipients) ? data.recipients.map(recipient => ({
    label:roomText(recipient?.label,800), address:roomText(recipient?.address,254), status:recipient?.status
  })).filter(recipient => recipient.label || recipient.address) : [];
  const to = typeof data.recipientText === 'string' ? data.recipientText : recipients.map(recipient => recipient.address || recipient.label).join(', ');
  const body = typeof data.body === 'string' ? data.body : '';
  const edited = roomDraft && !roomDraft.busy && to === roomDraft.to && body === roomDraft.body && draftEdited(roomDraft) ?
    {to:$('roomDraftTo').value, body:$('roomDraftBody').value} : null;
  closeRoomDraft();
  closeComposer();
  if (data.duringTask !== true) finishRoomWait();
  const draft = {id, expires, to, body, duringTask:data.duringTask === true,
    canSend:data.canSend === true && recipients.length > 0 && recipients.length <= 10 && !!body.trim(),
    seen:false, busy:false, painting:false, timer:null};
  roomDraft = draft;
  const statuses = {ready:'Ready', resolving:'Looking up contact', unresolved:'Contact not found', unavailable:'Contacts unavailable', ambiguous:'More than one match'};
  $('roomDraftRecipients').replaceChildren();
  for (const recipient of recipients) {
    appendText($('roomDraftRecipients'),'li','',[
      recipient.label || recipient.address,
      recipient.address && recipient.address !== recipient.label ? recipient.address : '',
      Object.hasOwn(statuses,recipient.status) ? statuses[recipient.status] : ''
    ].filter(Boolean).join(' · '));
  }
  $('roomDraftSummary').textContent = roomText(data.summary,240) || (recipients.length > 1 ? 'Each recipient gets a separate iMessage.' : '');
  $('roomDraftTo').value = edited ? edited.to : to;
  $('roomDraftBody').value = edited ? edited.body : body;
  $('roomDraftStatus').textContent = recipients.some(recipient => ['unresolved','ambiguous','unavailable'].includes(recipient.status)) ?
    'Edit the To field with a phone number or email, then update the draft.' : '';
  $('roomDraft').hidden = false;
  $('wake').classList.add('has-message-draft');
  $('answerBody').scrollTop = 0;
  showWorkingRoom();
  paintStatus();
  paintDraftControls();
  draft.timer = setTimeout(() => {
    if (roomDraft !== draft) return;
    closeRoomDraft();
    showMessageReceipt({kind:'status',duringTask:draft.duringTask,summary:'Draft expired. Ask Monday to draft it again.'});
  }, Math.min(expires - Date.now(),2147483647));
}

function submitRoomDraft(decision) {
  const draft = roomDraft;
  if (!draft || !nativeRoomToken() || document.body.classList.contains('privacy') || draft.busy || Date.now() >= draft.expires) return;
  let message;
  if (decision === 'edit') {
    const recipientText = $('roomDraftTo').value.trim(), body = $('roomDraftBody').value;
    if (!draftEdited(draft) || !recipientText || !body.trim()) return;
    message = {type:'message_draft_edit',draftId:draft.id,recipientText,body};
  } else {
    if (decision === 'send' && (!draft.canSend || !draft.seen || draftEdited(draft) || document.hidden)) return;
    message = {type:'message_draft_decision',draftId:draft.id,decision};
  }
  if (!sendMonday(message)) {
    $('roomDraftStatus').textContent = 'Monday is offline. Reconnect to review a new draft.';
    return;
  }
  draft.busy = true;
  $('roomDraftStatus').textContent = {send:'Sending message…', discard:'Discarding draft…', edit:'Updating draft…'}[decision];
  paintDraftControls();
}

function showMessageReceipt(data) {
  if (!nativeRoomToken()) return;
  const id = roomText(data.draftId,160);
  if (id && roomDraft?.id !== id) {
    if (data.kind === 'error' && !document.body.classList.contains('privacy')) showDetachedMessageNotice();
    return;
  }
  if (ignoreSceneResult) return;
  const summary = roomText(data.summary,540) || roomText(data.title,120);
  if (data.messagePending === true && roomDraft) {
    roomDraft.busy = true;
    $('roomDraftStatus').textContent = summary;
    paintDraftControls();
    return;
  }
  closeRoomDraft();
  if (document.body.classList.contains('privacy')) {
    if (data.duringTask !== true) finishRoomWait();
    return;
  }
  if (!summary) return;
  if (data.duringTask === true) {
    setRoomReceipt(summary);
    return;
  }
  finishRoomWait();
  clearAnswer();
  showRoomReply(summary);
}

for (const id of ['roomDraftTo','roomDraftBody']) $(id).addEventListener('input',paintDraftControls);
$('roomDraft').addEventListener('submit',event => { event.preventDefault(); submitRoomDraft('edit'); });
$('roomDraftSend').addEventListener('click',() => submitRoomDraft('send'));
$('roomDraftDiscard').addEventListener('click',() => submitRoomDraft('discard'));
document.addEventListener('visibilitychange',paintDraftControls);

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

const chartValue = new Intl.NumberFormat('en-US',{maximumSignificantDigits:17});
const chartExponent = new Intl.NumberFormat('en-US',{maximumSignificantDigits:17,notation:'scientific'});
const chartQuantity = /^(?<sign>[+−-])?\s*(?:(?<currency>[$€£¥]|[A-Z]{3})\s*(?<currencySign>[+−-])?\s*)?(?<number>(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)\s*(?<unit>%|°[CF]|[a-zA-Z]+(?:[ /-][a-zA-Z]+){0,2})?$/;

function chartUnitsMatch(detailUnit, unit) {
  if (/^(?:percent|per cent)$/i.test(detailUnit)) detailUnit = '%';
  if (detailUnit === unit) return true;
  if (!/^(?:[a-z]{3,}|ad|hr)$/.test(unit)) return false;
  return detailUnit === unit+'s' || detailUnit === unit+'es' ||
    (unit.endsWith('y') && detailUnit === unit.slice(0,-1)+'ies');
}

function chartPointWords(point, unit) {
  const {detail,value} = point;
  if (/[<>]/.test(detail)) return {valueText:'',note:''};
  const accounting = detail.startsWith('(') && detail.endsWith(')');
  const parts = chartQuantity.exec(accounting ? detail.slice(1,-1).trim() : detail)?.groups;
  if (!parts) return {valueText:'',note:detail};
  const {sign, currency, currencySign, number, unit:detailUnit} = parts;
  if ((currency && detailUnit) || (sign && currencySign) || (accounting && (!currency || sign || currencySign))) {
    return {valueText:'',note:''};
  }
  const negative = accounting || /[−-]/.test(sign || currencySign || '');
  const [whole, fraction=''] = number.replaceAll(',','').split('.');
  const decimals = fraction.replace(/0+$/,'');
  const magnitude = (whole.replace(/^0+(?=\d)/,'') || '0') + (decimals ? '.'+decimals : '');
  const matches = magnitude === String(Math.abs(value)) && (value === 0 || negative === (value < 0)) &&
    chartUnitsMatch(currency || detailUnit || '',unit);
  return {valueText:matches ? detail : '',note:''};
}

function roomChartValue(value, unit) {
  const absolute = Math.abs(value);
  const format = absolute >= 1e12 || (absolute > 0 && absolute < 1e-5) ? chartExponent : chartValue;
  const digits = format.format(absolute).replace('-','−');
  const sign = value < 0 ? '−' : '';
  if (/^[$€£¥]$/.test(unit)) return [sign+unit+digits,''];
  if (/^(?:USD|EUR|GBP|CAD|AUD|NZD|JPY|CNY|INR|CHF)$/.test(unit)) return [sign+unit+' '+digits,''];
  if (unit === '%') return [sign+digits+unit,''];
  return [sign+digits,unit ? ' '+unit : ''];
}

function normalizeRoomChart(chart) {
  if (!Array.isArray(chart?.points)) return null;
  const points = chart.points.slice(0,12).map(point => ({
    label:roomText(point?.label,120), detail:roomText(point?.detail,360), value:point?.value
  })).filter(point => point.label && Number.isFinite(point.value));
  const unit = roomText(chart.unit,28);
  return points.length ? {points, unit:/[<>]/.test(unit) ? '' : unit} : null;
}

// Adapts MagicMirror's moduleNeedsUpdate and updateModuleContent (MIT). See docs/visual-runtime-sources.md.
// Keep existing nodes when the supplied content is equal and refresh only the affected row.
function refreshRoomList(list, entries, makeRow) {
  entries.forEach((entry,index) => {
    const next = makeRow(entry);
    const current = list.children[index];
    if (!current) list.append(next);
    else if (!current.isEqualNode(next)) current.replaceWith(next);
  });
  while (list.children.length > entries.length) list.lastElementChild.remove();
}

function changeRoomText(id, text) {
  if ($(id).textContent !== text) $(id).textContent = text;
}

function cleanRoomAnswerLead(value) {
  const text = roomText(value,600);
  return /^(?:```(?:json)?\s*)?(?:\{\s*(?:"|\}|$)|\[\s*(?:\{|"|\]|$))/i.test(text) ? '' : text;
}

function paintRoomChart(id, chart) {
  const figure = $(id), list = figure.querySelector('ul');
  figure.hidden = !chart;
  if (!chart) {
    list.replaceChildren();
    figure.style.removeProperty('--zero');
    return;
  }
  const scale = Math.max(...chart.points.map(point => Math.abs(point.value))) || 1;
  const values = chart.points.map(point => point.value / scale);
  const min = Math.min(0,...values), max = Math.max(0,...values);
  const position = value => (value - min) / (max - min || 1) * 100;
  const zero = position(0), zeroMark = zero + '%';
  if (figure.style.getPropertyValue('--zero') !== zeroMark) figure.style.setProperty('--zero',zeroMark);
  refreshRoomList(list,chart.points,point => {
    const row = document.createElement('li');
    row.className = 'room-chart-row';
    row.toggleAttribute('data-negative',point.value < 0);
    const words = chartPointWords(point,chart.unit);
    const identity = appendText(row,'div','room-chart-name','');
    appendText(identity,'strong','room-chart-label',point.label);
    appendText(identity,'span','room-chart-detail',words.note);
    const [number,unit] = words.valueText ? [words.valueText,''] : roomChartValue(point.value,chart.unit);
    const value = appendText(row,'span','room-chart-value',number);
    if (unit) appendText(value,'small','',unit);
    const track = appendText(row,'span','room-chart-track','');
    track.setAttribute('aria-hidden','true');
    const bar = appendText(track,'span','room-chart-bar','');
    const end = position(point.value / scale);
    bar.style.setProperty('--from',Math.min(zero,end)+'%');
    bar.style.setProperty('--size',Math.abs(end-zero)+'%');
    return row;
  });
}

function roomRowsAlongsideChart(rows, chart) {
  if (!chart) return rows;
  return rows.filter(row => !chart.points.some(point => point.label === roomText(row.label,120) &&
    point.detail === roomText(row.detail,360)));
}

function paintRoomHistory(history, focusId = '') {
  roomHistory = Number.isSafeInteger(history?.index) && Number.isSafeInteger(history.count) &&
    history.index >= 1 && history.index <= history.count ? {index:history.index, count:history.count} : null;
  const nav = $('roomHistory'), previous = $('roomResultPrevious'), next = $('roomResultNext');
  nav.hidden = !nativeRoomToken() || !roomHistory || roomHistory.count < 2;
  changeRoomText('roomHistoryCounter',nav.hidden ? '' : `${roomHistory.index} / ${roomHistory.count}`);
  changeRoomText('roomHistoryReadout',nav.hidden ? '' : `Result ${roomHistory.index} of ${roomHistory.count}`);
  previous.disabled = nav.hidden || roomHistory.index === 1;
  next.disabled = nav.hidden || roomHistory.index === roomHistory.count;
  if (focusId && !nav.hidden) {
    const target = $(focusId);
    (target.disabled ? (previous.disabled ? next : previous) : target).focus({preventScroll:true});
  }
}

function keepRoomResultForSpeech(text) {
  if (!roomHistory || document.body.classList.contains('privacy')) return false;
  return /^(?:(?:hey\s+)?monday[\s,]+)?(?:show\s+(?:me\s+)?(?:the\s+)?)?(?:previous|next)\s+(?:result|answer|visual|artifact)[.!?]?$/i.test(text.trim());
}

function moveRoomResult(direction) {
  if (!nativeRoomToken() || $('roomHistory').hidden || document.body.classList.contains('privacy')) return;
  if (!sendMonday({type:'simulate', utterance:`Hey Monday, ${direction} result`})) {
    changeRoomText('roomHistoryReadout','Monday is offline. Try again when it reconnects.');
  }
}

$('roomResultPrevious').addEventListener('click',() => moveRoomResult('previous'));
$('roomResultNext').addEventListener('click',() => moveRoomResult('next'));

function paintRoomDetails(details, label) {
  $('artifactKind').textContent = ['Codex',label].filter(Boolean).join(' · ');
  paintCodexSettings('resultRoomSettings',details.settings);
  changeRoomText('resultRoomContinuity',details.continuity);
  $('roomSources').hidden = !details.tools.length;
  $('roomTools').textContent = details.tools.join(' · ');
  paintRoomChart('roomChart',details.chart);
  paintRoomHistory(details.history,details.focusId);
  if (!details.chart) displayRoomPreview(details.preview);
}

function paintFirstRoomView(view, lead, live = false) {
  if (document.body.classList.contains('privacy')) return;
  const title = roomText(view?.title,90), summary = roomText(view?.summary,320);
  const rows = Array.isArray(view?.rows) ? view.rows.slice(0,12).map(row => ({
    label:roomText(row?.label,110), detail:roomText(row?.detail,360)
  })).filter(row => row.label) : [];
  const chart = normalizeRoomChart(view?.chart);
  if (live) {
    const clearsChart = view?.chart === null && !!liveRoomCard?.chart;
    if (!title && !summary && !rows.length && !chart && !clearsChart) return;
    if (keepFollowupAnswer && !summary && !rows.length && !chart) return;
    if ($('firstRoomView').hidden) clearAnswer();
    liveRoomCard = {title:title || liveRoomCard?.title || 'Codex preview',
      summary:summary || liveRoomCard?.summary || '', rows:rows.length ? rows : liveRoomCard?.rows || [],
      chart:clearsChart ? null : chart || liveRoomCard?.chart || null};
    paintFirstRoomContent(liveRoomCard,'','Live preview');
    return;
  }
  if (liveRoomCard || (keepFollowupAnswer && !chart)) return;
  if (!title && !chart) {
    if (lead && !$('firstRoomView').hidden) {
      if ($('firstRoomState').textContent) {
        $('firstRoomState').textContent = '';
        $('firstRoomSummary').textContent = '';
      }
      changeRoomText('firstRoomLead',lead);
    } else if (lead && (!roomLeadVisible || $('wReply').textContent !== lead)) {
      showRoomReply(lead,true);
      roomLeadVisible = true;
    }
    return;
  }
  if ($('firstRoomView').hidden) clearAnswer();
  const provisional = view.provisional === true;
  paintFirstRoomContent({title:title || 'Codex preview',summary:summary === lead || (provisional && lead) ? '' : summary,
    chart, rows},lead,provisional && !lead ? 'Preliminary answer' : '');
}

function paintFirstRoomContent(view, lead, state) {
  changeRoomText('firstRoomState',state);
  changeRoomText('firstRoomTitle',view.title);
  changeRoomText('firstRoomSummary',view.summary);
  changeRoomText('firstRoomLead',lead);
  paintRoomChart('firstRoomChart',view.chart);
  refreshRoomList($('firstRoomRows'),roomRowsAlongsideChart(view.rows,view.chart),row => {
    const li = document.createElement('li');
    li.className = 'artifact-item';
    appendText(li,'strong','',row.label);
    appendText(li,'span','artifact-detail',row.detail);
    return li;
  });
  $('firstRoomView').hidden = false;
  $('wake').classList.add('has-first-view');
}

function showCodexRoom(data) {
  const states = {working:'Working', catalog:'Catalog', answer:'Answer', approval:'Approval',
    error:'Error', status:'Status'};
  if (!data) return;
  if (data.kind === 'message_draft') { showMessageDraft(data); return; }
  if (!Object.hasOwn(states,data.kind)) return;
  if (data.kind === 'approval' && roomRequest && roomRequest.id === data.requestId) return;
  browsingSaved = false;
  const continuity = roomText(data.continuity,240);
  if (data.kind === 'working') {
    if (roomPhase === 'ready' || roomPhase === 'waiting') return;
    const lead = cleanRoomAnswerLead(data.answerLead);
    if ((lead || data.firstView || data.liveCard || data.phase) && data.approvalResolved !== true && codexDecisionPending()) return;
    if (roomRequest) {
      endRoomRequest();
      $('roomDecision').hidden = true;
      $('roomDecisionActions').hidden = true;
    }
    showAnswerPending();
    paintCodexSettings('workingRoomSettings',data);
    if (continuity) changeRoomText('workingRoomContinuity',continuity);
    const phases = {preparing:'Preparing Codex', connected:'Codex connected', working:'Codex is working',
      tool:'Codex is using a tool', answering:'Answer coming in'};
    const knownPhase = Object.hasOwn(phases,data.phase);
    setRoomActivity(knownPhase ? phases[data.phase] : 'Codex is working',
      knownPhase && !document.body.classList.contains('privacy') ? roomText(data.summary,160) : '');
    if (data.liveCard) paintFirstRoomView(data.liveCard,'',true);
    if (!liveRoomCard) paintFirstRoomView(data.firstView,lead);
    if (knownPhase || data.firstView || lead || liveRoomCard) showWorkingRoom();
    return;
  }
  const resultContinuity = continuity || (!data.replay ? $('workingRoomContinuity').textContent : '');
  finishRoomWait();
  if (document.body.classList.contains('privacy')) { artifactSurface(); return; }

  // A room answer is transient, even when it has checklist or comparison formatting.
  const card = data.kind === 'answer' && data.card && normalizeArtifact({
    ...data.card, id:roomText(data.turnId,120) || 'room-turn', private:true, source:'Codex'
  });
  const tools = Array.isArray(data.tools) ? [...new Set(data.tools.map(tool => roomText(tool,160)).filter(Boolean))] : [];
  const chart = data.kind === 'answer' ? normalizeRoomChart(data.chart) || normalizeRoomChart(data.card?.chart) : null;
  const focused = document.activeElement?.id;
  const {model,effort,speed,routed} = data;
  const details = {settings:{model,effort,speed,routed},continuity:resultContinuity,tools,chart,
    history:data.history,preview:data.kind === 'answer' ? data.preview : null,
    focusId:['roomResultPrevious','roomResultNext'].includes(focused) ? focused : ''};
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
    } else { drawRoomRows(roomRowsAlongsideChart(rows,chart)); }
    paintRoomDetails(details,states[data.kind]);
  }
  roomPhase = data.kind === 'approval' ? 'approval' : 'ready';
  if (data.kind === 'approval') showRoomDecision(data);
  else {
    if (data.kind === 'error') $('artifactView').dataset.roomError = 'true';
    paintStatus();
    if (turnState === 'idle') setMonday('idle');
    $('wState').textContent = data.kind === 'error' ? 'needs attention' : 'on screen';
    if (data.kind === 'error' && (document.activeElement === document.body || $('monday').contains(document.activeElement))) {
      $('wakeType').focus({preventScroll:true});
    }
  }
}

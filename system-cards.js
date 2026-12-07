/* HQ's local records are transient views. The saved-answer shelf is separate. */
function showSystemCard(name, data) {
  const sources = {
    clock: ['', 'Local time'],
    mcp: ['This Mac · Codex', 'MCP connections'],
    todo: ['HQ task list', 'open tasks'],
    fleet: ['HQ session log', 'project updates'],
    school: ['HQ school ledger', 'recorded deadlines'],
    brief: ['Samuel HQ', 'your daily brief']
  };
  if (!Object.hasOwn(sources, name)) return;
  data = data && typeof data === 'object' ? data : {};
  artifactSurface();
  if (document.body.classList.contains('privacy')) return;

  const [source, title] = sources[name];
  $('artifactKind').textContent = source;
  $('artifactTitle').textContent = title;
  const list = $('artifactRows');
  list.className = 'artifact-rows';
  if (name === 'clock') {
    const row = appendText(list, 'li', 'room-clock', '');
    appendText(row, 'span', '', '').id = 'roomClockDigits';
    appendText(row, 'small', '', '').id = 'roomClockPeriod';
    paintClockTime(new Date());
    return;
  }
  function text(value) { return typeof value === 'string' ? value.trim() : ''; }
  function add(label, details) {
    if (!text(label)) return;
    const row = appendText(list, 'li', 'artifact-item', '');
    const body = appendText(row, 'div', '', '');
    appendText(body, 'strong', '', label);
    appendText(body, 'span', 'artifact-detail', details.filter(Boolean).join(' · '));
  }
  function sourceDate(value) {
    const d = new Date(value);
    if (!text(value) || !Number.isFinite(d.getTime()) || d > new Date()) return '';
    return d.toLocaleDateString('en-US', {month:'short', day:'numeric', year:'numeric', timeZone:'America/New_York'});
  }
  function ledgerSource(generated) {
    const date = sourceDate(generated);
    return date ? 'Ledger prepared ' + date : 'Local ledger · update date unavailable';
  }
  function each(rows, render) {
    if (Array.isArray(rows)) rows.filter(row => row && typeof row === 'object').forEach(render);
  }
  function deadline(item, prefix) {
    const day = /^\d{4}-\d{2}-\d{2}$/.test(item.date) ? item.date : '';
    if (!day) return;
    const due = new Date(day + 'T12:00:00Z');
    if (!Number.isFinite(due.getTime())) return;
    const dateLabel = due.toLocaleDateString('en-US', {weekday:'short', month:'short', day:'numeric', year:'numeric', timeZone:'UTC'});
    add(text(item.title), ['Due ' + dateLabel, text(item.course) === '-' ? '' : text(item.course), prefix]);
  }
  function task(item, prefix) {
    const when = text(item.when);
    const whenLabel = /^(today|tonight|tomorrow|this week|next week)$/i.test(when) ? 'Listed as “' + when + '”' : when;
    if (!item.done) add(text(item.text), [prefix, whenLabel, text(item.area)]);
  }
  function update(item) {
    if (!item || typeof item !== 'object') return;
    add(text(item.note), [text(item.project), text(item.machine), text(item.when)]);
  }
  let empty = 'Source unavailable.';
  if (name === 'mcp') {
    const checked = sourceDate(data.checked);
    $('artifactSummary').textContent = checked ? 'Configuration checked ' + checked : '';
    each(data.rows, row => add(text(row.name), [text(row.status)]));
    empty = text(data.message) || 'Configuration unavailable.';
  } else if (name === 'todo') {
    each(data.items, item => task(item, ''));
    empty = 'No open tasks returned by the local list.';
  } else if (name === 'fleet') {
    each(data.entries, update);
    empty = data.state === 'unavailable' ? 'The session log is unavailable.' : 'No dated updates in the session log.';
  } else if (name === 'school') {
    each(data.items, item => deadline(item, ''));
    $('artifactSummary').textContent = data.state === 'unavailable' ? '' : ledgerSource(data.generated);
    empty = data.state === 'unavailable' ? 'The school ledger is unavailable.' : 'No upcoming deadlines listed in this ledger.';
  } else {
    $('artifactSummary').textContent = text(data.date);
    if (text(data.weather)) add(text(data.weather), ['Weather']);
    each(data.school, item => deadline(item, ledgerSource(data.schoolGenerated)));
    each(data.todos, item => task(item, 'HQ task list'));
    update(data.fleet);
    empty = 'The local sources returned no briefing items.';
  }
  if (!list.childElementCount) {
    const prior = $('artifactSummary').textContent;
    $('artifactSummary').textContent = prior ? prior + '. ' + empty : empty;
  }
}

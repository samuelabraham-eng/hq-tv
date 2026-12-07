/* Only the selected local CSV is sent to the board service on this Mac. */
(() => {
  const button = document.getElementById('cardImport');
  if (!button) return;
  const dialog = document.createElement('dialog');
  dialog.id = 'cardImportDialog';
  dialog.setAttribute('aria-labelledby', 'importTitle');
  dialog.innerHTML = `
    <form method="dialog">
      <h2 id="importTitle">import card activity</h2>
      <p>Choose an Apple Card or Chase credit card CSV in USD. This replaces the previous export on this Mac. Your latest dated activity will appear on the board.</p>
      <label>Card activity CSV<input type="file" accept=".csv,text/csv"></label>
      <p role="status" aria-live="polite"></p>
      <div><button type="button" data-close>Cancel</button><button type="submit" disabled>Import purchases</button></div>
    </form>`;
  const style = document.createElement('style');
  style.textContent = `
    #cardImportDialog {box-sizing:border-box;margin:auto;width:min(92vw,30rem);max-height:90vh;padding:1.65rem;
      border:1px solid var(--line);border-radius:14px;background:var(--tile);color:var(--bone);font:inherit}
    #cardImportDialog::backdrop {background:rgb(16 14 12 / 85%)}
    #cardImportDialog form {display:grid;gap:1rem}
    #cardImportDialog h2,#cardImportDialog p {margin:0}
    #cardImportDialog p,#cardImportDialog label {font-size:1rem;font-weight:500;line-height:1.5}
    #cardImportDialog input {display:block;margin-top:.5rem;width:100%;font:inherit}
    #cardImportDialog form>div {display:flex;gap:.6rem;justify-content:flex-end}
    #cardImportDialog button,#cardImportDialog ::file-selector-button {font:inherit;border:1px solid var(--line);border-radius:8px;padding:.55rem .8rem;background:var(--tile2);color:var(--bone);cursor:pointer}
    #cardImportDialog button[type=submit] {border-color:var(--accent);color:var(--accent)}
    #cardImportDialog button:disabled {opacity:.4;cursor:default}
    #cardImportDialog [role=status]:empty {display:none}`;
  document.head.append(style);
  document.body.append(dialog);
  const file = dialog.querySelector('input');
  const submit = dialog.querySelector('[type=submit]');
  const close = dialog.querySelector('[data-close]');
  const status = dialog.querySelector('[role=status]');
  let saving = false;
  button.addEventListener('click', () => {
    if (dialog.open) return;
    file.value = '';
    submit.disabled = true;
    status.textContent = '';
    dialog.showModal();
  });
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('cancel', event => { if (saving) event.preventDefault(); });
  file.addEventListener('change', () => { submit.disabled = !file.files.length; });
  dialog.querySelector('form').addEventListener('submit', async event => {
    event.preventDefault();
    const selected = file.files[0];
    if (!selected || saving) return;
    if (selected.size > 2 * 1024 * 1024) {
      status.textContent = 'Choose a CSV smaller than 2 MB.';
      return;
    }
    saving = true;
    file.disabled = close.disabled = submit.disabled = true;
    status.textContent = 'Reading card activity…';
    try {
      const response = await fetch('/api/card-import', {
        method: 'POST', headers: {'Content-Type': 'text/csv'}, body: selected,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'The export could not be saved.');
      dialog.close();
      document.dispatchEvent(new CustomEvent('card-imported'));
    } catch (error) {
      status.textContent = error instanceof SyntaxError || error instanceof TypeError
        ? 'The board could not reach the import service. Try again.' : error.message;
    } finally {
      saving = false;
      file.disabled = close.disabled = submit.disabled = false;
    }
  });
})();

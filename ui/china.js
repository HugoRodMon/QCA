/* Price Extractor, China: the WeChat reports (pasted as they come, .txt, or the cleaned Word files) split into
   the China sheets' columns. Shown inside the Price Extractor page when its Europe | China switch is on China. */
dqs.chinaPage = root => {
  const { esc, call, on, plural } = dqs;
  const S = { files: [], out: '', phase: 'ready', report: null, error: '', pasted: null, mode: 'paste' };   // paste | word

  root.innerHTML = `<div class="columns">
      <section class="card files-card" id="cn-files">
        <div class="card-head" id="cn-head"></div>
        <div class="cn-tools" id="cn-tools">
          <button class="btn btn-small" data-c="mark" title="Highlight the selected text (Ctrl+H): its rows come out highlighted in the Excel">Highlight</button>
          <button class="btn btn-small ghost" data-c="unmark" title="Take the highlight off the selected text">Remove highlight</button>
          <div class="muted small ellipsis">Select a price to check later, then Highlight</div>
        </div>
        <div class="cn-editor selectable" id="cn-text" contenteditable="true" spellcheck="false"
          data-empty="Paste the WeChat messages here (Ctrl+V), just as they come: no cleaning, no tabs. Or drop .txt or Word files."></div>
        <div id="cn-list"></div>
        <div class="card-footer" id="cn-foot"></div>
      </section>
      <section class="output-col">
        <div class="card output-card">
          <div style="display:flex;flex-direction:column;gap:6px"><div class="label-up">Save to</div>
            <div style="display:flex;gap:6px;align-items:center"><div class="path" id="cn-out"></div>
              <button class="btn" data-c="change" style="padding:7px 10px">Change</button><button class="btn" data-c="open" style="padding:7px 10px">Open</button></div></div>
          <div id="cn-run"></div>
        </div>
        <div id="cn-results" style="display:flex;flex-direction:column;gap:14px;flex:1"></div>
      </section>
    </div>`;
  const headEl = root.querySelector('#cn-head'), listEl = root.querySelector('#cn-list'), runEl = root.querySelector('#cn-run');
  const resultsEl = root.querySelector('#cn-results'), outEl = root.querySelector('#cn-out'), ed = root.querySelector('#cn-text');
  const toolsEl = root.querySelector('#cn-tools'), footEl = root.querySelector('#cn-foot');

  // ---- the paste box: plain text only; highlighted text is a span with a background colour
  const marked = el => {
    for (let n = el; n && n !== ed; n = n.parentElement) {
      const c = n.style && n.style.backgroundColor;
      if (c && !/^(transparent|initial|inherit|rgba\(0, 0, 0, 0\))$/.test(c)) return true;
    }
    return false;
  };

  function textLines() {
    /* The box's text as [[line, highlighted]]: a line is highlighted when any of its text is (as in Word). */
    const lines = [{ t: '', m: false }];
    const cur = () => lines[lines.length - 1];
    const walk = node => {
      for (const c of node.childNodes) {
        if (c.nodeType === 3) {
          c.nodeValue.split('\n').forEach((piece, i) => {
            if (i) lines.push({ t: '', m: false });
            cur().t += piece;
            if (piece.trim() && marked(c.parentElement)) cur().m = true;
          });
        } else if (c.nodeName === 'BR') lines.push({ t: '', m: false });
        else if (c.nodeType === 1) {
          const block = /^(DIV|P|LI|TR)$/.test(c.nodeName);
          if (block && cur().t) lines.push({ t: '', m: false });
          walk(c);
          if (block && cur().t) lines.push({ t: '', m: false });
        }
      }
    };
    walk(ed);
    return lines.map(l => [l.t.replace(/\u00a0/g, ' '), l.m]);
  }
  const pastedCount = () => textLines().filter(([t]) => t.trim()).length;

  function insertText(text) {
    ed.focus();
    const sel = getSelection();
    if (!sel.rangeCount || !ed.contains(sel.anchorNode)) {       // dropped .txt: at the end of the box
      const range = document.createRange();
      range.selectNodeContents(ed);
      range.collapse(false);
      sel.removeAllRanges();
      sel.addRange(range);
      if (ed.textContent.trim()) text = '\n' + text;
    }
    document.execCommand('insertText', false, text.replace(/\r\n?/g, '\n'));
  }

  function highlight(on) {
    const sel = getSelection();
    if (!sel.rangeCount || sel.isCollapsed || !ed.contains(sel.anchorNode)) return;
    document.execCommand('styleWithCSS', false, true);
    document.execCommand('backColor', false, on ? '#ffeb3b' : 'transparent');
    sel.collapseToEnd();
  }

  ed.addEventListener('paste', e => {
    e.preventDefault();                       // WeChat's formatting (and pictures) stay out: only the text
    insertText(e.clipboardData.getData('text/plain'));
  });
  ed.addEventListener('drop', e => e.preventDefault());
  ed.addEventListener('keydown', e => {
    if (e.ctrlKey && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 'h') {
      e.preventDefault();
      const sel = getSelection();
      highlight(!(sel.rangeCount && marked(sel.anchorNode.parentElement) && marked(sel.focusNode.parentElement)));
    }
  });
  ed.addEventListener('input', () => { if (S.phase !== 'running') { reset(); drawFiles(); drawRun(); drawResults(); } });

  // ---- drawing
  function drawFiles() {
    const n = S.files.length, lines = pastedCount(), paste = S.mode === 'paste';
    const said = paste ? (lines ? plural(lines, 'line') + ' pasted' : 'nothing pasted yet') : (n ? plural(n, 'file') : 'none yet');
    const status = paste && S.pasted && S.pasted.rows !== undefined ? ` · <span class="mono">${esc(plural(S.pasted.rows, 'row'))}</span>` : '';
    headEl.innerHTML = `<div style="display:flex;align-items:center;gap:10px;min-width:0">
        <div class="segment segment-small"><div data-c="mode" data-mode="paste"${paste ? ' class="on"' : ''}>Paste from WeChat</div><div data-c="mode" data-mode="word"${paste ? '' : ' class="on"'}>Word files</div></div>
        <div class="muted small ellipsis">${esc(said)}${status}</div></div>
      <div style="display:flex;gap:6px"><button class="btn" data-c="add">${paste ? 'Open .txt' : 'Add files'}</button><button class="btn ghost" data-c="clear">Clear</button></div>`;
    toolsEl.style.display = ed.style.display = paste ? '' : 'none';
    listEl.style.display = paste ? 'none' : 'contents';
    footEl.textContent = paste
      ? 'Headings (market, date, product, seller) and one offer per line, just as WeChat sends them. Repeated reports are kept once. Lines without a price are left out.'
      : 'The Word file with the cleaned WeChat lines: headings (market, date, product) and one line per offer.';
    if (paste) return;
    if (!n) {
      listEl.innerHTML = `<div class="dz dz-big" data-c="add"><div class="dz-head">Drop the cleaned WeChat reports</div><div class="muted">or click to choose</div>
        <div class="dz-chips"><div class="dz-chip">Word (DOCX)</div></div></div>`;
      return;
    }
    const st = f => f.error ? `<div style="color:var(--bad);font-weight:600" title="${esc(f.error)}">Not read</div>`
      : f.rows !== undefined ? `<div class="mono">${esc(plural(f.rows, 'row'))}</div>`
      : S.phase === 'running' ? '<div style="color:var(--accent-text);font-weight:600">Reading…</div>' : '<div class="muted">Ready</div>';
    listEl.innerHTML = `<div class="table-grid table-head cn-grid"><div>Type</div><div>File</div><div style="text-align:right">Status</div><div></div></div>
      <div class="table-body">${S.files.map((f, i) => `<div class="table-grid table-row cn-grid" title="${esc(f.path)}">
        <div class="badge">DOCX</div><div class="ellipsis">${esc(f.name)}</div><div class="status">${st(f)}</div>
        <div class="x" data-c="remove" data-i="${i}">×</div></div>`).join('')}</div>`;
  }

  function drawRun() {
    outEl.textContent = S.out;
    outEl.title = S.out;
    const ready = S.mode === 'paste' ? pastedCount() : S.files.length;
    const banner = S.error ? `<div class="banner bad selectable" style="margin-bottom:14px">${esc(S.error)}</div>` : '';
    const label = S.phase === 'running' ? 'Splitting into columns…' : S.phase === 'done' ? 'Split again'
      : ready ? 'Split into columns' : S.mode === 'paste' ? 'Paste the WeChat text first' : 'Add a Word file first';
    runEl.innerHTML = `${banner}<button class="btn primary btn-big" data-c="start"${ready && S.phase !== 'running' ? '' : ' disabled'}>${esc(label)}</button>`;
  }

  function drawResults() {
    const r = S.report;
    if (S.phase !== 'done' || !r) {
      resultsEl.innerHTML = '<div class="placeholder">The Excel with a tab per product (CHERRIES, BLUEBERRY, CITRUS...), in the same columns as the China file, will show here.</div>';
      return;
    }
    const tile = (number, label, color) => `<div class="tile"><div class="tile-number" style="${color ? `color:${color}` : ''}">${number}</div><div class="muted small">${label}</div></div>`;
    const output = r.workbook ? `<div class="out-row"><div class="xls">XLS</div><div class="out-text"><div class="out-name ellipsis">${esc(r.name)}</div>
        <div class="muted small ellipsis">${esc(r.sheets.map(s => `${s.name} ${s.rows}`).join(' · '))}</div></div>
        <button class="btn btn-small" data-c="open-file" data-path="${esc(r.workbook)}">Open</button></div>`
      : '<div class="empty-note">No Excel was written: no line could be read.</div>';
    const checks = r.check.length ? r.check.map(c => `<div class="issue tone-${c.kind}"><div class="issue-dot"></div><div class="issue-text">
        <div class="issue-title selectable">${esc(c.why.charAt(0).toUpperCase() + c.why.slice(1))}</div><div class="issue-detail selectable">${esc(c.line)}</div></div></div>`).join('')
      : '<div class="empty-note">Nothing to check.</div>';
    resultsEl.innerHTML = `<div class="tiles">${tile(r.rows, 'rows')}${tile(r.red, 'red cells to fill in', 'var(--warn)')}${tile(r.check.length, 'lines to check', r.check.some(c => c.kind === 'bad') ? 'var(--bad)' : 'var(--warn)')}</div>
      <div class="card"><div class="results-head"><div>Excel file</div><div class="link" data-c="open">Open folder</div></div>${output}
        <div class="tab-note">Copy each tab's rows (without the heading row) into the same tab of the China file. Red cells: the WeChat line doesn't say it (e.g. the box weight). Orange cells: the app worked it out or corrected it, so check it. Yellow rows: highlighted in the text.</div></div>
      <div class="card" style="overflow:hidden"><div class="results-head"><div>To check</div></div><div style="padding:4px 0">${checks}</div></div>`;
  }

  function drawAll() { drawFiles(); drawRun(); drawResults(); }

  function reset() {
    if (S.phase !== 'running') {
      S.phase = 'ready'; S.report = null; S.error = ''; S.pasted = null;
      S.files.forEach(f => { delete f.rows; delete f.error; });
    }
  }

  async function add(paths) {
    if (S.phase === 'running' || !paths || !paths.length) return;
    const found = await call('china', 'add', paths, S.files.map(f => f.path));
    reset();
    const texts = found.filter(f => f.text !== undefined || f.path.toLowerCase().endsWith('.txt'));
    const words = found.filter(f => !texts.includes(f));
    if (texts.length) S.mode = 'paste';
    else if (words.length) S.mode = 'word';
    drawFiles();                                     // the box shows before the text goes in
    for (const t of texts) {
      if (t.error) S.error = `${t.name}: ${t.error}`;
      else insertText(t.text);
    }
    S.files.push(...words);
    if (!found.length) S.error = 'Only WeChat text (.txt) and Word files (.docx) are read here.';
    drawAll();
  }

  on('china.done', report => {
    S.phase = 'done';
    S.report = report;
    for (const r of report.files) {
      if (!r.path) { S.pasted = { rows: r.rows }; continue; }
      const f = S.files.find(x => x.path === r.path);
      if (f) Object.assign(f, r.error ? { error: r.error } : { rows: r.rows });
    }
    drawAll();
  });
  on('china.error', message => { S.phase = 'error'; S.error = message; drawAll(); });

  root.addEventListener('mousedown', e => {
    if (e.target.closest('[data-c="mark"],[data-c="unmark"]')) e.preventDefault();    // keep the text selected
  });
  root.addEventListener('click', async e => {
    const target = e.target.closest('[data-c]');
    if (!target) return;
    const act = target.dataset.c;
    if (act === 'add') add(await call('china', 'choose', S.mode));
    else if (act === 'mode') {
      if (S.phase !== 'running' && target.dataset.mode !== S.mode) { S.mode = target.dataset.mode; reset(); drawAll(); }
    }
    else if (act === 'mark' || act === 'unmark') highlight(act === 'mark');
    else if (act === 'clear') {
      if (S.phase !== 'running') { if (S.mode === 'paste') ed.innerHTML = ''; else S.files = []; reset(); drawAll(); }
    }
    else if (act === 'remove') { if (S.phase !== 'running') { S.files.splice(+target.dataset.i, 1); reset(); drawAll(); } }
    else if (act === 'start') {
      const paste = S.mode === 'paste', lines = paste ? textLines() : [], paths = paste ? [] : S.files.map(f => f.path);
      if ((!paths.length && !lines.some(([t]) => t.trim())) || S.phase === 'running') return;
      S.phase = 'running'; S.error = ''; S.report = null; S.pasted = null;
      S.files.forEach(f => { delete f.rows; delete f.error; });
      drawAll();
      call('china', 'start', paths, S.out, lines);
    } else if (act === 'change') {
      const folder = await call('china', 'choose_out', S.out);
      if (folder) { S.out = folder; drawRun(); }
    } else if (act === 'open') {
      const problem = await call('china', 'open_out', S.out);
      if (problem) { S.error = problem; drawRun(); }
    } else if (act === 'open-file') {
      const problem = await call('china', 'open_file', target.dataset.path);
      if (problem) { S.error = problem; drawRun(); }
    }
  });

  drawAll();
  call('china', 'state').then(state => { S.out = state.out; drawRun(); });
  return { onDrop: add };
};

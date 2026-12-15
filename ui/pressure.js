/* Pressure reader, the other half of Harvest (fruit.js shows one or the other): the gauge's value on every photo,
   for the person to check. Returns the hooks Harvest passes on while it's showing. */
dqs.pressureReader = (root, switcher) => {
  const { esc, call, on, plural, shortPath } = dqs;
  const S = { photos: [], current: null, shown: null, view: 'dial', out: '', saving: false, message: null, ready: true };
  const cache = new Map();                       // path -> {photo, dial}
  const P = [600, 270], R = 420;                 // the straightened dial: the hub, and the scale's outer edge
  const BOX = [80, 0, 630, 770];                 // the part of it that's shown

  const at = (v, r) => { const a = (150 + 1.2 * v) * Math.PI / 180; return [P[0] + r * Math.cos(a), P[1] - r * Math.sin(a)]; };

  root.innerHTML = `
    <div class="panel-list fc-list">
      <div class="panel-head"><div class="panel-title">Harvest</div>${switcher}<div class="muted small">Reads the gauge, for you to check</div></div>
      <div class="dz dz-small" data-p="add">Drop gauge photos or folders</div>
      <div class="list" id="pr-list"></div>
      <div class="fc-total">
        <div class="fc-total-row"><div class="muted">Average</div><div class="fc-total-number" id="pr-average">—</div></div>
        <div class="pr-range" id="pr-range"></div>
        <button class="btn primary fc-save" data-p="save" id="pr-save">Save results</button>
        <div class="fc-caption" id="pr-caption"></div>
      </div>
    </div>
    <div class="fc-main">
      <div class="fc-top">
        <input class="pr-value" id="pr-value" inputmode="numeric" maxlength="3" spellcheck="false" placeholder="—" title="Type the right value to correct it">
        <div class="pr-note" id="pr-note"></div>
        <div class="spacer"></div>
        <button class="btn" data-p="ok" id="pr-ok" hidden>It's right</button>
        <div class="segment"><div data-p="dial">Dial</div><div data-p="photo">Photo</div></div>
      </div>
      <div class="fc-canvas pr-canvas" id="pr-area"><div class="fc-label" id="pr-label" hidden></div><div class="fc-empty" id="pr-empty"></div><div class="pr-picture" id="pr-picture"></div></div>
      <div class="fc-hints" id="pr-hints"></div>
    </div>`;
  const $ = id => root.querySelector(id);
  const toCheck = p => p.done && !!p.doubt && !p.checked;

  function drawList() {
    const list = $('#pr-list'), top = list.scrollTop;
    list.innerHTML = S.photos.map((p, i) => `<div class="list-row${p === S.current ? ' on' : ''}" data-pick="${i}" title="${esc(toCheck(p) ? p.doubt : p.path)}">
      ${p.thumb ? `<img class="thumb" width="40" height="30" src="${p.thumb}" alt="">` : '<div class="thumb" style="width:40px;height:30px"></div>'}
      <div class="small ellipsis" style="flex:1">${esc(p.name)}</div>
      <div class="mono small ${toCheck(p) ? 'pr-doubt' : ''}" ${p.done ? '' : 'style="color:var(--dim)"'}>${p.done ? `${p.value === null ? '?' : p.value}${toCheck(p) ? ' !' : ''}` : '…'}</div>
      <div class="x" data-p="remove" data-i="${i}">×</div></div>`).join('');
    list.scrollTop = top;
    const values = S.photos.filter(p => p.done && p.value !== null).map(p => p.value);
    $('#pr-average').textContent = values.length ? (values.reduce((a, b) => a + b, 0) / values.length).toFixed(1) : '—';
    const waiting = S.photos.filter(p => !p.done).length, check = S.photos.filter(toCheck).length;
    $('#pr-range').innerHTML = (values.length ? `<div>${plural(values.length, 'photo')} · from ${Math.min(...values)} to ${Math.max(...values)}</div>` : '')
      + (waiting ? `<div>Reading… ${waiting} to go</div>` : '')
      + (check ? `<div class="link pr-doubt" data-p="next">${check} to check</div>` : '');
    $('#pr-save').disabled = S.saving || !!waiting || !values.length;
  }

  function drawSave() {
    const m = S.message;
    $('#pr-caption').innerHTML = `Fruit pressures.xlsx<br>to <span title="${esc(S.out)}">${esc(shortPath(S.out))}</span> · <span class="link" data-p="change">Change</span> · <span class="link" data-p="open">Open</span>
      ${m ? `<div class="banner ${m.kind} selectable" style="margin-top:8px;text-align:left">${esc(m.text)}</div>` : ''}`;
  }

  // the value is drawn outside the scale, so the needle itself stays in sight
  const line = (v, r0, r1, cls) => { const [a, b] = at(v, r0), [c, d] = at(v, r1); return `<line x1="${a}" y1="${b}" x2="${c}" y2="${d}" class="${cls}"/>`; };
  function drawMark() {
    const g = $('#pr-mark'), p = S.current;
    if (!g) return;
    const v = p && p.done ? p.value : null;
    if (v === null) { g.innerHTML = ''; return; }
    const [x, y] = at(v, R * 1.2);
    g.innerHTML = line(v, R * 1.015, R * 1.13, 'pr-mark') + `<text x="${x}" y="${y + 9}" class="pr-text">${v}</text>`;
  }

  function drawMain() {
    const p = S.current, shown = S.shown, box = $('#pr-value');
    if (document.activeElement !== box) box.value = p && p.done && p.value !== null ? p.value : '';
    box.disabled = !p || !p.done;
    box.classList.toggle('pr-doubt', !!p && toCheck(p));
    $('#pr-note').innerHTML = !p ? '' : !p.done ? 'Reading…' : toCheck(p) ? `<span class="pr-doubt">${esc(p.doubt)}</span>`
      : p.value !== p.read ? `corrected${p.read === null ? '' : ` (it read ${p.read})`}` : p.checked ? 'checked' : '';
    $('#pr-ok').hidden = !p || !toCheck(p) || p.value === null;
    const dial = shown && shown.dial && S.view === 'dial';
    for (const k of ['dial', 'photo']) root.querySelector(`.segment [data-p=${k}]`).classList.toggle('on', (k === 'dial') === !!dial);
    const empty = $('#pr-empty');
    empty.hidden = !!shown && !shown.error;
    empty.textContent = !S.ready ? 'The gauge models are missing from this build.' : shown && shown.error ? shown.error : S.photos.length ? '' : 'Add photos of the pressure gauge (0 to 100).';
    const picture = $('#pr-picture'), want = !shown || shown.error ? '' : dial ? 'dial' : 'photo';
    if (picture.dataset.of !== `${want}${p ? p.path : ''}`) {
      picture.dataset.of = `${want}${p ? p.path : ''}`;
      picture.innerHTML = want === 'dial'
        ? `<svg viewBox="${BOX.join(' ')}" id="pr-dial"><image href="${shown.dial}" width="800" height="800"/><g>${[0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100].map(v => line(v, R * 1.02, R * 1.05, 'pr-ten')).join('')}</g><g id="pr-mark"></g></svg>`
        : want === 'photo' ? `<img src="${shown.photo}" alt="">` : '';
    }
    drawMark();
    $('#pr-hints').innerHTML = !p ? '' : `${dial ? '<div><span>Click</span> on the scale sets the value</div>' : ''}<div><span>← →</span> one less or more</div><div><span>↑ ↓</span> other photos</div><div><span>Enter</span> it's right, next to check</div>`;
  }
  const refresh = () => { drawList(); drawMain(); drawSave(); };

  async function add(paths) {
    if (!paths.length) return;
    const files = await call('pressure', 'add', paths, S.photos.map(p => p.path));
    for (const f of files) {
      const early = waitingReads.get(f.path);             // read before the list arrived
      waitingReads.delete(f.path);
      S.photos.push({ ...f, value: null, read: null, doubt: '', checked: false, done: false, ...early });
    }
    S.message = null;
    if (!S.current && S.photos.length) select(S.photos[0]); else refresh();
  }

  const waitingReads = new Map();
  on('pressure.read', r => {
    const news = { value: r.value, read: r.value, doubt: r.doubt, thumb: r.thumb, done: true };
    const p = S.photos.find(x => x.path === r.path);
    if (!p) { waitingReads.set(r.path, news); return; }
    Object.assign(p, news);
    if (p === S.current) { cache.delete(p.path); open(p); }
    refresh();
  });

  async function open(p) {
    let shown = cache.get(p.path);
    if (!shown) {
      shown = await call('pressure', 'load', p.path);
      if (p.done) { cache.set(p.path, shown); if (cache.size > 12) cache.delete(cache.keys().next().value); }
    }
    if (S.current !== p) return;
    S.shown = shown;
    $('#pr-picture').dataset.of = '-';
    drawMain();
  }

  function select(p) {
    S.current = p; S.shown = null;
    $('#pr-value').blur();
    refresh();
    const row = root.querySelector('.list-row.on');
    if (row) row.scrollIntoView({ block: 'nearest' });
    if (p) open(p);
  }

  function set(v) {
    const p = S.current;
    if (!p || !p.done) return;
    p.value = v === null ? null : Math.min(100, Math.max(0, Math.round(v)));
    p.checked = p.value !== null;
    S.message = null;
    refresh();
  }

  function next() {                                         // the next one to check, from the current one on
    const i = S.photos.indexOf(S.current), order = [...S.photos.slice(i + 1), ...S.photos.slice(0, i + 1)];
    const p = order.find(toCheck);
    if (p && p !== S.current) select(p);
  }

  function step(d) {
    const i = S.photos.indexOf(S.current) + d;
    if (i >= 0 && i < S.photos.length) select(S.photos[i]);
  }

  async function save() {
    S.saving = true; S.message = null; drawList();
    const r = await call('pressure', 'save', S.photos.map(({ name, value, read, doubt, checked }) => ({ name, value, read, doubt, checked })), S.out);
    S.saving = false;
    S.message = r.error ? { kind: 'bad', text: r.error } : { kind: 'good', text: `Saved ${r.workbook} with ${plural(r.n, 'photo')}.` };
    refresh();
  }

  root.addEventListener('click', async e => {
    if (e.target.closest('[data-harvest]')) return;         // Harvest's own switch
    e.stopPropagation();
    const svg = e.target.closest('#pr-dial');
    if (svg) {
      const box = svg.getBoundingClientRect(), k = Math.min(box.width / BOX[2], box.height / BOX[3]);
      const x = BOX[0] + (e.clientX - box.left - (box.width - BOX[2] * k) / 2) / k, y = BOX[1] + (e.clientY - box.top - (box.height - BOX[3] * k) / 2) / k;
      const far = Math.hypot(x - P[0], y - P[1]), v = ((Math.atan2(P[1] - y, x - P[0]) * 180 / Math.PI + 360) % 360 - 150) / 1.2;
      if (far > R * 0.55 && v > -5 && v < 105) set(v);
      return;
    }
    const a = e.target.closest('[data-p]');
    if (!a) {
      const row = e.target.closest('[data-pick]');
      if (row) select(S.photos[+row.dataset.pick]);
      return;
    }
    const act = a.dataset.p;
    if (act === 'add') add(await call('pressure', 'choose'));
    else if (act === 'remove') {
      const i = +a.dataset.i, [gone] = S.photos.splice(i, 1);
      cache.delete(gone.path);
      call('pressure', 'forget', [gone.path]);
      if (gone === S.current) select(S.photos[Math.min(i, S.photos.length - 1)] || null); else refresh();
    } else if (act === 'dial' || act === 'photo') { S.view = act; drawMain(); }
    else if (act === 'ok') { S.current.checked = true; refresh(); next(); }
    else if (act === 'next') next();
    else if (act === 'save') save();
    else if (act === 'change') { const f = await call('pressure', 'choose_out', S.out); if (f) { S.out = f; drawSave(); } }
    else if (act === 'open') { const problem = await call('pressure', 'open_out', S.out); if (problem) { S.message = { kind: 'bad', text: problem }; drawSave(); } }
  });

  $('#pr-value').addEventListener('input', e => {
    e.target.value = e.target.value.replace(/\D/g, '');
    if (e.target.value) set(+e.target.value);
  });
  $('#pr-value').addEventListener('blur', () => drawMain());

  call('pressure', 'state').then(s => { S.out = s.out; S.ready = s.ready; refresh(); });
  refresh();

  return {
    onDrop: add,
    onShow: () => {},
    onKey: e => {
      const typing = e.target.id === 'pr-value';
      if (!S.current || (e.target.matches('input, select, textarea') && !typing)) return;
      const p = S.current;
      if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); step(e.key === 'ArrowUp' ? -1 : 1); }
      else if (!typing && (e.key === 'ArrowLeft' || e.key === 'ArrowRight') && p.value !== null) { e.preventDefault(); set(p.value + (e.key === 'ArrowLeft' ? -1 : 1)); }
      else if (e.key === 'Enter' && p.done && p.value !== null) { e.preventDefault(); p.checked = true; $('#pr-value').blur(); refresh(); next(); }
    },
  };
};

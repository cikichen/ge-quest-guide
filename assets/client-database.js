(function () {
  const form = document.getElementById('client-data-filters');
  if (!form) return;
  const status = document.getElementById('client-data-status');
  const results = document.getElementById('client-data-results');
  const pagination = document.getElementById('client-data-pages');
  const url = new URL('client-database/index.json', document.currentScript.src);
  url.search = new URL(document.currentScript.src).search;
  const labels = { character: '角色', item: '物品', stance: '姿势', skill: '技能', mission: '副本', raid: '野外首领', alchemy: '炼金', map: '地图', tip: '旧版操作提示' };
  const esc = value => String(value).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const norm = value => value.normalize('NFKC').toLowerCase().replace(/\s+/g, '');
  let rows = null;
  let page = 1;
  const fromURL = () => {
    const params = new URLSearchParams(location.search);
    for (const name of ['q', 'kind', 'scope']) {
      const control = form.elements.namedItem(name);
      const value = params.get(name) || '';
      control.value = name === 'q' || [...control.options].some(option => option.value === value) ? value : '';
    }
    page = Math.max(1, Number.parseInt(params.get('page'), 10) || 1);
  };
  const render = (saveURL = false) => {
    if (!rows) return;
    const query = form.elements.q.value.trim();
    const words = query.split(/\s+/).filter(Boolean).map(norm);
    const kind = form.elements.kind.value;
    const all = form.elements.scope.value === 'all';
    const matched = rows.filter(row => (!kind || row.c === kind) && (all || row.v) && words.every(word => row.search.includes(word)));
    if (words.length) {
      const q = norm(query);
      const score = row => row.id === q || row.code === q ? 6 : row.name === q || row.shortName === q ? 4 : row.name.includes(q) ? 2 : 0;
      matched.sort((a, b) => score(b) - score(a));
    }
    const size = 30;
    const pages = Math.max(1, Math.ceil(matched.length / size));
    page = Math.min(page, pages);
    const start = (page - 1) * size;
    status.textContent = `找到 ${matched.length.toLocaleString('zh-CN')} 条记录${matched.length ? `，显示 ${start + 1} 至 ${Math.min(start + size, matched.length)} 条` : ''} · Steam 国际服`;
    results.innerHTML = matched.length ? matched.slice(start, start + size).map(row => {
      const term = words[0] || '';
      const position = term ? row.s.toLowerCase().indexOf(term) : 0;
      const snippet = row.s.slice(Math.max(0, position - 30), Math.max(0, position - 30) + 180);
      return `<article class="quest-result"><div><h3><a href="${row.u}">${esc(row.h)}</a></h3><p>${esc(snippet)}${snippet.length < row.s.length ? '…' : ''}</p></div><div class="quest-result-meta"><span>${labels[row.c]}</span><span>${row.v ? '客户端资料' : '隐藏或基础定义'}</span></div></article>`;
    }).join('') : '<div class="library-empty"><h2>没有找到相关记录</h2><p>可尝试英文名、数字 ID，或切换到“全部定义”检索隐藏内容。</p></div>';
    pagination.innerHTML = `<button type="button" data-page="${page - 1}" ${page === 1 ? 'disabled' : ''}>上一页</button><span>第 ${page} / ${pages} 页</span><button type="button" data-page="${page + 1}" ${page === pages ? 'disabled' : ''}>下一页</button>`;
    if (saveURL) {
      const params = new URLSearchParams();
      for (const name of ['q', 'kind', 'scope']) {
        const value = form.elements.namedItem(name).value.trim();
        if (value) params.set(name, value);
      }
      if (page > 1) params.set('page', page);
      history.replaceState(null, '', location.pathname + (params.size ? '?' + params : ''));
    }
  };
  let timer;
  form.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(() => { page = 1; render(true); }, 120);
  });
  form.addEventListener('submit', event => { event.preventDefault(); clearTimeout(timer); page = 1; render(true); });
  form.addEventListener('reset', () => { clearTimeout(timer); setTimeout(() => { page = 1; render(true); }, 0); });
  pagination.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button) return;
    page = Number(button.dataset.page);
    render(true);
    status.scrollIntoView({ block: 'start' });
  });
  window.addEventListener('popstate', () => { fromURL(); render(); });
  fromURL();
  fetch(url).then(response => {
    if (!response.ok) throw new Error('客户端资料索引加载失败');
    return response.json();
  }).then(data => {
    rows = data.map(row => ({ ...row, search: norm(row.s), name: norm(row.h), shortName: norm(row.h.split(/[（(]/)[0]), code: norm(row.s.split(' ID ')[0]), id: row.u.slice(row.u.lastIndexOf('-') + 1) }));
    render();
  }).catch(() => {
    status.innerHTML = '客户端资料索引加载失败。<button type="button">重新加载</button>，或打开下方静态分卷。';
    status.querySelector('button').addEventListener('click', () => location.reload());
  });
}());

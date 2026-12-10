(function () {
  const form = document.getElementById('client-quest-filters');
  if (!form) return;
  const scriptURL = new URL(document.currentScript.src);
  const indexURL = new URL('client-quests/index.json', scriptURL);
  indexURL.search = scriptURL.search;
  const results = document.getElementById('client-results');
  const count = document.getElementById('client-result-count');
  const empty = document.getElementById('client-empty');
  const error = document.getElementById('client-load-error');
  const pagination = document.querySelector('.client-pagination');
  const previous = document.getElementById('client-previous');
  const next = document.getElementById('client-next');
  const pageLabel = document.getElementById('client-page-label');
  const names = ['q', 'server', 'kind', 'reward'];
  const servers = { chuangtian: '创天', steam: 'Steam 国际服' };
  const kinds = { main: '主线任务', side: '支线任务', recruit: '角色收集／编入', repeat: '重复任务', event: '活动任务', episode: '角色剧集', unknown: '其他／待分类' };
  const rewards = { 'mcc-exp': 'MCC经验', 'character-card': '角色经验卡', 'stance-card': '姿势经验卡', 'exp-boost': '经验加成道具', 'exp-unspecified': '经验相关·类型待核', other: '其他已记载奖励', unrecorded: '奖励未记载／待核' };
  const esc = text => String(text).replace(/[&<>"']/g, value => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[value]));
  const normalize = text => text.toLowerCase().replace(/\s+/g, '');
  let records = null;
  let page = 1;
  const pageSize = 40;

  const readURL = () => {
    const params = new URLSearchParams(location.search);
    names.forEach(name => {
      const control = form.elements.namedItem(name);
      const value = params.get(name) || '';
      control.value = name === 'q' || [...control.options].some(option => option.value === value) ? value : '';
    });
    const value = Number(params.get('page') || 1);
    page = Number.isSafeInteger(value) && value > 0 ? value : 1;
  };

  const render = () => {
    if (!records) return;
    const values = Object.fromEntries(names.map(name => [name, form.elements.namedItem(name).value.trim()]));
    const query = normalize(values.q);
    const exactId = /^\d+$/.test(query) ? query.replace(/^0+(?=\d)/, '') : '';
    const visible = records.filter(record => (!query || (exactId ? record.quest_id === exactId : record.search.includes(query)))
      && (!values.server || record.server === values.server)
      && (!values.kind || record.kinds.includes(values.kind))
      && (!values.reward || record.reward_types.includes(values.reward)));
    const pages = Math.max(1, Math.ceil(visible.length / pageSize));
    page = Math.min(page, pages);
    const start = (page - 1) * pageSize;
    results.innerHTML = visible.slice(start, start + pageSize).map(record => {
      const detail = [record.start_map, record.start_npc, record.class_name, record.system === 'nquest' ? 'NQuest' : `${record.stage_count} 个阶段`].filter(Boolean).join(' · ');
      return `<li class="quest-result"><div><h3><a href="${esc(record.url)}">${esc(record.title)}</a></h3><p>${esc(record.summary)}</p><p class="quest-result-tags">${esc(detail)}</p></div><div class="quest-result-meta"><span>${servers[record.server]}</span><span>${kinds[record.kind]}</span><span>${record.reward_types.map(value => rewards[value]).join('、')}</span></div></li>`;
    }).join('');
    count.textContent = visible.length ? `符合 ${visible.length.toLocaleString('zh-CN')} / ${records.length.toLocaleString('zh-CN')} 条定义，显示第 ${start + 1}—${Math.min(start + pageSize, visible.length)} 条。` : `符合 0 / ${records.length.toLocaleString('zh-CN')} 条定义。`;
    empty.hidden = visible.length !== 0;
    pagination.hidden = visible.length === 0;
    previous.disabled = page === 1;
    next.disabled = page === pages;
    pageLabel.textContent = `第 ${page} / ${pages} 页`;
    const params = new URLSearchParams();
    names.forEach(name => { if (values[name]) params.set(name, values[name]); });
    if (page > 1) params.set('page', page);
    history.replaceState(null, '', location.pathname + (params.size ? '?' + params : '') + location.hash);
  };

  const load = () => {
    error.hidden = true;
    count.textContent = '正在加载客户端任务筛选索引…';
    form.setAttribute('aria-busy', 'true');
    return fetch(indexURL).then(response => {
      if (!response.ok) throw new Error('任务索引请求失败');
      return response.json();
    }).then(data => {
      if (!Array.isArray(data)) throw new Error('任务索引格式不正确');
      records = data.map(record => ({ ...record, search: normalize([record.title, record.quest_id, record.class_name, record.start_map, record.start_npc, record.group, record.summary, record.references, ...record.reward_types.map(value => rewards[value])].join(' ')) }));
      form.setAttribute('aria-busy', 'false');
      render();
    }).catch(() => {
      form.setAttribute('aria-busy', 'false');
      error.hidden = false;
      count.textContent = '筛选索引加载失败；下方保留初始资料和全部静态分卷入口。';
    });
  };
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('input', () => { page = 1; render(); });
  form.addEventListener('change', () => { page = 1; render(); });
  form.addEventListener('reset', () => requestAnimationFrame(() => { page = 1; render(); }));
  previous.addEventListener('click', () => { page--; render(); document.getElementById('client-results-heading').scrollIntoView({ block: 'start' }); });
  next.addEventListener('click', () => { page++; render(); document.getElementById('client-results-heading').scrollIntoView({ block: 'start' }); });
  document.getElementById('client-retry').addEventListener('click', load);
  window.addEventListener('popstate', () => { readURL(); render(); });
  readURL();
  load();
})();

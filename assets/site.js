(function () {
  const basePath = '';
  const NAV = [
    { href: '/', text: '首页' },
    { href: '/newbie.html', text: '新手入门' },
    { href: '/current-events.html', text: '当前活动' },
    { href: '/quests.html', text: '任务资料库' },
    { href: '/characters.html', text: '角色与天赋' },
    { href: '/dungeons.html', text: '副本与日常' },
    { href: '/farm.html', text: '农场' },
    { href: '/economy.html', text: '搬砖经济' },
    { href: '/tools.html', text: '技巧工具' },
    { href: '/client-database.html', text: '信息中心' },
    { href: '/downloads.html', text: '资料索引' }
  ];

  function esc(s) { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }

  // Old bookmarks stay on the original page as native links, with a direct handoff when JS is available.
  const legacyTarget = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (legacyTarget?.classList.contains('legacy-anchor')) {
    location.replace(legacyTarget.href);
    return;
  }

  // header
  const header = document.createElement('header');
  header.className = 'site-header';
  const path = location.pathname.slice(basePath.length).replace(/\/index\.html$/, '/').replace(/\/+$/, '/') || '/';
  header.innerHTML = `
    <div class="inner">
      <a class="brand" href="${basePath}/"><svg viewBox="0 0 32 32" fill="none" stroke="#d9a441" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4l14 3-3 6-8-1z"/><path d="M17 13l7 7-4 4-7-7"/><path d="M24 20l3 3-4 4-3-3"/><path d="M6 4l-2 2 2 9 4-3"/></svg>卓越之剑攻略站</a>
      <button class="nav-toggle" aria-label="打开菜单" aria-expanded="false">菜单</button>
      <nav id="main-nav" class="main-nav" aria-label="主导航"></nav>
      <div class="search-wrap">
        <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input type="search" placeholder="搜索攻略…" aria-label="搜索攻略" autocomplete="off">
        <div class="search-results" role="region" aria-label="搜索结果" aria-live="polite"></div>
      </div>
    </div>`;
  const nav = header.querySelector('.main-nav');
  const taskPages = ['/quests.html', '/main-quest.html', '/side-quests.html', '/recruitment.html', '/repeatable.html', '/events.html', '/episodes.html', '/other-quests.html'];
  nav.innerHTML = NAV.map(n => `<a href="${basePath}${n.href}" ${n.href === path || (n.href === '/client-database.html' && path.startsWith('/client-data/')) || (n.href === '/quests.html' && (taskPages.includes(path) || path.startsWith('/client-quests/') || path.startsWith('/task-routes/') || ['/client-quests.html', '/client-systems.html'].includes(path))) ? 'aria-current="page"' : ''}>${n.text}</a>`).join('');
  document.body.prepend(header);
  const content = document.querySelector('.content');
  if (content) {
    if (!content.id) content.id = 'main-content';
    const skip = document.createElement('a');
    skip.className = 'skip-link';
    skip.href = '#' + content.id;
    skip.textContent = '跳到正文';
    document.body.prepend(skip);
    if (!document.body.classList.contains('library-page') && path !== '/') {
      const tools = document.createElement('div');
      tools.className = 'reading-tools';
      tools.setAttribute('role', 'group');
      tools.setAttribute('aria-label', '正文字号');
      tools.innerHTML = '<span>正文字号</span><button type="button" data-size="1rem" aria-pressed="true">标准</button><button type="button" data-size="1.125rem" aria-pressed="false">较大</button>';
      tools.addEventListener('click', e => {
        const button = e.target.closest('button');
        if (!button) return;
        content.style.setProperty('--reading-size', button.dataset.size);
        tools.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      });
      const title = content.querySelector('h1');
      if (title) title.after(tools);
    }
  }

  // A collapsed, native TOC keeps long lists from displacing the article on phones.
  const sidebar = document.querySelector('.sidebar.toc');
  if (sidebar) {
    sidebar.querySelectorAll('h5').forEach(h => {
      const label = document.createElement('p');
      label.className = 'nav-heading';
      label.textContent = h.textContent;
      h.replaceWith(label);
    });
    const disclosure = document.createElement('details');
    disclosure.className = 'toc-disclosure';
    disclosure.open = !matchMedia('(max-width: 760px)').matches;
    const label = document.createElement('summary');
    label.textContent = '本页目录';
    disclosure.append(label, ...sidebar.childNodes);
    sidebar.append(disclosure);
    const mobile = matchMedia('(max-width: 760px)');
    mobile.addEventListener('change', e => { disclosure.open = !e.matches; });
    disclosure.addEventListener('click', e => {
      if (e.target.closest('a') && mobile.matches) disclosure.open = false;
    });
  }

  const toggle = header.querySelector('.nav-toggle');
  toggle.setAttribute('aria-controls', 'main-nav');
  const setNav = open => {
    nav.classList.toggle('open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? '关闭菜单' : '打开菜单');
  };
  toggle.addEventListener('click', () => {
    setNav(!nav.classList.contains('open'));
  });
  nav.addEventListener('click', e => { if (e.target.closest('a')) setNav(false); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') setNav(false); });

  // footer
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = `<div class="inner">
    <div>卓越之剑（Granado Espada）玩家攻略。任务条件和奖励以游戏内显示为准。</div>
    <div><a href="/contribute.html"${path === '/contribute.html' ? ' aria-current="page"' : ''}>攻略共建</a></div>
  </div>`;
  document.body.append(footer);

  // Carry the exact quest anchor to the contribution form.
  document.querySelectorAll('.task[id], .task-flow[id][data-task-key]').forEach(task => {
    const heading = task.querySelector(':scope > .task-head > h4, :scope > summary > h3');
    if (!heading || task.querySelector(':scope > [data-continued-in]')) return;
    const title = heading.textContent.trim();
    const params = new URLSearchParams({ source: `${path}#${task.id}`, title });
    const server = task.dataset.taskKey?.split(':', 1)[0];
    if (server) params.set('server', server);

    const link = document.createElement('a');
    link.href = `/contribute.html?${params}`;
    link.textContent = '补充或纠错';
    link.setAttribute('aria-label', `补充或纠错：${title}`);
    const actions = task.querySelector(':scope > .chapter-body > .route-task-actions > nav');
    if (actions) {
      actions.prepend(link);
    } else {
      const note = document.createElement('div');
      note.className = 'route-note';
      note.append(link);
      task.append(note);
    }
  });

  // active sidebar links
  document.querySelectorAll('.sidebar.side-nav a').forEach(a => {
    const href = a.getAttribute('href');
    if (href === path) a.classList.add('active');
  });

  // Build each chapter's disclosure from its existing task headings and anchors.
  const chapterToc = new Map();
  const tocEntries = [];
  sidebar?.querySelectorAll('a[href^="#"]').forEach(link => {
    const target = document.getElementById(link.hash.slice(1));
    if (!target) return;
    const entry = { target, label: link };
    tocEntries.push(entry);
    if (!sidebar.hasAttribute('data-chapter-toc') || !target.matches('details.chapter')) return;

    const branch = document.createElement('details');
    branch.className = 'toc-chapter';
    const title = document.createElement('summary');
    title.textContent = link.textContent;
    const list = document.createElement('ul');
    link.replaceWith(branch);
    branch.append(title, list);
    link.textContent = '查看本章正文';
    list.appendChild(document.createElement('li')).append(link);
    const tasks = Array.from(target.querySelectorAll('.task[id] .task-head h4')).filter(head => !head.closest('[data-continued-in]')).map(head => {
      const task = head.closest('.task');
      const taskLink = document.createElement('a');
      taskLink.href = '#' + task.id;
      taskLink.textContent = Array.from(head.childNodes).filter(node => node.nodeType === Node.TEXT_NODE).map(node => node.textContent).join('').trim();
      list.appendChild(document.createElement('li')).append(taskLink);
      return { target: task, link: taskLink };
    });
    const desc = target.querySelector(':scope > summary span');
    if (tasks.length && desc) desc.textContent = `${desc.textContent.replace(/[。.]?$/, '')} · ${tasks.length} 个任务`;
    entry.label = title;
    chapterToc.set(target, { branch, tasks });
  });

  // TOC scroll spy + progress
  if (tocEntries.length) {
    let activeTask;
    const spy = () => {
      let current = tocEntries[0];
      const line = header.getBoundingClientRect().bottom + 24;
      for (const entry of tocEntries) {
        if (entry.target.getBoundingClientRect().top > line) break;
        current = entry;
      }
      tocEntries.forEach(entry => entry.label.classList.toggle('active', entry === current));
      let taskLink;
      const chapter = chapterToc.get(current.target);
      if (chapter && current.target.open) {
        for (const task of chapter.tasks) {
          if (task.target.getBoundingClientRect().top > line) break;
          taskLink = task.link;
        }
      }
      if (activeTask !== taskLink) {
        activeTask?.classList.remove('active');
        activeTask?.removeAttribute('aria-current');
        taskLink?.classList.add('active');
        taskLink?.setAttribute('aria-current', 'location');
        activeTask = taskLink;
      }
    };
    let ticking = false;
    const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(() => { spy(); progress(); ticking = false; }); } };
    const bar = document.createElement('div');
    bar.className = 'toc-progress';
    document.body.append(bar);
    const progress = () => {
      const h = document.documentElement;
      const p = h.scrollTop / Math.max(1, h.scrollHeight - h.clientHeight);
      bar.style.width = (p * 100) + '%';
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    chapterToc.forEach((_entry, chapter) => chapter.addEventListener('toggle', onScroll));
    onScroll();
  }

  // Open the containing chapter for both old task links and the revised TOC.
  const revealHash = () => {
    let target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
    const continuation = target?.querySelector(':scope > [data-continued-in]');
    if (continuation) target = document.getElementById(continuation.dataset.continuedIn);
    if (target?.classList.contains('legacy-anchor')) { location.replace(target.href); return; }
    const anchor = target;
    while (target) {
      if (target.tagName === 'DETAILS') {
        target.open = true;
        const chapter = chapterToc.get(target);
        if (chapter) chapter.branch.open = true;
      }
      target = target.parentElement;
    }
    if (anchor) requestAnimationFrame(() => anchor.scrollIntoView({ block: 'start' }));
  };
  document.querySelectorAll('.sidebar.toc a[href^="#"]').forEach(a => {
    a.addEventListener('click', () => {
      const target = document.getElementById(a.hash.slice(1));
      const chapter = target && target.closest('details.chapter');
      if (chapter) chapter.open = true;
    });
  });
  window.addEventListener('hashchange', revealHash);
  revealHash();

  // image lightbox
  const lb = document.createElement('dialog');
  lb.className = 'lightbox';
  lb.setAttribute('aria-label', '图片预览');
  lb.innerHTML = '<button type="button" class="lightbox-close" aria-label="关闭图片预览">关闭</button><img alt="">';
  document.body.append(lb);
  lb.addEventListener('click', () => lb.close());
  lb.addEventListener('close', () => lb.classList.remove('open'));
  document.querySelectorAll('figure.zoom img').forEach(img => {
    const fig = img.closest('figure');
    if (fig) fig.classList.add('zoom');
    img.tabIndex = 0;
    img.setAttribute('role', 'button');
    img.setAttribute('aria-label', img.alt + '，打开大图');
    const open = () => {
      const preview = lb.querySelector('img');
      preview.src = img.src;
      preview.alt = img.alt;
      lb.classList.add('open');
      lb.showModal();
    };
    img.addEventListener('click', open);
    img.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
    });
  });

  // search
  const input = header.querySelector('input');
  const panel = header.querySelector('.search-results');
  const scriptURL = new URL(document.currentScript.src);
  const searchURL = new URL('search-index.json', scriptURL);
  searchURL.search = scriptURL.search;
  const clientURL = new URL('client-database/index.json', scriptURL);
  clientURL.search = scriptURL.search;
  const fetchIndex = url => fetch(url).then(response => {
    if (!response.ok) throw new Error('搜索索引加载失败');
    return response.json();
  });
  let clientIndexLoad = null;
  window.loadGEClientIndex = () => {
    if (!clientIndexLoad) clientIndexLoad = fetchIndex(clientURL).catch(error => { clientIndexLoad = null; throw error; });
    return clientIndexLoad;
  };
  let index = null;
  let loadingIndex = null;
  const load = () => {
    if (index) return Promise.resolve(index);
    if (loadingIndex) return loadingIndex;
    loadingIndex = Promise.all([fetchIndex(searchURL), window.loadGEClientIndex()])
      .then(([guides, client]) => (index = [...guides, ...client.filter(row => row.v)]))
      .catch(error => { loadingIndex = null; throw error; });
    return loadingIndex;
  };
  const norm = s => s.toLowerCase().replace(/\s+/g, '');
  const run = () => {
    const raw = input.value.trim();
    const q = norm(raw);
    if (q.length < 1) { panel.classList.remove('open'); return; }
    const esc_re = c => c.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const rx = new RegExp(q.split('').map(esc_re).join('\\s*'), 'i');
    load().then(data => {
      if (norm(input.value.trim()) !== q) return;
      const destinations = new Map();
      for (const item of data) {
        const heading = norm(item.h);
        const body = norm(item.s);
        if (heading.includes(q) || body.includes(q)) {
          const display = item.k === 'client-data' ? (item.c === 'item' ? `获取途径：${item.a}。` : '') + (item.d || item.h) : item.s;
          const m = item.k === 'client-data' ? null : rx.exec(display);
          const i = m ? m.index : 0;
          const exactClientKey = item.k === 'client-data' && (norm(item.s.split(' ID ')[0]) === q || item.u.endsWith(`-${q}`));
          const score = (heading === q || norm(item.h.split(/[（(]/)[0]) === q || exactClientKey ? 1200 : heading.startsWith(q) ? 900 : heading.includes(q) ? 650 : 100)
            + (item.k === 'heading' ? 80 : 0) - Math.min(heading.length, 60);
          const hit = { ...item, score, display, snip: display.slice(Math.max(0, i - 30), i + 100) };
          if (!destinations.has(item.u) || destinations.get(item.u).score < score) destinations.set(item.u, hit);
        }
      }
      const hits = [...destinations.values()].sort((a, b) => b.score - a.score).slice(0, 12);
      panel.innerHTML = hits.length
        ? `<div class="search-count">找到 ${destinations.size} 处相关内容${destinations.size > 12 ? '，显示前 12 处' : ''}</div>` + hits.map(h => `<a href="${h.u}"><span class="t">${esc(h.t)}</span><span class="s">${esc(h.snip)}${h.snip.length < h.display.length ? '…' : ''}</span></a>`).join('')
        : '<div class="empty">没有找到相关内容，请换用任务名、地图名或角色名搜索。</div>';
      panel.classList.add('open');
    }).catch(() => {
      if (norm(input.value.trim()) !== q) return;
      panel.innerHTML = '<div class="empty">搜索索引加载失败，请检查连接后重新输入关键词。</div>';
      panel.classList.add('open');
    });
  };
  let timer;
  input.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(run, 120); });
  input.addEventListener('keydown', e => {
    if (e.key === 'Enter') { clearTimeout(timer); run(); }
    if (e.key === 'Escape') { panel.classList.remove('open'); input.blur(); }
    if (e.key === 'ArrowDown' && panel.classList.contains('open')) {
      const first = panel.querySelector('a');
      if (first) { e.preventDefault(); first.focus(); }
    }
  });
  panel.addEventListener('keydown', e => {
    const links = [...panel.querySelectorAll('a')];
    const current = links.indexOf(document.activeElement);
    if (e.key === 'ArrowDown' && current < links.length - 1) { e.preventDefault(); links[current + 1].focus(); }
    if (e.key === 'ArrowUp') { e.preventDefault(); (current > 0 ? links[current - 1] : input).focus(); }
    if (e.key === 'Escape') { panel.classList.remove('open'); input.focus(); }
  });
  panel.addEventListener('click', e => {
    if (e.target.closest('a')) panel.classList.remove('open');
  });
  document.addEventListener('click', e => { if (!header.contains(e.target)) panel.classList.remove('open'); });

  const filters = document.getElementById('quest-filters');
  if (filters) {
    const rows = [...document.querySelectorAll('.quest-result')];
    const count = document.getElementById('quest-result-count');
    const empty = document.getElementById('quest-empty');
    const names = ['q', 'kind', 'server', 'coverage'];
    const fromURL = () => {
      const params = new URLSearchParams(location.search);
      names.forEach(name => {
        const control = filters.elements.namedItem(name);
        const value = params.get(name) || '';
        control.value = name === 'q' || [...control.options].some(o => o.value === value) ? value : '';
      });
    };
    const filter = () => {
      const params = new URLSearchParams();
      const values = Object.fromEntries(names.map(name => [name, filters.elements.namedItem(name).value.trim()]));
      const q = norm(values.q);
      let visible = 0;
      rows.forEach(row => {
        row.hidden = !!((q && !norm(row.dataset.search).includes(q)) || ['kind', 'server', 'coverage'].some(name => values[name] && row.dataset[name] !== values[name]));
        if (!row.hidden) visible++;
      });
      names.forEach(name => { if (values[name]) params.set(name, values[name]); });
      history.replaceState(null, '', location.pathname + (params.size ? '?' + params : '') + location.hash);
      count.textContent = `显示 ${visible} / ${rows.length} 条资料；条目数不等于游戏任务总数。`;
      empty.hidden = visible !== 0;
    };
    filters.addEventListener('submit', e => e.preventDefault());
    filters.addEventListener('input', filter);
    filters.addEventListener('change', filter);
    filters.addEventListener('reset', () => requestAnimationFrame(filter));
    document.getElementById('quest-clear').addEventListener('click', () => { filters.reset(); filters.elements.namedItem('q').focus(); });
    window.addEventListener('popstate', () => { fromURL(); filter(); });
    fromURL();
    filter();
  }

  const dateParts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Singapore', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const parts = Object.fromEntries(dateParts.map(p => [p.type, p.value]));
  const today = `${parts.year}-${parts.month}-${parts.day}`;
  document.querySelectorAll('[data-official-activity]').forEach(row => {
    const { start, end } = row.dataset;
    row.hidden = today > end;
    row.querySelector('.activity-state').textContent = today > end ? '已结束' : today < start ? '即将开始' : today === start || today === end ? '维护切换日' : '进行中';
  });
  document.querySelectorAll('.official-activity-group').forEach(group => {
    const available = [...group.querySelectorAll('[data-official-activity]:not([hidden])')];
    if (document.body.classList.contains('home-page')) available.slice(3).forEach(row => { row.hidden = true; });
    group.querySelector('.activity-empty').hidden = available.length > 0;
  });
  // 活动入口直接打开对应公告，包括归档中的公告。
  const revealNotice = () => {
    const target = document.getElementById(location.hash.slice(1));
    if (!target?.classList.contains('official-notice')) return;
    target.open = true;
    const archive = target.closest('.official-archive');
    if (archive) archive.open = true;
    requestAnimationFrame(() => target.scrollIntoView());
  };
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#official-"]');
    if (link) {
      const target = document.getElementById(link.hash.slice(1));
      if (target?.classList.contains('official-notice')) {
        target.open = true;
        const archive = target.closest('.official-archive');
        if (archive) archive.open = true;
      }
    }
  });
  window.addEventListener('hashchange', revealNotice);
  revealNotice();
  document.querySelectorAll('.event-status').forEach(status => {
    const { start, end } = status.dataset;
    status.textContent = today < start ? '按公告日期：尚未开始' : today > end ? '按公告日期：已结束' : today === start || today === end ? '今天为公告维护切换日，请核对服务器状态' : '按公告日期：时段内；实际开放以服务器为准';
  });
})();

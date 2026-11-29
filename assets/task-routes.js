(function () {
  const directory = document.querySelector('.category-task-routes');
  const filter = directory?.querySelector('.route-directory-filters');
  if (filter) {
    const query = filter.elements.namedItem('q');
    const server = filter.elements.namedItem('server');
    const normalize = text => text.toLocaleLowerCase().replace(/\s+/g, '');
    const regions = [...directory.querySelectorAll('details.route-region')];
    const resultType = directory.classList.contains('recruit-roster') ? '个编入路线入口' : '个章节／分组';
    const groups = [...directory.querySelectorAll('.route-server-group')];
    const maps = [...directory.querySelectorAll('[data-route-map]')];
    const rows = [...directory.querySelectorAll('[data-route-search]')];
    const guides = [...document.querySelectorAll('[data-guide-search]')];
    const taskTargets = new Map(rows.map(row => [row, JSON.parse(row.dataset.routeTasks).map(([id, title, questId, className]) => ({ id, title, questId, search: normalize(title + ' ' + className) }))]));
    rows.forEach(row => { row.dataset.routeSearch = normalize(row.dataset.routeSearch); });
    const render = () => {
      const search = normalize(query.value.trim());
      const exactId = /^\d+$/.test(search) ? search.replace(/^0+(?=\d)/, '') : '';
      const exactMap = maps.some(region => normalize(region.dataset.routeMap) === search && (!server.value || region.closest('.route-server-group').dataset.server === server.value));
      let visible = 0;
      groups.forEach(group => {
        const serverMatches = !server.value || server.value === group.dataset.server;
        let groupCount = 0;
        group.querySelectorAll('.route-region').forEach(region => {
          let count = 0;
          region.querySelectorAll('[data-route-search]').forEach(row => {
            const matches = search ? taskTargets.get(row).filter(task => exactId ? task.questId === exactId : task.search.includes(search)) : [];
            const matchesQuery = exactMap ? normalize(region.dataset.routeMap) === search : exactId ? matches.length > 0 : row.dataset.routeSearch.includes(search);
            row.hidden = !serverMatches || !matchesQuery;
            const routeMatch = normalize(row.dataset.routeTitle) === search;
            row.querySelector('a').href = row.dataset.routeUrl + (matches.length && !routeMatch && !exactMap ? '#' + matches[0].id : '');
            if (!row.hidden) count++;
          });
          region.hidden = count === 0;
          if (search && count && region.tagName === 'DETAILS') region.open = true;
          groupCount += count;
        });
        group.hidden = !groupCount;
        visible += groupCount;
      });
      directory.querySelector('.route-directory-count').textContent = `显示 ${visible} / ${rows.length} ${resultType}。`;
      let guideMatches = 0;
      guides.forEach(guide => {
        const inServer = !server.value || guide.dataset.guideServer === server.value || guide.dataset.guideServer === 'unknown';
        guide.hidden = !(inServer && (!search || normalize(guide.dataset.guideSearch).includes(search)));
        if (!guide.hidden) guideMatches++;
      });
      if (guides.length) {
        document.getElementById('existing-guides').hidden = guideMatches === 0;
        document.getElementById('guide-version-note').hidden = guideMatches === 0;
      }
      directory.querySelector('.route-directory-empty').hidden = visible !== 0 || guideMatches !== 0;
      if (search && visible === 0 && guideMatches) {
        directory.querySelector('.route-directory-count').textContent = `在下方「更多攻略」找到 ${guideMatches} 项。`;
      }
      const params = new URLSearchParams(location.search);
      for (const [key, value] of [['server', server.value], ['q', query.value.trim()]]) {
        if (value) params.set(key, value); else params.delete(key);
      }
      history.replaceState(null, '', location.pathname + (params.size ? '?' + params : '') + location.hash);
    };
    const readURL = () => {
      const params = new URLSearchParams(location.search);
      query.value = params.get('q') || '';
      server.value = [...server.options].some(option => option.value === params.get('server')) ? params.get('server') : '';
    };
    filter.addEventListener('submit', event => event.preventDefault());
    filter.addEventListener('input', render);
    filter.addEventListener('change', render);
    filter.addEventListener('reset', () => requestAnimationFrame(() => { regions.forEach(region => { region.open = false; }); render(); }));
    window.addEventListener('popstate', () => { readURL(); render(); });
    readURL();
    render();
  }

  const tasks = [...document.querySelectorAll('details.task-flow')];
  if (!tasks.length) return;
  const toc = document.getElementById('route-tasks');
  const tocLinks = new Map([...toc.querySelectorAll('a')].map(link => [link.hash.slice(1), link]));
  const wide = window.matchMedia('(min-width: 900px)');
  if (wide.matches) toc.open = true;
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link) return;
    const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
    const task = target?.closest('details.task-flow');
    if (task) {
      task.open = true;
      if (toc.contains(link) && !wide.matches) {
        toc.open = false;
        task.querySelector('summary').focus({ preventScroll: true });
      }
    }
  });
  const storageKey = 'ge-task-completion-v1';
  let completed = new Set();
  let storage = null;
  // The browser storage boundary may reject reads or writes; the guide remains usable.
  try {
    storage = window.localStorage;
    const saved = JSON.parse(storage.getItem(storageKey) || '[]');
    if (Array.isArray(saved)) completed = new Set(saved.filter(value => typeof value === 'string'));
    storage.setItem(storageKey, JSON.stringify([...completed]));
  } catch {
    storage = null;
    document.getElementById('route-save-note').textContent = '本机保存不可用，完成标记仅在本页有效。';
  }
  const renderProgress = () => {
    let count = 0;
    let firstIncomplete = null;
    tasks.forEach(task => {
      const done = completed.has(task.dataset.taskKey);
      task.querySelector('input[data-task-key]').checked = done;
      task.classList.toggle('is-complete', done);
      const tocLink = tocLinks.get(task.id);
      tocLink.toggleAttribute('data-complete', done);
      if (task.open) tocLink.setAttribute('aria-current', 'location');
      else tocLink.removeAttribute('aria-current');
      if (done) count++; else if (!firstIncomplete) firstIncomplete = task;
    });
    document.getElementById('route-progress-text').textContent = `本页已标记完成 ${count} / ${tasks.length} 项`;
    const resume = document.getElementById('route-resume');
    resume.href = firstIncomplete ? '#' + firstIncomplete.id : '#route-tasks';
    resume.textContent = firstIncomplete ? '查看未完成任务' : '查看任务目录';
  };
  tasks.forEach(task => {
    task.addEventListener('toggle', () => {
      const tocLink = tocLinks.get(task.id);
      if (task.open) tocLink.setAttribute('aria-current', 'location');
      else tocLink.removeAttribute('aria-current');
    });
    task.querySelector('input[data-task-key]').addEventListener('change', event => {
      if (event.target.checked) completed.add(task.dataset.taskKey); else completed.delete(task.dataset.taskKey);
      if (storage) {
        try { storage.setItem(storageKey, JSON.stringify([...completed])); }
        catch {
          storage = null;
          document.getElementById('route-save-note').textContent = '本机保存失败，当前完成标记仅在本页有效。';
        }
      }
      renderProgress();
    });
  });
  document.querySelector('.route-progress').hidden = false;
  renderProgress();
})();

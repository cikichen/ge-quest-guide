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
    const rows = [...directory.querySelectorAll('[data-route-search]')];
    const taskTargets = new Map(rows.map(row => [row, JSON.parse(row.dataset.routeTasks).map(([id, title, questId, className]) => ({ id, title, questId, search: normalize(title + ' ' + className) }))]));
    rows.forEach(row => { row.dataset.routeSearch = normalize(row.dataset.routeSearch); });
    const render = () => {
      const search = normalize(query.value.trim());
      const exactId = /^\d+$/.test(search) ? search.replace(/^0+(?=\d)/, '') : '';
      let visible = 0;
      groups.forEach(group => {
        const serverMatches = !server.value || server.value === group.dataset.server;
        let groupCount = 0;
        group.querySelectorAll('.route-region').forEach(region => {
          let count = 0;
          region.querySelectorAll('[data-route-search]').forEach(row => {
            const matches = search ? taskTargets.get(row).filter(task => exactId ? task.questId === exactId : task.search.includes(search)) : [];
            row.hidden = !serverMatches || (search && (exactId ? !matches.length : !row.dataset.routeSearch.includes(search)));
            const routeMatch = normalize(row.dataset.routeTitle) === search;
            row.querySelector('a').href = row.dataset.routeUrl + (matches.length && !routeMatch ? '#' + matches[0].id : '');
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
      directory.querySelector('.route-directory-empty').hidden = visible !== 0;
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
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link) return;
    const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
    const task = target?.closest('details.task-flow');
    if (task) task.open = true;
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
      if (done) count++; else if (!firstIncomplete) firstIncomplete = task;
    });
    document.getElementById('route-progress-text').textContent = `本页手动完成 ${count} / ${tasks.length} 项`;
    const resume = document.getElementById('route-resume');
    resume.href = firstIncomplete ? '#' + firstIncomplete.id : '#route-tasks';
    resume.textContent = firstIncomplete ? '前往首个未完成任务' : '已全部标记完成，查看目录';
  };
  tasks.forEach(task => {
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

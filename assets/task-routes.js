(async function () {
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
            const anchor = matches.length && !routeMatch && !exactMap ? matches[0].id : row.dataset.routeAnchor;
            row.querySelector('a').href = row.dataset.routeUrl + (anchor ? '#' + anchor : '');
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
  const toc = document.getElementById('route-tasks');
  const tocLinks = new Map([...(toc?.querySelectorAll('a') || [])].map(link => [link.hash.slice(1), link]));
  const wide = window.matchMedia('(min-width: 900px)');
  if (toc && wide.matches) toc.open = true;
  document.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (!link) return;
    const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
    const task = target?.closest('details.task-flow');
    if (task) {
      task.open = true;
      if (toc?.contains(link) && !wide.matches) {
        toc.open = false;
        task.querySelector('summary').focus({ preventScroll: true });
      }
    }
  });
  tasks.forEach(task => {
    task.addEventListener('toggle', () => {
      const tocLink = tocLinks.get(task.id);
      if (task.open) tocLink?.setAttribute('aria-current', 'location');
      else tocLink?.removeAttribute('aria-current');
    });
  });

  // Track a task's actionable steps once; expanded source copies and notes stay read-only.
  const ownerSelector = '.task[id], .task-flow[data-task-key], details.chapter[id]';
  const stepsByOwner = new Map();
  document.querySelectorAll('.quest-stage-list > li, .task-steps > ol > li, .task-steps > ul > li, .flow > li, .guide-prose > ol > li').forEach(step => {
    if (step.matches('.note, .hd') || step.closest('.route-extra, details.src, [data-continued-in]')) return;
    const owner = step.closest(ownerSelector);
    if (!owner || owner.querySelector(':scope > [data-continued-in]')) return;
    if (!stepsByOwner.has(owner)) stepsByOwner.set(owner, []);
    stepsByOwner.get(owner).push(step);
  });
  const groups = [...document.querySelectorAll(ownerSelector)].filter(owner => stepsByOwner.has(owner) || owner.matches('.task-flow')).map(owner => ({
    owner,
    key: owner.dataset.taskKey || location.pathname + '#' + owner.id,
    title: owner.querySelector(':scope > .task-head > h4, :scope > summary > h3').textContent.trim(),
    steps: stepsByOwner.get(owner) || [],
    whole: owner.querySelector('input[data-task-key]')
  }));
  if (!groups.length) return;

  const scriptURL = new URL(document.currentScript.src);
  const prerequisitesURL = new URL('task-prerequisites.json', scriptURL);
  prerequisitesURL.search = scriptURL.search;
  const prerequisites = await fetch(prerequisitesURL).then(response => {
    if (!response.ok) throw new Error('Task prerequisites unavailable');
    return response.json();
  }).catch(() => null);
  const requires = prerequisites?.requires || {};
  const totals = prerequisites?.totals || {};
  const dependents = new Map();
  for (const [key, requirements] of Object.entries(requires)) {
    for (const previous of new Set(requirements.flat())) {
      if (!dependents.has(previous)) dependents.set(previous, []);
      dependents.get(previous).push(key);
    }
  }
  const visiblePredecessors = new Map();
  groups.forEach((group, index) => {
    totals[group.key] = group.steps.length || 1;
    if (index && group.owner.matches('.task-flow')) visiblePredecessors.set(group.key, groups[index - 1].key);
  });

  let panel = document.querySelector('.route-progress');
  if (!panel) {
    panel = document.createElement('div');
    panel.className = 'route-progress';
    panel.innerHTML = '<p id="route-progress-text" role="status" aria-live="polite"></p><a id="route-resume"></a><span id="route-save-note"></span>';
    const content = document.querySelector('.content');
    const intro = content.querySelector(':scope > .page-intro') || content.querySelector(':scope > .reading-tools') || content.querySelector('h1');
    intro.after(panel);
  }
  panel.hidden = false;
  const saveNote = panel.querySelector('#route-save-note');
  const instructions = prerequisites
    ? '勾选某步，此前步骤及关联前置任务一并完成；取消或重置会回退依赖它的后续任务。'
    : '前置关系加载失败，当前仅记录本任务步骤，请刷新重试。';
  const storageKey = 'ge-task-step-progress-v1';
  const state = { tasks: {}, last: {} };
  let storage = null;
  // Browser storage and saved JSON are the only untrusted boundary.
  try {
    storage = window.localStorage;
    const raw = storage.getItem(storageKey);
    if (raw !== null) {
      const saved = JSON.parse(raw);
      if (saved && typeof saved === 'object' && !Array.isArray(saved)) {
        for (const field of ['tasks', 'last']) {
          const values = saved[field];
          if (values && typeof values === 'object' && !Array.isArray(values)) {
            state[field] = Object.fromEntries(Object.entries(values).filter(([, value]) => field === 'tasks' ? Number.isSafeInteger(value) && value >= 0 : typeof value === 'string'));
          }
        }
      }
    } else {
      const completed = JSON.parse(storage.getItem('ge-task-completion-v1') || '[]');
      if (Array.isArray(completed)) {
        state.tasks = Object.fromEntries(completed.filter(key => typeof key === 'string').map(key => [key, Number.MAX_SAFE_INTEGER]));
      }
    }
  } catch {
    storage = null;
  }

  const completePrerequisites = (key, followVisibleRoute = false) => {
    const pending = [key];
    const visited = new Set();
    while (pending.length) {
      const current = pending.pop();
      if (visited.has(current)) continue;
      visited.add(current);
      for (const alternatives of requires[current] || []) {
        const previous = (followVisibleRoute && alternatives.find(option => option === visiblePredecessors.get(current)))
          || alternatives.find(option => state.tasks[option] >= totals[option])
          || alternatives.find(option => state.tasks[option] > 0) || alternatives[0];
        state.tasks[previous] = totals[previous];
        pending.push(previous);
      }
    }
  };
  // Backfill prerequisite marks for progress saved by the earlier, per-task release.
  for (const [key, count] of Object.entries(state.tasks)) {
    if (count > 0) completePrerequisites(key);
  }
  if (storage) {
    try { storage.setItem(storageKey, JSON.stringify(state)); }
    catch { storage = null; }
  }

  const renderProgress = () => {
    groups.forEach(group => { group.count = Math.min(state.tasks[group.key] || 0, group.total); });
    const last = groups.findIndex(group => group.key === state.last[location.pathname]);
    const current = last >= 0 && groups[last].count < groups[last].total ? groups[last]
      : groups.find((group, index) => index > last && group.count < group.total) || groups.find(group => group.count < group.total);
    groups.forEach(group => {
      const done = group.count === group.total;
      group.owner.classList.toggle('is-complete', done);
      group.status.textContent = group.steps.length ? `已完成 ${group.count} / ${group.total} 步` : done ? '已完成' : '未完成';
      const target = group.steps[group.count] || group.owner;
      group.resume.href = '#' + target.id;
      group.resume.textContent = done || !group.steps.length ? '查看此任务' : '继续此任务';
      group.reset.disabled = group.count === 0;
      if (group.whole) {
        group.whole.checked = done;
        group.whole.indeterminate = group.count > 0 && !done;
      }
      const tocLink = tocLinks.get(group.owner.id);
      tocLink?.toggleAttribute('data-complete', done);
      if (group.owner.open) tocLink?.setAttribute('aria-current', 'location');
      else tocLink?.removeAttribute('aria-current');
      group.controls.forEach(({ step, input, marker }, index) => {
        input.checked = index < group.count;
        step.classList.toggle('is-step-complete', input.checked);
        const next = !done && index === group.count && (group === current || group.count > 0);
        step.classList.toggle('is-current-step', next);
        marker.hidden = !next;
      });
    });
    const completedTasks = groups.filter(group => group.count === group.total).length;
    const completedSteps = groups.reduce((sum, group) => sum + (group.steps.length ? group.count : 0), 0);
    const totalSteps = groups.reduce((sum, group) => sum + group.steps.length, 0);
    panel.querySelector('#route-progress-text').textContent = `本页已完成 ${completedTasks} / ${groups.length} 项任务` + (totalSteps ? ` · ${completedSteps} / ${totalSteps} 步` : '');
    const resume = panel.querySelector('#route-resume');
    resume.href = '#' + (current ? (current.steps[current.count] || current.owner).id : groups[0].owner.id);
    resume.textContent = current ? `继续：${current.title}${current.steps.length ? ` · 第 ${current.count + 1} 步` : ''}` : '本页全部完成，查看任务';
    resume.dataset.questResume = '';
    saveNote.textContent = instructions + (storage ? '进度保存在当前浏览器。' : '本机保存不可用，当前勾选仅在本页有效。');
  };
  const setProgress = (group, count) => {
    state.tasks[group.key] = count;
    state.last[location.pathname] = group.key;
    if (count > 0) completePrerequisites(group.key, true);
    if (count < group.total) {
      const pending = [group.key];
      const visited = new Set();
      while (pending.length) {
        const current = pending.pop();
        if (visited.has(current)) continue;
        visited.add(current);
        for (const next of dependents.get(current) || []) {
          const missing = requires[next].some(alternatives =>
            !alternatives.some(previous => state.tasks[previous] >= totals[previous]));
          if (missing) {
            state.tasks[next] = 0;
            pending.push(next);
          }
        }
      }
    }
    if (storage) {
      try { storage.setItem(storageKey, JSON.stringify(state)); }
      catch { storage = null; }
    }
    renderProgress();
  };
  groups.forEach(group => {
    group.total = group.steps.length || 1;
    group.controls = group.steps.map((step, index) => {
      if (!step.id) step.id = `progress-${group.owner.id}-step-${index + 1}`;
      step.classList.add('quest-progress-step');
      const label = document.createElement('label');
      label.className = 'quest-step-check';
      const input = document.createElement('input');
      input.type = 'checkbox';
      input.setAttribute('aria-label', `${group.title}：完成第 ${index + 1} 步`);
      label.append(input);
      const marker = document.createElement('span');
      marker.className = 'quest-step-marker';
      marker.textContent = '下一步';
      marker.hidden = true;
      step.prepend(label, marker);
      input.addEventListener('change', () => setProgress(group, input.checked ? index + 1 : index));
      return { step, input, marker };
    });
    const tools = document.createElement('div');
    tools.className = 'quest-task-progress';
    group.status = document.createElement('span');
    group.status.className = 'quest-task-status';
    group.resume = document.createElement('a');
    group.resume.dataset.questResume = '';
    group.reset = document.createElement('button');
    group.reset.type = 'button';
    group.reset.textContent = '重置此任务';
    group.reset.setAttribute('aria-label', `重置此任务进度：${group.title}`);
    group.reset.addEventListener('click', () => setProgress(group, 0));
    tools.append(group.status, group.resume, group.reset);
    const body = group.owner.matches('details') ? group.owner.querySelector(':scope > .chapter-body') : group.owner;
    if (body === group.owner) group.owner.querySelector(':scope > .task-head').after(tools);
    else body.prepend(tools);
    group.whole?.addEventListener('change', () => setProgress(group, group.whole.checked ? group.total : 0));
  });
  const revealStep = target => {
    let ancestor = target;
    while (ancestor) {
      if (ancestor.tagName === 'DETAILS') ancestor.open = true;
      ancestor = ancestor.parentElement;
    }
    requestAnimationFrame(() => {
      target.scrollIntoView({ block: 'start' });
      target.querySelector('.quest-step-check input')?.focus({ preventScroll: true });
    });
  };
  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-quest-resume]');
    if (!link) return;
    const target = document.getElementById(link.hash.slice(1));
    if (target) revealStep(target);
  });
  renderProgress();
  const initialStep = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (initialStep?.classList.contains('quest-progress-step')) revealStep(initialStep);
  else if (!initialStep) {
    const last = groups.find(group => group.key === state.last[location.pathname]);
    if (last) revealStep(last.steps[last.count] || last.steps[last.steps.length - 1] || last.owner);
  }
})();

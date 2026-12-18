(function () {
  const form = document.getElementById('official-guide-filters');
  const query = document.getElementById('official-guide-query');
  const group = document.getElementById('official-guide-group');
  const count = document.getElementById('official-guide-count');
  const empty = document.getElementById('official-guide-empty');
  const articles = Array.from(document.querySelectorAll('.official-guide'));
  const sections = Array.from(document.querySelectorAll('.official-guide-group'));
  const params = new URLSearchParams(location.search);
  query.value = params.get('q') || '';
  group.value = params.get('group') || '';

  const filter = () => {
    const terms = query.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let visible = 0;
    articles.forEach(article => {
      const matches = (!group.value || article.dataset.group === group.value) &&
        terms.every(term => article.dataset.search.includes(term));
      article.hidden = !matches;
      if (matches) visible++;
    });
    sections.forEach(section => {
      section.hidden = !articles.some(article => article.parentElement === section && !article.hidden);
    });
    count.textContent = '显示 ' + visible + ' / ' + articles.length + ' 篇攻略，点击标题展开。';
    empty.hidden = visible > 0;
    const next = new URLSearchParams();
    if (query.value.trim()) next.set('q', query.value.trim());
    if (group.value) next.set('group', group.value);
    history.replaceState(null, '', location.pathname + (next.size ? '?' + next : '') + location.hash);
  };

  form.addEventListener('input', filter);
  form.addEventListener('change', filter);
  form.addEventListener('submit', event => { event.preventDefault(); filter(); });
  form.addEventListener('reset', () => {
    query.value = '';
    group.value = '';
    filter();
  });
  const reveal = () => {
    const target = document.getElementById(location.hash.slice(1));
    if (!target) return;
    // 目录或全站搜索的固定链接始终能显示对应主题与条目。
    if (target.hidden || target.closest('.official-guide-group')?.hidden) {
      query.value = '';
      group.value = '';
      filter();
    }
    if (target.matches('.official-guide')) target.open = true;
    requestAnimationFrame(() => target.scrollIntoView({ block: 'start' }));
  };
  window.addEventListener('hashchange', reveal);
  filter();
  reveal();
})();

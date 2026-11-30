(() => {
  const params = new URLSearchParams(location.search);
  const source = params.get('source') || '';
  if (source.length <= 250 && /^\/(?:[a-z0-9_-]+\/)*[a-z0-9_-]+\.html(?:#[a-z0-9:_-]+)?$/i.test(source)) {
    const title = (params.get('title') || '').replace(/\s+/g, ' ').trim().slice(0, 100);
    const server = params.get('server');
    const realm = server === 'chuangtian' ? '创天（请注明区服）' : server === 'steam' ? 'Steam 国际服' : '';
    const page = document.getElementById('contribution-page');
    page.href = source;
    page.textContent = title || '返回原攻略';
    if (realm) document.getElementById('contribution-server').textContent = ` · ${realm}`;
    document.getElementById('contribution-source').hidden = false;

    const canonical = new URL(source, 'https://ge.ithome.me');
    const submit = document.getElementById('contribution-submit');
    const issue = new URL(submit.href);
    if (title) issue.searchParams.set('title', `[攻略共建] ${title}`);
    issue.searchParams.set('page', canonical.href);
    submit.href = issue.href;
  }

  const status = document.getElementById('contribution-status');
  const list = document.getElementById('contribution-list');
  const repository = 'cikichen/ge-quest-guide';
  status.textContent = '正在读取最近更新的投稿…';
  fetch(`https://api.github.com/repos/${repository}/issues?state=all&sort=updated&per_page=30`, {
    signal: AbortSignal.timeout(8000),
  })
    .then(response => {
      if (!response.ok) throw new Error('Issue list unavailable');
      return response.json();
    })
    .then(issues => {
      const recent = issues.filter(issue => !issue.pull_request).slice(0, 6);
      if (!recent.length) {
        status.textContent = '暂无投稿。';
        return;
      }
      for (const issue of recent) {
        const row = document.createElement('li');
        const link = document.createElement('a');
        link.href = `https://github.com/${repository}/issues/${issue.number}`;
        link.textContent = `#${issue.number} ${issue.title}`;
        const state = document.createElement('span');
        state.className = 'source-note';
        state.textContent = issue.state === 'open' ? '开放' : '已关闭';
        row.append(link, state);
        list.append(row);
      }
      status.hidden = true;
      list.hidden = false;
    })
    .catch(() => {
      status.textContent = '暂时无法读取最近的投稿，可通过下方链接打开完整列表。';
    });
})();

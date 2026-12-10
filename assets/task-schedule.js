(async function () {
  const scriptURL = new URL(document.currentScript.src);
  const dataURL = new URL('task-schedule.json', scriptURL);
  dataURL.search = scriptURL.search;
  const status = document.getElementById('today-tasks-status');
  const todayList = document.getElementById('today-tasks-list');
  const fullList = document.getElementById('special-schedule-list');
  const schedule = await fetch(dataURL).then(response => {
    if (!response.ok) throw new Error('Task schedule unavailable');
    return response.json();
  }).catch(() => null);
  if (!schedule) {
    if (status) status.textContent = '今日提醒暂时无法加载。可打开完整时间表查看常用入口。';
    return;
  }

  const escape = text => text.replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
  const servers = { chuangtian: '创天', steam: 'Steam 国际服' };
  const renderItem = (item, weekday) => {
    const links = item.href ? [['查看攻略', item.href]] : Object.entries(item.links).map(([server, href]) => [servers[server], href]);
    const detail = item.dayDetails?.[weekday] || item.detail;
    return `<li data-schedule-id="${escape(item.id)}">
      <div class="task-calendar-label"><h3>${escape(item.title)}</h3><span>${escape(item.when)}</span></div>
      <p>${escape(detail)}</p>
      <p class="task-calendar-links">${links.map(([label, href]) => `<a href="${escape(href)}" aria-label="${escape(item.title)} · ${label}">${label}</a>`).join('')}</p>
      ${weekday === undefined ? `<p class="source-note">${escape(item.basis)}</p>` : ''}
    </li>`;
  };
  if (fullList) {
    fullList.innerHTML = schedule.map(item => renderItem(item)).join('');
    fullList.hidden = false;
  }
  if (!todayList) return;

  const dayNames = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  const utc8 = 8 * 60 * 60 * 1000;
  let displayedDate;
  let timer;
  const renderToday = () => {
    // Read calendar fields in UTC after shifting to the site's UTC+8 reference date.
    const date = new Date(Date.now() + utc8);
    const day = date.toISOString().slice(0, 10);
    const weekday = date.getUTCDay();
    if (day !== displayedDate) {
      displayedDate = day;
      const due = schedule.filter(item => item.days?.includes(weekday) || item.monthDays?.includes(date.getUTCDate()));
      const daily = schedule.filter(item => item.daily);
      status.textContent = `${day} · ${dayNames[weekday]}（北京时间／新加坡时间）。具体时段看游戏内的服务器时间。`;
      todayList.innerHTML = [...due, ...daily].map(item => renderItem(item, weekday)).join('');
      todayList.hidden = false;
    }
    const midnight = Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + 1);
    clearTimeout(timer);
    timer = setTimeout(renderToday, midnight - date.getTime());
  };
  renderToday();
  window.addEventListener('pageshow', renderToday);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) renderToday(); });
})();

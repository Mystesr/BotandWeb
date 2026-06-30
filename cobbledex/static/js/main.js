// Mark active nav link
document.querySelectorAll('.nav-link').forEach(link => {
  if (link.getAttribute('href') === window.location.pathname) {
    link.classList.add('active');
  }
});

// Check bot status
fetch('/api/status')
  .then(r => r.json())
  .then(d => {
    const dot  = document.querySelector('.status-dot');
    const text = document.querySelector('.status-text');
    if (d.status === 'online') {
      dot.style.background  = '#3FB950';
      dot.style.boxShadow   = '0 0 6px #3FB950';
      text.textContent       = 'Online';
    }
  })
  .catch(() => {
    const dot  = document.querySelector('.status-dot');
    const text = document.querySelector('.status-text');
    if (dot) { dot.style.background = '#E74C3C'; dot.style.boxShadow = 'none'; }
    if (text) text.textContent = 'Offline';
  });

// Type badge helper
function typeBadge(type) {
  return `<span class="type-badge type-${type.toLowerCase()}">${type}</span>`;
}

// Stat bar helper
function statBar(name, val) {
  const pct  = Math.round((val / 255) * 100);
  const hue  = Math.round((val / 255) * 120); // red→green
  return `
    <div class="stat-row">
      <span class="stat-label">${name}</span>
      <div class="stat-bar-wrap">
        <div class="stat-bar" style="width:${pct}%; background:hsl(${hue},70%,45%)"></div>
      </div>
      <span class="stat-val">${val}</span>
    </div>`;
}

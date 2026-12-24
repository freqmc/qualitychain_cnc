(() => {
  const chartDataNode = document.getElementById('chart-data');
  const chartData = chartDataNode ? JSON.parse(chartDataNode.textContent) : {};
  const empty = { labels: [], datasets: [] };
  const data = {
    suppliers: chartData.suppliers || empty,
    defects: chartData.defects || empty,
    monthly: chartData.monthly || empty
  };
  const palette = { blue: '#2563EB', blue2: '#60A5FA', indigo: '#A5B4FC', slate: '#CBD5E1', grid: '#EEF0F3', muted: '#8B93A0' };
  const colors = [palette.blue, palette.blue2, palette.indigo, palette.slate, '#94A3B8', '#64748B', '#CBD5E1'];
  Chart.defaults.font.family = "'Inter', sans-serif";
  Chart.defaults.font.size = 10;
  Chart.defaults.color = palette.muted;
  Chart.defaults.plugins.legend.display = false;
  Chart.defaults.plugins.tooltip.backgroundColor = '#111827';
  Chart.defaults.plugins.tooltip.padding = 10;
  Chart.defaults.plugins.tooltip.cornerRadius = 7;

  // Supplier chart: use real defect rates and let Chart.js choose a suitable maximum.
  const supplierCtx = document.getElementById('supplierChart');
  const supplierValues = data.suppliers.datasets?.[0]?.data || [];
  if (supplierCtx) new Chart(supplierCtx, {
    type: 'bar',
    data: { labels: data.suppliers.labels || [], datasets: [{
      label: data.suppliers.datasets?.[0]?.label || 'Процент брака',
      data: supplierValues,
      backgroundColor: supplierValues.map((_, i) => colors[i % colors.length]),
      borderRadius: 4, borderSkipped: false, barThickness: 18
    }] },
    options: {
      responsive: true, maintainAspectRatio: false, indexAxis: 'y',
      scales: {
        x: { beginAtZero: true, suggestedMax: Math.max(5, ...supplierValues.map(Number)) * 1.15, grid: { color: palette.grid, drawBorder: false }, border: { display: false }, ticks: { callback: v => v + '%', padding: 7 } },
        y: { grid: { display: false }, border: { display: false }, ticks: { color: '#667085', padding: 9 } }
      },
      plugins: { tooltip: { callbacks: { label: c => ` ${Number(c.raw).toFixed(2)}% брака` } } },
      animation: { duration: 650, easing: 'easeOutQuart' }
    }
  });

  // Defect chart and legend share the same ordered labels and numeric values.
  const defectLabels = data.defects.labels || [];
  const defectValues = (data.defects.datasets?.[0]?.data || []).map(v => Number(v || 0));
  const totalDefects = defectValues.reduce((sum, value) => sum + value, 0);
  const legendNode = document.getElementById('defectLegend');
  if (legendNode) {
    if (!totalDefects) {
      legendNode.innerHTML = '<div class="empty-chart-state">Пока нет зарегистрированных дефектов</div>';
    } else {
      legendNode.innerHTML = defectLabels.map((label, i) => {
        const value = defectValues[i] || 0;
        const pct = value * 100 / totalDefects;
        const item = document.createElement('div');
        const dot = document.createElement('i');
        dot.style.setProperty('--legend-color', colors[i % colors.length]);
        const name = document.createElement('span');
        name.textContent = label;
        const percent = document.createElement('b');
        percent.textContent = `${pct.toFixed(1)}%`;
        item.append(dot, name, percent);
        return item.outerHTML;
      }).join('');
    }
  }
  const defectCtx = document.getElementById('defectChart');
  if (defectCtx) new Chart(defectCtx, {
    type: 'doughnut',
    data: { labels: defectLabels, datasets: [{
      data: defectValues, backgroundColor: colors, borderWidth: 0,
      hoverOffset: 4, spacing: 3, borderRadius: 3
    }] },
    options: {
      responsive: true, maintainAspectRatio: false, cutout: '76%',
      plugins: { tooltip: { callbacks: { label: c => {
        const count = Number(c.raw || 0);
        const pct = totalDefects ? count * 100 / totalDefects : 0;
        return ` ${c.label}: ${count} (${pct.toFixed(1)}%)`;
      } } } },
      animation: { animateRotate: true, duration: 700 }
    }
  });

  // Monthly chart uses the pre-calculated weighted rate (defective / all supplied units).
  const monthLabels = data.monthly.labels || [];
  const monthRates = data.monthly.datasets?.[2]?.data || [];
  const trendCtx = document.getElementById('trendChart');
  let trendChart = null;
  if (trendCtx) {
    const gradient = trendCtx.getContext('2d').createLinearGradient(0, 0, 0, 170);
    gradient.addColorStop(0, 'rgba(37,99,235,.15)');
    gradient.addColorStop(1, 'rgba(37,99,235,0)');
    trendChart = new Chart(trendCtx, {
      type: 'line',
      data: { labels: monthLabels, datasets: [{
        label: 'Доля брака', data: monthRates, borderColor: palette.blue,
        backgroundColor: gradient, fill: true, tension: .36, borderWidth: 2,
        pointRadius: 2, pointHoverRadius: 5, pointHoverBackgroundColor: palette.blue,
        pointHoverBorderColor: '#fff', pointHoverBorderWidth: 2
      }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        interaction: { intersect: false, mode: 'index' },
        scales: {
          x: { grid: { display: false }, border: { display: false }, ticks: { padding: 9 } },
          y: { beginAtZero: true, suggestedMax: Math.max(1, ...monthRates.map(Number)) * 1.2,
            grid: { color: palette.grid, drawBorder: false }, border: { display: false },
            ticks: { callback: v => v + '%', padding: 9 } }
        },
        plugins: { tooltip: { callbacks: { label: c => ` Брак: ${Number(c.raw).toFixed(2)}%` } } },
        animation: { duration: 700, easing: 'easeOutQuart' }
      }
    });
  }
  document.querySelectorAll('.segmented__item').forEach(button => {
    button.addEventListener('click', () => {
      document.querySelectorAll('.segmented__item').forEach(b => b.classList.remove('segmented__item--active'));
      button.classList.add('segmented__item--active');
      const count = Number(button.dataset.period);
      if (trendChart) {
        trendChart.data.labels = monthLabels.slice(-count);
        trendChart.data.datasets[0].data = monthRates.slice(-count);
        trendChart.update();
      }
    });
  });

  const toastRegion = document.getElementById('toastRegion');
  function toast(message) {
    const node = document.createElement('div');
    node.className = 'toast';
    node.innerHTML = '<span class="toast__mark">✓</span><span></span>';
    node.querySelector('span:last-child').textContent = message;
    toastRegion.appendChild(node);
    window.setTimeout(() => {
      node.style.opacity = '0'; node.style.transform = 'translateX(10px)';
      window.setTimeout(() => node.remove(), 220);
    }, 4000);
  }

  const modal = document.getElementById('defectModal');
  const openModal = () => { modal.classList.add('is-open'); modal.setAttribute('aria-hidden', 'false'); document.body.style.overflow = 'hidden'; };
  const closeModal = () => { modal.classList.remove('is-open'); modal.setAttribute('aria-hidden', 'true'); document.body.style.overflow = ''; };
  const addDefectButton = document.getElementById('addDefect');
  if (addDefectButton) addDefectButton.addEventListener('click', openModal);
  ['closeModal', 'cancelModal'].forEach(id => document.getElementById(id).addEventListener('click', closeModal));
  modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
  document.getElementById('defectForm').addEventListener('submit', async e => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!form.reportValidity()) return;
    const submit = form.querySelector('[type=submit]'); submit.disabled = true;
    try {
      const response = await fetch(form.action, {method:'POST', body:new FormData(form), headers:{'X-Requested-With':'XMLHttpRequest'}});
      const result = await response.json();
      if (!response.ok) {
        const details = Object.values(result.errors || {}).flat().map(x => x.message).join(' ');
        throw new Error(details || 'Не удалось сохранить дефект.');
      }
      closeModal(); form.reset(); toast(result.message || 'Дефект зарегистрирован.');
      window.setTimeout(() => window.location.reload(), 700);
    } catch (error) { toast(error.message || 'Ошибка соединения с сервером.'); }
    finally { submit.disabled = false; }
  });


  document.querySelectorAll('.clickable-row[data-href]').forEach(row => {
    const navigate = () => { window.location.href = row.dataset.href; };
    row.addEventListener('click', navigate);
    row.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); navigate(); }
    });
  });

  const exportButton = document.getElementById('exportBtn');
  if (exportButton) exportButton.addEventListener('click', () => { window.location.href = '/export/report.csv'; });
  document.getElementById('modelDetails').addEventListener('click', () => toast('Статус ML-модели показан в блоке предиктивной аналитики.')); 
  document.getElementById('notifications').addEventListener('click', () => toast('У вас 3 события, требующих внимания.'));
  document.getElementById('userMenu').addEventListener('click', () => toast('Профиль пользователя · Инженер ОКК.'));

  const sidebar = document.getElementById('sidebar');
  document.getElementById('menuToggle').addEventListener('click', () => sidebar.classList.toggle('is-visible'));
  document.querySelectorAll('.nav__item').forEach(item => item.addEventListener('click', () => sidebar.classList.remove('is-visible')));
})();

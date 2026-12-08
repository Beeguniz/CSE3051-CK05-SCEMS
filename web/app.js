const $ = (id) => document.getElementById(id);
const api = async (path) => {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${response.status}: ${await response.text()}`);
  return response.json();
};
const number = (value, digits = 2) => Number(value || 0).toLocaleString('vi-VN', {maximumFractionDigits: digits});
const query = () => { const params = new URLSearchParams(); const from = $('from-date').value; const to = $('to-date').value; const building = $('building-filter').value; if (from) params.set('start_time', `${from}T00:00:00`); if (to) { const next = new Date(`${to}T00:00:00`); next.setDate(next.getDate() + 1); params.set('end_time', next.toISOString().slice(0, 19)); } if (building) params.set('building_id', building); return params.toString(); };

function showError(error) { $('error').textContent = `Không thể tải dữ liệu: ${error.message}`; $('error').classList.remove('hidden'); }
function renderBuildings(rows) {
  $('buildings').innerHTML = rows.length ? `<table><thead><tr><th>Tòa nhà</th><th>Phòng đang theo dõi</th><th>Điện năng</th></tr></thead><tbody>${rows.map(row => `<tr><td><b>${row.building_name}</b><br><small>${row.building_id}</small></td><td>${row.active_rooms ?? 0}</td><td>${number(row.total_energy_kwh)} kWh</td></tr>`).join('')}</tbody></table>` : '<p class="muted">Chưa có dữ liệu năng lượng.</p>';
}
function renderWaste(summary) {
  const types = ['AC_WASTE','LIGHT_WASTE','AFTER_HOURS','POWER_SPIKE'];
  $('waste').innerHTML = types.map(type => `<div class="event"><div><b>${type}</b><small>${summary[type]?.total_duration_minutes || 0} phút</small></div><strong>${summary[type]?.event_count || 0} event</strong></div>`).join('');
}
function renderAlerts(alerts) {
  if (!alerts.length) { $('alerts').innerHTML = '<p class="muted">Chưa có cảnh báo.</p>'; return; }
  $('alerts').innerHTML = alerts.slice(0, 8).map(alert => { const next = alert.status === 'OPEN' ? 'ACKNOWLEDGED' : alert.status === 'ACKNOWLEDGED' ? 'RESOLVED' : null; return `<div class="event"><div><b>${alert.event_type} · ${alert.room_id}</b><small>${alert.severity} · ${alert.status}<br>${alert.start_time}</small></div>${next ? `<button class="mini-button" data-alert="${alert.alert_id}" data-next="${next}">${next === 'ACKNOWLEDGED' ? 'Xác nhận' : 'Giải quyết'}</button>` : '<strong>✓</strong>'}</div>`; }).join('');
  document.querySelectorAll('[data-alert]').forEach(button => button.addEventListener('click', async () => { button.disabled = true; try { const response = await fetch(`/api/alerts/${button.dataset.alert}/status`, { method:'PATCH', headers:{'Content-Type':'application/json'}, body:JSON.stringify({status:button.dataset.next}) }); if (!response.ok) throw new Error(await response.text()); await load(); } catch (error) { showError(error); button.disabled = false; } }));
}
function renderChart(rows) {
  if (!rows.length) { $('daily-chart').innerHTML = '<p class="muted">Chưa có dữ liệu trong khoảng lọc.</p>'; return; }
  const width = 640, height = 220, pad = { left: 42, right: 12, top: 14, bottom: 30 }; const max = Math.max(...rows.map(row => Number(row.total_energy_kwh)), 1); const x = i => pad.left + i * ((width - pad.left - pad.right) / Math.max(rows.length - 1, 1)); const y = value => height - pad.bottom - (value / max) * (height - pad.top - pad.bottom); const points = rows.map((row, i) => `${x(i)},${y(row.total_energy_kwh)}`).join(' '); const area = `${pad.left},${height-pad.bottom} ${points} ${x(rows.length-1)},${height-pad.bottom}`; const dots = rows.map((row, i) => `<circle class="chart-dot" cx="${x(i)}" cy="${y(row.total_energy_kwh)}" r="3"><title>${row.date}: ${number(row.total_energy_kwh)} kWh</title></circle>`).join(''); const labels = rows.map((row, i) => i % Math.ceil(rows.length / 6) === 0 ? `<text class="chart-label" x="${x(i)}" y="${height-8}" text-anchor="middle">${row.date.slice(5)}</text>` : '').join(''); $('daily-chart').innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Điện năng theo ngày"><line class="chart-grid" x1="${pad.left}" y1="${pad.top}" x2="${width-pad.right}" y2="${pad.top}"/><line class="chart-grid" x1="${pad.left}" y1="${height-pad.bottom}" x2="${width-pad.right}" y2="${height-pad.bottom}"/><text class="chart-label" x="4" y="${pad.top+4}">${number(max)}</text><text class="chart-label" x="16" y="${height-pad.bottom+4}">0</text><polygon class="chart-area" points="${area}"/><polyline class="chart-line" points="${points}"/>${dots}${labels}</svg>`;
}
async function loadWeeklyReport() {
  const start = $('from-date').value;
  if (!start) { showError(new Error('Hãy chọn ngày bắt đầu trước khi tạo báo cáo tuần')); return; }
  try {
    const building = $('building-filter').value; const params = new URLSearchParams({week_start: `${start}T00:00:00`}); if (building) params.set('building_id', building);
    const report = await api(`/api/reports/weekly?${params}`); const energy = report.energy; const occupancy = report.occupancy; const waste = report.waste.TOTAL || {};
    $('report-result').innerHTML = `<div class="report-stat"><span>Điện năng</span><b>${number(energy.total_energy_kwh)} kWh</b></div><div class="report-stat"><span>Occupancy</span><b>${number(occupancy.occupancy_utilization_pct, 1)}%</b></div><div class="report-stat"><span>Event lãng phí</span><b>${number(waste.event_count, 0)}</b></div><div class="report-stat"><span>Waste ước tính</span><b>${number(waste.estimated_waste_kwh)} kWh</b></div>`; $('report-result').classList.remove('hidden');
  } catch (error) { showError(error); }
}
async function load() {
  $('error').classList.add('hidden');
  try {
    const params = query(); const buildingQuery = $('building-filter').value ? `&building_id=${encodeURIComponent($('building-filter').value)}` : '';
    const [energy, buildings, daily, occupancy, alerts, alertSummary] = await Promise.all([
      api(`/api/energy/summary?${params.replace(/building_id=[^&]+&?/, '')}`), api(`/api/energy/buildings?${params.replace(/building_id=[^&]+&?/, '')}`), api(`/api/energy/daily?${params}`),
      api(`/api/occupancy/summary?${params}`), api('/api/alerts?limit=8'), api('/api/alerts/summary')
    ]);
    $('energy').textContent = number(energy.total_energy_kwh); $('average').textContent = number(energy.average_power_kw); $('peak').textContent = number(energy.peak_power_kw); $('rooms').textContent = number(energy.monitored_rooms, 0);
    renderChart(daily); renderBuildings(buildings); const utilization = occupancy.occupancy_utilization_pct == null ? 0 : occupancy.occupancy_utilization_pct; $('utilization').textContent = number(utilization, 1); $('utilization-bar').style.width = `${Math.min(Math.max(utilization, 0), 100)}%`; $('scheduled').textContent = number(occupancy.scheduled_readings, 0); $('valid').textContent = number(occupancy.valid_occupancy_readings, 0); renderAlerts(alerts); $('alerts').setAttribute('data-summary', JSON.stringify(alertSummary));
    $('waste').innerHTML = '<p class="muted">Đang phân tích sự kiện lãng phí...</p>';
    api(`/api/waste/summary?${params}`).then(renderWaste).catch(showError);
  } catch (error) { showError(error); }
}
async function init() { const buildings = await api('/api/buildings'); buildings.forEach(row => { const option = document.createElement('option'); option.value = row.building_id; option.textContent = `${row.building_id} · ${row.building_name}`; $('building-filter').appendChild(option); }); load(); }
$('refresh').addEventListener('click', load); $('apply-filters').addEventListener('click', load); $('weekly-report').addEventListener('click', loadWeeklyReport); init().catch(showError);

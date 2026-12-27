const $ = id => document.getElementById(id);
const eventTypes = ['AC_WASTE', 'LIGHT_WASTE', 'AFTER_HOURS', 'POWER_SPIKE', 'SENSOR_FAULT'];
const pageSize = 10;
let filters = new URLSearchParams();
let rooms = [];
let roomId = '';
let alertOffset = 0;
let alertChangePending = false;
let lastChatScope = {};
let reportParams;
let dashboardGeneration = 0;
const requests = new Map();
let accessToken = sessionStorage.getItem('scems_access_token') || '';
let lastChatTopics = [];

function defer(task) {
  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(task, { timeout: 1200 });
  } else {
    window.setTimeout(task, 0);
  }
}

function safe(value) {
  const replacements = {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'};
  return String(value ?? '—').replace(/[&<>"']/g, char => replacements[char]);
}

function measure(value, unit = '', digits = 2) {
  return Number.isFinite(value)
    ? value.toLocaleString('vi-VN', { maximumFractionDigits: digits }) + unit
    : '—';
}

function message(id, content, isError = false) {
  $(id).innerHTML = `<p class="${isError ? 'error' : 'muted'}">${safe(content)}</p>`;
}

function table(headers, rows) {
  return `<table><thead><tr>${headers.map(item => `<th scope="col">${safe(item)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map(item => `<td>${safe(item)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}

async function api(path, params, options = {}) {
  const headers = new Headers(options.headers || {});
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);
  const response = await fetch(params ? `${path}?${params}` : path, {
    cache: 'no-store',
    ...options,
    headers,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    const detail = typeof error?.detail === 'string' ? ` · ${error.detail}` : '';
    throw new Error(`HTTP ${response.status}${detail}`);
  }
  return response.json();
}

function updateAuthState(user) {
  $('auth-state').textContent = user ? `${user.username} · ${user.role}` : 'Chưa đăng nhập';
  $('login-form').classList.toggle('hidden', Boolean(user));
  $('logout').classList.toggle('hidden', !user);
  const canOperate = Boolean(user && ['operator', 'admin'].includes(user.role));
  $('chat-panel').classList.toggle('hidden', !canOperate);
  $('weekly-report').classList.toggle('hidden', !canOperate);
  $('weekly-ai').classList.toggle('hidden', !canOperate);
  $('report-panel').querySelector('.muted').textContent = canOperate
    ? 'Chọn ngày bắt đầu ở bộ lọc phía trên để tổng hợp một chu kỳ 7 ngày.'
    : 'Viewer chỉ có quyền xem các chỉ số dashboard.';
}

async function login(event) {
  event.preventDefault();
  try {
    const result = await api('/api/auth/login', null, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: $('login-username').value, password: $('login-password').value, otp: $('login-otp').value || null }),
    });
    accessToken = result.access_token;
    sessionStorage.setItem('scems_access_token', accessToken);
    updateAuthState(result.user);
    if (['operator', 'admin'].includes(result.user.role)) syncDetectedAlerts();
    message('login-hint', 'Đăng nhập thành công.');
  } catch (error) {
    message('login-hint', `Đăng nhập thất bại: ${error.message}`, true);
  }
}

async function syncDetectedAlerts() {
  try {
    await api('/api/alerts/sync-detected', null, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    loadAlerts();
  } catch (error) {
    // Alert sync is additive and should not block dashboard rendering.
    console.warn('Alert synchronization unavailable', error);
  }
}

function logout() {
  accessToken = '';
  sessionStorage.removeItem('scems_access_token');
  updateAuthState(null);
  message('login-hint', 'Đã đăng xuất.');
}

function cancel(id) {
  requests.get(id)?.abort();
  requests.delete(id);
}

async function loadPanel(id, read, render) {
  cancel(id);
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  requests.set(id, controller);
  message(id, 'Đang tải dữ liệu…');
  try {
    const result = await read(controller.signal);
    if (!controller.signal.aborted) render(result);
  } catch (error) {
    if (!controller.signal.aborted) message(id, `Không thể tải dữ liệu. ${error.message}`, true);
  } finally {
    window.clearTimeout(timeout);
    if (requests.get(id) === controller) requests.delete(id);
  }
}

function readFilters() {
  const from = $('from-date').value;
  const to = $('to-date').value;
  if (from && to && from > to) throw new Error('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.');
  const params = new URLSearchParams();
  if (from) params.set('start_time', `${from}T00:00:00`);
  if (to) {
    // The backend uses local dataset timestamps and an exclusive end date.
    const end = new Date(`${to}T00:00:00Z`);
    end.setUTCDate(end.getUTCDate() + 1);
    params.set('end_time', end.toISOString().slice(0, 19));
  }
  const building = $('building-filter').value;
  if (building) params.set('building_id', building);
  return params;
}

function renderEnergy(data) {
  const hasReadings = data?.total_readings > 0;
  $('energy').textContent = measure(hasReadings ? data.total_energy_kwh : null);
  $('average').textContent = measure(hasReadings ? data.average_power_kw : null);
  $('peak').textContent = measure(hasReadings ? data.peak_power_kw : null);
  $('rooms').textContent = measure(data?.monitored_rooms ?? data?.active_rooms, '', 0);
  message('energy-state', hasReadings
    ? `n = ${measure(data.total_readings, ' mẫu', 0)} · Công suất trên mỗi mẫu phòng`
    : 'Chưa có số đo năng lượng trong khoảng lọc.');
}

function renderBuildings(rows) {
  $('buildings').innerHTML = rows.length ? table(
    ['Tòa nhà', 'Phòng có mẫu', 'Điện năng (kWh)', 'TB (kW)', 'n'],
    rows.map(row => [
      row.building_name, measure(row.active_rooms, '', 0),
      measure(row.total_readings > 0 ? row.total_energy_kwh : null),
      measure(row.average_power_kw), measure(row.total_readings, '', 0),
    ]),
  ) : '<p class="muted">Chưa có số đo theo tòa nhà trong khoảng lọc.</p>';
}

function renderOccupancy(data) {
  const utilization = data.occupancy_utilization_pct;
  $('utilization').textContent = measure(utilization, '%', 1);
  $('utilization-bar').style.width = `${Math.min(100, Math.max(0, utilization ?? 0))}%`;
  $('scheduled').textContent = measure(data.scheduled_readings, '', 0);
  $('valid').textContent = measure(data.valid_occupancy_readings, '', 0);
  message('occupancy-state', data.valid_occupancy_readings
    ? `Trung bình ${measure(data.average_actual_occupancy, ' người', 1)} trên các mẫu hợp lệ.`
    : 'Chưa có mẫu hiện diện hợp lệ theo lịch.');
}

function renderRoom() {
  const room = rooms.find(item => item.room_id === roomId);
  if (!room) return;
  const details = $('room-detail');
  const energy = room.energy;
  details.innerHTML = table(['Chỉ số', 'Giá trị'], [
    ['Điện năng trong kỳ', measure(energy?.total_energy_kwh, ' kWh')],
    ['Công suất trung bình', measure(energy?.average_power_kw, ' kW')],
    ['Số mẫu (n)', measure(energy?.total_readings ?? 0, '', 0)],
    ['Sức chứa danh mục', measure(room.capacity, ' người', 0)],
    ['Diện tích danh mục', measure(room.area_m2, ' m²')],
    ['Công suất định mức AC / đèn', `${measure(room.ac_kw, ' kW')} / ${measure(room.light_kw, ' kW')}`],
  ]);
  if (!energy?.total_readings) details.insertAdjacentHTML('beforeend', '<p class="muted">Phòng chưa có số đo trong khoảng lọc.</p>');
}

function renderRooms([building, energy]) {
  const readings = new Map(energy.map(row => [row.room_id, row]));
  rooms = building.rooms.map(room => ({ ...room, energy: readings.get(room.room_id) }));
  if (!rooms.length) return message('room-panel', 'Tòa nhà chưa có phòng trong danh mục.');
  if (!rooms.some(room => room.room_id === roomId)) roomId = rooms[0].room_id;
  const options = rooms.map(room => `<option value="${safe(room.room_id)}">${safe(room.room_id)}</option>`);
  $('room-panel').innerHTML = `<label class="control">Phòng <select id="room-select">${options.join('')}</select></label>
    <div id="room-detail"></div>
    <p class="muted">API chưa cung cấp số người, nhiệt độ và trạng thái bật/tắt AC, đèn theo phòng.</p>`;
  $('room-select').value = roomId;
  $('room-select').addEventListener('change', event => {
    roomId = event.target.value;
    renderRoom();
  });
  renderRoom();
}

function renderChart(rows) {
  const readings = rows.filter(row => Number.isFinite(row.total_energy_kwh));
  if (!readings.length) return message('daily-chart', 'Chưa có dữ liệu trong khoảng lọc.');
  const width = 640;
  const height = 220;
  const baseline = 190;
  const max = Math.max(1, ...readings.map(row => row.total_energy_kwh));
  const x = i => 54 + i * (570 / Math.max(readings.length - 1, 1));
  const y = value => baseline - (value / max) * 174;
  const points = readings.map((row, i) => `${x(i)},${y(row.total_energy_kwh)}`).join(' ');
  const dots = readings.map((row, i) => `<circle class="chart-dot" cx="${x(i)}" cy="${y(row.total_energy_kwh)}" r="3">
    <title>${safe(row.date)} · ${measure(row.total_energy_kwh, ' kWh')} · n = ${measure(row.total_readings, '', 0)}</title></circle>`).join('');
  const step = Math.ceil(readings.length / 6);
  const labels = readings.map((row, i) => i % step === 0
    ? `<text class="chart-label" x="${x(i)}" y="211" text-anchor="middle">${safe(row.date?.slice(5))}</text>` : '').join('');
  $('daily-chart').innerHTML = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Điện năng theo ngày (kWh), trục bắt đầu từ 0">
    <path class="chart-grid" d="M54 16H624 M54 190H624"/>
    <text class="chart-label" x="4" y="20">${measure(max, '', 0)}</text><text class="chart-label" x="16" y="194">0</text>
    <polyline class="chart-line" points="${points}"/>${dots}${labels}</svg>`;
}

function renderWaste(summary) {
  $('waste').innerHTML = table(['Loại', 'Sự kiện', 'Phút', 'Ước tính (kWh)'], eventTypes.map(type => {
    const event = summary[type];
    return [type, measure(event?.event_count, '', 0), measure(event?.total_duration_minutes, '', 0),
      type === 'AFTER_HOURS' || type === 'POWER_SPIKE' ? '—' : measure(event?.excess_energy_kwh)];
  }));
}

function loadWasteEvents() {
  const params = new URLSearchParams(filters);
  const type = $('waste-type').value;
  params.set('event_type', type);
  loadPanel('waste-events', signal => api('/api/waste/events', params, { signal }), rows => {
    if (!rows.length) return message('waste-events', 'Không phát hiện sự kiện loại này trong khoảng lọc.');
    $('waste-events').innerHTML = `<p class="muted">Hiển thị ${Math.min(rows.length, 25)} / ${rows.length} sự kiện.</p>` + table(
      ['Phòng', 'Bắt đầu', 'Phút', 'n', 'Ước tính (kWh)'],
      rows.slice(0, 25).map(row => [row.room_id, row.start_time, measure(row.duration_minutes, '', 0),
        measure(row.sample_count, '', 0), ['AFTER_HOURS', 'POWER_SPIKE'].includes(type) ? '—' : measure(row.excess_energy_kwh)]),
    );
  });
}

function renderAlerts(rows) {
  if (!rows.length) return message('alerts', 'Không có cảnh báo phù hợp.');
  $('alerts').innerHTML = rows.map(alert => {
    const next = { OPEN: 'ACKNOWLEDGED', ACKNOWLEDGED: 'RESOLVED' }[alert.status];
    const label = next === 'ACKNOWLEDGED' ? 'Xác nhận' : 'Giải quyết';
    return `<div class="event"><div><b>${safe(alert.event_type)} · ${safe(alert.room_id)}</b>
      <small>${safe(alert.severity)} · ${safe(alert.status)}<br>${safe(alert.start_time)}</small></div>
      ${next ? `<button class="mini-button" data-alert="${safe(alert.alert_id)}" data-next="${next}">${label}</button>` : ''}</div>`;
  }).join('');
}

function loadAlerts() {
  const params = new URLSearchParams({ limit: pageSize + 1, offset: alertOffset });
  for (const key of ['status', 'severity']) {
    if ($(`alert-${key}`).value) params.set(key, $(`alert-${key}`).value);
  }
  $('alerts-prev').disabled = true;
  $('alerts-next').disabled = true;
  loadPanel('alerts', signal => api('/api/alerts', params, { signal }), rows => {
    if (!rows.length && alertOffset > 0) {
      alertOffset -= pageSize;
      loadAlerts();
      return;
    }
    renderAlerts(rows.slice(0, pageSize));
    $('alerts-prev').disabled = alertOffset === 0;
    $('alerts-next').disabled = rows.length <= pageSize;
  });
  loadPanel('alert-summary', signal => api('/api/alerts/summary', null, { signal }), data => {
    $('alert-summary').textContent = `Toàn hệ thống · ${measure(data.open_alerts)} mở · ${measure(data.acknowledged_alerts)} đã xác nhận · ${measure(data.resolved_alerts)} đã giải quyết`;
  });
}

async function changeAlert(event) {
  const button = event.target.closest('button[data-alert]');
  if (!button || alertChangePending) return;
  alertChangePending = true;
  button.disabled = true;
  message('alert-feedback', 'Đang cập nhật cảnh báo…');
  try {
    await api(`/api/alerts/${encodeURIComponent(button.dataset.alert)}/status`, null, {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: button.dataset.next }),
    });
    message('alert-feedback', 'Đã cập nhật trạng thái cảnh báo.');
    loadAlerts();
  } catch (error) {
    message('alert-feedback', `Cập nhật cảnh báo thất bại. ${error.message}`, true);
  } finally {
    alertChangePending = false;
    button.disabled = false;
  }
}

function resetReport() {
  cancel('report-state');
  cancel('ai-result');
  reportParams = null;
  $('weekly-ai').disabled = true;
  for (const id of ['report-state', 'report-result', 'ai-result']) $(id).replaceChildren();
}

function loadWeeklyReport() {
  resetReport();
  const start = $('from-date').value;
  if (!start) return message('report-state', 'Hãy chọn ngày bắt đầu để tạo báo cáo.', true);
  const params = new URLSearchParams({ week_start: `${start}T00:00:00` });
  const building = filters.get('building_id');
  if (building) params.set('building_id', building);
  loadPanel('report-state', signal => api('/api/reports/weekly', params, { signal }), report => {
    const energy = report.energy;
    const occupancy = report.occupancy;
    const waste = report.waste.TOTAL;
    const scope = building || 'toàn campus';
    const range = report.period;
    message('report-state', `${range.start_time.slice(0, 10)} đến trước ${range.end_time.slice(0, 10)} · [MÔ PHỎNG]`);
    const metrics = [
      ['Điện năng toàn campus', measure(energy.total_readings ? energy.total_energy_kwh : null, ' kWh')],
      [`Hiện diện · ${scope}`, measure(occupancy.occupancy_utilization_pct, '%', 1)],
      [`Sự kiện · ${scope}`, measure(waste?.event_count, '', 0)],
      [`Lãng phí ước tính · ${scope}`, measure(energy.total_readings ? waste?.estimated_waste_kwh : null, ' kWh')],
    ];
    $('report-result').innerHTML = metrics.map(([label, value]) =>
      `<div class="report-stat"><span>${safe(label)}</span><b>${safe(value)}</b></div>`).join('');
    if (!energy.total_readings) {
      message('ai-result', 'Không có số đo năng lượng trong kỳ báo cáo.');
    } else {
      reportParams = Object.fromEntries(params);
      $('weekly-ai').disabled = false;
    }
  });
}

function summarizeReport() {
  if (!reportParams) return;
  $('weekly-ai').disabled = true;
  const payload = reportParams;
  loadPanel('ai-result', signal => api('/api/assistant/weekly-summary', null, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload), signal,
  }), result => {
    const sources = { ollama: 'OLLAMA', deterministic_template: 'FALLBACK' };
    const source = sources[result.source] ?? 'Không xác định';
    const content = result.content ?? result;
    // The fallback counts TOTAL as well as its constituent event types.
    // Keep the authoritative event count in the weekly report above.
    const findings = result.source === 'ollama' ? content.findings ?? [] : [];
    const items = [...findings, ...(content.recommendations ?? [])];
    $('ai-result').innerHTML = `<p><strong>Nguồn: ${source} · [MÔ PHỎNG]</strong></p>
      <p class="muted">Điện năng trong tóm tắt tính trên toàn campus.</p>
      <p>${safe(content.summary)}</p><ul>${items.map(item => `<li>${safe(item)}</li>`).join('')}</ul>`;
  }).finally(() => {
    if (reportParams === payload) $('weekly-ai').disabled = false;
  });
}

function renderChat(result) {
  const answer = result.answer ?? {};
  const findings = Array.isArray(answer.findings) ? answer.findings : [];
  const recommendations = Array.isArray(answer.recommendations) ? answer.recommendations : [];
  const items = [...findings, ...recommendations];
  const topics = Array.isArray(result.topics) && result.topics.length ? result.topics.join(' + ') : result.topic;
  const scope = result.scope || {};
  const scopeLabel = scope.room_id || scope.building_id || (scope.building_ids || []).join(', ') || 'toàn hệ thống';
  const sampleLabel = scope.sample_count == null ? '' : ` · ${safe(scope.sample_count)} mẫu`;
  $('chat-result').innerHTML = `<h3>${safe(result.source === 'ollama' ? 'OLLAMA' : 'FALLBACK')} · ${safe(topics)}</h3>
    <p class="muted">Phạm vi: ${safe(scopeLabel)}${sampleLabel} · Ý định: ${safe(result.intent || 'summary')} · Dữ liệu mô phỏng</p>
    <p>${safe(answer.summary ?? 'Không có tóm tắt.')}</p>
    ${items.length ? `<ul>${items.map(item => `<li>${safe(item)}</li>`).join('')}</ul>` : ''}
    <p class="muted">Kết quả chỉ mang tính tư vấn; hãy đối chiếu với số liệu backend.</p>`;
}

async function askChat(event) {
  event.preventDefault();
  const question = $('chat-question').value.trim();
  if (!question) return;
  const button = $('chat-submit');
  button.disabled = true;
  message('chat-result', 'Đang phân tích câu hỏi…');
  $('chat-hint').textContent = '';
  const payload = {
    question,
    ...Object.fromEntries(filters),
    context_topics: lastChatTopics,
    context_building_id: lastChatScope.building_id || null,
    context_room_id: lastChatScope.room_id || null,
  };
  if (/báo cáo tuần|weekly/.test(question.toLowerCase()) && $('from-date').value) {
    payload.week_start = `${$('from-date').value}T00:00:00`;
  }
  try {
    const result = await api('/api/assistant/chat', null, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    lastChatTopics = Array.isArray(result.topics) ? result.topics : lastChatTopics;
    lastChatScope = result.scope || lastChatScope;
    renderChat(result);
  } catch (error) {
    message('chat-result', `Không thể trả lời. ${error.message}`, true);
    $('chat-hint').textContent = 'Hãy hỏi về năng lượng, lãng phí, hiện diện, cảnh báo hoặc báo cáo tuần.';
  } finally {
    button.disabled = false;
  }
}

async function runReadTool(event) {
  const button = event.target.closest('button[data-tool]');
  if (!button) return;
  const tool = button.dataset.tool;
  const arguments_ = tool === 'weekly_report'
    ? { week_start: $('from-date').value ? `${$('from-date').value}T00:00:00` : '' }
    : tool === 'list_alerts' ? { limit: 20, offset: 0 } : {};
  if (tool === 'weekly_report' && !arguments_.week_start) {
    return message('tool-result', 'Hãy chọn ngày bắt đầu trước khi đọc báo cáo tuần.', true);
  }
  document.querySelectorAll('button[data-tool]').forEach(item => { item.disabled = true; });
  message('tool-result', 'Đang chạy công cụ đọc…');
  try {
    const response = await api('/api/agent/tool', null, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tool, arguments: arguments_, confirm: false }),
    });
    $('tool-result').innerHTML = `<p><strong>${safe(tool)} · EXECUTED</strong></p>
      <pre class="tool-json">${safe(JSON.stringify(response.result, null, 2))}</pre>`;
  } catch (error) {
    message('tool-result', `Công cụ thất bại. ${error.message}`, true);
  } finally {
    document.querySelectorAll('button[data-tool]').forEach(item => { item.disabled = false; });
  }
}

function loadDashboard(event) {
  event?.preventDefault();
  try {
    filters = readFilters();
  } catch (error) {
    $('error').textContent = error.message;
    $('error').classList.remove('hidden');
    return;
  }
  $('error').classList.add('hidden');
  resetReport();
  const generation = ++dashboardGeneration;
  const params = filters;
  const building = params.get('building_id');
  const dates = new URLSearchParams(params);
  dates.delete('building_id');
  for (const id of ['energy', 'average', 'peak', 'rooms', 'utilization', 'scheduled', 'valid']) {
    $(id).textContent = '—';
  }
  $('utilization-bar').style.width = '0%';

  const buildingRows = api('/api/energy/buildings', dates);
  loadPanel('buildings', () => buildingRows, renderBuildings);
  loadPanel('energy-state', async signal => {
    if (!building) return api('/api/energy/summary', dates, { signal });
    const rows = await buildingRows;
    return rows.find(row => row.building_id === building) ?? { active_rooms: 0, total_readings: 0 };
  }, renderEnergy);
  loadPanel('daily-chart', signal => api('/api/energy/daily', params, { signal }), renderChart);
  defer(() => {
    if (generation === dashboardGeneration) {
      loadPanel('occupancy-state', signal => api('/api/occupancy/summary', params, { signal }), renderOccupancy);
    }
  });
  cancel('room-panel');
  if (building) {
    loadPanel('room-panel', signal => Promise.all([
      api(`/api/buildings/${encodeURIComponent(building)}`, null, { signal }),
      api('/api/energy/rooms', params, { signal }),
    ]), renderRooms);
  } else {
    message('room-panel', 'Chọn một tòa nhà ở bộ lọc để xem danh sách và chi tiết phòng.');
  }
  defer(() => {
    if (generation === dashboardGeneration) {
      loadPanel('waste', signal => api('/api/waste/summary', params, { signal }), renderWaste);
    }
  });
  loadPanel('waste-rooms', signal => api('/api/waste/rooms', params, { signal }), rows => {
    if (!rows.length) return message('waste-rooms', 'Chưa phát hiện lãng phí AC hoặc đèn trong khoảng lọc.');
    $('waste-rooms').innerHTML = table(['Phòng', 'Sự kiện AC / đèn', 'Ước tính (kWh)'],
      rows.map(row => [row.room_id, measure(row.event_count, '', 0), measure(row.estimated_waste_kwh)]));
  });
  defer(() => {
    if (generation === dashboardGeneration) loadWasteEvents();
  });
}

async function loadBuildingOptions() {
  const select = $('building-filter');
  try {
    const rows = await api('/api/buildings');
    const previous = select.value;
    select.replaceChildren(new Option('Tất cả tòa nhà', ''),
      ...rows.map(row => new Option(`${row.building_id} · ${row.building_name}`, row.building_id)));
    if (rows.some(row => row.building_id === previous)) select.value = previous;
    $('building-state').textContent = rows.length ? '' : 'Chưa có tòa nhà trong danh mục.';
  } catch (error) {
    $('building-state').textContent = `Không thể tải danh mục tòa nhà. ${error.message}`;
  }
}

$('dashboard-filters').addEventListener('submit', loadDashboard);
$('refresh').addEventListener('click', () => { loadBuildingOptions(); loadDashboard(); loadAlerts(); });
$('weekly-report').addEventListener('click', loadWeeklyReport);
$('weekly-ai').addEventListener('click', summarizeReport);
$('chat-form').addEventListener('submit', askChat);
$('tool-result').parentElement.addEventListener('click', runReadTool);
$('login-form').addEventListener('submit', login);
$('logout').addEventListener('click', logout);
if (accessToken) {
  api('/api/auth/me').then(user => {
    updateAuthState(user);
    if (['operator', 'admin'].includes(user.role)) syncDetectedAlerts();
  }).catch(() => logout());
} else {
  updateAuthState(null);
}
$('waste-type').addEventListener('change', loadWasteEvents);
$('alerts').addEventListener('click', changeAlert);
for (const id of ['alert-status', 'alert-severity']) {
  $(id).addEventListener('change', () => { alertOffset = 0; loadAlerts(); });
}
$('alerts-prev').addEventListener('click', () => { alertOffset -= pageSize; loadAlerts(); });
$('alerts-next').addEventListener('click', () => { alertOffset += pageSize; loadAlerts(); });
loadBuildingOptions();
loadDashboard();
loadAlerts();

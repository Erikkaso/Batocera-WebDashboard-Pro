/**
 * Batocera Web Dashboard PRO - Play Statistics
 */

let graphicsSystemsLoaded = false;
let graphicsLoading = false;

async function showGraphics() {
  await loadGraphicsSystems();
  await loadGraphics();
}

async function loadGraphicsSystems() {
  if (graphicsSystemsLoaded) return;

  try {
    const data = await fetchJSON('/api/systems');
    const select = document.getElementById('graphics-system');

    (data.systems || []).forEach(system => {
      select.add(new Option(system.toUpperCase(), system));
    });

    graphicsSystemsLoaded = true;
  } catch (error) {
    toast(`Failed to load systems: ${error.message}`, true);
  }
}

async function loadGraphics() {
  if (graphicsLoading) return;

  const system = document.getElementById('graphics-system').value;
  const dateFrom = document.getElementById('graphics-date-from').value;
  const dateTo = document.getElementById('graphics-date-to').value;

  if (dateFrom && dateTo && dateFrom > dateTo) {
    toast('The start date must be before the end date.', true);
    return;
  }

  const params = new URLSearchParams();
  if (system) params.set('system', system);
  if (dateFrom) params.set('date_from', dateFrom);
  if (dateTo) params.set('date_to', dateTo);

  const status = document.getElementById('graphics-status');
  const content = document.getElementById('graphics-content');
  const query = params.toString();

  graphicsLoading = true;
  content.hidden = true;
  status.innerHTML = getLoadingHtml('LOADING PLAY DATA...');

  try {
    const data = await fetchJSON(`/api/database${query ? `?${query}` : ''}`);
    renderGraphics(data);
    status.innerHTML = '';
    content.hidden = false;
  } catch (error) {
    status.innerHTML = `<p class="graphics-empty">Failed to load play statistics.</p>`;
    toast(`Play statistics failed: ${error.message}`, true);
  } finally {
    graphicsLoading = false;
  }
}

function resetGraphicsFilters() {
  document.getElementById('graphics-system').value = '';
  document.getElementById('graphics-date-from').value = '';
  document.getElementById('graphics-date-to').value = '';
  loadGraphics();
}

function renderGraphics(data) {
  const topGame = data.top_game || {};
  const topName = topGame.name || 'No play data';
  const sessions = Number(topGame.total_sessions) || 0;

  document.getElementById('graphics-top-game').textContent = topName;
  document.getElementById('graphics-top-game-details').textContent = topGame.name
    ? `${formatGraphicsHours(topGame.total_hours)} across ${sessions} ${sessions === 1 ? 'session' : 'sessions'}`
    : 'No sessions match the selected filters.';

  renderGraphicsBars('graphics-month', data.month);
  renderGraphicsBars('graphics-week', data.week);
  renderGraphicsBars('graphics-days', data.days);
  renderGraphicsBars('graphics-hours', data.hours);
}

function renderGraphicsBars(targetId, dataset) {
  const target = document.getElementById(targetId);
  const labels = Array.isArray(dataset?.labels) ? dataset.labels : [];
  const hours = Array.isArray(dataset?.hours) ? dataset.hours : [];
  const values = labels
    .map((label, index) => ({ label, value: Number(hours[index]) || 0 }))
    .filter(item => item.value > 0);

  if (!values.length) {
    target.innerHTML = '<p class="graphics-empty">No play data for this period.</p>';
    return;
  }

  const maxValue = Math.max(...values.map(item => item.value));

  target.innerHTML = values.map(item => {
    const width = Math.max(2, (item.value / maxValue) * 100);
    const label = escapeGraphicsHtml(item.label);
    const value = formatGraphicsHours(item.value);

    return `
      <div class="graphics-bar-row">
        <span class="graphics-bar-label" title="${label}">${label}</span>
        <div class="graphics-bar-track" role="img" aria-label="${label}: ${value}">
          <div class="graphics-bar-fill" style="width: ${width}%"></div>
        </div>
        <span class="graphics-bar-value">${value}</span>
      </div>
    `;
  }).join('');
}

function formatGraphicsHours(value) {
  const hours = Number(value) || 0;
  if (hours > 0 && hours < 1) return `${Math.max(1, Math.round(hours * 60))}m`;
  return `${Number(hours.toFixed(hours < 10 ? 2 : 1))}h`;
}

function escapeGraphicsHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

const state = {
  model: null,
  view: "resources",
  search: "",
  selectedResourceId: null,
  selectedResourceProjectId: null,
  areaFilter: "",
  activeFilter: "active",
};

const formatNumber = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });
const formatCurrency = new Intl.NumberFormat("it-IT", {
  style: "currency",
  currency: "EUR",
  maximumFractionDigits: 0,
});

function n(value) {
  return Number(value || 0);
}

function text(value, fallback = "N.D.") {
  return value === null || value === undefined || value === "" ? fallback : value;
}

function hours(value) {
  return `${formatNumber.format(n(value))} h`;
}

function pct(value) {
  return `${formatNumber.format(n(value) * 100)}%`;
}

async function api(path, options = {}) {
  const response = await fetch(path, options);
  if (!response.ok) throw new Error(`Errore API ${response.status}`);
  return response.json();
}

async function loadDashboard(forceReload = false) {
  setSync(false, forceReload ? "Ricarico dati..." : "Caricamento dati...");
  if (forceReload) await api("/api/reload", { method: "POST" });
  state.model = await api("/api/dashboard");
  initializeResourceState();
  setSync(true, `Dati aggiornati: ${state.model.summary.loadedAt}`);
  render();
}

function setSync(ok, label) {
  document.getElementById("syncDot").classList.toggle("ok", ok);
  document.getElementById("loadedAt").textContent = label;
}

function render() {
  if (!state.model) return;
  renderKpis();
  renderOverview();
  renderResources();
  renderProjects();
  renderGantt();
  setView(state.view);
}

function renderKpis() {
  const cards = state.model.summary.cards;
  const items = [
    ["Ore actual", hours(cards.actualHours)],
    ["Costo lavoro", formatCurrency.format(cards.actualCost)],
    ["Ricavi", formatCurrency.format(cards.revenue)],
    ["Costi esterni", formatCurrency.format(cards.externalCosts)],
    ["Progetti aperti", formatNumber.format(cards.openProjects)],
    ["Risorse attive", formatNumber.format(cards.activeResources)],
    ["Ore residue", hours(cards.residualHours)],
    ["Capacità libera 90g", hours(cards.next90FreeCapacity)],
  ];
  document.getElementById("kpiGrid").innerHTML = items
    .map(([label, value]) => `<article class="kpi"><span>${label}</span><strong>${value}</strong></article>`)
    .join("");
}

function renderOverview() {
  renderMonthlyChart();
  renderResourceLoadChart();
  renderProjectWatchList();
}

function renderMonthlyChart() {
  const operativeRows = state.model.monthly.filter((row) => n(row.ActualHours) || n(row.WorkableHours) || n(row.Revenue));
  const rows = operativeRows.slice(-18);
  const max = Math.max(
    1,
    ...rows.map((row) => Math.max(n(row.ActualHours), n(row.WorkableHours), n(row.Revenue) / 1000)),
  );
  document.getElementById("monthlyChart").innerHTML = rows
    .map((row) => {
      const actual = (n(row.ActualHours) / max) * 100;
      const capacity = (n(row.WorkableHours) / max) * 100;
      const revenue = (n(row.Revenue) / 1000 / max) * 100;
      return `
        <div class="month-col" title="${row.Month}: ${hours(row.ActualHours)} actual, ${hours(row.WorkableHours)} capacità, ${formatCurrency.format(n(row.Revenue))} ricavi">
          <div class="bars">
            <div class="bar capacity" style="height:${capacity}%"></div>
            <div class="bar actual" style="height:${actual}%"></div>
            <div class="bar revenue" style="height:${revenue}%"></div>
          </div>
          <div class="month-label">${row.Month.slice(2)}</div>
        </div>`;
    })
    .join("");
}

function filteredResources() {
  const needle = state.search.toLowerCase();
  return state.model.resources.filter((row) => {
    const matchesSearch = !needle || [row.IdHResource, row.ResourceName, row.AreaDesc, row.BusinessUnitDesc].some((field) =>
      String(field || "").toLowerCase().includes(needle),
    );
    const matchesArea = !state.areaFilter || text(row.AreaDesc, "") === state.areaFilter;
    const matchesActive = state.activeFilter !== "active" || String(row.ChkActive) === "1" || row.IdHResource === "__UNASSIGNED__";
    return matchesSearch && matchesArea && matchesActive;
  });
}

function initializeResourceState() {
  const activeRows = state.model.resources.filter((row) => String(row.ChkActive) === "1" && row.IdHResource !== "__UNASSIGNED__");
  const rows = activeRows.length ? activeRows : state.model.resources;
  if (!state.selectedResourceId || !state.model.resources.some((row) => row.IdHResource === state.selectedResourceId)) {
    state.selectedResourceId = rows[0]?.IdHResource || null;
  }
  const areas = [...new Set(state.model.resources.map((row) => text(row.AreaDesc, "")).filter(Boolean))].sort();
  const areaFilter = document.getElementById("areaFilter");
  if (areaFilter) {
    areaFilter.innerHTML = `<option value="">Tutte le aree</option>` + areas.map((area) => `<option value="${area}">${area}</option>`).join("");
    areaFilter.value = state.areaFilter;
  }
}

function filteredProjects() {
  const needle = state.search.toLowerCase();
  return state.model.projects.filter((row) => {
    if (!needle) return true;
    return [row.IdProject, row.ProjectDesc, row.CustomerName, row.ProjectManagerName].some((field) =>
      String(field || "").toLowerCase().includes(needle),
    );
  });
}

function renderResourceLoadChart() {
  const rows = [...state.model.resources].sort((a, b) => n(b.ResidualHours) - n(a.ResidualHours)).slice(0, 12);
  const max = Math.max(1, ...rows.map((row) => n(row.ResidualHours)));
  document.getElementById("resourceLoadChart").innerHTML = rows
    .map((row) => `
      <div class="metric-row">
        <span title="${text(row.ResourceName, row.IdHResource)}">${text(row.ResourceName, row.IdHResource)}</span>
        <div class="track"><div class="fill" style="width:${(n(row.ResidualHours) / max) * 100}%"></div></div>
        <strong class="numeric">${formatNumber.format(n(row.ResidualHours))}</strong>
      </div>`)
    .join("");
}

function renderProjectWatchList() {
  const rows = [...state.model.projects].sort((a, b) => n(b.ResidualHours) - n(a.ResidualHours)).slice(0, 8);
  document.getElementById("projectWatchList").innerHTML = rows
    .map((row) => `
      <div class="watch-item">
        <div>
          <strong>${text(row.ProjectDesc, row.IdProject)}</strong>
          <span>${row.IdProject} · ${text(row.CustomerName)} · ${text(row.ProjectManagerName)}</span>
        </div>
        <span class="badge">${hours(row.ResidualHours)}</span>
      </div>`)
    .join("");
}

function renderResources() {
  const rows = filteredResources().sort((a, b) => n(b.ResidualHours) - n(a.ResidualHours));
  if (!rows.some((row) => row.IdHResource === state.selectedResourceId)) {
    state.selectedResourceId = rows[0]?.IdHResource || null;
  }
  renderResourceList(rows);
  renderSelectedResource();
}

function renderResourceList(rows) {
  document.getElementById("resourceList").innerHTML = rows
    .map((row) => {
      const selected = row.IdHResource === state.selectedResourceId ? "selected" : "";
      const utilization = Math.min(100, n(row.UtilizationPct) * 100);
      return `
        <button class="resource-card ${selected}" type="button" data-resource-id="${row.IdHResource}">
          <span>
            <strong>${text(row.ResourceName, row.IdHResource)}</strong>
            <small>${text(row.AreaDesc)} · ${hours(row.ResidualHours)} residue</small>
          </span>
          <em>${formatNumber.format(utilization)}%</em>
        </button>`;
    })
    .join("") || `<div class="empty">Nessuna risorsa trovata.</div>`;

  document.querySelectorAll(".resource-card").forEach((button) => {
    button.addEventListener("click", () => {
      state.selectedResourceId = button.dataset.resourceId;
      state.selectedResourceProjectId = null;
      renderResources();
    });
  });
}

function selectedResource() {
  return state.model.resources.find((row) => row.IdHResource === state.selectedResourceId) || null;
}

function selectedResourceDetail() {
  if (!state.selectedResourceId) return { months: [], projects: [], phases: [] };
  return state.model.resourceDetails[state.selectedResourceId] || { months: [], projects: [], phases: [] };
}

function renderSelectedResource() {
  const resource = selectedResource();
  const detail = selectedResourceDetail();
  if (!resource) {
    document.getElementById("selectedResourceName").textContent = "Nessuna risorsa";
    document.getElementById("selectedResourceMeta").textContent = "";
    document.getElementById("selectedResourceKpis").innerHTML = "";
    document.getElementById("resourceMonthChart").innerHTML = `<div class="empty">Seleziona una risorsa.</div>`;
    document.getElementById("resourceProjectTable").innerHTML = "";
    document.getElementById("resourcePhaseList").innerHTML = "";
    return;
  }

  document.getElementById("selectedResourceName").textContent = text(resource.ResourceName, resource.IdHResource);
  document.getElementById("selectedResourceMeta").textContent = `${resource.IdHResource} · ${text(resource.AreaDesc)} · ${text(resource.BusinessUnitDesc, "")}`;
  const kpis = [
    ["Ore cliente", hours(resource.CustomerProjectHours)],
    ["Utilizzo", pct(resource.UtilizationPct)],
    ["Residuo", hours(resource.ResidualHours)],
    ["Libero 90g", hours(resource.Next90Free)],
  ];
  document.getElementById("selectedResourceKpis").innerHTML = kpis
    .map(([label, value]) => `<div><span>${label}</span><strong>${value}</strong></div>`)
    .join("");

  renderResourceMonthChart(detail.months);
  renderResourceProjects(detail.projects);
  renderResourcePhases(detail.phases);
}

function renderResourceMonthChart(months) {
  const max = Math.max(
    1,
    ...months.map((row) => Math.max(n(row.WorkableHours), n(row.WorkedHours), n(row.CustomerProjectHours), n(row.ActualHours))),
  );
  document.getElementById("resourceMonthChart").innerHTML = months
    .map((row) => {
      const workable = (n(row.WorkableHours) / max) * 100;
      const worked = (n(row.WorkedHours) / max) * 100;
      const customer = (n(row.CustomerProjectHours) / max) * 100;
      const actual = (n(row.ActualHours) / max) * 100;
      return `
        <div class="resource-month" title="${row.Month}: lavorabili ${hours(row.WorkableHours)}, lavorate ${hours(row.WorkedHours)}, cliente ${hours(row.CustomerProjectHours)}, commesse ${hours(row.ActualHours)}">
          <div class="resource-month-bars">
            <div class="bar capacity" style="height:${workable}%"></div>
            <div class="bar worked" style="height:${worked}%"></div>
            <div class="bar customer" style="height:${customer}%"></div>
            <div class="bar actual" style="height:${actual}%"></div>
          </div>
          <span>${row.Month.slice(2)}</span>
          <strong>${formatNumber.format(n(row.UtilizationPct) * 100)}%</strong>
        </div>`;
    })
    .join("");
}

function renderResourceProjects(projects) {
  document.getElementById("resourceProjectTable").innerHTML = projects
    .map((row) => `
      <tr class="project-drill ${row.IdProject === state.selectedResourceProjectId ? "selected" : ""}" data-project-id="${row.IdProject}">
        <td><strong>${text(row.ProjectDesc, row.IdProject)}</strong><div class="muted">${row.IdProject}</div></td>
        <td>${text(row.CustomerName)}</td>
        <td class="numeric">${hours(row.ActualHours)}</td>
        <td class="numeric">${hours(row.ResidualHours)}</td>
        <td class="numeric">${text(row.LastTimeDate, "")}</td>
      </tr>`)
    .join("") || `<tr><td colspan="5" class="empty">Nessun progetto per la risorsa selezionata.</td></tr>`;

  document.querySelectorAll(".project-drill").forEach((row) => {
    row.addEventListener("click", () => {
      const projectId = row.dataset.projectId;
      state.selectedResourceProjectId = state.selectedResourceProjectId === projectId ? null : projectId;
      renderSelectedResource();
    });
  });
}

function renderResourcePhases(phases) {
  const rows = state.selectedResourceProjectId ? phases.filter((row) => row.IdProject === state.selectedResourceProjectId) : phases;
  document.getElementById("resourcePhaseList").innerHTML = rows.slice(0, 30)
    .map((row) => {
      const risk = n(row.OverrunHours) > 0;
      return `
        <div class="phase-item ${risk ? "risk" : ""}">
          <div>
            <strong>${text(row.PhaseHRDescImpromptu)}</strong>
            <span>${text(row.ProjectDesc, row.IdProject)} · ${text(row.CustomerName)}</span>
          </div>
          <div class="phase-metrics">
            <span>${text(row.StatusDescription)}</span>
            <strong>${hours(row.ResidualHours)}</strong>
          </div>
        </div>`;
    })
    .join("") || `<div class="empty">Nessuna fase aperta o fuori budget.</div>`;
}

function renderProjects() {
  const rows = filteredProjects().slice(0, 500);
  document.getElementById("projectTable").innerHTML = rows
    .map((row) => {
      const risk = n(row.BurnPct) > 1 || n(row.GrossMargin) < 0;
      return `
        <tr>
          <td><strong>${text(row.ProjectDesc, row.IdProject)}</strong><div class="muted">${row.IdProject}</div></td>
          <td>${text(row.CustomerName)}</td>
          <td>${text(row.ProjectManagerName)}</td>
          <td><span class="status ${row.ProjectStatusDesc === "Chiusa" ? "closed" : risk ? "risk" : ""}">${text(row.ProjectStatusDesc)}</span></td>
          <td class="numeric">${hours(row.ActualHours)}</td>
          <td class="numeric">${hours(row.ResidualHours)}</td>
          <td class="numeric">${formatCurrency.format(n(row.Revenue))}</td>
          <td class="numeric">${formatCurrency.format(n(row.GrossMargin))}</td>
        </tr>`;
    })
    .join("") || `<tr><td colspan="8" class="empty">Nessuna commessa trovata.</td></tr>`;
}

function renderGantt() {
  const rows = state.model.gantt.filter((row) => {
    const needle = state.search.toLowerCase();
    if (!needle) return true;
    return [row.IdProject, row.ProjectDesc, row.CustomerName, row.ResourceName, row.PhaseHRDescImpromptu].some((field) =>
      String(field || "").toLowerCase().includes(needle),
    );
  });
  if (!rows.length) {
    document.getElementById("ganttRows").innerHTML = `<div class="empty">Nessuna fase trovata.</div>`;
    return;
  }
  const dates = rows.flatMap((row) => [new Date(row.StartDate), new Date(row.EndDate)]).filter((date) => !Number.isNaN(date.valueOf()));
  const min = Math.min(...dates.map((date) => date.valueOf()));
  const max = Math.max(...dates.map((date) => date.valueOf()));
  const span = Math.max(1, max - min);
  document.getElementById("ganttRows").innerHTML = rows
    .slice(0, 180)
    .map((row) => {
      const start = new Date(row.StartDate).valueOf();
      const end = new Date(row.EndDate).valueOf();
      const left = Math.max(0, ((start - min) / span) * 100);
      const width = Math.max(1.5, ((end - start) / span) * 100);
      const risk = n(row.OverrunHours) > 0 || n(row.ProgressPct) > 0.95 && n(row.ResidualHours) > 0;
      return `
        <div class="gantt-row">
          <div class="gantt-label">
            <strong>${text(row.PhaseHRDescImpromptu)}</strong>
            <span>${row.IdProject} · ${text(row.ResourceName, row.IdHResource)} · ${hours(row.ResidualHours)}</span>
          </div>
          <div class="gantt-time" title="${row.StartDate} → ${row.EndDate}">
            <div class="gantt-bar ${risk ? "risk" : ""}" style="left:${left}%; width:${width}%">
              <div class="gantt-progress" style="width:${n(row.ProgressPct) * 100}%"></div>
            </div>
          </div>
        </div>`;
    })
    .join("");
}

function setView(view) {
  state.view = view;
  document.querySelectorAll(".tab").forEach((button) => button.classList.toggle("active", button.dataset.view === view));
  document.querySelectorAll(".view").forEach((node) => node.classList.remove("active"));
  document.getElementById(`${view}View`).classList.add("active");
}

document.querySelectorAll(".tab").forEach((button) => {
  button.addEventListener("click", () => setView(button.dataset.view));
});

document.getElementById("searchInput").addEventListener("input", (event) => {
  state.search = event.target.value;
  renderResources();
  renderProjects();
  renderGantt();
});

document.getElementById("areaFilter").addEventListener("change", (event) => {
  state.areaFilter = event.target.value;
  renderResources();
});

document.getElementById("activeFilter").addEventListener("change", (event) => {
  state.activeFilter = event.target.value;
  renderResources();
});

document.getElementById("reloadButton").addEventListener("click", () => {
  loadDashboard(true).catch((error) => setSync(false, error.message));
});

loadDashboard().catch((error) => setSync(false, error.message));

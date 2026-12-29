/* Raumklima: Temperatur, Feuchte, Taupunkt und Abstand zum Vorlauf je Raum. */
(async () => {
  const TYPE = "daikin-raumklima-card";
  /* Home Assistant tauscht beim Start die Verwaltung eigener Elemente aus. Wer
     sich vorher anmeldet, geht verloren und erscheint als Konfigurationsfehler. */
  await Promise.race([
    customElements.whenDefined("home-assistant"),
    new Promise((resolve) => setTimeout(resolve, 10000)),
  ]);
  if (customElements.get(TYPE)) return;

  const NAMES = { temperatur: "Temperatur", feuchte: "Feuchte", taupunkt: "Taupunkt" };
  const LEVELS = {
    good: { icon: "mdi:check-circle", text: "ausreichend" },
    warn: { icon: "mdi:alert", text: "knapp" },
    bad: { icon: "mdi:alert-octagon", text: "zu klein" },
    none: { icon: "mdi:help-circle-outline", text: "unbekannt" },
  };
  const esc = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
    );
  const num = (value, digits = 1) =>
    value === null || value === undefined
      ? "–"
      : value.toLocaleString("de-DE", { minimumFractionDigits: digits, maximumFractionDigits: digits });

  const STYLE = `
    :host { display:block; container-type:inline-size;
      --good:var(--success-color,#0aac23); --warn:var(--warning-color,#fbb315); --bad:var(--error-color,#dc3c3d);
      --muted:var(--secondary-text-color,#727272); --line:var(--divider-color,rgba(0,0,0,.12));
      color:var(--primary-text-color,#212121); }
    * { box-sizing:border-box; }
    .card { background:var(--ha-card-background,var(--card-background-color,#fff));
      -webkit-backdrop-filter:var(--ha-card-backdrop-filter,none); backdrop-filter:var(--ha-card-backdrop-filter,none);
      border-radius:var(--ha-card-border-radius,12px); border:var(--ha-card-border-width,1px) solid var(--ha-card-border-color,var(--line));
      box-shadow:var(--ha-card-box-shadow,none); padding:16px; }
    h2 { font-size:17px; line-height:1.3; font-weight:600; margin:0 0 12px; }
    .head { display:grid; grid-template-columns:auto minmax(0,1fr); gap:4px 12px; align-items:center; }
    .head > ha-icon { --mdc-icon-size:28px; color:var(--tone); }
    .head b { display:block; font-size:17px; line-height:1.3; font-weight:600; }
    .head span { display:block; font-size:14px; line-height:1.4; color:var(--muted); }
    .top { display:flex; flex-direction:column; gap:14px; }
    .facts { display:flex; flex-wrap:wrap; gap:8px 28px; }
    .facts button { text-align:left; }
    .facts small, .cols { font-size:13px; color:var(--muted); }
    .facts small { display:block; }
    .facts em { font-style:normal; font-size:20px; font-weight:500; }
    .miss { margin:12px 0 0; font-size:14px; line-height:1.4; color:var(--muted); display:flex; gap:8px; }
    .miss ha-icon { --mdc-icon-size:18px; flex:none; }
    .top + .floors, .miss + .floors { margin-top:16px; padding-top:16px; border-top:1px solid var(--line); }
    .floors { display:grid; gap:20px 32px; }
    h3 { font-size:15px; font-weight:600; margin:0 0 2px; }
    button { font:inherit; color:inherit; background:none; border:0; padding:0; cursor:pointer; -webkit-tap-highlight-color:transparent; }
    button:focus-visible { outline:2px solid var(--primary-color,#03a9f4); outline-offset:2px; border-radius:4px; }
    .room { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:4px 12px; align-items:center;
      padding:10px 0; border-bottom:1px solid var(--line); }
    .room:first-child { padding-top:0; }
    .room:last-child { border-bottom:0; padding-bottom:0; }
    .room > strong { font-size:16px; font-weight:500; overflow-wrap:anywhere; }
    .res { display:inline-flex; align-items:center; gap:5px; font-weight:500; font-variant-numeric:tabular-nums; white-space:nowrap; }
    .res ha-icon { --mdc-icon-size:18px; color:var(--tone); }
    .bar { grid-column:1 / -1; position:relative; height:8px; border-radius:4px;
      background:color-mix(in srgb,var(--tone) 22%,transparent); }
    .bar i { position:absolute; inset:0 auto 0 0; border-radius:4px; background:var(--tone); min-width:4px; }
    .bar u { position:absolute; top:-2px; bottom:-2px; width:2px; margin-left:-1px; background:var(--primary-text-color,#212121); opacity:.45; }
    .vals { grid-column:1 / -1; display:flex; flex-wrap:wrap; gap:2px 14px; font-size:14px; color:var(--muted); font-variant-numeric:tabular-nums; }
    .vals button { min-height:28px; }
    .vals b { font-weight:500; color:var(--primary-text-color,#212121); }
    .good { --tone:var(--good); } .warn { --tone:var(--warn); } .bad { --tone:var(--bad); } .none { --tone:var(--muted); }
    .legend { margin:14px 0 0; font-size:13px; line-height:1.4; color:var(--muted); }
    .empty { margin:0; line-height:1.5; color:var(--muted); }
    @container (min-width:640px) {
      .floors.many { grid-template-columns:1fr 1fr; }
      .top { flex-direction:row; align-items:center; justify-content:space-between; }
      .facts { flex:none; }
    }
  `;

  class RoomCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" }).innerHTML = `<style>${STYLE}</style><div class="card"></div>`;
      this._root = this.shadowRoot.querySelector(".card");
      this._config = {};
      this._root.addEventListener("click", (ev) => {
        const entityId = ev.target.closest("[data-entity]")?.dataset.entity;
        if (!entityId) return;
        this.dispatchEvent(
          new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId } })
        );
      });
    }
    setConfig(config) {
      this._config = config;
      this._render();
    }
    getCardSize() { return 6; }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
    static getStubConfig() { return {}; }
    static getConfigForm() {
      const labels = { titel: "Überschrift", etage: "Nur diese Etage", status: "Status anzeigen", raeume: "Räume anzeigen", legende: "Erklärung zum Balken" };
      return {
        schema: [
          { name: "titel", selector: { text: {} } },
          { name: "etage", selector: { text: {} } },
          { name: "status", default: true, selector: { boolean: {} } },
          { name: "raeume", default: true, selector: { boolean: {} } },
          { name: "legende", default: true, selector: { boolean: {} } },
        ],
        computeLabel: (field) => labels[field.name],
      };
    }
    set hass(hass) {
      const first = this._hass?.connection !== hass.connection;
      this._hass = hass;
      if (first) this._subscribe();
    }
    connectedCallback() { this._subscribe(); }
    disconnectedCallback() { this._unsubscribe(); }

    async _subscribe() {
      if (!this._hass || !this.isConnected) return;
      this._unsubscribe();
      const token = (this._token = {});
      try {
        const unsub = await this._hass.connection.subscribeMessage(
          (data) => {
            if (token !== this._token) return;
            this._data = data;
            this._error = null;
            this._render();
          },
          { type: "daikin_waermepumpe_addon/rooms" }
        );
        if (token === this._token) this._unsub = unsub;
        else unsub();
      } catch {
        if (token !== this._token) return;
        this._error = "Die Integration „Daikin Wärmepumpe Add-On“ antwortet nicht.";
        this._render();
        this._retry = setTimeout(() => this._subscribe(), 5000);
      }
    }
    _unsubscribe() {
      clearTimeout(this._retry);
      this._token = null;
      this._unsub?.()?.catch?.(() => {});
      this._unsub = null;
    }

    _level(reserve) {
      if (reserve === null) return "none";
      const { stop, start } = this._data;
      return reserve < stop ? "bad" : reserve < start ? "warn" : "good";
    }
    _status() {
      const d = this._data;
      let level = this._level(d.reserve);
      let title = {
        good: "Taupunktreserve ausreichend",
        warn: "Taupunktreserve knapp",
        bad: "Kondensationsgefahr",
        none: "Taupunkt nicht prüfbar",
      }[level];
      let text = d.reserve === null
        ? "Vorlauf oder Raumsensoren liefern keine Werte."
        : `Geringste Reserve ${num(d.reserve)} K, ${esc(d.room)}`;
      if (d.halted) {
        level = d.halted === "dew" ? "bad" : "none";
        title = "Kühlen gestoppt";
        text = d.halted === "dew"
          ? `Der Taupunkt war zu nah am Vorlauf. ${text}`
          : "Der Taupunkt war nicht prüfbar.";
      } else if (d.cooling) {
        text += d.guard ? ". Es wird gekühlt, der Wächter passt auf." : ". Es wird gekühlt, der Wächter ist aus.";
      }
      const fact = (label, value, entity) =>
        `<button ${entity ? `data-entity="${esc(entity)}"` : "disabled"}><small>${label}</small><em>${value}</em></button>`;
      return `<div class="top"><div class="head ${level}"><ha-icon icon="${LEVELS[level].icon}"></ha-icon><div><b>${title}</b><span>${text}</span></div></div>
        <div class="facts">${fact("Vorlauf", `${num(d.flow)} °C`, d.flow_entity)}${fact("Höchster Taupunkt", `${num(d.highest)} °C`, d.highest_entity)}</div></div>
        ${d.missing.length ? `<p class="miss"><ha-icon icon="mdi:access-point-off"></ha-icon><span>Keine Daten: ${esc(d.missing.join(", "))}</span></p>` : ""}`;
    }
    _room(room, scale) {
      const { stop, start, flow } = this._data;
      const { temperatur, feuchte, taupunkt } = room.values;
      const reserve = flow === null || taupunkt === null ? null : Math.round((flow - taupunkt) * 10) / 10;
      const level = this._level(reserve);
      const pos = (value) => Math.min(100, Math.max(0, (value / scale) * 100)).toFixed(1);
      const value = (key, text) => {
        const entity = room.entities[key];
        const label = key === "taupunkt" ? "Taupunkt " : "";
        return entity
          ? `<button data-entity="${esc(entity)}" aria-label="${NAMES[key]} ${text}">${label}<b>${text}</b></button>`
          : `<span>${label}<b>${text}</b></span>`;
      };
      const values = [];
      if (temperatur !== null || room.entities.temperatur) values.push(value("temperatur", `${num(temperatur)} °C`));
      if (feuchte !== null || room.entities.feuchte) values.push(value("feuchte", `${num(feuchte, 0)} %`));
      values.push(value("taupunkt", `${num(taupunkt)} °C`));
      return `<div class="room ${level}"><strong>${esc(room.name)}</strong>
        <span class="res" title="Taupunktreserve ${LEVELS[level].text}"><ha-icon icon="${LEVELS[level].icon}"></ha-icon>${reserve === null ? "–" : `${num(reserve)} K`}</span>
        <div class="bar" role="img" aria-label="Taupunktreserve ${reserve === null ? "unbekannt" : `${num(reserve)} Kelvin, ${LEVELS[level].text}`}">
          ${reserve === null ? "" : `<i style="width:${pos(reserve)}%"></i>`}<u style="left:${pos(stop)}%"></u><u style="left:${pos(start)}%"></u></div>
        <div class="vals">${values.join("")}</div></div>`;
    }
    _render() {
      const { titel, etage, status = true, raeume = true, legende = true } = this._config;
      const title = titel ? `<h2>${esc(titel)}</h2>` : "";
      if (this._error || !this._data) {
        this._root.innerHTML = `${title}<p class="empty">${this._error || "Wird geladen …"}</p>`;
        return;
      }
      const d = this._data;
      if (!d.rooms.length) {
        this._root.innerHTML = `${title}<p class="empty">Noch keine Räume angelegt. Das geht unter Einstellungen, Geräte &amp; Dienste, Daikin Wärmepumpe Add-On über das Zahnrad.</p>`;
        return;
      }
      const wanted = etage?.trim().toLowerCase();
      const rooms = d.rooms.filter((r) => !wanted || (r.floor || "").toLowerCase() === wanted);
      const floors = [...new Set(rooms.map((r) => r.floor))];
      // Darüber ist jede Reserve gleich sicher, der Balken bleibt voll
      const scale = Math.max(6, d.start * 3);
      const list = !raeume ? "" : rooms.length
        ? `<div class="floors ${floors.length > 1 ? "many" : ""}">${floors
            .map((floor) => `<section>${floor && !wanted ? `<h3>${esc(floor)}</h3>` : ""}${rooms
              .filter((r) => r.floor === floor)
              .map((r) => this._room(r, scale))
              .join("")}</section>`)
            .join("")}</div>
          ${legende ? `<p class="legend">Balken: Abstand des Vorlaufs zum Taupunkt. Unter dem ersten Strich (${num(d.stop)} K) stoppt das Kühlen, ab dem zweiten (${num(d.start)} K) ist es unkritisch.</p>` : ""}`
        : `<p class="empty">Auf dieser Etage gibt es keinen Raum.</p>`;
      this._root.innerHTML = title + (status ? this._status() : "") + list;
    }
  }
  customElements.define(TYPE, RoomCard);

  window.customCards = window.customCards || [];
  window.customCards.push({
    type: TYPE,
    name: "Raumklima (Daikin Wärmepumpe Add-On)",
    description: "Temperatur, Feuchte und Taupunktreserve aller Räume",
    preview: true,
  });
})();

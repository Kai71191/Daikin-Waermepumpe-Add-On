/* Karten fürs Dashboard: Raumklima, Warmwasser, Abtaudiagnose und Einstellungen. */
(async () => {
  const ROOMS = "daikin-raumklima-card";
  const WATER = "daikin-warmwasser-card";
  const DEFROST = "daikin-abtau-card";
  const FUNCTION = "daikin-funktion-card";
  /* Home Assistant tauscht beim Start die Verwaltung eigener Elemente aus. Wer
     sich vorher anmeldet, geht verloren und erscheint als Konfigurationsfehler. */
  await Promise.race([
    customElements.whenDefined("home-assistant"),
    new Promise((resolve) => setTimeout(resolve, 10000)),
  ]);
  if (customElements.get(ROOMS)) return;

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
      --blue:var(--primary-color,#257de0); --lila:color-mix(in srgb,#a855f7 65%,var(--primary-text-color,#212121)); --muted:var(--secondary-text-color,#727272); --line:var(--divider-color,rgba(0,0,0,.12));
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
    .plan { --tone:var(--blue); } .lila { --tone:var(--lila); }
    .conds { display:grid; gap:18px 32px; margin-top:18px; align-items:start; }
    .cond { --tone:var(--muted); display:grid; gap:6px; }
    .cond.ok { --tone:var(--good); }
    .line { display:flex; justify-content:space-between; align-items:center; gap:4px 12px; }
    .line strong { font-size:16px; font-weight:500; }
    .line button { font-size:18px; font-weight:500; font-variant-numeric:tabular-nums; }
    .sub { flex-wrap:wrap; font-size:14px; color:var(--muted); }
    .sub button { font-size:inherit; font-weight:inherit; color:var(--primary-text-color,#212121); }
    .state { display:inline-flex; align-items:center; gap:5px; color:var(--primary-text-color,#212121); }
    .state ha-icon { --mdc-icon-size:18px; color:var(--tone); }
    .cond .bar { grid-column:auto; }
    .legend2 { display:flex; flex-wrap:wrap; gap:4px 16px; margin:16px 0 4px; font-size:13px; color:var(--muted); }
    .legend2 span { display:inline-flex; align-items:center; gap:6px; }
    .legend2 i { width:16px; height:0; border-top:2px solid var(--blue); }
    .legend2 .k2 { border-top:2px dashed var(--muted); }
    .legend2 .k3 { height:12px; border:0; border-radius:3px; background:color-mix(in srgb,var(--good) 20%,transparent); }
    .plot { position:relative; touch-action:pan-y; }
    svg { display:block; overflow:visible; }
    svg text { font-size:12px; fill:var(--muted); }
    svg .strong { fill:var(--primary-text-color,#212121); font-weight:600; }
    svg .grid { stroke:var(--line); }
    svg .zone { fill:var(--good); stroke:none; opacity:.16; }
    svg .fore, svg .meas { fill:none; stroke-width:2; stroke-linejoin:round; stroke-linecap:round; }
    svg .fore { stroke:var(--muted); stroke-dasharray:5 5; }
    svg .meas { stroke:var(--blue); }
    svg .plan { stroke:var(--muted); stroke-dasharray:2 3; }
    svg .sun { stroke:var(--warn); stroke-width:2; }
    svg .ring { fill:var(--ha-card-background,var(--card-background-color,#fff)); stroke:var(--primary-text-color,#212121); stroke-width:2; }
    svg .dot { fill:var(--blue); stroke:var(--ha-card-background,var(--card-background-color,#fff)); stroke-width:2; }
    svg .start { stroke:var(--good); stroke-width:2; }
    svg .cross { stroke:var(--muted); }
    svg [hidden] { display:none; }
    .tip { position:absolute; top:22px; pointer-events:none; padding:6px 10px; border-radius:8px; font-size:13px; line-height:1.4;
      background:var(--primary-text-color,#212121); color:var(--card-background-color,#fff); white-space:nowrap; }
    .tip[hidden] { display:none; }
    .tip b, .tip span { display:block; }
    .legend2 .k4, .legend2 .k5 { width:10px; height:10px; border:0; border-radius:50%; background:var(--tone); }
    .legend2 .k5 { background:var(--blue); }
    .legend2 .k6 { width:10px; height:10px; box-sizing:border-box; border:2px solid var(--blue); border-radius:50%; }
    svg .area { stroke:none; fill:var(--tone); opacity:.1; }
    svg .area.on { opacity:.38; }
    svg .edge { fill:none; stroke:var(--tone); stroke-width:2; stroke-linejoin:round; }
    svg .axis { stroke:var(--muted); opacity:.6; }
    svg .name { font-size:13px; }
    svg .name.on { fill:var(--primary-text-color,#212121); font-weight:600; }
    svg .guide { stroke:var(--primary-text-color,#212121); opacity:.45; stroke-dasharray:2 3; }
    svg .event { fill:var(--blue); stroke:var(--ha-card-background,var(--card-background-color,#fff)); stroke-width:1.5; }
    svg .event.odd { fill:var(--ha-card-background,var(--card-background-color,#fff)); stroke:var(--blue); stroke-width:2; }
    svg line.te { stroke:var(--primary-text-color,#212121); stroke-width:1.5; }
    svg circle.te { fill:var(--ha-card-background,var(--card-background-color,#fff)); stroke:var(--primary-text-color,#212121); stroke-width:2; }
    svg .event.lila { fill:var(--lila); }
    svg .event.picked { stroke:var(--primary-text-color,#212121); stroke-width:2; }
    svg .here { fill:var(--tone); stroke:var(--primary-text-color,#212121); stroke-width:2; stroke-dasharray:none; }
    svg .here.out { fill:var(--ha-card-background,var(--card-background-color,#fff)); stroke:var(--tone); stroke-width:3; }
    .tip { z-index:1; }
    .runs { width:100%; margin-top:18px; border-collapse:collapse; font-size:14px; font-variant-numeric:tabular-nums; }
    .runs caption { text-align:left; font-size:15px; font-weight:600; padding-bottom:4px; }
    .runs th { font-size:13px; font-weight:400; color:var(--muted); }
    .runs th, .runs td { text-align:right; padding:6px 0 6px 10px; border-bottom:1px solid var(--line); white-space:nowrap; }
    .runs th:first-child, .runs td:first-child { text-align:left; padding-left:0; }
    .runs tr:last-child td { border-bottom:0; }
    .runs i { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; background:var(--tone); }
    .runs .cam { margin-left:8px; color:var(--muted); vertical-align:middle; }
    .runs .cam ha-icon { --mdc-icon-size:18px; display:block; }
    .pics { margin-top:18px; }
    .shots { display:flex; gap:10px; overflow-x:auto; margin:8px -16px 0; padding:2px 16px 6px; }
    .shots button { flex:none; width:116px; text-align:left; font-size:12px; color:var(--muted); font-variant-numeric:tabular-nums; }
    .shots div, .shots img { display:block; width:116px; height:74px; border-radius:8px; }
    .shots div { background:var(--line); margin-bottom:4px; }
    .shots img { object-fit:cover; }
    dialog { width:min(96vw,1200px); max-width:none; max-height:none; margin:auto; padding:0; border:0; border-radius:12px; overflow:hidden; background:#111; color:#fff; }
    dialog::backdrop { background:rgba(0,0,0,.8); }
    dialog .pic { display:grid; place-items:center; min-height:200px; }
    dialog img { display:block; max-width:100%; max-height:calc(100dvh - 120px); }
    dialog nav { display:flex; align-items:center; gap:4px; padding:8px; }
    dialog nav span { flex:1; text-align:center; font-size:14px; line-height:1.35; }
    dialog nav button { width:44px; height:44px; display:grid; place-items:center; }
    dialog nav button:disabled { opacity:.3; cursor:default; }
    .legend { margin:14px 0 0; font-size:13px; line-height:1.4; color:var(--muted); }
    .empty { margin:0; line-height:1.5; color:var(--muted); }
    @container (min-width:640px) {
      .floors.many { grid-template-columns:1fr 1fr; }
      .top { flex-direction:row; align-items:center; justify-content:space-between; }
      .facts { flex:none; }
      .conds { grid-template-columns:1fr 1fr; }
    }
  `;

  /* Gemeinsames: Daten abonnieren, Werte antippen, Fehler anzeigen. */
  class BaseCard extends HTMLElement {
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
    static form(labels, texts) {
      return {
        schema: Object.keys(labels).map((name) =>
          texts.includes(name) ? { name, selector: { text: {} } } : { name, default: true, selector: { boolean: {} } }
        ),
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
          { type: `daikin_waermepumpe_addon/${this.feed}` }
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
    _title() { return this._config.titel ? `<h2>${esc(this._config.titel)}</h2>` : ""; }
    /* true, solange es noch nichts zu zeigen gibt */
    _waiting() {
      if (!this._error && this._data) return false;
      this._root.innerHTML = `${this._title()}<p class="empty">${this._error || "Wird geladen …"}</p>`;
      return true;
    }
  }

  class RoomCard extends BaseCard {
    get feed() { return "rooms"; }
    static getConfigForm() {
      return BaseCard.form(
        { titel: "Überschrift", etage: "Nur diese Etage", status: "Status anzeigen", raeume: "Räume anzeigen", legende: "Erklärung zum Balken" },
        ["titel", "etage"]
      );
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
      const { etage, status = true, raeume = true, legende = true } = this._config;
      if (this._waiting()) return;
      const title = this._title();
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

  /* Warmwasser: Was fehlt noch zum Nachladen, und wie verläuft der Tag? */
  const HEIGHT = 190;
  const PAD = { left: 34, right: 10, top: 24, bottom: 24 };
  const clock = (ms, zone) =>
    new Date(ms).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit", timeZone: zone });
  const ms = (iso) => new Date(iso).getTime();

  /* Karte mit Diagramm: Breite beobachten, Werte unter dem Zeiger zeigen. */
  class ChartCard extends BaseCard {
    constructor() {
      super();
      this._size = new ResizeObserver(() => {
        const width = this._root.clientWidth;
        if (width && width !== this._width) {
          this._width = width;
          this._render();
        }
      });
      for (const type of ["pointermove", "pointerdown"]) this._root.addEventListener(type, (ev) => this._hover(ev));
      this._root.addEventListener("pointerleave", (ev) => this._leave(ev));
    }
    connectedCallback() {
      super.connectedCallback();
      this._size.observe(this._root);
    }
    disconnectedCallback() {
      super.disconnectedCallback();
      this._size.disconnect();
    }
    get _zone() { return this._hass?.config?.time_zone; }
  }

  class WaterCard extends ChartCard {
    get feed() { return "water"; }
    static getConfigForm() {
      return BaseCard.form({ titel: "Überschrift", verlauf: "Tagesverlauf anzeigen", werte: "Bedingungen anzeigen" }, ["titel"]);
    }
    connectedCallback() {
      super.connectedCallback();
      this._timer = setInterval(() => this._history(), 300000);
    }
    disconnectedCallback() {
      super.disconnectedCallback();
      clearInterval(this._timer);
    }

    /* Der gemessene Verlauf kommt aus der vorhandenen Aufzeichnung. */
    async _history() {
      const eid = this._data?.outside_entity;
      if (!eid || this._config.verlauf === false) return;
      const day = this._data.day_start;
      try {
        const result = await this._hass.callWS({
          type: "history/history_during_period", start_time: day, end_time: new Date().toISOString(),
          entity_ids: [eid], minimal_response: true, no_attributes: true, significant_changes_only: false,
        });
        const points = [];
        for (const { s, lu, lc } of result[eid] || []) {
          const value = parseFloat(s);
          const at = Math.max((lu ?? lc) * 1000, ms(day));
          // Ein Punkt je fünf Minuten reicht für die Kurve
          if (Number.isFinite(value) && (!points.length || at - points[points.length - 1][0] >= 300000)) points.push([at, value]);
        }
        this._measured = { day, points };
        this._render();
      } catch {
        this._measured = { day, points: [] };
      }
    }

    _headline() {
      const d = this._data;
      const at = d.at && clock(ms(d.at), this._zone);
      const done = d.result && clock(ms(d.result.at), this._zone);
      if (!d.enabled) return ["none", "mdi:water-boiler-off", "Nachladen ist ausgeschaltet", ""];
      const texts = {
        started: ["good", "mdi:check-circle", `Nachgeladen um ${done}`, d.pv ? "Die Wärmepumpe wurde zur PV-Spitze gestartet." : "Die Wärmepumpe wurde zum wärmsten Zeitpunkt gestartet."],
        early: ["good", "mdi:check-circle", `Vorzeitig nachgeladen um ${done}`, `Es war schon so warm wie für ${at} vorhergesagt.`],
        warm: ["none", "mdi:check-circle", "Heute nicht nötig", `Um ${done} war das Wasser noch warm genug.`],
        cold: ["none", "mdi:snowflake", "Heute nicht nachgeladen", "Draußen blieb es kälter als erwartet."],
        outdoor: ["warn", "mdi:timer-sand", "Wartet, draußen noch zu kalt", `Geplant war ${at}.`],
        standby: ["warn", "mdi:power-standby", "Wartet auf die Wärmepumpe", "Sie ist wegen Taktens in Bereitschaft."],
        heater: ["warn", "mdi:heating-coil", "Heizstab läuft", "Reicht er nicht, übernimmt die Wärmepumpe."],
        season: ["none", "mdi:heating-coil", "Heizstab-Zeitraum", "Die Wärmepumpe lädt jetzt nicht nach."],
        sensor: ["warn", "mdi:alert", "Ein Messwert fehlt", "Geprüft wird, sobald er wieder da ist."],
        failed: ["bad", "mdi:alert-octagon", "Start fehlgeschlagen", "Es wird jede Minute neu versucht."],
        missed: ["none", "mdi:clock-alert-outline", "Heute verpasst", "Home Assistant war zur geplanten Zeit nicht bereit."],
      };
      if (d.result && (d.done || Date.now() >= ms(d.at))) return texts[d.result.code] || texts.sensor;
      if (!at) return ["none", "mdi:weather-cloudy-clock", "Noch keine Vorhersage", ""];
      if (d.pv) return ["plan", "mdi:white-balance-sunny", `Geplant um ${at}`, this._peakText()];
      return ["plan", "mdi:clock-outline", `Geplant um ${at}`,
        [d.early && d.outside_entity ? `Oder früher, sobald es draußen ${num(d.expected)} °C sind.` : "Dann ist es heute am wärmsten.", this._peakText()].filter(Boolean).join(" ")];
    }

    /* Warum zur PV-Spitze geladen wird oder warum nicht */
    _peakText() {
      const d = this._data;
      if (!d.pv_enabled) return "";
      if (!d.pv_at) return "Für heute fehlt die PV-Prognose.";
      const peak = clock(ms(d.pv_at), this._zone);
      const gap = d.pv_expected === null || d.warm_expected === null ? null : Math.round((d.warm_expected - d.pv_expected) * 10) / 10;
      if (d.pv) {
        if (gap === null) return "Dann liefert die PV am meisten.";
        return gap > 0 ? `Dann liefert die PV am meisten. Um ${clock(ms(d.warm_at), this._zone)} wäre es nur ${num(gap)} K wärmer.` : "Dann liefert die PV am meisten, und wärmer wird es nicht.";
      }
      if (ms(d.pv_at) < ms(d.from) || ms(d.pv_at) >= ms(d.to)) return `Die PV-Spitze um ${peak} liegt außerhalb der Ladezeit.`;
      if (gap !== null && gap > d.pv_colder) return `Zur PV-Spitze um ${peak} ist es ${num(gap)} K kälter.`;
      return "";
    }

    _condition({ name, value, entity, ok, text, fill, tick, note }) {
      return `<div class="cond ${ok === null ? "none" : ok ? "ok" : "open"}">
        <div class="line"><strong>${name}</strong><button data-entity="${esc(entity)}">${num(value)} °C</button></div>
        <div class="bar" role="img" aria-label="${name}: ${num(value)} °C, ${text}"><i style="width:${fill}%"></i><u style="left:${tick}%"></u></div>
        <div class="line sub"><span class="state"><ha-icon icon="${ok ? "mdi:check-circle" : "mdi:circle-outline"}"></ha-icon>${text}</span><span>${note}</span></div></div>`;
    }
    _conditions() {
      const d = this._data;
      const pos = (value, low, high) => Math.min(100, Math.max(0, ((value - low) / (high - low)) * 100)).toFixed(1);
      const rows = [];
      if (d.current !== null && d.target !== null) {
        const gap = Math.round((d.target - d.current) * 10) / 10;
        const low = d.limit - 12;
        rows.push(this._condition({
          name: "Warmwasser", value: d.current, entity: d.current_entity, ok: d.current <= d.limit,
          text: d.current <= d.limit ? `${num(gap)} K unter Soll` : "Warm genug",
          fill: pos(d.current, low, d.target), tick: pos(d.limit, low, d.target),
          note: `Grenze ${num(d.limit)} °C, Soll ${num(d.target)} °C`,
        }));
      }
      if (d.outside !== null && d.expected !== null) {
        // Vor der geplanten Zeit zählt der volle Vorhersagewert, danach der Abgleich
        const later = d.expected - (d.compare ? d.tolerance : 0);
        const before = !d.done && Date.now() < ms(d.at);
        const need = before && d.early ? d.expected : later;
        const low = later - 8;
        const at = clock(ms(d.at), this._zone);
        rows.push(this._condition({
          name: "Außentemperatur", value: d.outside, entity: d.outside_entity, ok: d.outside >= need,
          text: d.outside >= d.expected ? "So warm wie erwartet"
            : d.outside >= later ? (before ? `Reicht ab ${at}` : "Warm genug")
            : `Noch ${num(need - d.outside)} K zu kalt`,
          fill: pos(d.outside, low, d.expected + 1), tick: pos(need, low, d.expected + 1),
          note: `Erwartet ${num(d.expected)} °C${d.compare ? `, Abgleich ± ${num(d.tolerance)} K` : ""}`,
        }));
      }
      return rows.length ? `<div class="conds">${rows.join("")}</div>` : "";
    }

    _chart() {
      const d = this._data;
      const curve = d.curve.map(([at, value]) => [ms(at), value]);
      const now = Date.now();
      const measured = this._measured?.day === d.day_start ? [...this._measured.points] : [];
      if (d.outside !== null && now < ms(d.day_end)) measured.push([now, d.outside]);
      const values = [...curve, ...measured].map((p) => p[1]);
      if ((curve.length < 2 && measured.length < 2) || !this._width) return "";
      const need = d.expected === null ? null : d.expected - (d.compare ? d.tolerance : 0);
      if (need !== null) values.push(need);
      const span = Math.max(...values) - Math.min(...values);
      const step = [1, 2, 5, 10].find((s) => span / s <= 4) || 10;
      const low = Math.floor((Math.min(...values) - step * 0.2) / step) * step;
      const high = Math.ceil((Math.max(...values) + step * 0.2) / step) * step;
      const W = this._width - 32;
      const [t0, t1] = [ms(d.day_start), ms(d.day_end)];
      const x = (t) => PAD.left + ((t - t0) / (t1 - t0)) * (W - PAD.left - PAD.right);
      const y = (v) => PAD.top + ((high - v) / (high - low)) * (HEIGHT - PAD.top - PAD.bottom);
      const path = (points) => points.map(([t, v], i) => `${i ? "L" : "M"}${x(t).toFixed(1)} ${y(v).toFixed(1)}`).join("");
      this._scale = { x, y, t0, t1, W, curve, measured };
      const grid = [];
      for (let v = low; v <= high; v += step)
        grid.push(`<line class="grid" x1="${PAD.left}" x2="${W - PAD.right}" y1="${y(v)}" y2="${y(v)}"/><text x="${PAD.left - 6}" y="${y(v) + 4}" text-anchor="end">${v}°</text>`);
      const planned = d.at && d.expected !== null ? ms(d.at) : null;
      const hours = [0, 6, 12, 18, 24].map((h) => [t0 + ((t1 - t0) * h) / 24, h])
        .filter(([t]) => planned === null || Math.abs(x(t) - x(planned)) > 44)
        .map(([t, h]) => `<text x="${x(t)}" y="${HEIGHT - 6}" text-anchor="${h === 0 ? "start" : h === 24 ? "end" : "middle"}">${h}</text>`);
      const [from, to] = [ms(d.from), ms(d.to)];
// Vor der geplanten Zeit muss der Vorhersagewert erreicht sein, danach reicht der Abgleich
      const top = PAD.top - 8;
      const edge = planned === null ? 0 : x(Math.min(Math.max(planned, from), to));
      const zone = planned === null ? "" : `<path class="zone" d="M${d.early ? `${x(from)} ${top}V${y(d.expected)}H${edge}` : `${edge} ${top}`}V${y(need)}H${x(to)}V${top}Z"/>`;
      const plan = planned === null ? "" : `<line class="plan" x1="${x(planned)}" x2="${x(planned)}" y1="${y(d.expected)}" y2="${HEIGHT - PAD.bottom}"/>
        <circle class="ring" cx="${x(planned)}" cy="${y(d.expected)}" r="5"/><text class="strong" x="${x(planned)}" y="${HEIGHT - 6}" text-anchor="middle">${clock(planned, this._zone)}</text>`;
      const sun = d.pv_enabled && d.pv_at ? ms(d.pv_at) : null;
      const started = d.result && ["started", "early"].includes(d.result.code) ? ms(d.result.at) : null;
      const start = started === null ? "" : `<line class="start" x1="${x(started)}" x2="${x(started)}" y1="${PAD.top - 8}" y2="${HEIGHT - PAD.bottom}"/>
        <text class="strong" x="${x(started)}" y="${PAD.top - 13}" text-anchor="middle">Start ${clock(started, this._zone)}</text>`;
      // Liegt der Start daneben, hat seine Beschriftung Vorrang
      const peak = sun === null ? "" : `<line class="sun" x1="${x(sun)}" x2="${x(sun)}" y1="${PAD.top - 8}" y2="${HEIGHT - PAD.bottom}"/>
        ${started !== null && Math.abs(x(started) - x(sun)) < 70 ? "" : `<text x="${x(sun)}" y="${PAD.top - 13}" text-anchor="middle">PV-Spitze ${clock(sun, this._zone)}</text>`}`;
      const last = measured[measured.length - 1];
      const dot = last ? `<circle class="dot" cx="${x(last[0])}" cy="${y(last[1])}" r="4.5"/>` : "";
      return `<div class="legend2"><span><i class="k1"></i>Gemessen</span><span><i class="k2"></i>Vorhersage</span>${need === null ? "" : `<span><i class="k3"></i>Warm genug zum Nachladen</span>`}</div>
        <div class="plot"><svg width="${W}" height="${HEIGHT}" role="img" aria-label="Außentemperatur heute: gemessen ${num(d.outside)} °C, erwartet ${num(d.expected)} °C">
        ${zone}${grid.join("")}${hours.join("")}${peak}${plan}${curve.length > 1 ? `<path class="fore" d="${path(curve)}"/>` : ""}${measured.length > 1 ? `<path class="meas" d="${path(measured)}"/>` : ""}${start}${dot}
        <line class="cross" y1="${PAD.top - 8}" y2="${HEIGHT - PAD.bottom}" hidden/></svg><div class="tip" hidden></div></div>`;
    }
    _hover(ev) {
      const svg = this._root.querySelector("svg");
      if (!svg || !this._scale || !ev.target.closest(".plot")) return this._leave();
      const { x, t0, t1, W, curve, measured } = this._scale;
      const px = Math.min(W - PAD.right, Math.max(PAD.left, ev.clientX - svg.getBoundingClientRect().left));
      const t = t0 + ((px - PAD.left) / (W - PAD.left - PAD.right)) * (t1 - t0);
      const near = (points, max) => {
        const best = points.reduce((a, b) => (!a || Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a), null);
        return best && Math.abs(best[0] - t) <= max ? best[1] : null;
      };
      const seen = near(measured, 1800000);
      const fore = near(curve, 3600000);
      const cross = svg.querySelector(".cross");
      cross.removeAttribute("hidden");
      cross.setAttribute("x1", px);
      cross.setAttribute("x2", px);
      const tip = this._root.querySelector(".tip");
      tip.hidden = false;
      tip.innerHTML = `<b>${clock(t, this._zone)}</b>${seen === null ? "" : `<span>Gemessen ${num(seen)} °C</span>`}${fore === null ? "" : `<span>Vorhersage ${num(fore)} °C</span>`}`;
      const width = tip.offsetWidth;
      tip.style.left = `${px + 12 + width > W ? px - 12 - width : px + 12}px`;
    }
    _leave() {
      this._root.querySelector(".cross")?.setAttribute("hidden", "");
      const tip = this._root.querySelector(".tip");
      if (tip) tip.hidden = true;
    }

    _render() {
      if (this._waiting()) return;
      const d = this._data;
      if (!d.ready) {
        this._root.innerHTML = `${this._title()}<p class="empty">Warmwasser ist noch nicht eingerichtet. Das geht über das Zahnrad der Integration.</p>`;
        return;
      }
      if (this._measured?.day !== d.day_start) {
        this._measured = { day: d.day_start, points: [] };
        this._history();
      }
      const [level, icon, title, text] = this._headline();
      const { verlauf = true, werte = true } = this._config;
      this._root.innerHTML = `${this._title()}<div class="head ${level}"><ha-icon icon="${icon}"></ha-icon><div><b>${title}</b>${text ? `<span>${text}</span>` : ""}</div></div>
        ${verlauf ? this._chart() : ""}${werte ? this._conditions() : ""}`;
    }
  }

  /* Abtaudiagnose: Wo steht die Wärmepumpe im Diagramm, und wo wurde abgetaut? */
  const TA = [-20, 10];
  const TB = [-30, 5];
  const ZONES = {
    free: { level: "good", icon: "mdi:check-circle", name: "Kein Abtauen" },
    timed: { level: "warn", icon: "mdi:timer-sand", name: "Abtauen nach 2 Stunden" },
    now: { level: "bad", icon: "mdi:snowflake-alert", name: "Abtauen angefordert" },
  };
  const CAUSES = { cold: "Temperatur", time: "Zeitgrenze", runtime: "Ölrückführung (vermutet)", early: "zu früh laut Handbuch", warm: "zu warm laut Handbuch" };
  const odd = (event) => event.cause === "early" || event.cause === "warm";
  // Manche Außengeräte messen Te beim Heizen nicht, dann bleibt es überall weg
  const hasTe = (d) => d.te !== null || d.events.some((event) => event.te !== null);
  const hours = (minutes) => `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")} h`;
  const length = (minutes) => minutes < 60 ? `${minutes} min` : `${Math.floor(minutes / 60)} h${minutes % 60 ? ` ${minutes % 60} min` : ""}`;
  const clamp = (value, [low, high]) => Math.min(high, Math.max(low, value));

  class DefrostCard extends ChartCard {
    get feed() { return "defrost"; }
    constructor() {
      super();
      // Adressen der geladenen Bilder, damit sie beim Neuzeichnen nicht flackern
      this._shots = new Map();
      // Außerhalb der Karte, weil diese bei jedem neuen Wert neu gezeichnet wird
      this._view = document.createElement("dialog");
      this._view.innerHTML = `<div class="pic"></div><nav><button data-step="1" aria-label="Älteres Bild"><ha-icon icon="mdi:chevron-left"></ha-icon></button><span></span><button data-step="-1" aria-label="Neueres Bild"><ha-icon icon="mdi:chevron-right"></ha-icon></button><button data-close aria-label="Schließen"><ha-icon icon="mdi:close"></ha-icon></button></nav>`;
      this.shadowRoot.append(this._view);
      this._root.addEventListener("click", (ev) => {
        const name = ev.target.closest("[data-picture]")?.dataset.picture;
        if (name) this._open(name);
      });
      this._view.addEventListener("click", (ev) => {
        const step = ev.target.closest("[data-step]")?.dataset.step;
        if (step) this._step(Number(step));
        else if (ev.target === this._view || ev.target.closest("[data-close]")) this._view.close();
      });
      this._view.addEventListener("keydown", (ev) => {
        if (ev.key === "ArrowLeft") this._step(1);
        if (ev.key === "ArrowRight") this._step(-1);
      });
    }

    /* Die Bilder gibt es nur mit Anmeldung, deshalb nicht einfach als Adresse. */
    async _load(name, small) {
      const key = `${name}${small ? "?klein" : ""}`;
      if (!this._shots.has(key)) {
        const loading = this._hass.fetchWithAuth(`/api/daikin_waermepumpe_addon/abtaubild/${key}`)
          .then(async (response) => {
            if (!response.ok) throw new Error(response.status);
            const url = URL.createObjectURL(await response.blob());
            this._shots.set(key, { url });
            return url;
          })
          .catch(() => {
            // Beim nächsten Zeichnen noch einmal versuchen
            this._shots.delete(key);
            return null;
          });
        this._shots.set(key, { loading });
      }
      const { url, loading } = this._shots.get(key);
      return url ?? loading;
    }
    async _open(name) {
      const { pictures, events } = this._data;
      const index = pictures.findIndex((p) => p.name === name);
      const picture = pictures[index];
      if (!picture) return;
      this._opened = name;
      const event = events.find((e) => e.picture === name);
      const facts = picture.test ? "Testbild" : event
        ? [`Ta ${num(event.ta)} °C, Tb ${num(event.tb)} °C`, event.cause ? CAUSES[event.cause] : ""].filter(Boolean).join("<br>") : "";
      this._view.querySelector("span").innerHTML = `<b>${this._day(picture.at)}, ${clock(ms(picture.at), this._zone)}</b>${facts ? `<br>${facts}` : ""}`;
      this._view.querySelector('[data-step="1"]').disabled = index === pictures.length - 1;
      this._view.querySelector('[data-step="-1"]').disabled = index === 0;
      const frame = this._view.querySelector(".pic");
      frame.textContent = "Wird geladen …";
      if (!this._view.open) this._view.showModal();
      const url = await this._load(name, false);
      if (this._opened !== name) return;
      if (url) frame.innerHTML = `<img src="${url}" alt="Abtaubild">`;
      else frame.textContent = "Das Bild lässt sich nicht laden.";
    }
    _step(by) {
      const names = this._data.pictures.map((p) => p.name);
      const next = names[names.indexOf(this._opened) + by];
      if (next) this._open(next);
    }
    _pictures() {
      const { pictures } = this._data;
      if (!pictures.length) return "";
      return `<div class="pics"><h3>Bilder</h3><div class="shots">${pictures.map(({ name, at, test }) => {
        const url = this._shots.get(`${name}?klein`)?.url;
        const label = `${this._day(at)}, ${clock(ms(at), this._zone)}`;
        return `<button data-picture="${esc(name)}" aria-label="Bild von ${label} ansehen"><div data-shot="${esc(name)}">${url ? `<img src="${url}" alt="">` : ""}</div>${label}${test ? "<br>Testbild" : ""}</button>`;
      }).join("")}</div></div>`;
    }
    _loadShots() {
      const names = new Set(this._data.pictures.map((p) => p.name));
      for (const [key, { url }] of this._shots) {
        const name = key.split("?")[0];
        if (names.has(name) || name === this._opened) continue;
        if (url) URL.revokeObjectURL(url);
        this._shots.delete(key);
      }
      for (const { dataset: { shot } } of this._root.querySelectorAll("[data-shot]:empty"))
        this._load(shot, true).then((url) => {
          const frame = [...this._root.querySelectorAll("[data-shot]:empty")].find((el) => el.dataset.shot === shot);
          if (url && frame) frame.innerHTML = `<img src="${url}" alt="">`;
        });
    }
    static getConfigForm() {
      return BaseCard.form({ titel: "Überschrift", diagramm: "Diagramm anzeigen", werte: "Messwerte anzeigen", liste: "Letzte Abtauvorgänge anzeigen", bilder: "Abtaubilder anzeigen" }, ["titel"]);
    }

    _headline() {
      const d = this._data;
      if (!d.enabled) return ["none", "mdi:snowflake-off", "Abtaudiagnose ist ausgeschaltet", ""];
      if (d.active) {
        const last = d.events[d.events.length - 1];
        return ["plan", "mdi:snowflake-melt", "Taut gerade ab", last && !last.end ? `Seit ${clock(ms(last.at), this._zone)} Uhr, höchstens 10 Minuten lang.` : ""];
      }
      if (!d.zone) return ["none", "mdi:help-circle-outline", "Ein Messwert fehlt", "Außenluft oder Wärmetauscher liefern keinen Wert."];
      const { level, icon, name } = ZONES[d.zone];
      const { run, min_run: min, max_run: max } = d;
      let text;
      if (d.zone === "free") text = d.te_zone && d.te_zone !== "free" ? `Der Wärmetauscher ist warm genug, Te liegt aber im Bereich „${ZONES[d.te_zone].name}“.` : "Der Wärmetauscher ist warm genug.";
      else if (d.zone === "timed")
        text = run === null ? "Gezählt wird die Laufzeit des Verdichters seit dem letzten Abtauen."
          : run < max ? `Spätestens in ${length(max - run)} Laufzeit ist es so weit.` : "Die Zeit ist um, Abtauen ist fällig.";
      else
        text = run === null ? `Der Wärmetauscher ist kalt genug. Abgetaut wird frühestens nach ${min} Minuten Laufzeit.`
          : run < min ? `Der Wärmetauscher ist kalt genug, frühestens in ${length(min - run)} Laufzeit geht es los.` : `Der Wärmetauscher ist kalt genug, und die ${min} Minuten Laufzeit sind um.`;
      return [level, icon, name, d.running === false ? "Der Verdichter steht gerade." : text];
    }

    _chart() {
      const d = this._data;
      if (!this._width) return "";
      const W = this._width - 32;
      const H = Math.round(Math.min(420, Math.max(270, W * 0.72)));
      const pad = { left: 32, right: 8, top: 24, bottom: 38 };
      const x = (v) => pad.left + ((v - TA[0]) / (TA[1] - TA[0])) * (W - pad.left - pad.right);
      const y = (v) => pad.top + ((TB[1] - v) / (TB[1] - TB[0])) * (H - pad.top - pad.bottom);
      const at = ([a, b]) => `${x(a).toFixed(1)} ${y(b).toFixed(1)}`;
      const line = (points) => points.map(at).join("L");
      const [left, right, top, bottom] = [x(TA[0]), x(TA[1]), y(TB[1]), y(TB[0])];
      const back = (points) => [...points].reverse();
      const areas = {
        free: `M${left} ${top}H${right}V${y(d.upper[d.upper.length - 1][1])}L${line(back(d.upper))}Z`,
        timed: `M${line(d.upper)}L${line(back(d.lower))}Z`,
        now: `M${line(d.lower)}V${bottom}H${left}Z`,
      };
      const shown = d.enabled && !d.active ? d.zone : null;
      const zones = Object.entries(areas)
        .map(([zone, path]) => `<path class="area ${ZONES[zone].level} ${zone === shown ? "on" : ""}" d="${path}"/>`).join("");
      const edges = `<path class="edge warn" d="M${line(d.upper)}"/><path class="edge bad" d="M${line(d.lower)}"/>`;
      const grid = [];
      for (let v = TA[0]; v <= TA[1]; v += 5)
        grid.push(`<line class="${v ? "grid" : "axis"}" x1="${x(v)}" x2="${x(v)}" y1="${top}" y2="${bottom}"/><text x="${x(v)}" y="${bottom + 16}" text-anchor="middle">${v}</text>`);
      for (let v = TB[0]; v <= TB[1]; v += 5)
        grid.push(`<line class="${v ? "grid" : "axis"}" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`);
      const label = (on, text, a, b, anchor) =>
        `<text class="name ${on ? "on" : ""}" x="${x(a)}" y="${y(b)}" text-anchor="${anchor}">${text}</text>`;
      const names = label(shown === "free", ZONES.free.name, -19.3, 1.6, "start")
        + label(shown === "timed", ZONES.timed.name, -19.3, -14.6, "start")
        + label(shown === "now", `Abtauen ab ${d.min_run} Minuten`, 9.3, -27.8, "end");
      const points = [];
      // Ältere Vorgänge verblassen
      const age = (event) => (Date.now() - ms(event.at)) / (d.days * 86400000);
      const events = d.events.filter((e) => e.ta !== null && e.tb !== null).map((event) => {
        const point = { key: event.at, event, x: x(clamp(event.ta, TA)), y: y(clamp(event.tb, TB)) };
        points.push(point);
        return `<circle class="event ${odd(event) ? "odd" : event.cause === "runtime" ? "lila" : ""} ${event.at === this._picked ? "picked" : ""}" cx="${point.x}" cy="${point.y}" r="5" opacity="${(1 - 0.65 * clamp(age(event), [0, 1])).toFixed(2)}"/>`;
      }).join("");
      // Verdampfungstemperatur unter dem aktuellen oder dem angetippten Punkt
      const evaporating = (ta, tb, te) => te === null || ta === null || tb === null ? "" : `<line class="te" x1="${x(clamp(ta, TA))}" x2="${x(clamp(ta, TA))}" y1="${y(clamp(tb, TB))}" y2="${y(clamp(te, TB))}"/>
        <circle class="te" cx="${x(clamp(ta, TA))}" cy="${y(clamp(te, TB))}" r="4.5"/><text class="name on" x="${x(clamp(ta, TA)) + 9}" y="${y(clamp(te, TB)) + 4}">Te</text>`;
      const chosen = d.events.find((e) => e.at === this._picked) ?? (d.active ? null : d);
      const te = chosen ? evaporating(chosen.ta, chosen.tb, chosen.te) : "";
      let here = "", outside = false;
      if (d.zone) {
        const point = { key: "now", x: x(clamp(d.ta, TA)), y: y(clamp(d.tb, TB)) };
        points.push(point);
        outside = clamp(d.ta, TA) !== d.ta || clamp(d.tb, TB) !== d.tb;
        here = `<line class="guide" x1="${point.x}" x2="${point.x}" y1="${point.y}" y2="${bottom}"/><line class="guide" x1="${left}" x2="${point.x}" y1="${point.y}" y2="${point.y}"/>
          <circle class="here ${outside ? "out" : ""} ${d.active ? "plan" : ZONES[d.zone].level}" cx="${point.x}" cy="${point.y}" r="7.5"/>`;
      }
      this._scale = { W, points };
      const level = d.active ? "plan" : d.zone ? ZONES[d.zone].level : "none";
      return `<div class="legend2"><span class="${level}"><i class="k4"></i>Jetzt</span>${d.defrost_entity ? `<span><i class="k5"></i>Abgetaut, ${d.days === 1 ? "letzter Tag" : `letzte ${d.days} Tage`}</span>` : ""}${d.events.some((e) => e.cause === "runtime") ? `<span class="lila"><i class="k4"></i>${CAUSES.runtime}</span>` : ""}${d.events.some(odd) ? `<span><i class="k6"></i>Nicht nach Handbuch</span>` : ""}</div>
        <div class="plot"><svg width="${W}" height="${H}" role="img" aria-label="Abtaudiagramm: Außenluft ${num(d.ta)} °C, Wärmetauscher ${num(d.tb)} °C, Bereich ${d.zone ? ZONES[d.zone].name : "unbekannt"}">
        ${zones}${grid.join("")}${edges}${names}<text x="0" y="12">Wärmetauscher Tb${hasTe(d) ? " und Verdampfung Te" : ""} in °C</text><text x="${right}" y="${H - 4}" text-anchor="end">Außenluft Ta in °C</text>${events}${te}${here}</svg><div class="tip" hidden></div></div>
        ${outside ? `<p class="legend">Der aktuelle Wert liegt außerhalb des Diagramms und ist am Rand eingezeichnet.</p>` : ""}`;
    }

    _day(iso) {
      const date = (value) => new Date(value).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", timeZone: this._zone });
      const day = date(ms(iso));
      if (day === date(Date.now())) return "Heute";
      return day === date(Date.now() - 86400000) ? "Gestern" : day;
    }
    _lasted(event) {
      return event.end ? length(Math.max(1, Math.round((ms(event.end) - ms(event.at)) / 60000))) : "–";
    }
    _hover(ev) {
      const svg = this._root.querySelector("svg");
      // Neu zeichnen würde den Fingertipp auf ein Bild verschlucken
      if (ev.target.closest("[data-picture]")) return;
      if (!svg || !this._scale || !ev.target.closest(".plot")) return this._leave();
      const box = svg.getBoundingClientRect();
      const reach = ev.pointerType === "touch" ? 28 : 16;
      let best = null;
      for (const point of this._scale.points) {
        const gap = Math.hypot(point.x - (ev.clientX - box.left), point.y - (ev.clientY - box.top));
        if (gap <= reach && (!best || gap <= best.gap)) best = { gap, point };
      }
      this._pick(best?.point.key ?? null);
    }
    _leave(ev) {
      // Ein angetippter Punkt bleibt stehen, bis woanders hingetippt wird
      if (ev?.pointerType !== "touch") this._pick(null);
    }
    _pick(key) {
      if (key === (this._picked ?? null)) return;
      this._picked = key;
      this._render();
    }
    _tip() {
      const tip = this._root.querySelector(".tip");
      const point = tip && this._picked && this._scale.points.find((p) => p.key === this._picked);
      if (!point) return;
      const d = this._data;
      const { event } = point;
      const rows = event
        ? [`<b>${this._day(event.at)}, ${clock(ms(event.at), this._zone)}</b>`, `Ta ${num(event.ta)} °C, Tb ${num(event.tb)} °C`, event.te === null ? "" : `Te ${num(event.te)} °C`,
            event.run === null ? "" : `Nach ${length(event.run)} Laufzeit`, event.heat === null ? "" : `Wärmeleistung ${num(event.heat)} kW`,
            event.end ? `Dauer ${this._lasted(event)}` : "", event.cause ? odd(event) ? `Nicht erklärt, ${CAUSES[event.cause]}` : `Auslöser: ${CAUSES[event.cause]}${event.by_te ? " nach Te" : ""}` : ""]
        : ["<b>Jetzt</b>", `Ta ${num(d.ta)} °C, Tb ${num(d.tb)} °C`, d.te === null ? "" : `Te ${num(d.te)} °C`];
      tip.innerHTML = rows.filter(Boolean).map((row, i) => (i ? `<span>${row}</span>` : row)).join("");
      tip.hidden = false;
      const { offsetWidth: width, offsetHeight: height } = tip;
      tip.style.left = `${Math.max(0, point.x + 14 + width > this._scale.W ? point.x - 14 - width : point.x + 14)}px`;
      tip.style.top = `${Math.max(0, point.y - height / 2)}px`;
    }

    _values() {
      const d = this._data;
      const cond = (level, name, entity, shown, fill, tick, icon, text, note) => `<div class="cond" style="--tone:var(--${level})">
        <div class="line"><strong>${name}</strong><button ${entity ? `data-entity="${esc(entity)}"` : "disabled"}>${shown}</button></div>
        <div class="bar" role="img" aria-label="${name}: ${shown}, ${text}"><i style="width:${fill.toFixed(1)}%"></i>${tick === null ? "" : `<u style="left:${tick.toFixed(1)}%"></u>`}</div>
        <div class="line sub"><span class="state"><ha-icon icon="${icon}"></ha-icon>${text}</span><span>${note}</span></div></div>`;
      const rows = [];
      if (d.zone) {
        // Voller Balken: Abtauen angefordert. Strich: ab hier zählt die Zeit.
        // Beim Abtauen läuft er auf die Endtemperatur zu.
        const start = d.upper_limit + 10;
        const pos = (value) => clamp(((start - value) / (start - d.lower_limit)) * 100, [0, 100]);
        const until = (value, zone) => ({
          free: `Noch ${num(value - d.upper_limit)} K bis zum Zeitbereich`,
          timed: `Noch ${num(value - d.lower_limit)} K bis zur Anforderung`,
          now: "Kalt genug zum Abtauen",
        })[zone];
        const [level, icon, state] = d.active
          ? ["blue", "mdi:snowflake-melt", "Fertig bei etwa 12 °C"]
          : [ZONES[d.zone].level, ZONES[d.zone].icon, until(d.tb, d.zone)];
        rows.push(cond(level, "Wärmetauscher (Tb)", d.tb_entity, `${num(d.tb)} °C`, d.active ? clamp(((d.tb + 15) / 27) * 100, [0, 100]) : pos(d.tb), d.active ? null : pos(d.upper_limit), icon, state,
          `Grenzen ${num(d.upper_limit)} und ${num(d.lower_limit)} °C bei <button data-entity="${esc(d.ta_entity)}">Ta ${num(d.ta)} °C</button>`));
        if (d.te_zone && !d.active)
          rows.push(cond(ZONES[d.te_zone].level, "Verdampfung (Te)", d.te_entity, `${num(d.te)} °C`, pos(d.te), pos(d.upper_limit), ZONES[d.te_zone].icon, until(d.te, d.te_zone), ""));
      }
      if (d.run !== null && !d.active) {
        const { run, min_run: min, max_run: max, interval } = d;
        const cold = !d.zone || [d.zone, d.te_zone].some((zone) => zone && zone !== "free");
        // Ohne Kälte zählt nur die lange Laufzeit, die beiden Stunden nicht
        if (!cold)
          rows.push(interval
            ? cond("lila", "Seit dem letzten Abtauen", d.defrost_entity, length(run), clamp((run / interval) * 100, [0, 100]), null,
              "mdi:timer-sand", run < interval ? `Noch etwa ${length(interval - run)} bis zur Ölrückführung` : "Ölrückführung ist fällig", `bisher nach ${length(interval)} Laufzeit`)
            : cond("muted", "Seit dem letzten Abtauen", d.defrost_entity, length(run), clamp((run / max) * 100, [0, 100]), null,
              "mdi:timer-sand", "Zählt erst im gelben Bereich", "Laufzeit des Verdichters"));
        else rows.push(cond(run >= max ? "warn" : "muted", "Seit dem letzten Abtauen", d.defrost_entity, length(run), clamp((run / max) * 100, [0, 100]), (min / max) * 100,
          run >= max ? "mdi:timer-check-outline" : "mdi:timer-sand",
          run < min ? `Frühestens in ${length(min - run)}` : run < max ? `Noch ${length(max - run)} bis zur Zeitgrenze` : "Zeitgrenze erreicht", "Laufzeit des Verdichters"));
      }
      return rows.length ? `<div class="conds">${rows.join("")}</div>` : "";
    }
    _list() {
      const d = this._data;
      if (!d.defrost_entity) return "";
      const rows = d.events.slice(-5).reverse();
      if (!rows.length) return `<p class="legend">In den letzten ${d.days} Tagen wurde nicht abgetaut.</p>`;
      const heat = d.events.some((e) => e.heat !== null);
      const columns = [["Beginn", (e) => `<i title="${e.cause === "runtime" ? CAUSES.runtime : e.zone ? ZONES[e.zone].name : "Bereich unbekannt"}"></i>${this._day(e.at)}, ${clock(ms(e.at), this._zone)}${e.picture && this._config.bilder !== false ? `<button class="cam" data-picture="${esc(e.picture)}" aria-label="Bild ansehen"><ha-icon icon="mdi:camera"></ha-icon></button>` : ""}`],
        ["Laufzeit", (e) => e.run === null ? "–" : hours(e.run)], heat ? ["kW", (e) => num(e.heat)] : ["Dauer", (e) => this._lasted(e)],
        ...["ta", "tb", ...(hasTe(d) ? ["te"] : [])].map((key) => [`T${key[1]}`, (e) => e[key] === null ? "–" : `${num(e[key])}°`])];
      const counts = Object.entries(CAUSES).map(([cause, text]) => [d.events.filter((e) => e.cause === cause).length, text]).filter(([n]) => n);
      return `<table class="runs"><caption>Letzte Abtauvorgänge</caption><thead><tr>${columns.map(([name]) => `<th scope="col">${name}</th>`).join("")}</tr></thead><tbody>${rows
        .map((e) => `<tr class="${e.cause === "runtime" ? "lila" : e.zone ? ZONES[e.zone].level : "none"}">${columns.map(([, cell]) => `<td>${cell(e)}</td>`).join("")}</tr>`).join("")}</tbody></table>
        ${counts.length ? `<p class="legend"><b>Auslöser, ${d.days === 1 ? "letzter Tag" : `letzte ${d.days} Tage`}:</b> ${counts.map(([n, text]) => `${n} × ${text}`).join(", ")}</p>` : ""}
        ${d.events.some((e) => e.cause === "runtime") ? `<p class="legend"><b>Ölrückführung:</b> Der Wärmetauscher war warm genug, der Verdichter lief aber schon mindestens 8 Stunden. Beim Heizen bringt das Abtauen auch Öl zum Verdichter zurück, das ist normal.</p>` : ""}
        <p class="legend">Heute ${d.today}-mal abgetaut. Laufzeit: Verdichter seit dem Abtauen davor.${heat ? " kW: Wärmeleistung vor dem Abtauen." : ""}</p>`;
    }

    _render() {
      if (this._waiting()) return;
      const d = this._data;
      if (!d.ready) {
        this._root.innerHTML = `${this._title()}<p class="empty">Die Abtaudiagnose ist noch nicht eingerichtet. Wähle über das Zahnrad der Integration unter „Entitäten zuordnen“ die Außenluft (Ta) und den Wärmetauscher (Tb).</p>`;
        return;
      }
      const [level, icon, title, text] = this._headline();
      const { diagramm = true, werte = true, liste = true, bilder = true } = this._config;
      const scrolled = this._root.querySelector(".shots")?.scrollLeft;
      this._root.innerHTML = `${this._title()}<div class="head ${level}"><ha-icon icon="${icon}"></ha-icon><div><b>${title}</b>${text ? `<span>${text}</span>` : ""}</div></div>
        ${diagramm ? this._chart() : ""}${werte && d.enabled ? this._values() : ""}${liste && d.enabled ? this._list() : ""}${bilder ? this._pictures() : ""}`;
      if (diagramm) this._tip();
      if (!bilder || !d.pictures.length) return;
      if (scrolled) this._root.querySelector(".shots").scrollLeft = scrolled;
      this._loadShots();
    }
  }

  /* Einstellungen einer Funktion. Die Karte sucht die Entitäten selbst, weil
     ihre Namen je nach Installation verschieden sind, und zeigt sie in der
     normalen Entitäten-Karte von Home Assistant. */
  const FUNCTIONS = {
    warmwasser: {
      name: "Warmwasser nachladen", area: "water", icon: "mdi:water-boiler",
      status: ["result", "last_start", "planned", "warmest", "expected", "outside", "current", "target"],
      groups: { "Wann nachladen": ["diff", "from", "to", "in_season"], "PV-Prognose": ["pv", "pv_colder"], "Außentemperatur": ["compare", "tolerance", "early", "fallback"] },
    },
    heizstab: {
      name: "Heizstab Automatik", area: "heater", icon: "mdi:heating-coil",
      status: ["status"],
      groups: {
        "Wassertemperatur": ["on_below", "off_above"], "Überschuss": ["surplus", "draw", "delay"],
        "Akku": ["use_soc", "soc_min", "soc_off"],
        "Zeitraum": ["limit_season", "start_day", "start_month", "end_day", "end_month", "lower", "lower_to"],
      },
    },
    takten: {
      name: "Takterkennung", area: "compressor", icon: "mdi:sync-alert",
      status: ["cycling", "count", "today", "standby_until", "last_alert"],
      groups: { "Erkennung": ["starts", "minutes"], "Bereitschaft": ["standby", "standby_minutes"], "Meldung": ["notify", "pause", "test"] },
    },
    sperre: {
      name: "WP Sperre", area: "lock", icon: "mdi:lock-clock",
      status: ["locked", "next_lock", "next_release"], groups: { "Uhrzeiten": ["lock_time", "release_time"] },
    },
    kuehlen: {
      name: "Kühlbetrieb", area: "cooling", icon: "mdi:snowflake",
      status: ["status", "day_temp", "reserve", "room"],
      groups: { "Kühlen": ["above", "from", "to", "after"], "Taupunktwächter": ["guard", "reserve_stop", "reserve_start", "notify"] },
    },
    abtauen: {
      name: "Abtaudiagnose", area: "defrost", icon: "mdi:snowflake-melt",
      status: ["status", "last", "today"], groups: { "Diagramm": ["days"] },
    },
    abtaubild: {
      name: "Abtaubild", area: "picture", icon: "mdi:camera",
      status: ["last"],
      groups: { "Kamera": ["preset_at", "wait", "preset_after"], "Meldung": ["notify", "title", "message", "test"], "Speicher": ["keep"] },
    },
    arbeitszahl: {
      name: "Arbeitszahl", area: "efficiency", icon: "mdi:chart-line",
      status: ["now", "kind"],
      groups: Object.fromEntries(
        [["Gesamt", "total"], ["Heizen", "heat"], ["Warmwasser", "water"], ["Kühlen", "cool"]]
          .map(([label, key]) => [label, ["day", "month", "year"].map((period) => `${key}_${period}`)])
      ),
    },
  };

  class FunctionCard extends HTMLElement {
    static getStubConfig() { return { funktion: "warmwasser" }; }
    static getConfigForm() {
      const labels = { funktion: "Funktion", titel: "Überschrift", status: "Messwerte und Status anzeigen", einstellungen: "Einstellungen anzeigen" };
      const options = [
        { value: "alle", label: "Alle Funktionen, nur Ein/Aus" },
        ...Object.entries(FUNCTIONS).map(([value, { name }]) => ({ value, label: name })),
      ];
      return {
        schema: [
          { name: "funktion", required: true, selector: { select: { mode: "dropdown", options } } },
          { name: "titel", selector: { text: {} } },
          { name: "status", default: true, selector: { boolean: {} } },
          { name: "einstellungen", default: true, selector: { boolean: {} } },
        ],
        computeLabel: (field) => labels[field.name],
      };
    }
    setConfig(config) {
      const { funktion = "alle" } = config;
      if (funktion !== "alle" && !FUNCTIONS[funktion])
        throw new Error(`Unbekannte Funktion „${funktion}“. Möglich: alle, ${Object.keys(FUNCTIONS).join(", ")}`);
      this._config = { ...config, funktion };
      this._shown = null;
      this._update();
    }
    getCardSize() { return (this._rows?.length || 3) + 1; }
    getGridOptions() { return { columns: 12, min_columns: 6 }; }
    set hass(hass) {
      const changed = this._hass?.entities !== hass.entities;
      this._hass = hass;
      // Beim Start von Home Assistant kommen die Zustände erst nach und nach
      if (changed || this._missing || !this._card) this._update();
      else this._card.hass = hass;
    }

    /* Übersetzungsschlüssel → Entität */
    _entities() {
      const found = {};
      this._missing = false;
      for (const [id, item] of Object.entries(this._hass.entities || {})) {
        if (item.platform !== "daikin_waermepumpe_addon" || !item.translation_key) continue;
        if (this._hass.states[id]) found[item.translation_key] = { entity: id, name: item.name };
        else this._missing = true;
      }
      return found;
    }
    _build() {
      const { funktion, status = true, einstellungen = true } = this._config;
      const found = this._entities();
      if (funktion === "alle")
        return Object.values(FUNCTIONS).flatMap(({ name, area, icon }) => {
          const main = found[`${area}_enabled`];
          return main ? [{ ...main, name, icon }] : [];
        });
      const { area, status: values, groups } = FUNCTIONS[funktion];
      const used = new Set(["enabled"]);
      const pick = (keys) => keys.flatMap((key) => {
        used.add(key);
        return found[`${area}_${key}`] ? [found[`${area}_${key}`]] : [];
      });
      const rows = pick(["enabled"]);
      const shown = pick(values);
      if (status) rows.push(...shown);
      const parts = Object.entries(groups).map(([label, keys]) => [label, pick(keys)]);
      // Was eine spätere Version dazubekommt, fehlt so nicht
      const rest = Object.keys(found).filter((key) => key.startsWith(`${area}_`) && !used.has(key.slice(area.length + 1)));
      parts.push(["Weitere", rest.map((key) => found[key])]);
      if (einstellungen)
        for (const [label, items] of parts) if (items.length) rows.push({ type: "section", label }, ...items);
      return rows;
    }
    async _update() {
      if (!this._hass || !this._config) return;
      const rows = this._build();
      const title = this._config.titel ?? (FUNCTIONS[this._config.funktion]?.name || "Automatiken");
      const key = JSON.stringify([title, rows]);
      if (key === this._shown) {
        if (this._card) this._card.hass = this._hass;
        return;
      }
      this._shown = key;
      this._rows = rows;
      const config = rows.length
        ? { type: "entities", title: title || undefined, show_header_toggle: false, state_color: true, entities: rows }
        : { type: "markdown", title: title || undefined, content: "Diese Funktion ist noch nicht eingerichtet. Das geht unter Einstellungen, Geräte & Dienste, Daikin Wärmepumpe Add-On über das Zahnrad." };
      const helpers = await window.loadCardHelpers();
      if (key !== this._shown) return;
      this._card = helpers.createCardElement(config);
      this._card.hass = this._hass;
      this.replaceChildren(this._card);
    }
  }

  customElements.define(ROOMS, RoomCard);
  customElements.define(FUNCTION, FunctionCard);
  customElements.define(DEFROST, DefrostCard);
  customElements.define(WATER, WaterCard);

  window.customCards = window.customCards || [];
  window.customCards.push(
    {
      type: ROOMS,
      name: "Raumklima (Daikin Wärmepumpe Add-On)",
      description: "Temperatur, Feuchte und Taupunktreserve aller Räume",
      preview: true,
    },
    {
      type: WATER,
      name: "Warmwasser nachladen (Daikin Wärmepumpe Add-On)",
      description: "Geplanter Zeitpunkt, Tagesverlauf und was noch fehlt",
      preview: true,
    },
    {
      type: DEFROST,
      name: "Abtaudiagnose (Daikin Wärmepumpe Add-On)",
      description: "Lage im Abtaudiagramm und die letzten Abtauvorgänge",
      preview: true,
    },
    {
      type: FUNCTION,
      name: "Einstellungen (Daikin Wärmepumpe Add-On)",
      description: "Status und Einstellungen einer Funktion oder Ein/Aus für alle",
      preview: true,
    }
  );
})();

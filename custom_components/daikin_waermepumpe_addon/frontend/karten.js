/* Karten fürs Dashboard: Raumklima, Warmwasser und Einstellungen. */
(async () => {
  const ROOMS = "daikin-raumklima-card";
  const WATER = "daikin-warmwasser-card";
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
      --blue:var(--primary-color,#257de0); --muted:var(--secondary-text-color,#727272); --line:var(--divider-color,rgba(0,0,0,.12));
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
    .plan { --tone:var(--blue); }
    .conds { display:grid; gap:18px 32px; margin-top:18px; }
    .cond { --tone:var(--muted); display:grid; gap:6px; }
    .cond.ok { --tone:var(--good); }
    .line { display:flex; justify-content:space-between; align-items:center; gap:4px 12px; }
    .line strong { font-size:16px; font-weight:500; }
    .line button { font-size:18px; font-weight:500; font-variant-numeric:tabular-nums; }
    .sub { flex-wrap:wrap; font-size:14px; color:var(--muted); }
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
    svg .ring { fill:var(--ha-card-background,var(--card-background-color,#fff)); stroke:var(--primary-text-color,#212121); stroke-width:2; }
    svg .dot { fill:var(--blue); stroke:var(--ha-card-background,var(--card-background-color,#fff)); stroke-width:2; }
    svg .start { stroke:var(--good); stroke-width:2; }
    svg .cross { stroke:var(--muted); }
    svg [hidden] { display:none; }
    .tip { position:absolute; top:22px; pointer-events:none; padding:6px 10px; border-radius:8px; font-size:13px; line-height:1.4;
      background:var(--primary-text-color,#212121); color:var(--card-background-color,#fff); white-space:nowrap; }
    .tip[hidden] { display:none; }
    .tip b, .tip span { display:block; }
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

  class WaterCard extends BaseCard {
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
      this._root.addEventListener("pointerleave", () => this._leave());
    }
    get feed() { return "water"; }
    static getConfigForm() {
      return BaseCard.form({ titel: "Überschrift", verlauf: "Tagesverlauf anzeigen", werte: "Bedingungen anzeigen" }, ["titel"]);
    }
    connectedCallback() {
      super.connectedCallback();
      this._size.observe(this._root);
      this._timer = setInterval(() => this._history(), 300000);
    }
    disconnectedCallback() {
      super.disconnectedCallback();
      this._size.disconnect();
      clearInterval(this._timer);
    }
    get _zone() { return this._hass?.config?.time_zone; }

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
        started: ["good", "mdi:check-circle", `Nachgeladen um ${done}`, "Die Wärmepumpe wurde zum wärmsten Zeitpunkt gestartet."],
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
      return ["plan", "mdi:clock-outline", `Geplant um ${at}`,
        d.early && d.outside_entity ? `Oder früher, sobald es draußen ${num(d.expected)} °C sind.` : "Dann ist es heute am wärmsten."];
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
        const need = before ? d.expected : later;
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
      const started = d.result && ["started", "early"].includes(d.result.code) ? ms(d.result.at) : null;
      const start = started === null ? "" : `<line class="start" x1="${x(started)}" x2="${x(started)}" y1="${PAD.top - 8}" y2="${HEIGHT - PAD.bottom}"/>
        <text class="strong" x="${x(started)}" y="${PAD.top - 13}" text-anchor="middle">Start ${clock(started, this._zone)}</text>`;
      const last = measured[measured.length - 1];
      const dot = last ? `<circle class="dot" cx="${x(last[0])}" cy="${y(last[1])}" r="4.5"/>` : "";
      return `<div class="legend2"><span><i class="k1"></i>Gemessen</span><span><i class="k2"></i>Vorhersage</span>${need === null ? "" : `<span><i class="k3"></i>Warm genug zum Nachladen</span>`}</div>
        <div class="plot"><svg width="${W}" height="${HEIGHT}" role="img" aria-label="Außentemperatur heute: gemessen ${num(d.outside)} °C, erwartet ${num(d.expected)} °C">
        ${zone}${grid.join("")}${hours.join("")}${plan}${curve.length > 1 ? `<path class="fore" d="${path(curve)}"/>` : ""}${measured.length > 1 ? `<path class="meas" d="${path(measured)}"/>` : ""}${start}${dot}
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

  /* Einstellungen einer Funktion. Die Karte sucht die Entitäten selbst, weil
     ihre Namen je nach Installation verschieden sind, und zeigt sie in der
     normalen Entitäten-Karte von Home Assistant. */
  const FUNCTIONS = {
    warmwasser: {
      name: "Warmwasser nachladen", area: "water", icon: "mdi:water-boiler",
      status: ["result", "last_start", "warmest", "expected", "outside", "current", "target"],
      groups: { "Wann nachladen": ["diff", "from", "to", "in_season"], "Außentemperatur": ["compare", "tolerance", "early", "fallback"] },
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
      type: FUNCTION,
      name: "Einstellungen (Daikin Wärmepumpe Add-On)",
      description: "Status und Einstellungen einer Funktion oder Ein/Aus für alle",
      preview: true,
    }
  );
})();

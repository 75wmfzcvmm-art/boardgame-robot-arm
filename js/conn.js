// WebSocket-Verbindung zum Laptop (remote.server). Protokoll: PROTOCOL.md
export const PROTOCOL = 1;
const FRAME_VIDEO = 1, FRAME_SNAPSHOT = 2, FRAME_BOARD = 3;
const PING_MS = 500;              // Lebenszeichen; der Server haelt den Arm nach 2,5 s ohne an

export class Conn extends EventTarget {
  constructor() {
    super();
    this.ws = null;
    this.status = "idle";         // idle | connecting | open | error
    this.want = false;            // soll verbunden sein (automatisch neu verbinden)
    this.pending = new Map();
    this.nextId = 1;
    this.retry = 0;
    this.latency = null;
    this.welcome = null;
  }

  connect(opts) {
    this.opts = opts;
    this.want = true;
    this.retry = 0;
    this._open();
  }

  disconnect() {
    this.want = false;
    clearTimeout(this._retryTimer);
    if (this.ws) this.ws.close(1000, "bye");
    this._setStatus("idle");
  }

  _setStatus(s, detail) {
    this.status = s;
    this.dispatchEvent(new CustomEvent("status", { detail: { status: s, detail } }));
  }

  _open() {
    clearTimeout(this._retryTimer);
    if (this.ws) { try { this.ws.close(); } catch { /* egal */ } }
    let ws;
    try {
      ws = new WebSocket(this.opts.url);
    } catch (e) {
      this._setStatus("error", "Adresse ungültig: " + e.message);
      this.want = false;
      return;
    }
    ws.binaryType = "arraybuffer";
    this.ws = ws;
    this._setStatus("connecting");
    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "hello", token: this.opts.token, client_key: this.opts.key,
                               name: this.opts.name, app: "robot-arm-remote", protocol: PROTOCOL }));
    };
    ws.onmessage = (ev) => this._onMessage(ev);
    ws.onclose = (ev) => {
      if (ws !== this.ws) return;
      clearInterval(this._ping);
      for (const [, p] of this.pending) p.reject(new Error("Verbindung getrennt"));
      this.pending.clear();
      this.welcome = null;
      if (ev.code === 4001) {           // Token falsch: nicht endlos wiederholen
        this.want = false;
        this._setStatus("error", "Token falsch");
        return;
      }
      if (this.want) {
        const wait = Math.min(5000, 400 * 2 ** this.retry++);
        this._setStatus("connecting", `neuer Versuch in ${(wait / 1000).toFixed(1)} s`);
        this._retryTimer = setTimeout(() => this._open(), wait);
      } else {
        this._setStatus("idle");
      }
    };
    ws.onerror = () => { /* onclose folgt */ };
  }

  _onMessage(ev) {
    if (typeof ev.data !== "string") {
      const buf = new Uint8Array(ev.data);
      const blob = new Blob([buf.subarray(1)], { type: "image/jpeg" });
      const kind = { [FRAME_SNAPSHOT]: "snapshot", [FRAME_VIDEO]: "frame", [FRAME_BOARD]: "boardview" }[buf[0]] || null;
      if (kind) this.dispatchEvent(new CustomEvent(kind, { detail: blob }));
      return;
    }
    let m;
    try { m = JSON.parse(ev.data); } catch { return; }
    switch (m.type) {
      case "welcome":
        this.welcome = m;
        this.retry = 0;
        this._setStatus("open");
        clearInterval(this._ping);
        this._ping = setInterval(() => this.send({ type: "ping", t: performance.now() }), PING_MS);
        this.dispatchEvent(new CustomEvent("welcome", { detail: m }));
        break;
      case "pong":
        if (typeof m.t === "number") {
          this.latency = performance.now() - m.t;
          this.dispatchEvent(new CustomEvent("latency", { detail: this.latency }));
        }
        break;
      case "result": {
        const p = this.pending.get(m.id);
        if (p) {
          this.pending.delete(m.id);
          m.ok ? p.resolve(m.data || {}) : p.reject(new Error(m.error || "Fehler"));
        }
        break;
      }
      case "error":
        this.dispatchEvent(new CustomEvent("servererror", { detail: m }));
        break;
      default:
        this.dispatchEvent(new CustomEvent(m.type, { detail: m }));
    }
  }

  send(obj) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(obj));
      return true;
    }
    return false;
  }

  /** Befehl schicken; das Promise endet, wenn der Arm fertig ist (oder abgelehnt hat). */
  cmd(name, args = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      if (!this.send({ type: "cmd", id, name, args })) {
        reject(new Error("Nicht verbunden"));
        return;
      }
      this.pending.set(id, { resolve, reject });
    });
  }

  video(on) { this.send({ type: "video", on: !!on }); }
}

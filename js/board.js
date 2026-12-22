// Schachbrett aus FEN zeichnen und Felder antippen. Weiss unten (Sicht des Arms).
const GLYPH = { k: "\u265A", q: "\u265B", r: "\u265C", b: "\u265D", n: "\u265E", p: "\u265F" };
const NAMES = { k: "König", q: "Dame", r: "Turm", b: "Läufer", n: "Springer", p: "Bauer" };
const FILES = "abcdefgh";

export function parseFen(fen) {
  const map = {};
  const rows = fen.split(" ")[0].split("/");
  rows.forEach((row, i) => {
    let f = 0;
    for (const ch of row) {
      if (/\d/.test(ch)) { f += +ch; continue; }
      map[FILES[f] + (8 - i)] = { type: ch.toLowerCase(), white: ch === ch.toUpperCase() };
      f++;
    }
  });
  return map;
}

export function pieceName(p) { return p ? `${p.white ? "weißer" : "schwarzer"} ${NAMES[p.type]}` : "leer"; }

export class Board {
  constructor(el, onTap) {
    this.el = el;
    this.onTap = onTap;
    this.squares = {};
    for (let r = 8; r >= 1; r--) {
      for (let f = 0; f < 8; f++) {
        const sq = FILES[f] + r;
        const b = document.createElement("button");
        b.type = "button";
        b.className = "sq" + ((f + r) % 2 === 1 ? " dark" : "");   // a1 dunkel
        b.dataset.sq = sq;
        b.innerHTML = `<span class="pc"></span>${r === 1 ? `<span class="co f">${FILES[f]}</span>` : ""}${f === 0 ? `<span class="co r">${r}</span>` : ""}`;
        b.addEventListener("click", () => this.onTap(sq));
        el.appendChild(b);
        this.squares[sq] = b;
      }
    }
  }

  render({ fen, last, sel, targets = [], check }) {
    const map = parseFen(fen);
    const turnWhite = fen.split(" ")[1] === "w";
    for (const [sq, b] of Object.entries(this.squares)) {
      const p = map[sq];
      const pc = b.firstChild;
      // U+FE0E: Textdarstellung erzwingen (iOS zeigt den Bauern sonst als Emoji)
      pc.textContent = p ? GLYPH[p.type] + "\uFE0E" : "";
      pc.className = "pc " + (p ? (p.white ? "w" : "b") : "");
      b.classList.toggle("last", !!last && (sq === last.slice(0, 2) || sq === last.slice(2, 4)));
      b.classList.toggle("sel", sq === sel);
      b.classList.toggle("target", targets.includes(sq));
      b.classList.toggle("occ", targets.includes(sq) && !!p);
      b.classList.toggle("check", !!check && p && p.type === "k" && p.white === turnWhite);
      b.setAttribute("aria-label", `${sq}: ${pieceName(p)}`);
    }
    return map;
  }
}

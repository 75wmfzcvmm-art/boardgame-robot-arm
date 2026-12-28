// Eigene Startstellung antippen (oder als FEN einfuegen).
import { Chess } from "./vendor/chess.js";
import { Board, parseFen, pieceName } from "./board.js";

const $ = (s) => document.querySelector(s);
const START = new Chess().fen();
const GLYPH = { k: "\u265A", q: "\u265B", r: "\u265C", b: "\u265D", n: "\u265E", p: "\u265F" };

/** Fehlertext, wenn die Stellung so nicht spielbar ist, sonst null. */
export function checkPosition(fen) {
  const [placement, turn] = fen.split(" ");
  const rows = placement.split("/");
  for (const [side, name] of [["KQRBNP", "Weiß"], ["kqrbnp", "Schwarz"]]) {
    const own = [...placement].filter((c) => side.includes(c));
    if (own.filter((c) => c === side[0]).length !== 1) return `${name} braucht genau einen König.`;
    if (own.length > 16 || own.filter((c) => c === side[5]).length > 8) return `${name} hat zu viele Figuren.`;
  }
  if (/p/i.test(rows[0] + rows[7])) return "Bauern können nicht auf der 1. oder 8. Reihe stehen.";
  try {
    const other = fen.split(" ");
    other[1] = turn === "w" ? "b" : "w";
    other[3] = "-";
    if (new Chess(other.join(" ")).inCheck()) {
      return `Der ${turn === "w" ? "schwarze" : "weiße"} König steht im Schach. Dann wäre diese Seite am Zug.`;
    }
    new Chess(fen);
  } catch {
    return "Diese Stellung ist nicht gültig.";
  }
  return null;
}

export class Editor {
  constructor() {
    this.brush = "P";                          // FEN-Buchstabe oder "" (Radierer)
    this.pieces = {};                          // { e4: "P" }
    this.loaded = null;                        // Rest der geladenen FEN, solange nichts veraendert wurde
    this.board = new Board($("#editBoard"), (sq) => this.tap(sq));
    const palette = $("#palette");
    for (const ch of ["K", "Q", "R", "B", "N", "P", "", "k", "q", "r", "b", "n", "p"]) {
      const b = document.createElement("button");
      b.type = "button";
      b.dataset.piece = ch;
      b.className = ch ? "pick " + (ch === ch.toUpperCase() ? "w" : "b") : "pick erase";
      b.textContent = ch ? GLYPH[ch.toLowerCase()] + "\uFE0E" : "✕";
      b.setAttribute("aria-label", ch ? pieceName({ type: ch.toLowerCase(), white: ch === ch.toUpperCase() }) : "Feld leeren");
      b.addEventListener("click", () => { this.brush = ch; this.draw(); });
      palette.append(b);
    }
    $("#turnSel").addEventListener("change", () => { this.loaded = null; this.draw(); });
    $("#editStart").addEventListener("click", () => this.setFen(START));
    $("#editClear").addEventListener("click", () => { this.pieces = {}; this.loaded = null; this.draw(); });
    $("#fenIn").addEventListener("change", (e) => {
      const text = e.target.value.trim();
      if (!text) return;
      try { this.setFen(new Chess(text).fen()); e.target.value = ""; }
      catch { $("#editError").textContent = "Diese FEN kann ich nicht lesen."; }
    });
    this.setFen(START);
  }

  setFen(fen) {
    this.pieces = {};
    for (const [sq, p] of Object.entries(parseFen(fen))) this.pieces[sq] = p.white ? p.type.toUpperCase() : p.type;
    const f = fen.split(" ");
    this.loaded = f.slice(2);
    $("#turnSel").value = f[1];
    this.draw();
  }

  tap(sq) {
    if (!this.brush || this.pieces[sq] === this.brush) delete this.pieces[sq];
    else this.pieces[sq] = this.brush;
    this.loaded = null;
    this.draw();
  }

  fen() {
    const rows = [];
    for (let r = 8; r >= 1; r--) {
      let row = "", empty = 0;
      for (const f of "abcdefgh") {
        const p = this.pieces[f + r];
        if (!p) { empty++; continue; }
        row += (empty || "") + p;
        empty = 0;
      }
      rows.push(row + (empty || ""));
    }
    // Rochade: erlaubt, wenn Koenig und Turm auf ihren Ausgangsfeldern stehen
    const at = (sq, p) => this.pieces[sq] === p;
    const rights = (at("e1", "K") && at("h1", "R") ? "K" : "") + (at("e1", "K") && at("a1", "R") ? "Q" : "") +
      (at("e8", "k") && at("h8", "r") ? "k" : "") + (at("e8", "k") && at("a8", "r") ? "q" : "");
    const rest = this.loaded ?? [rights || "-", "-", "0", "1"];
    return [rows.join("/"), $("#turnSel").value, ...rest].join(" ");
  }

  draw() {
    this.board.render({ fen: this.fen() });
    for (const b of $("#palette").children) b.classList.toggle("on", b.dataset.piece === this.brush);
    $("#editError").textContent = checkPosition(this.fen()) ?? "";
  }
}

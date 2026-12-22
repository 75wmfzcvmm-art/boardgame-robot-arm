# Protokoll Version 1

WebSocket `ws(s)://<laptop>:8765/ws`. Text-Nachrichten sind JSON. Bilder kommen als Binär-Nachricht: Das 1. Byte gibt die Art an, danach folgt ein JPEG.

| 1. Byte | Inhalt |
| --- | --- |
| `0x01` | Livebild (bis 960 px breit, nur wenn `video` an) |
| `0x02` | Foto in voller Auflösung (Antwort auf `snapshot`) |
| `0x03` | Draufsicht des Bretts aus dem letzten Scan (an alle, nach `reference`, `detect`, `look`; beim Verbinden die letzte) |

`GET /api/info` liefert ohne Token `{name, version, protocol, mode}`. Die App erkennt daran, ob sie vom Laptop selbst kommt.

## App → Server

```json
{"type": "hello", "token": "…", "client_key": "a1b2…", "name": "iPhone"}
{"type": "ping", "t": 123456.7}
{"type": "video", "on": true}
{"type": "cmd", "id": 7, "name": "move", "args": {"move": "e2e4"}}
```

- `hello` muss die erste Nachricht sein, sonst `{"type":"error","code":"auth"}` und Abbruch mit Code 4001.
- `client_key` ist pro Gerät fest (localStorage). Damit bleibt die Steuerung beim Neuverbinden bestehen.
- `ping` alle 0,5 s. Ohne Lebenszeichen der steuernden App hält der Arm nach 2,5 s an.
- Jedes `cmd` bekommt genau ein `{"type":"result","id":7,"name":"move","ok":true,"data":{…}}` oder `"ok":false,"error":"…"`. Fahrbefehle antworten, wenn die Fahrt zu Ende ist.

## Befehle

| Name | Argumente | Wer | Wirkung |
| --- | --- | --- | --- |
| `control` | `take` (bool), `force` | alle | Steuerung nehmen/abgeben; fremde nur mit `force` und im Stillstand |
| `stop` | | **alle** | sofort anhalten, Warteschlange leeren |
| `snapshot` | | alle | Foto als `0x02` |
| `speed` | `value` 0.1–1.0 | Steuernder | Tempo |
| `enable` / `disable` | | Steuernder | Drehmoment; `enable` fährt geprüft in die Parkposition |
| `park` / `scan` | | Steuernder | Park- bzw. Kamerapose |
| `hover` | `square` | Steuernder | 15 mm über das Feld |
| `jog` | `dx dy dz` (mm, je ±50), `drot` (°, ±45) | Steuernder | relativ, kollisionsgeprüft |
| `grip` | `width` (mm) | Steuernder | Greiferöffnung |
| `move` | `move` (UCI oder SAN), `park` | Steuernder | Schachzug ausführen |
| `new_game` | `fen` (optional) | Steuernder | Brettstand setzen (Figuren müssen so stehen) |
| `resolve` | `choice`: `done` \| `undo` | Steuernder | Störfall klären |
| `replay` | `game` (Datei), `step` (bool) | Steuernder | Partie nachspielen |
| `replay_next` / `replay_pause` | `on` | Steuernder | im Replay weiter / Schrittmodus |
| `play` | `robot`: `w` \| `b` \| `off`, `level` 1–10 | Steuernder | Spiel gegen den Roboter ein/aus (keine Fahrt) |
| `reference` | `park` (Standard ja) | Steuernder | beide Scanposen anfahren, Brett als Ausgangsstand merken |
| `detect` | `park` (Standard nein) | Steuernder | scannen, mit der Referenz vergleichen → `{move, san, confidence, changed[], alternatives[{san,score}], blind[], reason}`; ändert den Figurenstand nicht |
| `human_move` | `move` (UCI/SAN), `reply` | Steuernder | Zug des Menschen übernehmen (ohne Fahrt); mit `reply` und Spielmodus zieht der Roboter gleich → `{san, notes[], reply{san, reference, result?}}` |
| `robot_move` | `move` (optional) | Steuernder | Engine-Zug (oder `move`) ausführen, neue Referenz scannen, parken |
| `look` | | Steuernder | Draufsicht aus dem aktuellen Bild, ohne Fahrt |
| `sim` | `miss_grip` (bool) \| `human_move` | Steuernder | nur Simulation: nächster Griff geht daneben / Figuren im Bild umstellen |

## Server → App

- `welcome`: `{protocol, version, name, client_id, client_key, mode: "sim"|"hardware", log: [event…]}`
- `state` (bis 10 Hz, nur bei Änderung, sonst alle 2 s):
  `mode, torque, busy, bus_ok, speed, job{name,step,progress,eta}, fault{kind,move,text}, pose{joints[6],grip[3],close_deg,width}, servos[{id,joint,model,temp,volt,amps,load,err[],pos,age}], power[{name,source,volt,current,limit,servos,low}], grip{ok,width,expected,gap,load,piece,ts}, board{fen,turn,legal[],history[],last,check,over,result}, replay{game,title,ply,total,step,waiting,next}, vision{available,ref{views,ts,current},guess{…,fen,ts},play{robot,level},robot_to_move,engine,view_seq,sim_pending[]}, controller{key,name,id}, clients[], camera{kind,fps,error}, games[{file,white,black,date,event,plies}]`
- `event`: `{ts, level: "info"|"warn"|"error", text}`
- `pong`: `{t}`
- `error`: `{code, text}`

Neue Felder und Befehle sind Ergänzungen (Server 0.2.0): eine ältere App ignoriert sie, das Protokoll bleibt Version 1.

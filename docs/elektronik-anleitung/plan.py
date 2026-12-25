"""Schaltplan und Detailzeichnungen als SVG (heller Grund in beiden Farbmodi)."""
R,B,W,O,U="#d11f3a","#1b1c1e","#ffffff","#e07b00","#1668e3"
def esc(s): return s.replace("&","&amp;").replace("<","&lt;")
def T(x,y,s,sz=20,w=500,a="middle",c="#111"): return f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{w}" text-anchor="{a}" fill="{c}">{esc(s)}</text>'
def L(pts,c,w=6):
    d="M"+" L".join(f"{x} {y}" for x,y in pts)
    o=f'<path d="{d}" fill="none" stroke="#6b7078" stroke-width="{w+3}" stroke-linejoin="round"/>' if c==W else ""
    return o+f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round"/>'
def K(x,y,w,h,t,sub=(),f="#e4e6e9",c="#111",sz=22):
    s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="#50555c" stroke-width="2"/>'
    n=len(sub); y0=y+h/2+sz*.35-n*11
    s+=T(x+w/2,y0,t,sz,600,c=c)
    for i,q in enumerate(sub): s+=T(x+w/2,y0+24*(i+1),q,17,400,c=c)
    return s
def G(id,*s): return f'<g data-id="{id}">'+"".join(s)+"</g>"
D="#34383f"; E_="#1f7a4d"
def schaltplan():
    g=[]
    g+= [G("netz",L([(230,130),(300,130)],R),L([(230,250),(300,250)],B),K(40,90,190,200,"Netzteil",("12 V, 5 A","Hohlstecker"))),
     G("buchse",K(300,90,140,200,"DC-Buchse",("innen +","außen −"))),
     G("sich",L([(440,130),(510,130)],R),L([(660,130),(720,130)],R),K(510,95,150,70,"Sicherung",("3 A träge",),sz=20)),
     G("schalter",L([(870,130),(1060,130)],R),K(720,95,150,70,"Schalter",("nur in Plus",),sz=20)),
     G("minus",L([(440,250),(1060,250)],B)),
     G("elko",L([(960,130),(960,178)],R,5),L([(960,198),(960,250)],B,5),L([(930,178),(990,178)],R,8),L([(930,198),(990,198)],B,8),'<circle cx="960" cy="130" r="8" fill="#d11f3a"/><circle cx="960" cy="250" r="8" fill="#1b1c1e"/>',T(918,174,"+",26,600,"end",R),T(918,212,"− Streifen",18,500,"end"),T(960,290,"Elko 1000 µF / 25 V",18,500)),
     G("treiber",K(1060,90,230,200,"Servo-Treiber",("Schraubklemme links","Jumper auf B (USB)"),E_,"#fff"),T(1074,137,"+",24,600,"start","#fff"),T(1074,257,"−",24,600,"start","#fff")),
     G("mac",L([(1290,145),(1400,145)],U),T(1345,132,"USB",17,500),K(1400,90,160,110,"Mac"))]
    xs=[1100,890,680,470,260,50]; n=[("Servo 1","Basis"),("Servo 2","Schulter vorne"),("Servo 3","Schulter hinten"),("Servo 5","Ellbogen rechts"),("Servo 4","Ellbogen links"),("Servo 6","Unterarm")]
    g.append(G("K1",L([(1145,290),(1145,430)],R),L([(1175,290),(1175,430)],B),L([(1205,290),(1205,430)],W),T(1225,368,"K1",22,600,"start")))
    for i in range(5):
        a,b=xs[i],xs[i+1]+150
        g.append(G(f"K{i+2}",L([(a,465),(b,465)],R),L([(a,495),(b,495)],B),L([(a,525),(b,525)],W),T((a+b)/2,450,f"K{i+2}",22,600)))
    for x,(a,b) in zip(xs,n): g.append(G("sv"+a[-1],K(x,430,150,130,a,(b,"12 V"),D,"#fff")))
    g+=[G("K7",L([(95,560),(95,770),(330,770)],R),L([(125,560),(125,730),(330,730)],B),L([(155,560),(155,640),(725,640),(725,680)],W),T(70,660,"K7",22,600,"end")),
     G("wandler",L([(530,730),(640,730)],B),L([(530,770),(640,770)],O),T(585,800,"5 V",20,600,c="#a65b00"),K(330,690,200,120,"Wandler",("Mini560 Pro","12 V → 5 V"),E_,"#fff")),
     G("vert",K(640,680,170,220,"Verteiler",("5 V, Masse,","Daten"),E_,"#fff"))]
    for i,(k,a,b) in enumerate((("S5","Servo 7","Nicken"),("S6","Servo 8","Rollen"),("S7","Servo 9","Greifer"))):
        y=676+i*78
        g.append(G("sv"+a[-1],*[L([(810,y+16+j*18),(980,y+16+j*18)],c,5) for j,c in enumerate((B,O,W))],T(1175,y+42,k,22,600,"start"),K(980,y,180,70,a,(b+", 5 V",),D,"#fff",20)))
    g.append(G("kam",L([(1480,200),(1480,690)],U),T(1466,450,"USB",17,500,"end"),K(1395,690,170,100,"Kamera",("eigenes Kabel",),E_,"#fff")))
    return svg("".join(g),"0 0 1600 930")
def svg(s,vb): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" font-family="Geist,system-ui,sans-serif" role="img">{s}</svg>'
def stecker():
    s=T(400,50,"Stecker 5264, 3-polig: Plus ist immer in der Mitte",26,600)
    s+='<rect x="250" y="90" width="300" height="130" rx="10" fill="#fbfaf5" stroke="#50555c" stroke-width="3"/>'
    for x,c,n,k in ((310,B,"1","Masse"),(400,R,"2","Plus"),(490,W,"3","Daten")):
        s+=f'<rect x="{x-20}" y="130" width="40" height="50" fill="#34383f"/>'+T(x,116,n,20,600)+L([(x,220),(x,330)],c,12)+T(x,365,k,22,600)
    s+=T(400,410,"Farben gekaufter Kabel können abweichen. Es zählt die Lage im Stecker.",19,400)
    return svg(s,"0 0 800 440")
def loet():
    s=T(500,45,"Ein Buskabel, Stecker an beiden Enden 1:1",26,600)
    for x in (40,890): s+=f'<rect x="{x}" y="120" width="70" height="140" rx="8" fill="#fbfaf5" stroke="#50555c" stroke-width="3"/>'
    for y,c,o in ((145,B,0),(190,R,45),(235,W,90)):
        s+=L([(110,y),(890,y)],c,7)
        for x in (240+o,670+o): s+=f'<rect x="{x-24}" y="{y-11}" width="48" height="22" rx="5" fill="#1668e3" fill-opacity=".85"/>'
    s+=T(205,300,"Stecker mit 4 cm Kabel",20)+T(500,300,"Silikonlitze 22 AWG",20)+T(795,300,"Stecker mit 4 cm Kabel",20)
    s+=T(500,350,"Blau: Lötstelle mit Schrumpfschlauch. Versetzt anordnen, dann bleibt das Kabel dünn.",20,400)
    for y,n in ((153,"Masse"),(198,"Plus"),(243,"Daten")): s+=f'<rect x="460" y="{y-20}" width="80" height="27" rx="4" fill="#f4f4f1"/>'+T(500,y,n,19,600)
    return svg(s,"0 0 1000 380")
def verteiler():
    s=T(500,45,"Verteiler: drei Lötbahnen auf Lochraster, ca. 12 × 14 mm",26,600)
    s+='<rect x="330" y="110" width="250" height="270" rx="6" fill="#c89f62" stroke="#50555c" stroke-width="3"/>'
    for y,c,n in ((160,O,"5 V"),(245,B,"Masse"),(330,W,"Daten")):
        s+=L([(365,y),(545,y)],"#b9bec6",24)
        for i in range(4): s+=f'<circle cx="{365+60*i}" cy="{y}" r="7" fill="#34383f"/>'
        s+=L([(120,y),(365,y)],c,8)+T(110,y+7,n,21,600,"end")
    s+=T(235,140,"vom Wandler",18,400)+T(235,225,"vom Wandler",18,400)+T(235,310,"weiß aus K7",18,400)
    for i,(n,l) in enumerate((("Servo 7","3 cm"),("Servo 8","3 cm"),("Servo 9","12 cm"))):
        y0=120+i*105
        for j,(y,c) in enumerate(((160,O),(245,B),(330,W))):
            x=425+60*i
        s+=f'<rect x="780" y="{y0}" width="46" height="78" rx="4" fill="#34383f"/>'
        for j,c in enumerate((B,O,W)): s+=L([(700,y0+15+j*24),(780,y0+15+j*24)],c,7)+L([(826,y0+15+j*24),(856,y0+15+j*24)],"#b9bec6",6)
        s+=T(875,y0+36,n,21,600,"start")+T(875,y0+62,"Kabel "+l,18,400,"start")
    s+='<path d="M580 245 L690 245 M672 233 L690 245 L672 257" fill="none" stroke="#50555c" stroke-width="4"/>'+T(636,225,"3 × 3 Adern",18,500)
    s+=T(500,450,"Jede Stiftleiste: Masse, 5 V in der Mitte, Daten. Masse mit einem Punkt markieren.",20,400)
    return svg(s,"0 0 1000 475")
def tisch(klein):
    s=T(500,45,"Einrichten am Tisch: immer nur ein Servo",26,600)
    s+=K(40,150,170,110,"Mac",sz=22)+L([(210,205),(290,205)],U)+T(250,192,"USB",17)+K(290,130,200,150,"Treiber",("Jumper auf B","12 V an der Klemme"),E_,"#fff")
    if not klein:
        for j,c in enumerate((R,B,W)): s+=L([(490,180+j*25),(700,180+j*25)],c)
        s+=T(595,165,"kurzes Buskabel",18)+K(700,130,220,150,"ein STS3215",("frei liegend","12 V"),D,"#fff")
    else:
        s+=L([(490,180),(590,180)],B)+L([(490,205),(590,205)],R)+L([(490,240),(540,240),(540,305),(780,305),(780,270)],W)+T(540,165,"K7",20,600)
        s+=K(590,150,110,90,"Wandler",sz=19,f=E_,c="#fff")+L([(700,180),(740,180)],B)+L([(700,205),(740,205)],O)+K(740,150,100,120,"Verteiler",sz=18,f=E_,c="#fff")
        for j,c in enumerate((B,O,W)): s+=L([(840,185+j*20),(880,185+j*20)],c,5)
        s+=K(880,150,110,120,"STS3032",("5 V",),D,"#fff",19)
    return svg(s,"0 0 1000 340")
PLAN=dict(schalt=schaltplan(),stecker=stecker(),loet=loet(),verteiler=verteiler(),tisch=tisch(False),tisch5=tisch(True))

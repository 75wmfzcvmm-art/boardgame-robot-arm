"""Schaubilder der Software-Anleitung (SVG): Übersicht, Zahnradstufen, Servomitte, Sammelpaket. Steht für sich allein."""
import math
R,B,W,U="#d11f3a","#1b1c1e","#ffffff","#1668e3"; D="#34383f"; E_="#1f7a4d"; S="#fff4ec"; A="#ff4f00"; GR="#50555c"
def esc(s): return s.replace("&","&amp;").replace("<","&lt;")
def T(x,y,s,sz=20,w=500,a="middle",c="#111"): return f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{w}" text-anchor="{a}" fill="{c}">{esc(s)}</text>'
def L(pts,c,w=6):
    d="M"+" L".join(f"{x} {y}" for x,y in pts)
    o=f'<path d="{d}" fill="none" stroke="#6b7078" stroke-width="{w+3}" stroke-linejoin="round"/>' if c==W else ""
    return o+f'<path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round"/>'
def K(x,y,w,h,t,sub=(),f="#e4e6e9",c="#111",sz=22):
    s=f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{GR}" stroke-width="2"/>'
    n=len(sub); y0=y+h/2+sz*.35-n*11; s+=T(x+w/2,y0,t,sz,600,c=c)
    for i,q in enumerate(sub): s+=T(x+w/2,y0+24*(i+1),q,17,400,c=c)
    return s
def G(id,*s): return f'<g data-id="{id}">'+"".join(s)+"</g>"
def svg(i,vb): return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" font-family="Geist,system-ui,sans-serif" role="img">{i}</svg>'
def spitze(x,y,a,c): p=[(x-16*math.cos(a+s),y-16*math.sin(a+s)) for s in (.45,-.45)]; return f'<path d="M{x:.1f} {y:.1f} L{p[0][0]:.1f} {p[0][1]:.1f} L{p[1][0]:.1f} {p[1][1]:.1f} Z" fill="{c}"/>'
def pf(x0,y0,x1,y1,c=GR): return L([(x0,y0),(x1,y1)],c,4)+spitze(x1,y1,math.atan2(y1-y0,x1-x0),c)
def bogen(cx,cy,r,a0,a1,c,w=5):
    """Gebogener Pfeil von a0 nach a1 (Grad, gegen den Uhrzeigersinn positiv)."""
    p=lambda a:(cx+r*math.cos(math.radians(a)),cy-r*math.sin(math.radians(a))); (x0,y0),(x1,y1)=p(a0),p(a1); links=a1>a0
    return f'<path d="M{x0:.1f} {y0:.1f} A{r} {r} 0 {int(abs(a1-a0)>180)} {0 if links else 1} {x1:.1f} {y1:.1f}" fill="none" stroke="{c}" stroke-width="{w}"/>'+spitze(*p(a1+(4 if links else -4)),math.radians(-a1-(82 if links else -82)),c)
def uebersicht():
    r=lambda x,y,w,h,t,f:f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{f}" stroke="#9aa0a8" stroke-width="2" stroke-dasharray="8 6"/>'+T(x+20,y+34,t,22,600,"start")
    g=[r(30,30,930,590,"Dein Mac: Programm „brettbot“","#eceef1"),r(1030,30,540,590,"Roboter","#eceef1")]
    g+=[G("kamera",K(1210,90,190,100,"Kamera",("1920 × 1080",),E_,"#fff")),
     G("sehen",L([(1210,140),(330,140)],U,5),pf(345,140,322,140,U),T(1120,128,"USB",18,500),K(80,90,240,100,"Sehen",("vision/kamera.py","vision/zug.py"),S)),
     G("schach",pf(200,190,200,262),T(216,235,"erkannter Zug",18,400,"start"),K(80,265,240,100,"Schach",("games/schach.py","Stockfish"),S)),
     G("griffe",pf(320,315,412,315),T(366,300,"Zug",18,400),K(415,265,230,100,"Handgriffe",("arm/brett.py","nehmen, setzen"),S)),
     G("kin",pf(645,315,712,315),K(715,265,215,100,"Kinematik",("arm/kinematik.py","Ort → Winkel"),S)),
     G("arm",pf(822,365,822,452),T(838,415,"6 Winkel",18,400,"start"),K(690,455,240,110,"Armsteuerung",("arm/arm.py","50-mal je Sekunde"),S)),
     G("kal",pf(645,510,688,510),K(415,455,230,110,"Kalibrierung",("~/.brettbot/","kalibrierung.json"),"#ffffff")),
     G("bus",L([(930,510),(1080,510)],U,5),pf(1060,510,1078,510,U),T(996,497,"USB",18,500),K(1080,455,170,110,"Servo-Treiber",("arm/bus.py","spricht mit ihm"),E_,"#fff",19)),
     G("servos",L([(1250,490),(1340,490)],R),L([(1250,510),(1340,510)],B),L([(1250,530),(1340,530)],W),K(1340,455,200,110,"8 Servos",("Ziel hin,","Position zurück"),D,"#fff")),
     G("mech",pf(1440,455,1440,392),pf(1305,290,1305,192),T(1320,245,"trägt",18,400,"start"),K(1210,290,290,100,"Arm und Greifer",("bewegt Kamera und Figuren",),"#ffd9c4")),
     G("mensch",pf(200,480,200,367),K(80,480,240,80,"Du",("ziehst, dann Enter",),"#ffffff"))]
    return svg("".join(g),"0 0 1600 650")
def zahnraeder():
    """Blick auf die Hörner (von der Oberarmseite), das Brett liegt rechts. Maßstab 3 : 1 zu den Teilkreisen im CAD."""
    kreis=lambda x,y,r,f,s=GR:f'<circle cx="{x}" cy="{y}" r="{r}" fill="{f}" stroke="{s}" stroke-width="3" stroke-dasharray="7 4"/><circle cx="{x}" cy="{y}" r="6" fill="{GR}"/>'
    arm=lambda x0,y0,x1,y1:f'<path d="M{x0} {y0} L{x1} {y1}" stroke="#c9ccd1" stroke-width="46" stroke-linecap="round"/>'
    s=T(600,42,"Wohin dreht der Servo, wenn sich das Gelenk hebt?",28,600)
    x,y=290,290; s+=arm(x,y,x+150,y-150)+kreis(x,y,121.5,"#fff")
    for dx in (-67.5,67.5): s+=kreis(x+dx,y+147.3,40.5,"#ffd9c4",A)+bogen(x+dx,y+147.3,58,-20,-160,A)
    s+=bogen(x,y,92,110,215,D,6)+T(x-6,y+34,"Rad 54 Z",19,600)+T(x+168,y-178,"Oberarm",19,500)+T(x-67.5,y+226,"Servo 3",18,500)+T(x+67.5,y+226,"Servo 2",18,500)
    s+=T(x,y+278,"Schulter 1 : 3",24,600)+T(x,y+308,"Beide Servos drehen gleich, entgegen dem Arm.",19,400)
    x,y=880,290; s+=arm(x-121.5,y,x+200,y)+kreis(x,y,81,"#fff")+kreis(x-121.5,y,40.5,"#ffd9c4",A)+bogen(x-121.5,y,58,50,165,A)+bogen(x,y,215,8,38,D,6)
    s+=T(x,y+34,"Rad 36 Z",19,600)+T(x,y+58,"steht fest",17,400)+T(x+150,y+48,"Unterarm",19,500)+T(x-121.5,y+82,"Servo 4",18,500)+T(x-121.5,y+104,"fährt mit",17,400)
    s+=T(x,y+278,"Ellbogen 1 : 2",24,600)+T(x,y+308,"Das Ritzel rollt ab und dreht mit dem Arm.",19,400)
    return svg(s,"0 0 1200 620")
def nullung():
    s=T(500,40,"Warum Schulter und Ellbogen eine eigene Mitte brauchen",26,600)
    def uhr(cx,cy,r,a0,a1,t,u):
        p=lambda a,q:(cx+q*math.cos(math.radians(a)),cy-q*math.sin(math.radians(a))); (x0,y0),(x1,y1)=p(a0,r),p(a1,r)
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="#9aa0a8" stroke-width="3"/><path d="M{cx} {cy} L{x0:.1f} {y0:.1f} A{r} {r} 0 {int(abs(a1-a0)>180)} 0 {x1:.1f} {y1:.1f} Z" fill="{A}" fill-opacity=".28" stroke="{A}" stroke-width="3"/>'
                +T(cx,cy+r+32,t,21,600)+T(cx,cy+r+57,u,18,400))
    for y,n,a0,a1,i,w,m in ((165,"Schulter",12,108,3,288,"60°"),(435,"Ellbogen",-160,-8,2,304,"−84°")):
        s+=uhr(200,y,88,a0,a1,"Gelenk "+n,f"darf {a1-a0}° drehen")+pf(320,y,520,y)+T(420,y-16,f"Zahnrad 1 : {i}",20,500)+T(420,y+30,f"Mitte bei {m}",18,400)
        s+=uhr(650,y,88,90-w/2,90+w/2,"Servo",f"dreht dafür {w}°")+f'<path d="M650 {y} L650 {y+88}" stroke="{B}" stroke-width="5"/>'+T(860,y+66,"Grenze 0 / 4095",18,600)+L([(782,y+60),(658,y+76)],"#9aa0a8",2)+T(860,y-70,"Mitte 2048",18,600)+L([(802,y-76),(658,y-84)],"#9aa0a8",2)
    s+=T(500,625,"Kein Servo darf über die Grenze 0/4095 fahren. Liegt die Mitte richtig, bleibt links und rechts gleich viel Luft.",18,400)
    return svg(s,"0 0 1000 650")
def paket():
    s=T(500,44,"Ein Paket an alle Servos: „fahrt gleichzeitig zu euren Zielen“",26,600); x=40
    for t,u,w,f in (("FF FF","Start",110,"#e4e6e9"),("FE","an alle",90,"#e4e6e9"),("19","Länge",90,"#e4e6e9"),("83","gemeinsam",120,"#e4e6e9"),("2A 02","Zielposition",140,"#e4e6e9"),("01 00 08","Servo 1: 2048",160,"#ffd9c4"),("02 …","Servo 2 …",110,"#ffd9c4"),("xx","Prüfsumme",100,"#e4e6e9")):
        s+=f'<rect x="{x}" y="100" width="{w}" height="70" fill="{f}" stroke="{GR}" stroke-width="2"/>'+T(x+w/2,143,t,22,600)+T(x+w/2,200,u,17,400); x+=w
    s+=T(500,260,"4096 Schritte sind eine Umdrehung, ein Schritt also 0,088°. Das niedrige Byte kommt zuerst: 00 08 = 0x0800 = 2048.",17,400)
    return svg(s,"0 0 1000 290")
PLAN=dict(ueb=uebersicht(),zahn=zahnraeder(),null=nullung(),paket=paket())

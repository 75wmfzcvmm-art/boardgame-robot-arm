"""Übersicht: wie Software und Hardware zusammenhängen (SVG)."""
import sys; sys.path.insert(0,"/home/claude/anl_e"); sys.path.insert(0,__import__("os").path.dirname(__import__("os").path.abspath(__file__))+"/../elektronik-anleitung")
from plan import K,L,G,T,svg,R,B,W,O,U,D,E_
S="#fff4ec"
def pf(x0,y0,x1,y1,c="#50555c"):
    import math
    a=math.atan2(y1-y0,x1-x0); p=[(x1-16*math.cos(a+s),y1-16*math.sin(a+s)) for s in (.45,-.45)]
    return L([(x0,y0),(x1,y1)],c,4)+f'<path d="M{x1} {y1} L{p[0][0]:.1f} {p[0][1]:.1f} L{p[1][0]:.1f} {p[1][1]:.1f} Z" fill="{c}"/>'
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
     G("servos",L([(1250,490),(1340,490)],R),L([(1250,510),(1340,510)],B),L([(1250,530),(1340,530)],W),K(1340,455,200,110,"9 Servos",("Ziel hin,","Position zurück"),D,"#fff")),
     G("mech",pf(1440,455,1440,392),pf(1305,290,1305,192),T(1320,245,"trägt",18,400,"start"),K(1210,290,290,100,"Arm und Greifer",("bewegt Kamera und Figuren",),"#ffd9c4")),
     G("mensch",pf(200,480,200,367),K(80,480,240,80,"Du",("ziehst, dann Enter",),"#ffffff"))]
    return svg("".join(g),"0 0 1600 650")
def nullung():
    import math
    s=T(500,44,"Warum die Schulter einen eigenen Nullpunkt braucht",26,600)
    def uhr(cx,cy,r,a0,a1,t,u):
        p=lambda a,q:(cx+q*math.cos(math.radians(a)),cy-q*math.sin(math.radians(a)))
        (x0,y0),(x1,y1)=p(a0,r),p(a1,r); gr=1 if abs(a1-a0)>180 else 0
        o=f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="#9aa0a8" stroke-width="3"/><path d="M{cx} {cy} L{x0:.1f} {y0:.1f} A{r} {r} 0 {gr} 0 {x1:.1f} {y1:.1f} Z" fill="#ff4f00" fill-opacity=".28" stroke="#ff4f00" stroke-width="3"/>'
        return o+T(cx,cy+r+40,t,21,600)+T(cx,cy+r+68,u,18,400)
    s+=uhr(230,210,120,10,118,"Gelenk Schulter","braucht rund 110°")+pf(390,210,570,210)+T(480,195,"Riemen 1 : 3",20,500)
    s+=uhr(720,210,120,-70,254,"Servo der Schulter","dreht dafür rund 325°")
    s+='<path d="M720 210 L720 330" stroke="#1b1c1e" stroke-width="5"/>'+T(790,372-0,"",1)+T(610,345,"0 / 4095",19,600,"end")+L([(618,338),(712,322)],"#9aa0a8",2)
    s+=T(500,440,"Der Servo darf nie über die Grenze 0/4095 fahren. Deshalb liegt seine Mitte bei 60°, nicht bei 90°.",20,400)
    return svg(s,"0 0 1000 470")
def paket():
    s=T(500,44,"Ein Paket an alle Servos: „fahrt gleichzeitig zu euren Zielen“",26,600); x=40
    for t,u,w,f in (("FF FF","Start",110,"#e4e6e9"),("FE","an alle",90,"#e4e6e9"),("1C","Länge",90,"#e4e6e9"),("83","gemeinsam",120,"#e4e6e9"),("2A 02","Zielposition",140,"#e4e6e9"),("01 00 08","Servo 1: 2048",160,"#ffd9c4"),("02 …","Servo 2 …",110,"#ffd9c4"),("xx","Prüfsumme",100,"#e4e6e9")):
        s+=f'<rect x="{x}" y="100" width="{w}" height="70" fill="{f}" stroke="#50555c" stroke-width="2"/>'+T(x+w/2,143,t,22,600)+T(x+w/2,200,u,17,400); x+=w
    s+=T(500,260,"4096 Schritte sind eine Umdrehung, ein Schritt also 0,088°. Das niedrige Byte kommt zuerst: 00 08 = 0x0800 = 2048.",18,400)
    return svg(s,"0 0 1000 290")
PLAN=dict(ueb=uebersicht(),null=nullung(),paket=paket())

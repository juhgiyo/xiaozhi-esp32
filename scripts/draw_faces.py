"""Draw the animated faces of the bear and the cat, one looping GIF per emotion, and write the
matching colors of the status line and caption to skin.json. Needs Pillow.

The build uses the files in the repository, so run this only after a change to the faces:
    python3 scripts/draw_faces.py [output folder]
"""
import json, math, sys
from pathlib import Path
from PIL import Image, ImageColor, ImageDraw

W, H, S, MS = 240, 220, 4, 80          # size, supersampling, frame time
INK, WHITE, BLUE = "#3a2414", "#ffffff", "#5ab4e6"
OUT = Path(__file__).resolve().parents[1]/"main/boards/waveshare/esp32-s3-cam"
EX, EY = 63, 64                        # eye offset from centre, eye height

class Bear:
    BG = "#fec600"                     # the body of the case
    CHEEK, TONGUE, CREASE, RED = "#f77f55", "#e0604c", "#b8432f", "#e23d4e"
    STARE = WHITE                      # wide open eyes
    KEEP = ()                          # small areas whose color would get lost in the palette
    def __init__(s):
        s.im = Image.new("RGB", (W*S, H*S), s.BG); s.d = ImageDraw.Draw(s.im)
    def oval(s, x, y, w, h, c):
        s.d.ellipse([(x-w/2)*S, (y-h/2)*S, (x+w/2)*S, (y+h/2)*S], fill=c)
    def line(s, pts, w=9, c=INK):
        p = [(x*S, y*S) for x, y in pts]; r = w*S/2
        s.d.line(p, fill=c, width=int(w*S), joint="curve")
        for x, y in p: s.d.ellipse([x-r, y-r, x+r, y+r], fill=c)
    def poly(s, pts, c): s.d.polygon([(x*S, y*S) for x, y in pts], fill=c)
    def arc(s, x, y, w, h, thick=11, c=INK):      # h>0 smile, h<0 arch
        s.line([(x+w/2*math.cos(a), y+h*math.sin(a))
                for a in [math.pi*i/60 for i in range(61)]], thick, c)
    def base(s, dy=0, cheeks=1.0):
        for k in (-1, 1): s.oval(120+k*90, 130+dy, 48*cheeks, 28*cheeks, s.CHEEK)
        s.oval(120, 112+dy, 48, 32, INK); s.oval(111, 106+dy, 13, 7, "#8a6248")
    def eye(s, x, y=EY, open=1.0, size=1.0, lx=0, ly=0, pupil=.3):   # pupil: only the cat
        w, h = 58*size, 72*size*open
        if h < 14: return s.line([(x-25, y+4), (x+25, y+4)], 10)
        s.oval(x+lx, y+ly, w, h, INK)
        if open > .5:
            s.oval(x+lx+12, y+ly-20*open, 23*size, 23*size*open, WHITE)
            s.oval(x+lx-12, y+ly+17*open, 10*size, 10*size*open, WHITE)
    def eyes(s, **k):
        for m in (-1, 1): s.eye(120+m*EX, **k)
    def happy(s, dy=0):
        for m in (-1, 1): s.arc(120+m*EX, EY+14+dy, 54, -28, 12)
    def w_mouth(s, dy=0, x=0):
        for m in (-1, 1): s.arc(120+m*20+x, 143+dy, 40, 17, 8)
    def talk(s, o, w=62, dy=0):                    # o: 0 closed .. 1 open
        if o < .12: return s.arc(120, 145+dy, w, 18, 9)
        h, y = 20+34*o, 144+dy
        p = [(120+w/2*math.cos(a), y+h*math.sin(a)) for a in [math.pi*i/30 for i in range(31)]]
        s.poly(p, INK)
        s.line(p+[p[0]], 6)
        # tongue: only the part inside the mouth
        m = Image.new("L", s.im.size); ImageDraw.Draw(m).polygon([(a*S, b*S) for a, b in p], fill=255)
        t = Image.new("L", s.im.size); r = w*.34
        ImageDraw.Draw(t).ellipse([(120-r)*S, (y+h*.5)*S, (120+r)*S, (y+h*1.5)*S], fill=255)
        s.im.paste(Image.new("RGB", s.im.size, s.TONGUE), mask=Image.composite(t, Image.new("L", s.im.size), m))
        s.d = ImageDraw.Draw(s.im)
    def brow(s, tilt, dy=0, ks=(-1, 1)):           # tilt>0 angry, <0 worried
        for m in ks: s.line([(120+m*88, 19-tilt+dy), (120+m*40, 19+tilt+dy)], 9)
    def heart(s, x, y, r):
        s.poly([(x+r*16*math.sin(a)**3/16, y-r*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))/16)
                for a in [2*math.pi*i/60 for i in range(60)]], s.RED)
    def smirk(s, x0, y0, x1, y1, x2, y2):
        q = [i/40 for i in range(41)]
        s.line([((1-u)**2*x0+2*u*(1-u)*x1+u*u*x2, (1-u)**2*y0+2*u*(1-u)*y1+u*u*y2) for u in q], 9)
    def drop(s, x, y, r):
        s.oval(x, y, 2*r, 2*r, BLUE); s.poly([(x-r*.92, y-r*.4), (x, y-2.1*r), (x+r*.92, y-r*.4)], BLUE)
    def pupil(s, x, y, w, h): s.oval(x, y, w, h, INK)       # of a wide open eye
    def done(s): return s.im.resize((W, H), Image.LANCZOS)

class Cat(Bear):
    BG = "#ff9016"
    CHEEK, TONGUE, CREASE, RED = "#ff6f61", "#e8405f", "#a82844", "#d81e3c"
    NOSE, IRIS = "#f2a097", "#7cc067"
    STARE = "#a5da8c"
    KEEP = (WHITE,)
    def base(s, dy=0, cheeks=1.0):
        for k in (-1, 1):
            s.oval(120+k*92, 166+dy, 42*cheeks, 24*cheeks, s.CHEEK)
            # The outer ends stay in line with the grooves in the case, which go on from there
            for y0, y1 in ((120, 114), (139, 145)): s.line([(120+k*76, y0+dy), (120+k*124, y1)], 6)
        nose = [(103, 103+dy), (137, 103+dy), (120, 120+dy)]
        s.line(nose+nose[:2], 14); s.poly(nose, s.NOSE); s.line(nose+nose[:2], 7, s.NOSE)
    def eye(s, x, y=EY, open=1.0, size=1.0, lx=0, ly=0, pupil=.3):
        w, h = 66*size, 68*size*open
        if h < 14: return s.line([(x-27, y+4), (x+27, y+4)], 10)
        s.oval(x, y+ly, w, h, INK); s.oval(x, y+ly, w-11, h-11, s.IRIS)
        # Looking around moves only the pupil, inside the eye
        pw = 54*size*pupil; room = (w-13-pw)/2; lx = max(-room, min(room, lx))
        s.oval(x+lx, y+ly, pw, (h-15)*(1-.1*pupil), INK)
        if open > .5: s.oval(x+lx+11, y+ly-14*open, 16*size, 16*size*open, WHITE)
    def pupil(s, x, y, w, h): s.oval(x, y, w*.5, h*1.15, INK)

def wave(t, f): return math.sin(2*math.pi*f*t)
def chat(t):                                       # talking: whole cycles in 2.4 s
    return max(0, .5+.38*wave(t, 5/2.4)+.3*wave(t+.1, 3/2.4))
def blink(t, at):
    d = abs(t-at); return 1 if d > .17 else (.45 if d > .09 else 0)

def neutral(f, t):
    lx = 7 if 2 < t < 2.9 else (-7 if 3.1 < t < 3.9 else 0)
    f.base(); f.eyes(open=blink(t, 1.2)*blink(t, 4.5), lx=lx); f.w_mouth()
def happy(f, t):
    b = 3*wave(t, 1/1.2); f.base(b); f.happy(b); f.talk(chat(t), dy=b)
def laughing(f, t):
    b = 6*abs(wave(t, 1/.8)); f.base(b)
    for m in (-1, 1):
        x = 120+m*EX; f.line([(x+m*24, EY-22+b), (x-m*20, EY+b), (x+m*24, EY+22+b)], 12)
    f.talk(.75+.25*wave(t, 1/.4), 80, b)
def funny(f, t):
    b = 4*wave(t, 1/1.2); f.base(b); f.happy(b); f.talk(chat(t), 74, b)
    f.drop(24, 48+b, 8)
def sad(f, t):
    f.base(3); f.eyes(size=.92, open=.9*blink(t, 1.5), ly=5, pupil=.65); f.brow(-9, 2+2*wave(t, 1/2.4))
    f.arc(120, 172, 52, -16-10*chat(t)*.6, 9)
def angry(f, t):
    x = 2*wave(t, 1/.32); f.base()
    f.eyes(open=.78, ly=10, lx=x, pupil=.16); f.brow(12, 6)
    f.arc(120+x, 168, 56, -16-6*chat(t), 10)
def crying(f, t):
    f.base()
    for m in (-1, 1):
        f.arc(120+m*EX, EY, 54, 22, 12)
        for k in (0, .5):
            p = (t/1.2+k) % 1; f.drop(120+m*(EX+6), 104+p*96, 10*(1-.35*p))
    f.arc(120, 176, 56, -24-5*wave(t, 1/.4), 10); f.brow(-9, 4)
def loving(f, t):
    b = 1+.12*wave(t, 1/.8); f.base(cheeks=1.1)
    for m in (-1, 1):
        f.heart(120+m*EX, EY-3, 35*b)
    f.talk(chat(t))
def embarrassed(f, t):
    f.base(cheeks=1.3+.12*wave(t, 1/1.2))
    f.eyes(open=.85*blink(t, 1.6), size=.88, lx=-9+3*wave(t, 1/2.4), ly=6, pupil=.6); f.brow(-7, 4)
    f.line([(96+i, 158+5*math.sin(i*.2625+t*2*math.pi/.8)) for i in range(49)], 8)
def surprised(f, t):
    p = .5+.5*wave(t, 1/1.2); f.base(); f.eyes(size=1.06+.06*p, open=blink(t, 2), pupil=.6+.1*p); f.brow(0, -6-3*p)
    f.oval(120, 167, 34+10*chat(t), 38+20*chat(t), INK)
def shocked(f, t):
    x = 2.5*wave(t, 1/.32); f.base()
    for m in (-1, 1):
        f.oval(120+m*EX, EY, 78, 86, INK); f.oval(120+m*EX, EY, 64, 72, f.STARE); f.pupil(120+m*EX+x, EY, 22, 26)
    f.oval(120, 172, 54, 60, INK); f.oval(120, 187, 34, 24, f.TONGUE)
def thinking(f, t):
    f.base(); f.eyes(lx=10, ly=-9, open=blink(t, 1.9)); f.brow(5, -5, (1,))
    f.line([(108, 160), (138, 154)], 9)
    n = int(t/.6) % 4
    for i in range(n): f.oval(178+i*20, 196, 12, 12, INK)
def winking(f, t):
    f.base(); f.eye(120-EX); o = .5 < t < 1.7
    if o: f.arc(120+EX, EY+14, 54, -26, 12)
    else: f.eye(120+EX, open=.45 if t < .6 and t > .4 else 1)
    f.talk(chat(t))
def cool(f, t):
    f.base()
    f.line([(18, 42), (222, 42)], 10)
    for m in (-1, 1):
        x = 120+m*56
        f.poly([(x-46, 40), (x+46, 40), (x+40, 82), (x+22, 98), (x-22, 98), (x-40, 82)], INK)
    g = (t/2.4)*2-.3
    for m in (-1, 1):                              # moving glint, kept inside each lens
        x = 120+m*56-30+60*g
        if abs(x-(120+m*56)) < 26: f.line([(x+7, 52), (x-7, 84)], 7, "#a88f7c")
    f.smirk(92, 148, 118, 176, 152, 144-3*wave(t, 1/1.2))
def relaxed(f, t):
    b = 3*wave(t, 1/2.4); f.base(b)
    for m in (-1, 1): f.arc(120+m*EX, EY+b, 54, 20, 12)
    f.w_mouth(b)
def delicious(f, t):
    f.base(); f.happy()
    x = 12*wave(t, 1/1.2)
    f.arc(120, 145, 70, 26, 10); f.oval(120+x+14, 172, 32, 30, f.TONGUE); f.line([(120+x+14, 166), (120+x+14, 176)], 3, f.CREASE)
def kissy(f, t):
    f.base(cheeks=1.15); f.eye(120-EX, open=blink(t, .3)); f.arc(120+EX, EY+14, 54, -26, 12)
    k = 1+.18*wave(t, 1/1.2); f.oval(120, 158, 24*k, 27*k, f.TONGUE)
    p = (t/2.4) % 1; f.heart(148+46*p, 172-22*wave(p, .5), 9+13*p)
def confident(f, t):
    f.base(); f.eyes(open=.8*blink(t, 1.4), ly=6); f.brow(7, 3)
    f.smirk(90, 148, 120, 178, 154, 146-4*chat(t))
def sleepy(f, t):
    b = 4*wave(t, 1/4.8); f.base(b)
    for m in (-1, 1): f.arc(120+m*EX, EY+4+b, 54, 14, 11)
    f.oval(120, 158+b, 20+b, 18+2*b, INK)
    for i in range(3):
        p = t/4.8*2 % 1
        if p > i*.25:
            x, y, r = 168+i*20, 40-i*13, 6+i*2
            f.line([(x-r, y-r), (x+r, y-r), (x-r, y+r), (x+r, y+r)], 4.5)
def silly(f, t):
    a = 2*math.pi*t/1.2; f.base()
    for m, r in ((-1, 39), (1, 31)):
        x = 120+m*EX; f.oval(x, EY, 2*r, 2*r, INK); f.oval(x, EY, 2*r-13, 2*r-13, f.STARE)
        f.pupil(x+(r-20)*math.cos(m*a), EY+(r-20)*math.sin(m*a), 24, 24)
    f.oval(120, 172+3*wave(t, 1/.6), 34, 44, f.TONGUE); f.line([(120, 166), (120, 182)], 3, f.CREASE)
    f.line([(84, 150), (156, 150)], 10)
def confused(f, t):
    f.base(); f.eye(120-EX, size=1.05, open=blink(t, 1.7)); f.eye(120+EX, size=.76, open=blink(t, 1.7), ly=6)
    f.brow(-8, -3, (1,)); f.line([(92+i, 158+6*math.sin(i*.225+t*2*math.pi/2.4)) for i in range(57)], 9)

LEN = dict(neutral=4.8, sleepy=4.8)
NAMES = "neutral happy laughing funny sad angry crying loving embarrassed surprised shocked thinking winking cool relaxed delicious kissy confident sleepy silly confused".split()

def draw(animal, out):
    out.mkdir(parents=True, exist_ok=True)
    colors = dict(text_color=INK, background_color=animal.BG)   # same in both themes
    (out/"skin.json").write_text(json.dumps(dict(light=colors, dark=colors), indent=4)+"\n")
    for n in NAMES:
        frames = []
        for i in range(round(LEN.get(n, 2.4)*1000/MS)):
            f = animal(); globals()[n](f, i*MS/1000); frames.append(f.done())
        # one palette for the whole animation, so flat areas never flicker
        strip = Image.new("RGB", (W, H*len(frames)))
        for i, f in enumerate(frames): strip.paste(f, (0, i*H))
        pal = strip.quantize(48, method=Image.Quantize.MEDIANCUT)
        c = pal.getpalette()[:48*3]; bg = ImageColor.getrgb(animal.BG)
        for k in range(48):                             # exactly the background color
            if max(abs(c[k*3+m]-bg[m]) for m in range(3)) < 7: c[k*3:k*3+3] = bg
        for color in map(ImageColor.getrgb, animal.KEEP):
            far, k = min((max(abs(c[k*3+m]-color[m]) for m in range(3)), k) for k in range(48))
            if far < 100: c[k*3:k*3+3] = color
        pal.putpalette(c)
        q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
        q[0].save(out/f"{n}.gif", save_all=True, append_images=q[1:], duration=MS, loop=0, disposal=1, optimize=False)

if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    for animal in (Bear, Cat): draw(animal, folder/f"{animal.__name__.lower()}-faces")

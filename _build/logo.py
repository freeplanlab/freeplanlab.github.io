import json, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

SRC="/tmp/site/assets/fonts/inter-var.woff2"
OUT="/tmp/site/assets/logo"

def load(weight):
    f=TTFont(SRC)
    f=instantiateVariableFont(f,{"wght":weight},inplace=True,updateFontNames=False)
    return f

F800=load(800)
UPEM=F800["head"].unitsPerEm
CAP=F800["OS/2"].sCapHeight
print("upem",UPEM,"cap",CAP,"capratio",CAP/UPEM)

def text_path(font, text, size, tracking_em=0.0, x=0.0, baseline=0.0):
    gs=font.getGlyphSet(); cmap=font.getBestCmap(); hmtx=font["hmtx"]
    s=size/UPEM; track=tracking_em*size
    d=[]; cx=x
    for ch in text:
        gn=cmap.get(ord(ch))
        if gn is None: raise SystemExit("no glyph for %r"%ch)
        pen=SVGPathPen(gs)
        tp=TransformPen(pen,(s,0,0,-s,cx,baseline))
        gs[gn].draw(tp)
        d.append(pen.getCommands())
        cx += hmtx[gn][0]*s + track
    width = cx - x - (track if text else 0)
    return " ".join(p for p in d if p), width

def cap_px(size): return CAP/UPEM*size

INK="#14120F"; YEL="#FACC15"; WHT="#FFFFFF"

def svg(w,h,body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %g %g" width="%g" height="%g" role="img">%s</svg>'
            % (w,h,w,h,body))

def r2(v): return round(v,2)

def plate(w,h,r,fill=INK,extra=""):
    return '<rect x="0" y="0" width="%g" height="%g" rx="%g" fill="%s"%s/>'%(w,h,r,fill,extra)

def centre_baseline(h,size): return h/2 + cap_px(size)/2

# ---------------- option 1: the name inside a dark plate ----------------
def o1(H):
    size=0.445*H; track=-0.022
    _,tw=text_path(F800,"FreePlan Lab",size,track)
    pad=0.36*H; w=tw+2*pad
    d,_=text_path(F800,"FreePlan Lab",size,track,x=pad,baseline=centre_baseline(H,size))
    body=plate(w,H,0.27*H)
    body+='<rect x="0.5" y="0.5" width="%g" height="%g" rx="%g" fill="none" stroke="%s" stroke-width="1" stroke-opacity=".55"/>'%(w-1,H-1,0.27*H,YEL)
    body+='<path d="%s" fill="%s"/>'%(d,WHT)
    return svg(r2(w),H,body),w

# ---------------- option 2: glyph badge + name, one plate ----------------
def o2(H):
    size=0.425*H; track=-0.02
    _,tw=text_path(F800,"FreePlan Lab",size,track)
    pad=0.24*H; badge=0.62*H; gap=0.28*H
    w=pad+badge+gap+tw+pad
    by=(H-badge)/2
    body=plate(w,H,0.27*H)
    body+='<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>'%(r2(pad),r2(by),r2(badge),r2(badge),r2(0.19*badge),YEL)
    fs=0.52*badge
    _,fw=text_path(F800,"F",fs,0)
    fx=pad+(badge-fw)/2; fb=by+badge/2+cap_px(fs)/2
    fd,_=text_path(F800,"F",fs,0,x=fx,baseline=fb)
    body+='<path d="%s" fill="%s"/>'%(fd,INK)
    td,_=text_path(F800,"FreePlan Lab",size,track,x=pad+badge+gap,baseline=centre_baseline(H,size))
    body+='<path d="%s" fill="%s"/>'%(td,WHT)
    return svg(r2(w),H,body),w

# ---------------- option 3: FPL monogram + rule + name ----------------
def o3(H):
    msize=0.395*H; nsize=0.355*H
    _,mw=text_path(F800,"FPL",msize,-0.01)
    _,nw=text_path(F800,"FreePlan Lab",nsize,-0.005)
    pad=0.30*H; gap=0.26*H; rule=1.5
    w=pad+mw+gap+rule+gap+nw+pad
    body=plate(w,H,0.27*H)
    md,_=text_path(F800,"FPL",msize,-0.01,x=pad,baseline=centre_baseline(H,msize))
    body+='<path d="%s" fill="%s"/>'%(md,YEL)
    rx=pad+mw+gap
    body+='<rect x="%g" y="%g" width="%g" height="%g" fill="%s" fill-opacity=".45"/>'%(r2(rx),r2(0.22*H),rule,r2(0.56*H),YEL)
    nd,_=text_path(F800,"FreePlan Lab",nsize,-0.005,x=rx+rule+gap,baseline=centre_baseline(H,nsize))
    body+='<path d="%s" fill="%s"/>'%(nd,WHT)
    return svg(r2(w),H,body),w

# ---------------- square marks (favicon / avatar) ----------------
def sq1(S):
    body=plate(S,S,0.22*S)
    body+='<rect x="0.5" y="0.5" width="%g" height="%g" rx="%g" fill="none" stroke="%s" stroke-width="1" stroke-opacity=".55"/>'%(S-1,S-1,0.22*S,YEL)
    size=0.52*S
    d,dw=text_path(F800,"FL",size,-0.03,x=(S-dw)/2 if False else 0,baseline=centre_baseline(S,size))
    _,tw=text_path(F800,"FL",size,-0.03)
    d,_=text_path(F800,"FL",size,-0.03,x=(S-tw)/2,baseline=centre_baseline(S,size))
    body+='<path d="%s" fill="%s"/>'%(d,WHT)
    return svg(S,S,body)

def sq2(S):
    body='<rect width="%g" height="%g" rx="%g" fill="%s"/>'%(S,S,0.22*S,YEL)
    size=0.62*S
    d,dw=text_path(F800,"F",size,0)
    d,_=text_path(F800,"F",size,0,x=(S-dw)/2,baseline=centre_baseline(S,size))
    body+='<path d="%s" fill="%s"/>'%(d,INK)
    return svg(S,S,body)

def sq3(S):
    body=plate(S,S,0.22*S)
    size=0.34*S
    _,tw=text_path(F800,"FPL",size,-0.02)
    d,_=text_path(F800,"FPL",size,-0.02,x=(S-tw)/2,baseline=centre_baseline(S,size))
    body+='<path d="%s" fill="%s"/>'%(d,YEL)
    return svg(S,S,body)

# ---- what the site ships: option 2, glyph badge plus the name in one plate ----
# Text is converted to outlines from the self-hosted Inter at wght 800, so the
# files render the same everywhere without the font loading (the tab icon cannot
# load a webfont). Re-run this file to regenerate both marks after a change.
HDR=36
lockup,w=o2(HDR)
open(os.path.join(OUT,"freeplanlab-lockup.svg?v=2"),"w").write(lockup+"\n")
mark=sq2(48)
open(os.path.join(OUT,"freeplanlab-mark.svg"),"w").write(mark+"\n")
print("freeplanlab-lockup.svg  %gx%d  (name set at %.1fpx)"%(w,HDR,0.425*HDR))
print("freeplanlab-mark.svg    48x48")
print("header heights: 34px desktop, 30px phone; hero clamp(40px,6.2vw,62px), 38px phone")

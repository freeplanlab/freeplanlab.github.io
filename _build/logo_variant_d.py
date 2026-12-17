# Variant D: the avatar tile and the name straight on the background, no plate.
# Two files: the name in site ink for the white bar, and in white for the dark hero.
# Inter 800 outlined to paths, so no font has to load. Re-run to regenerate.
import base64, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

SRC="/tmp/site/assets/fonts/inter-var.woff2"
AV="/tmp/site/assets/channel-avatar.jpg"
OUT="/tmp/site/assets/logo"
f=instantiateVariableFont(TTFont(SRC),{"wght":800},inplace=True,updateFontNames=False)
UPEM=f["head"].unitsPerEm; CAP=f["OS/2"].sCapHeight

def text_path(text,size,tracking_em=0.0,x=0.0,baseline=0.0):
    gs=f.getGlyphSet(); cmap=f.getBestCmap(); hmtx=f["hmtx"]; s=size/UPEM; tr=tracking_em*size
    d=[]; cx=x
    for ch in text:
        gn=cmap[ord(ch)]; pen=SVGPathPen(gs); gs[gn].draw(TransformPen(pen,(s,0,0,-s,cx,baseline)))
        d.append(pen.getCommands()); cx+=hmtx[gn][0]*s+tr
    return " ".join(p for p in d if p), cx-x-(tr if text else 0)

def cap_px(size): return CAP/UPEM*size

INK="#14120F"; WHT="#FFFFFF"
b64=base64.b64encode(open(AV,'rb').read()).decode()
H=36
size=0.425*H; track=-0.02; badge=0.62*H; gap=0.30*H; by=(H-badge)/2
_,tw=text_path("FreePlan Lab",size,track)
w=badge+gap+tw
def build(name_colour):
    s=('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %g %g" width="%g" height="%g" role="img">'
       '<defs><clipPath id="av"><rect x="0" y="%g" width="%g" height="%g" rx="%g"/></clipPath></defs>'
       '<image x="0" y="%g" width="%g" height="%g" preserveAspectRatio="xMidYMid slice" clip-path="url(#av)" xlink:href="data:image/jpeg;base64,%s"/>'
       % (round(w,2),H,round(w,2),H, round(by,2),round(badge,2),round(badge,2),round(0.19*badge,2), round(by,2),round(badge,2),round(badge,2),b64))
    td,_=text_path("FreePlan Lab",size,track,x=badge+gap,baseline=H/2+cap_px(size)/2)
    return s+'<path d="%s" fill="%s"/></svg>'%(td,name_colour)

for fn,col in (("variant-d-light.svg",INK),("variant-d-dark.svg",WHT)):
    open(os.path.join(OUT,fn),"w").write(build(col)+"\n")
    print(fn, os.path.getsize(os.path.join(OUT,fn)), "bytes", "width %.2f"%w)

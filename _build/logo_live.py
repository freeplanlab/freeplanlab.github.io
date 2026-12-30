# The live lockup at the numbers from the adjuster code:
# mark 34, name 25, gap 23, plate #14120F, name #F3A64C, avatar mark.
import base64
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

SRC="/tmp/site/assets/fonts/inter-var.woff2"
AV="/tmp/site/assets/channel-avatar.jpg"
OUT="/tmp/site/assets/logo/freeplanlab-lockup.svg"
f=instantiateVariableFont(TTFont(SRC),{"wght":800},inplace=True,updateFontNames=False)
UPEM=f["head"].unitsPerEm; CAP=f["OS/2"].sCapHeight

BADGE=34.0; NAME=25.0; GAP=23.0; PLATE="#14120F"; INK="#F3A64C"
PADL=0.387*BADGE; PADV=0.3065*BADGE; PADR=0.41*BADGE
RAD=0.4355*BADGE

def text_path(text,size,tracking_em=0.0,x=0.0,baseline=0.0):
    gs=f.getGlyphSet(); cmap=f.getBestCmap(); hmtx=f["hmtx"]; s=size/UPEM; tr=tracking_em*size
    d=[]; cx=x
    for ch in text:
        gn=cmap[ord(ch)]; pen=SVGPathPen(gs); gs[gn].draw(TransformPen(pen,(s,0,0,-s,cx,baseline)))
        d.append(pen.getCommands()); cx+=hmtx[gn][0]*s+tr
    return " ".join(p for p in d if p), cx-x-(tr if text else 0)

def cap_px(size): return CAP/UPEM*size
b64=base64.b64encode(open(AV,'rb').read()).decode()
H=BADGE+2*PADV
_,tw=text_path("FreePlan Lab",NAME,-0.02)
W=PADL+BADGE+GAP+tw+PADR
name_x=PADL+BADGE+GAP
base=H/2+cap_px(NAME)/2
td,_=text_path("FreePlan Lab",NAME,-0.02,x=name_x,baseline=base)
svg=('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %g %g" width="%g" height="%g" role="img">'
 '<defs><clipPath id="av"><rect x="%g" y="%g" width="%g" height="%g" rx="%g"/></clipPath></defs>'
 '<rect x="0" y="0" width="%g" height="%g" rx="%g" fill="%s"/>'
 '<image x="%g" y="%g" width="%g" height="%g" preserveAspectRatio="xMidYMid slice" clip-path="url(#av)" xlink:href="data:image/jpeg;base64,%s"/>'
 '<path d="%s" fill="%s"/></svg>') % (
 round(W,2),round(H,2),round(W,2),round(H,2),
 round(PADL,2),round(PADV,2),BADGE,BADGE,round(0.19*BADGE,2),
 round(W,2),round(H,2),round(RAD,2),PLATE,
 round(PADL,2),round(PADV,2),BADGE,BADGE,b64,
 td,INK)
open(OUT,'w').write(svg)
print("wrote",OUT,"box",round(W,2),"x",round(H,2))

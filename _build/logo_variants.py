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
# ---- variant A: avatar in the yellow badge's place, name still inside the plate ----
size=0.425*H; track=-0.02; pad=0.24*H; badge=0.62*H; gap=0.28*H
_,tw=text_path("FreePlan Lab",size,track); w=pad+badge+gap+tw+pad; by=(H-badge)/2
body=('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %g %g" width="%g" height="%g" role="img">'
      '<defs><clipPath id="av"><rect x="%g" y="%g" width="%g" height="%g" rx="%g"/></clipPath></defs>'
      '<rect x="0" y="0" width="%g" height="%g" rx="%g" fill="%s"/>'
      '<image x="%g" y="%g" width="%g" height="%g" preserveAspectRatio="xMidYMid slice" clip-path="url(#av)" xlink:href="data:image/jpeg;base64,%s"/>'
      % (round(w,2),H,round(w,2),H, pad,by,badge,badge,0.19*badge, round(w,2),H,0.27*H,INK, pad,by,badge,badge,b64))
td,_=text_path("FreePlan Lab",size,track,x=pad+badge+gap,baseline=H/2+cap_px(size)/2)
body+='<path d="%s" fill="%s"/></svg>'%(td,WHT)
open(os.path.join(OUT,"variant-a-avatar-lockup.svg"),"w").write(body+"\n")
# ---- variant B: the avatar alone, no plate, no name ----
S=36; r=0.26*S
vb=('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 %g %g" width="%g" height="%g" role="img">'
    '<defs><clipPath id="av"><rect width="%g" height="%g" rx="%g"/></clipPath></defs>'
    '<image width="%g" height="%g" preserveAspectRatio="xMidYMid slice" clip-path="url(#av)" xlink:href="data:image/jpeg;base64,%s"/></svg>'
    % (S,S,S,S,S,S,round(r,2),S,S,b64))
open(os.path.join(OUT,"variant-b-avatar-only.svg"),"w").write(vb+"\n")
print("variant-a width %.2f, variant-b %dx%d"%(w,S,S))
for n in ("variant-a-avatar-lockup.svg","variant-b-avatar-only.svg"):
    print(n, os.path.getsize(os.path.join(OUT,n)), "bytes")

"""A hotbar square with a fish, drawn like the game does it (compared with a tester's recording). Needs the
font that comes with an installed Roblox; FONTS is None without it."""
import glob
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from autofisch.mutations import COLOURS

FONTS = next(iter(glob.glob(os.path.expandvars("%LOCALAPPDATA%/Roblox/Versions/*/content/fonts"))), None)
D, STROKE = FONTS, 3


def font(it,s): return ImageFont.truetype(D+("/SourceSansPro-It.ttf" if it else "/SourceSansPro-Semibold.ttf"),s)
COL = {n: c[0] if len(c) == 1 else tuple((a + b) // 2 for a, b in zip(*c)) for n, c in COLOURS.items()}
def colour(w,rng):
    return COL.get(w) or tuple(int(v) for v in rng.integers(60,256,3))
def tile(words,name,kg,t=67,seed=0,bg=None,cols=None):
    """words: tags; drawn at 4x and made smaller, like the game does it"""
    k=4; T=t*k; rng=np.random.default_rng(seed)
    im=Image.new("RGB",(T,T),(33,35,33)); d=ImageDraw.Draw(im)
    for y in range(T//2,T): d.line((0,y,T,y),fill=tuple(int(a+(b-a)*((y-T/2)/(T/2))**2) for a,b in zip((33,35,33),(75,30,120))))
    d.ellipse((.22*T,.25*T,.8*T,.75*T),fill=(62,36,95))
    fs=int(.158*T); I,N=font(1,fs),font(0,fs)
    items=[(w,(cols or {}).get(w) or colour(w,rng),I if w in("Shiny","Sparkling","Alpha") else N) for w in words]+[(w,(255,255,255),N) for w in name.split()]
    rows=[[]]; sp=d.textlength(" ",font=N); wd=lambda r:sum(d.textlength(w,font=f) for w,_,f in r)+sp*(len(r)-1)
    for it in items:
        if rows[-1] and wd(rows[-1]+[it])>.95*T: rows.append([])
        rows[-1].append(it)
    n=len(rows); st=.195*T; y0=.52*T-(n-1)/2*st
    for i,r in enumerate(rows):
        x=(T-wd(r))/2
        for w,c,f in r:
            d.text((x,y0+i*st),w,font=f,fill=c,anchor="lm",stroke_width=STROKE,stroke_fill=(255,255,255) if w in("Mourned","Decayed") else (18,18,18)); x+=d.textlength(w,font=f)+sp
    d.ellipse((.05*T,.85*T,.17*T,.97*T),outline=(110,230,130),width=10)
    d.text((.97*T,.88*T),kg,font=font(0,int(.18*T)),fill=(180,178,170),anchor="rm",stroke_width=k//2,stroke_fill=(20,20,20))
    d.text((.1*T,.14*T),"8",font=font(0,int(.17*T)),fill=(190,190,190),anchor="mm")
    im=np.array(im.resize((t,t),Image.LANCZOS)); im[:1]=im[-1:]=255; im[:,:1]=im[:,-1:]=255
    out=np.full((t+20,t+20,3),90,np.uint8); out[10:10+t,10:10+t]=im
    return out[:,:,::-1].copy(),(10,10,t),n

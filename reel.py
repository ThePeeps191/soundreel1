"""Render the synchronized score over the live-action video supplied by URL."""
from functools import lru_cache
from pathlib import Path
import subprocess as sp
import numpy as np
import cv2
from PIL import Image, ImageFont, ImageDraw
from scipy.ndimage import median_filter,gaussian_filter1d
import soundfile as sf
from synth import S,PRE,LEN,TAU,D,hits,chirp
import sys
fps=60
W,H=1080,1920
ink=(14,14,16)
paper=(253,253,252)
B=Path('work/frames.rgb')
# Decode once using libdav1d. The film runs at its original frame rate.
if not B.exists() or B.stat().st_size != 579*864*486*3:
    sp.run(['ffmpeg','-y','-loglevel','error','-i','reference/polyester.mp4','-vf','scale=864:486:flags=lanczos','-an','-pix_fmt','rgb24','-f','rawvideo',str(B)],check=True)
film=np.memmap(B,mode='r',dtype=np.uint8).reshape(-1,486,864,3)
d=np.load('work/score.npz')
live=dict(np.load('work/live.npz'))
music=sf.read('Polyester.wav')[0].mean(axis=1)
fonts='/System/Library/Fonts/'
@lru_cache(None)
def face(n,s):
    if n in ['bold','medium','regular']:
        return ImageFont.truetype(fonts+'HelveticaNeue.ttc',s,index={'bold':1,'medium':10,'regular':0}[n])
    return ImageFont.truetype(fonts+'Supplemental/STIXGeneral'+('Italic' if n=='i' else '')+'.otf',s)
def center(draw,y,st,font,col=ink,x=540):
    l,t,r,b=draw.textbbox((0,0),st,font=font)
    draw.text((round(x-(l+r)/2),round(y-(t+b)/2)),st,font=font,fill=col)
def mathline(draw,y,runs,size=42,x=540):
    width=0; boxes=[]
    expanded=[]
    for txt,style,*args in runs:
        partial=''
        for ch in txt:
            if ch in '₁₂₃ₖᵢₘ₌₀²⁵⁶⁴⁸ᵘ':
                if partial:expanded.append((partial,style,*args))
                partial=''
                sub='123kim=025648u'['₁₂₃ₖᵢₘ₌₀²⁵⁶⁴⁸ᵘ'.index(ch)]
                if ch in '²⁵⁶⁴⁸ᵘ' and expanded and expanded[-1][-1]==round(size*.22):
                    overlap = 3 if ch in '²⁴' else 1
                    # Superscripts over the lower limit, with advance set by both boxes.
                    delta=sum(face(run[1],run[2]).getlength(run[0]) for run in expanded[-overlap:])
                    expanded.append(('', 'm', 8, 0, -delta))
                expanded.append((sub,'m' if (sub.isdigit() or sub=='=') else 'i',int(size*.67),round(size*(-.42 if ch in '²⁵⁶⁴⁸ᵘ' else .22))))
            else:partial+=ch
        if partial:expanded.append((partial,style,*args))
    for data in expanded:
        st,sty,*params=data
        f=face(sty[0],params[0] if params else size)
        w=f.getlength(st) if len(params)<3 else params[2]
        pad=9 if '*' in sty else 0
        boxes.append((st,f,w,pad,params[1] if len(params)>1 else 0))
        width+=w+2*pad
    x-=width/2
    for st,f,w,pad,shift in boxes:
        if pad:draw.rectangle((round(x),y-int(size*.88)+shift,round(x+2*pad+w),y+int(size*.26)+shift),fill=ink)
        draw.text((round(x+pad),y+shift),st,font=f,anchor='ls',fill='white' if pad else ink)
        x+=w+2*pad
def line(im,points,color,thick=2):
    cv2.polylines(im,[np.rint(np.array(points)*16).astype('int32')],False,color,thick,cv2.LINE_AA,shift=4)
def dot(im,x,y,r,light=False):
    x,y=round(x),round(y)
    patch=im[y-39:y+40,x-39:x+40]
    buf=patch.copy()
    cv2.circle(buf,(39,39),int(r*2.22),ink,-1,cv2.LINE_AA)
    cv2.addWeighted(buf,.19,patch,.81,0,dst=patch)
    cv2.circle(im,(x,y),int(r+2),(251,251,251),-1,cv2.LINE_AA)
    cv2.circle(im,(x,y),int(r),ink if not light else (46,46,49),-1,cv2.LINE_AA)
base=Image.new('RGB',(W,H),paper)
center(ImageDraw.Draw(base),221,'math functions you can hear',face('bold',56))
@lru_cache(None)
def still(section):
    p=base.copy(); q=ImageDraw.Draw(p)
    center(q,336,('240 BPM','240 BPM','187.5 BPM','62.5 BPM')[section],face('medium',29),(70,70,74))
    return np.array(p)
def axes(im,ax,ay):
    col=(64,64,66)
    line(im,[(106,ay),(981,ay)],col,1)
    line(im,[(ax,1176),(ax,443)],col,1)
    cv2.fillConvexPoly(im,np.int32([[ax,435],[ax-6,451],[ax+6,451]]),col,cv2.LINE_AA)
    cv2.fillConvexPoly(im,np.int32([[990,ay],[974,ay-6],[974,ay+6]]),col,cv2.LINE_AA)
    for x,y,c in [(1006,ay,'x'),(ax,415,'y')]:
        p=Image.fromarray(im[y-20:y+20,x-20:x+20])
        center(ImageDraw.Draw(p),20,c,face('i',34),col,20)
        im[y-20:y+20,x-20:x+20]=np.asarray(p)
def putfilm(im,i,op):
    src=film[min(len(film)-1,max(0,i))]
    cv2.addWeighted(src,op,im[586:1072,108:972],1-op,0,dst=im[586:1072,108:972])
@lru_cache(None)
def signature_mask():
    # Supersample the small camera outline and the trailing underscore.
    scale=6
    font=face('bold',26*scale)
    label='@archallenge_'
    width=44+int(np.ceil(font.getlength(label)/scale))
    mask=Image.new('L',(width*scale,40*scale))
    pen=ImageDraw.Draw(mask)
    pen.rounded_rectangle((30,45,179,194),radius=43,outline=255,width=15)
    pen.ellipse((66,81,143,158),outline=255,width=15)
    pen.ellipse((136,69,154,87),fill=255)
    pen.text((38*scale,29*scale),label,font=font,fill=255,anchor='ls')
    alpha=np.asarray(mask.resize((width,40),Image.Resampling.LANCZOS),dtype=np.float32)/255
    return alpha[:,:,None]

def signature(im):
    # Inside the plot, above the highest notes and away from the Reel buttons.
    alpha=signature_mask()
    patch=im[453:493,128:128+alpha.shape[1]]
    patch[:]=np.rint(patch+(15-patch.astype(np.float32))*alpha*.48)

def score():
    ft=d['time']
    # First phrase: an octave pair switching every 80 ms with a pitch bend.
    u=np.arange(0,D,.002)
    high=np.where(np.floor(((u+.007)/.08))%2==0,934.3,880.)*2**(-.114*np.maximum(u-.94,0))
    high=gaussian_filter1d(high,1.15)
    first=[(u,high,np.ones(len(u),bool)),(u,high/2,np.ones(len(u),bool))]
    for i in range(3):
        start=D-.48+.16*i; a=(u>=start)&(u<start+.111)
        if i==0: drum=np.zeros_like(u);active=np.zeros(len(u),bool)
        v=u[a]-start
        drum[a]=40.7+205*np.exp(-134*v)+34*np.exp(-37*v)
        active[a]=True
    first.append((u,np.maximum(drum,1),active))
    v=ft>=D-.003; u=ft[v]; low,main,top=[d[k][v].copy() for k in ['low','main','top']]
    on=median_filter(d['la'][v],15)>.095
    for h in hits:
        a=(u>=h-.002)&(u<h+1.44)
        # Follow the stable formant in the bass instead of hopping to its overtones.
        main[a]=np.where((main[a]>550)&(main[a]<790),main[a],659.26)
        top[a]=np.where((top[a]>2400)&(top[a]<2820),top[a],2637)
        on[a]=True
    def clean(f):return 2**gaussian_filter1d(median_filter(np.log2(f),size=15),3.1)
    second=[(u,clean(main),d['ma'][v]>.01),(u,clean(top),d['ta'][v]>.009),(u,low,on)]
    return first,second
first,second=score()
def trace(im,xx,yy,valid,k,r=11):
    if k<0:return
    good=valid[:k+1]
    a=np.flatnonzero(np.diff(np.r_[False,good,False])).reshape(-1,2)
    for l,h in a:
        if h-l<2:continue
        xy=np.column_stack([xx[l:h],yy[l:h]])
        thick=3 if r>=10 else 2
        # Keep even the fine upper trace legible against the darker cuts.
        line(im,xy,(249,249,249),thick+2)
        line(im,xy,ink if r>=10 else (50,50,53),thick)
    if good[-1]:dot(im,xx[k],yy[k],r,r<10)
def formula_intro(q,t,sec):
    if sec==0:
        mathline(q,94,[('y','i'),(' = ','m'),('x','i*')],56)
    else:
        mathline(q,94,[('y','i'),(' = ','m'),('sin(5πx)','m*')],52)
def formula(q,sec,v,values,active):
    if sec==2:
        mathline(q,76,[('f','i'),(' (','m'),('t','i'),(') = ','m'),('b','i*'),(' (','m'),('t','i'),(') · 2','m'),('−0.114 max(0, t − 0.94)','m',25,-22)],45)
        mathline(q,157,[('b','i'),(' (','m'),('t','i'),(') = 907.15 + 27.15 sgn(sin θ)','m')],36)
        mathline(q,218,[('θ','i'),(' = 12.5π (','m'),('t','i'),(' + 0.007)','m')],36)
        mathline(q,295,[('f','i'),('₁ = ','m'),('%.1f Hz'%values[0],'m*'),('       ','m'),('f','i'),('₂ = ','m'),('%.1f Hz'%values[1],'m')],37)
    else:
        # The score expands into the actual window, oscillator coefficients,
        # bass phase, distortion and drum envelopes on the first downbeat.
        m=round(v*400)
        def eq(y,txt,size=25,on=False):
            runs=[(st,'m*' if on and i%2 else 'm') for i,st in enumerate(txt.split('|'))]
            mathline(q,y,runs,size)
        eq(42,'yᵢ = log₂ ( fᵢ / 220 )',37)
        for j,(key,idx) in enumerate([('₁',2),('₂',0),('₃',1)]):
            label=('%.1f'%values[idx]) if active[idx] else '—'
            highlight=(idx==2 and active[2]) or (idx==0 and not active[2])
            x=302+j*233
            mathline(q,93,[('f','i'),(key+' =','m')],30,x=x-77)
            if highlight:q.rectangle((x-49,66,x+55,101),fill=ink)
            center(q,83,label,face('m',30),'white' if highlight else ink,x=x+3)
            center(q,83,'Hz',face('m',28),x=x+81)
        eq(144,'s (t) = ∑ₘ [ w(τₘ) Fₘ(τₘ) / 6 + Rₘ(τₘ − 0.015) / 1.5 ]',28)
        eq(176,'τₘ = t − 0.0025m + 0.020,     w(τ) = sin²(25πτ),     0 ≤ τ < 0.04')
        eq(207,'Fₘ(τ) = ∑ₖ₌₁²⁵⁶ Aₘₖ cos(2π fₘₖ τ + φₘₖ)',26)
        idx=(m//32)*32
        for row in range(3):
            a=live['amp'][idx,row]; f=live['fr'][idx,row]; ph=live['phase'][idx,row]
            sign='+' if ph>=0 else '−'
            eq(240+row*30, 'a'+'₁₂₃'[row]+' (τ) = |%.4f| cos(2π · %dτ %s %.3f)'%(a,f,sign,abs(ph)),24,row==int(v*6.25)%3)
        eq(333,'Rₘ(τ) = sin²(100πτ) ∑ₖ₌₁⁴⁸   Bₘₖ cos(2π gₘₖ τ + ψₘₖ),    0 ≤ τ < 0.01',24)
        u=(v-D)%7.68
        sounding=u<5.76 and u%1.92<1.44
        eq(368,'u = mod(t − 4.733, 1.92),     |p(u) = 36.71 + 142 exp(−120u) + 31 exp(−26u)|',23,sounding)
        eq(401,'θ(u) = 2π ∫₀ᵘ p(v) dv,     E(u) = 1 + 0.39 exp(−22u) + 0.074 sin(25πu)',23)
        eq(434,'b(u) = E(u) · [ 0.424 tanh(1.84 sin θ) + 0.052 sin(2θ) + 0.149 sin(3θ)',23)
        eq(462,'+ 0.070 sin(5θ) + 0.029 sin(7θ) ] + 0.13 sin(5θ) exp(−93u)',23)
        eq(499,'|z(t) = 0.812 tanh(1.38 x(t)) / max abs(tanh(1.38 x))|',24,not sounding)
def frame(n):
    t=n/fps; v=t-PRE
    sec=0 if n<86 else 1 if n<198 else 2 if v<D else 3
    im=still(sec).copy()
    bottom=Image.new('RGB',(W,530),paper);q=ImageDraw.Draw(bottom)
    if sec<2:
        if sec==0:
            axes(im,540,809)
            u=np.linspace(0,t,400); xx=136+808*u/(86/fps); yy=809-250*(u/(86/fps)*2-1)
        else:
            axes(im,540,809)
            u=np.linspace(86/fps,t,850)
            xx=136+808*(u-86/fps)/(PRE-86/fps); yy=809-250*np.sin(5*np.pi*((xx-540)/404))
        line(im,np.column_stack([xx,yy]),ink,5)
        dot(im,xx[-1],yy[-1],13)
        formula_intro(q,t,sec)
        if 40<=n<54:putfilm(im,(n-40)//2,1)
    else:
        pulse=np.exp(-np.mod(v-D,.96)*15) if v>D else 0
        # Limit beat accents to 45% so the picture stays behind the graph.
        opacity=(.38+.07*pulse)*np.clip((19.18-v)/.22,0,1)
        putfilm(im,int(v*30+.0001),opacity)
        ay=881 if sec==3 else 944
        axes(im,540,ay)
        values=[];act=[]
        for j,(tm,f,valid) in enumerate(first if sec==2 else second):
            x=132+816*(tm-tm[0])/(tm[-1]-tm[0])
            y=ay-(83 if sec==3 else 130)*np.log2(f/220)
            y=np.clip(y,464,1158)
            k=np.clip(np.searchsorted(tm,v),0,len(tm)-1)
            trace(im,x,y,valid,k,[11,8,10][j])
            values.append(f[k]);act.append(valid[k])
        formula(q,sec,v,values,act)
    im[1196:1726]=np.asarray(bottom)
    if sec==2:
        h=1600
        u=int(S*t)
        # Oscillogram, 40 ms from the final stereo fold-down.
        w=music[max(0,u-960):u+960]
        line(im,[(222,h),(858,h)],(187,187,189),1)
        xy=np.column_stack([np.linspace(222,858,len(w)),h-85*w])
        line(im,xy,(24,24,26),1)
    if '--clean' not in sys.argv:
        signature(im)
    return im
if __name__=='__main__':
    if 'proof' in sys.argv:
        imgs=[]
        for t in [.45,.75,2.53,5.6,7.92,9.24,14.2,18.66,22.9]:
            img=frame(round(t*fps))
            imgs.append(cv2.resize(img,(360,640),interpolation=cv2.INTER_AREA))
        Image.fromarray(np.vstack([np.hstack(imgs[i:i+3]) for i in range(0,9,3)])).save('work/proof.png')
    else:
        destination='Polyester.mp4' if '--clean' in sys.argv else 'Polyester-archallenge.mp4'
        ff=sp.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r',str(fps),'-i','-','-i','Polyester.wav','-vf','scale=out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-preset','fast','-crf','15','-threads','8','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-af','volume=-1.5dB','-c:a','aac','-b:a','320k','-movflags','+faststart',destination],stdin=sp.PIPE)
        for n in range(round(fps*LEN)):ff.stdin.write(frame(n).tobytes())
        ff.stdin.close()
        if ff.wait():raise RuntimeError('encode failed')

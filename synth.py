"""Polyester • additive resynthesis and control tracks. Run in the project directory."""
from pathlib import Path
import numpy as np
import soundfile as sf
import scipy.signal as ss
from scipy.ndimage import gaussian_filter1d as smooth, maximum_filter1d,median_filter
from scipy.fft import rfft,irfft
import subprocess
S=48000
TAU=2*np.pi
PRE=3.3
LEN=23.4
D=4.733
hits=D+np.array([0,1.92,3.84,7.68,9.6,11.52])
def gate(t,a,b,r=.003):
    return np.clip(.5+(t-a)/r,0,1)*np.clip(.5+(b-t)/r,0,1)
def tone(f,partials):
    p=TAU*np.cumsum(f)/S
    return sum(v*np.sin(p*k) for k,v in enumerate(partials,1))
def chirp(t):
    return np.where(t<1.433333, 560*2**((t/.7166667-1)*2),392*2**(-1.32*np.sin((t-1.433333)*TAU*5/1.866667)))
def intro():
    t=np.arange(round(PRE*S))/S
    f=chirp(t)
    y=tone(f,[1,.43,.27,.16,.086,.05,.02])*np.minimum(1,(480/f)**.46)*.295
    y*=gate(t,0,PRE,.012)*(1-gate(t,.66667,.9,.009))*(1-.86*gate(t,1.432,1.435,.008))
    # An early, two-note preview with the same spectral emphasis as the lead.
    z=t-.66667
    g=np.where(z<.115,440.,467.15)
    y+=tone(g,[.2,1,.12,.08,.49,.69,.26,.12,.02,.15,.18,.1])*.195*gate(z,0,.23333,.007)
    return y
def make():
    Path('work').mkdir(exist_ok=True)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i','reference/polyester.mp4','-vn','-ar',str(S),'-ac','2','-c:a','pcm_f32le','work/polyester.wav'],check=True)
    x,_=sf.read('work/polyester.wav')
    # Restore the cut-off last beat using the corresponding fill one cycle earlier.
    t=np.arange(round((LEN-PRE)*S))/S
    ext=np.pad(x,((0,len(t)-len(x)),(0,0)))
    w=np.clip((t-19.092)/.024,0,1)[:,None]
    x=ext*(1-w)+np.roll(ext,round(S*7.68),axis=0)*w
    # Refit 256 sinusoidal components every 2.5 ms. 40ms Hann analysis,
    # overlapping Hann synthesis. A separate quota keeps attacks crisp.
    n=1920; hop=120; window=np.hanning(n+1)[:-1];freq=np.arange(n//2+1)*S/n
    buf=np.pad(x,((n//2,n//2),(0,0)))
    frames=np.lib.stride_tricks.sliding_window_view(buf,n,axis=0)[::hop]
    c=rfft(window*frames,axis=-1)
    energy=np.linalg.norm(c,axis=1)
    keep=np.zeros_like(energy,bool)
    for lo,hi,k in [(25,325,12),(325,1850,60),(1850,6200,96),(6200,18200,88)]:
        band=np.where((freq>=lo)&(freq<hi))[0]
        idx=band[np.argpartition(energy[:,band],-k,axis=1)[:,-k:]]
        np.put_along_axis(keep,idx,True,axis=1)
    # Revoice the piercing upper mids and give high harmonics space.
    eq=np.interp(freq,[0,25,50,150,500,920,1600,2650,4000,8500,16500],[0,.83,.92,1,1,.94,.9,.72,.81,1.08,.86])
    c*=keep[:,None,:]*eq
    ft=np.arange(len(c))*hop/S
    mask=sum(gate(ft,h,h+1.44,.012) for h in hits)
    # Remove the square-clipped low end under the roll. Replace below.
    c*=1-mask[:,None,None]*np.interp(freq,[0,210,340,18000],[1,1,0,0])
    subtime=gate(ft,D-.48,D,.008)
    c*=1-subtime[:,None,None]*np.interp(freq,[0,460,1000,20000],[1,1,.7,.7])
    # Analysis tracks for the score. Refine each peak with a log-parabola.
    def ridge(lo,hi):
        a=energy.copy()
        a[:,(freq<lo)|(freq>hi)]=0
        i=a.argmax(axis=1); j=np.arange(len(i)); p=np.log(energy+1e-6)
        u,v,q=p[j,i-1],p[j,i],p[j,i+1]
        pitch=25*(i+np.clip(.5*(u-q)/(u-2*v+q+1e-8),-.5,.5))
        pitch=smooth(median_filter(np.log2(pitch),size=5),.95)
        return 2**pitch, a[j,i]/(n/4*np.sqrt(2))
    main,ma=ridge(315,1950); top,ta=ridge(1950,8200); low,la=ridge(25,310)
    for h in hits:
        inside=(ft>h)&(ft<h+1.44); u=ft[inside]-h
        low[inside]=36.71+142*np.exp(-u*120)+31*np.exp(-u*26)
        la[inside]=.7
    for h in [D-.48,D-.32,D-.16]:
        inside=(ft>h)&(ft<h+.113);u=ft[inside]-h
        low[inside]=40.7+205*np.exp(-u*134)+34*np.exp(-u*37)
        la[inside]=.8
    # Synthesize the selected sinusoids with inverse real DFT and overlap-add.
    synth=np.zeros_like(buf)
    for i,block in enumerate(irfft(c,axis=-1)):
        synth[i*hop:i*hop+n]+=block.T*window[:,None]/6
    synth=synth[n//2:-n//2]
    # Use a second, 10 ms transform on the transient residual. Preserve
    # broadband attack timing while rejecting the deliberately replaced bass.
    n2=480
    hann=np.hanning(n2+1)[:-1]
    res=x-synth
    rpad=np.pad(res,((240,240),(0,0)))
    y2=np.zeros_like(rpad)
    f2=np.arange(241)*100
    hp=np.interp(f2,[0,800,1600,3300,6000,13000,17000],[0,0,.03,.045,.34,.53,0])
    rc=rfft(np.lib.stride_tricks.sliding_window_view(rpad,n2,axis=0)[::hop]*hann,axis=-1)*hp
    bandkeep=np.zeros((len(rc),241))
    idx=np.argpartition(np.linalg.norm(rc,axis=1),-48,axis=1)[:,-48:]
    np.put_along_axis(bandkeep,idx,1,axis=1)
    for i,block in enumerate(irfft(rc*bandkeep[:,None,:],axis=-1)):
        y2[i*hop:i*hop+n2]+=block.T*hann[:,None]/1.5
    synth+=y2[240:-240]
    # Preserve a compact bank of coefficients to display as live examples.
    strong=np.argsort(-abs(c[:,0,:]),axis=1)[:,:6]
    vals=c[np.arange(len(c))[:,None],0,strong]
    np.savez('work/live.npz',fr=freq[strong],amp=abs(vals)*2/n,phase=np.angle(vals),time=ft)

    g=np.interp(t,[0,.72,1,3.8,4.24,4.26,4.72,4.75,11.98,12.09,12.34,12.46,19.68,19.77,20.1],
        [.55,.55,.51,.45,.45,.42,.42,.58,.58,.32,.32,.58,.58,.32,.32])
    roll=sum(gate(t,h,h+1.44,.013) for h in hits)
    y=synth*(g+.207*roll)[:,None]
    def drum(start,dur,root,hard=False):
        u=t-start; i=(u>=0)&(u<dur); v=u[i]
        f=root+ (205*np.exp(-v*134)+34*np.exp(-v*37) if hard else 142*np.exp(-v*120)+31*np.exp(-v*26))
        phase=TAU*np.cumsum(f)/S
        sig=np.sin(phase)
        env=np.minimum(1,v/.0014)*np.clip((dur-v)/(.023 if hard else .031),0,1)
        # Fundamental and phase-locked harmonics, plus a short beater.
        if hard: b=.56*np.tanh(2.05*sig)+.095*np.sin(3*phase)
        else:
            b=.424*np.tanh(1.84*sig)+.149*np.sin(3*phase)+.070*np.sin(5*phase)+.052*np.sin(2*phase)+.029*np.sin(7*phase)
            b*=1+.39*np.exp(-v*22)+.074*np.sin(TAU*12.5*v)
        b+=.13*np.sin(phase*5)*np.exp(-v*93)
        y[i]+=(b*env)[:,None]
    for h in [D-.48,D-.32,D-.16]: drum(h,.111,40.7,True)
    for h in hits: drum(h,1.44,36.71)
    # Stereo ambience and midrange punch on the backbeat.
    rng=np.random.default_rng(625)
    for h in hits:
        for dt,gain in [(0,.095),(.96,.098)]:
            v=np.arange(7680)/S; i=round((h+dt)*S)
            z=ss.sosfilt(ss.butter(2,[1150,10600],fs=S,btype='band',output='sos'),rng.standard_normal((len(v),2)),axis=0)
            y[i:i+len(v)]+=gain*z*(np.exp(-v*33)*np.minimum(1,v/.001))[:,None]
    y*=gate(t,0,len(t)/S,.006)[:,None]
    a=intro()
    z=np.r_[np.stack([a,a],axis=1),y]
    for dt,amount in [(.091,.049),(.133,.038),(.224,.021)]:
        k=round(S*dt);z[k:]+=amount*z[:-k,::-1]
    z=ss.sosfilt(ss.butter(2,24,fs=S,btype='highpass',output='sos'),z,axis=0)
    z=np.tanh(z*1.38)
    z*=gate(np.arange(len(z))/S,.002,LEN-.006,.012)[:,None]
    z*=.812/abs(z).max()
    sf.write('Polyester.wav',z,S,subtype='PCM_24')
    np.savez('work/score.npz',time=ft,low=low,main=main,top=top,la=la,ma=ma,ta=ta)
if __name__=='__main__': make()

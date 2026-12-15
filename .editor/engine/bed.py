"""Warm plucked loop. Adapted from bars 1–4, J.S. Bach, BWV 846,
Bach-Gesellschaft Ausgabe XIV (Kroll, 1866). No third-party recordings.
"""
import math, wave, array
def generate(path):
    if path.exists():return
    sr=24000
    beat=6000
    size=64*beat
    samples=[0.0]*size
    for b,chord in enumerate(((60,64,67,72,76),(60,62,69,74,77),(59,62,67,74,77),(60,64,67,72,76))):
        for j,k in enumerate([0,1,2,3,4,2,3,4]*2):
            hz=440*2**((chord[k]-69)/12)
            for i in range(sr*2):
                t=i/sr
                phase=math.tau*t*hz
                value=math.sin(phase)+.29*math.sin(phase*2)+.08*math.sin(phase*3)
                env=(1-math.exp(-320*t))*math.exp(-t*(2.5 if k<2 else 4))
                samples[((16*b+j)*beat+i)%size]+=value*env
    scale=21000/max(map(abs,samples))
    with wave.open(str(path),'wb') as wav:
        wav.setparams((1,2,sr,0,'NONE','NONE'))
        wav.writeframes(array.array('h',(round(s*scale) for s in samples)).tobytes())

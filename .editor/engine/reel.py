"""AI Reel Kit 1.3.1 beta. Run from the extracted kit with reel.cmd."""
import argparse, datetime, hashlib, importlib.util, json, os, re, shutil, subprocess, sys
from pathlib import Path
from statistics import median
import imageio_ffmpeg, visuals

ROOT=Path(__file__).resolve().parents[2]
E=ROOT/'.editor'
CFG=E/'config'
FF=imageio_ffmpeg.get_ffmpeg_exe()
os.chdir(ROOT)
os.environ['PATH']=str(Path(FF).parent)+os.pathsep+os.environ.get('PATH','')
VIDEO={'.mp4','.mov','.mkv','.webm','.m4v','.avi'}
def check(ok,msg):
    if not ok: raise ValueError(msg)
def read(p,alt=None):
    if alt is not None and not p.exists():return alt
    return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.tmp')
    t.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    t.replace(p)
def key(x):return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()[:20]
def media(folder,name):
    base=(ROOT/folder).resolve()
    p=(base/name).resolve()
    check(p.parent==base and p.is_file(),'Missing or invalid media: '+name)
    return p
def ff(*args,inspect=False,cwd=ROOT):
    cmd=[FF,'-nostdin','-hide_banner','-n',*map(str,args)]
    r=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log=r.stdout.decode('utf8','replace')
    if r.returncode and not inspect:raise RuntimeError(log[-1800:])
    return log
def info(f):
    log=ff('-i',f,inspect=True)
    m=re.search(r'Duration: (\d+):(\d+):([\d.]+)',log)
    check(m and 'Video:' in log,'Unreadable video: '+str(f))
    return int(m[1])*3600+int(m[2])*60+float(m[3]),'Audio:' in log
def files(folder):
    return [p.name for p in sorted((ROOT/folder).iterdir()) if p.is_file() and p.suffix.lower() in VIDEO]
def fingerprint(p):
    return [p.name,p.stat().st_size,p.stat().st_mtime_ns]
def config(d):
    defaults=read(CFG/'defaults.json')
    prefs=read(CFG/'preferences.json',{})
    local=read(d/'project.json',{})
    masks=read(CFG/'presets.json')
    preset=local.get('preset',prefs.get('preset',defaults['preset']))
    overrides=read(CFG/'custom.json',{}) if preset=='custom' else {}
    gentle=not files('Reference')
    if gentle:
        defaults['zoom']=[1,1.03]
    c={**defaults,**masks[preset],**overrides,**prefs,**local}
    c['visuals']={**defaults['visuals'],**masks[preset].get('visuals',{}),**overrides.get('visuals',{}),**prefs.get('visuals',{}),**local.get('visuals',{})}
    c['source_color']=gentle
    opt=c['visuals']
    if gentle and preset=='smart' and opt['mode']=='auto' and not opt.get('events'):
        opt.update(mode='animation',max_events=1,subtle=True)
    else:
        opt.pop('subtle',None)
    c['dictionary']={**defaults['dictionary'],**prefs.get('dictionary',{}),**local.get('dictionary',{})}
    check(c['mode'] in ['highlight','plain','off'] and 1<=c['words']<=12 and 0.1<=c['position']<=0.82,'Check caption settings')
    check(.8<=c['speed']<=1.3 and c['zoom'] and all(1<=x<=1.6 for x in c['zoom']),'Check speed or zoom')
    check(-60<=c['music_db']<=-6 and 0<=c['opacity']<=1 and 28<=c['size']<=100,'Check music or type settings')
    check(0<=c['padding']<2 and .15<=c['silence_seconds']<=10 and -70<c['silence_db']<-10,'Check silence settings')
    return c
def hardware():
    ram=0
    if os.name=='nt':
        import ctypes
        data=ctypes.create_string_buffer(64)
        ctypes.c_ulong.from_buffer(data).value=64
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(data):
            ram=int.from_bytes(data.raw[8:16],'little')/2**30
    return ram
def doctor():
    s=ff('-filters')
    check('subtitles' in s and 'silencedetect' in s and 'libx264' in ff('-encoders'),'FFmpeg must support libass and x264')
    check((E/'fonts/Vazirmatn-Bold.ttf').exists(),'Missing font')
    print(ff('-version').splitlines()[0],sys.version.split()[0])
    print('RAM GiB %.1f | threads %s | free GiB %.1f | Whisper installed %s'%(hardware(),os.cpu_count(),shutil.disk_usage(ROOT).free/2**30,bool(importlib.util.find_spec('whisper'))))
    print('image',visuals.names(),'SVG support',bool(importlib.util.find_spec('resvg_py')))
    print('Raw',files('Raw'),'Reference',files('Reference'))
    print('Music',[x.name for x in (ROOT/'Music').iterdir() if x.is_file()])
def silences(f,c):
    log=ff('-i',f,'-vn','-af',f"silencedetect=noise={c['silence_db']}dB:d={c['silence_seconds']}",'-f','null','-')
    starts=re.findall(r'silence_start: ([\d.]+)',log)
    ends=re.findall(r'silence_end: ([\d.]+)',log)
    return [(float(a),float(b)) for a,b in zip(starts,ends)]
def keep(dur,quiet,pad):
    start=0; out=[]
    for a,b in quiet:
        if b-a<=2*pad:continue
        if a+pad-start>.25 and a>.03:out.append((start,a+pad))
        start=max(start,b-pad)
    if dur-start>.25:out.append((start,dur))
    return out or [(0,dur)]
def transcribe(f,c,cache):
    import torch, whisper
    torch.set_num_threads(min(4,os.cpu_count() or 2))
    model=c['model']
    if model=='auto':model='small' if hardware()>=11 else 'base'
    check(model in whisper.available_models(),'Unknown Whisper model')
    target=cache/(key([fingerprint(f),model,c['language']])+'.asr.json')
    if not target.exists():
        tool=E/'runtime/bin'
        tool.mkdir(exist_ok=True,parents=True)
        if not (tool/'ffmpeg.exe').exists():shutil.copyfile(FF,tool/'ffmpeg.exe')
        os.environ['PATH']=str(tool)+os.pathsep+os.environ['PATH']
        engine=whisper.load_model(model,device='cpu',download_root=str(E/'models'))
        r=engine.transcribe(str(f),language=c['language'] or None,temperature=0,fp16=False,word_timestamps=True,condition_on_previous_text=False,verbose=False)
        save(target,[dict(start=w['start'],end=w['end'],text=w['word'].strip(),confidence=round(w['probability'],3)) for s in r['segments'] for w in s['words']])
    return read(target)
def dictionary(words,c):
    for old,new in c['dictionary'].items():
        n=len(old.split())
        if not n:continue
        i=0
        while i<=len(words)-n:
            if ' '.join(x['text'] for x in words[i:i+n])==old:
                words[i:i+n]=[dict(words[i],text=new,end=words[i+n-1]['end'])]
            i+=1
    return words
def analyze(d,c,cache,manual):
    names=c.get('files',files('Raw'))
    check(names,'Put videos in Raw first')
    check(not (d/'plan.json').exists(),'Plan exists. Resume it or use a new project ID.')
    plan={'clips':[],'words':{},'sources':{},'silences':{}}
    for name in names:
        f=media('Raw',name); dur,sound=info(f)
        print(name,round(dur,2),'seconds',flush=True)
        plan['sources'][name]=fingerprint(f)
        q=silences(f,c) if sound and c.get('trim',True) else []
        plan['silences'][name]=q
        plan['words'][name]=dictionary(transcribe(f,c,cache),c) if sound and not manual else []
        for a,b in keep(dur,q,c['padding']):
            plan['clips'].append(dict(file=name,start=round(a,3),end=round(b,3)))
    save(d/'plan.json',plan)
    save(d/'state.json',{'stage':'review text and cuts','manual':manual})
    print(d/'plan.json')
def references(d,c):
    report=[]
    for name in files('Reference'):
        f=media('Reference',name); dur,sound=info(f)
        sub=d/('reference-'+key(fingerprint(f)))
        sub.mkdir(exist_ok=True)
        jpg=sub/'contact.jpg'
        if not jpg.exists():
            ff('-i',f,'-vf',f'fps={20/dur},scale=160:284:force_original_aspect_ratio=decrease,pad=160:284:(ow-iw)/2:(oh-ih)/2,tile=5x4','-frames:v',1,'-q:v',2,jpg)
        log=ff('-i',f,'-an','-vf',"scale=180:-2,select='gt(scene,0.14)',showinfo",'-f','null','-')
        stamps=[float(x) for x in re.findall(r'pts_time:([\d.]+)',log)]
        report.append(dict(file=name,seconds=dur,scene_candidates=stamps,contact=str(jpg.relative_to(ROOT)),silences=silences(f,c) if sound else []))
    check(report,'No videos in Reference')
    save(d/'reference.json',report); print(d/'reference.json')
def stamp(t,ass=False):
    base=100 if ass else 1000
    s,ms=divmod(round(t*base),base);h,s=divmod(s,3600);m,s=divmod(s,60)
    return f'{h}:{m:02}:{s:02}.{ms:02}' if ass else f'{h:02}:{m:02}:{s:02},{ms:03}'
def color(v):
    check(re.fullmatch('#[0-9a-fA-F]{6}',v),'Use #RRGGBB')
    return v[5:7]+v[3:5]+v[1:3]
def captions(words,c,folder):
    active=color(c['highlight']); dim=color(c['inactive'])
    bg=f"{round((1-c['opacity'])*255):02X}"+color(c['background'])
    font=c['font'];check(not any(a in font for a in ',\r\n'),'Invalid font')
    head=f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Reel,{font},{c['size']},&H00{active},&H00{dim},&HFF000000,&H{bg},-1,0,0,0,100,100,0,0,4,0,17,5,120,160,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups=[]; line=[]
    for w in words:
        if line and (w['clip']!=line[-1]['clip'] or len(line)>=c['words'] or w['start']-line[-1]['end']>.42 or len(' '.join(t['text'] for t in line+[w]))>int(2000/c['size']) or line[-1]['text'].endswith(('؟','!','.','?'))):
            groups.append(line);line=[]
        line.append(w)
    if line:groups.append(line)
    srt=[];ass=[head]
    for i,g in enumerate(groups):
        start=g[0]['start']; end=g[-1]['end']
        if i+1<len(groups):end=min(end+.12,groups[i+1][0]['start'])
        if end<=start:continue
        texts=[re.sub(r'[{}\\\r\n]','',w['text']).strip() for w in g]
        srt.append(f'{i+1}\n{stamp(start)} --> {stamp(end)}\n'+' '.join(texts)+'\n')
        for j,w in enumerate(g):
            a=w['start'];b=g[j+1]['start'] if j+1<len(g) else end
            if b<=a:continue
            rtl='\u200f' if re.search('[\u0600-\u06ff]',' '.join(texts)) else ''
            txt=rtl+' '.join('{\\1c&H'+(active if j==k or c['mode']=='plain' else dim)+'&}'+v for k,v in enumerate(texts))
            ass.append(f"Dialogue: 0,{stamp(a,True)},{stamp(b,True)},Reel,,0,0,0,,{{\\pos(520,{int(1920*c['position'])})}}{txt}\n")
    (folder/'captions.ass').write_text(''.join(ass),encoding='utf-8-sig')
    (folder/'subtitles.srt').write_text('\n'.join(srt),encoding='utf-8-sig')

def source_filters(f):
    # Standardize clips before concatenation. Never retag HDR samples as SDR.
    line=next((x for x in ff('-i',f,inspect=True).splitlines() if 'Video:' in x),'')
    hdr='smpte2084' in line or 'arib-std-b67' in line
    if hdr:
        transfer='smpte2084' if 'smpte2084' in line else 'arib-std-b67'
        return (f'zscale=pin=2020:min=2020_ncl:tin={transfer}:t=linear:npl=100,format=gbrpf32,'
                'zscale=p=709,tonemap=tonemap=mobius:desat=2,'
                'zscale=t=709:m=709:r=limited,format=yuv420p,','')
    # Preserve tagged SDR matrices. HD phone recordings without tags usually use 709.
    dims=re.search(r'\b(\d{2,5})x(\d{2,5})\b',line)
    hd=dims and max(map(int,dims.groups()))>=1280
    known=any(x in line for x in ('bt709','bt470bg','smpte170m','bt2020','smpte240m','fcc','gbr'))
    matrix=':in_color_matrix=bt709' if hd and not known and 'yuv' in line else ''
    if 'bt2020' in line:
        return 'zscale=pin=2020:min=2020_ncl:tin=709:p=709:m=709:t=709:r=limited,format=yuv420p,',''
    return '',matrix+':out_color_matrix=bt709:out_range=tv'

def compose(d,c,cache,stage):
    plan=read(d/'plan.json')
    events=visuals.resolve(plan,c)
    width=c['final_width' if stage=='final' else 'preview_width']
    check(width in (360,540,720,1080),'Choose 360, 540, 720 or 1080')
    h=width*16//9; pos=0;words=[];parts=[];meta={};profiles={}
    natural=c['source_color']
    tags=['-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv'] if natural else []
    for i,cut in enumerate(plan['clips']):
        name=cut['file'];f=media('Raw',name)
        check(fingerprint(f)==plan['sources'][name],'Source changed. Start another project.')
        if name not in meta:meta[name]=info(f)
        dur,sound=meta[name]
        a,b=float(cut['start']),float(cut['end'])
        check(0<=a<b<=dur+.01 and b-a>=.08,'Review cut '+str(i))
        z=cut.get('zoom',c['zoom'][i%len(c['zoom'])])
        check(1<=z<=1.6,'Invalid zoom')
        v=c['speed'];frames=round((b-a)*30/v);sec=frames/30
        for w in plan['words'][name]:
            if a<=(w['start']+w['end'])/2<b and w['text'].strip():
                words.append(dict(clip=i,start=pos+max(0,(w['start']-a)/v),end=pos+min(sec,(w['end']-a)/v),text=w['text']))
        pos+=sec
        if name not in profiles:profiles[name]=source_filters(f) if natural else ('','')
        pre,scale_opt=profiles[name]
        target=cache/(key([fingerprint(f),a,b,z,width,v,'natural131' if natural else '1.0'])+'.mkv')
        if not target.exists():
            temp=target.with_suffix('.partial.mkv')
            check(not temp.exists(),'Interrupted clip. Rename the partial file in cache and retry.')
            ins=['-ss',a,'-t',b-a,'-i',f]
            if not sound:ins+=['-f','lavfi','-t',b-a,'-i','anullsrc=r=48000:cl=stereo']
            vf=f"setpts=(PTS-STARTPTS)/{v},fps=30,{pre}scale={round(width*z/2)*2}:{round(h*z/2)*2}:force_original_aspect_ratio=increase:force_divisible_by=2{scale_opt},crop={width}:{h},setsar=1,tpad=stop_mode=clone:stop_duration=0.1"
            af=f"aresample=48000,atempo={v},apad,atrim=duration={sec},afade=t=in:d=0.006,afade=t=out:st={sec-.009}:d=0.009"
            ff(*ins,'-map','0:v:0','-map','0:a:0' if sound else '1:a:0','-vf',vf,'-af',af,'-ac',2,'-t',sec,'-c:v','libx264','-preset','veryfast','-crf',15,'-pix_fmt','yuv420p',*tags,'-c:a','pcm_s16le',temp)
            temp.rename(target)
        parts.append(target.name)
    check(parts,'No clips')
    words.sort(key=lambda t:t['start'])
    check(words or c['mode']=='off','No captions. Review transcription or use clean mode.')
    out=ROOT/'Out'/d.name;out.mkdir(parents=True,exist_ok=True)
    folder=out/('v%03d'%(1+max([int(f.name[1:]) for f in out.glob('v*') if f.name[1:].isdigit()] or [0])))
    folder.mkdir()
    save(folder/'visuals.json',events)
    captions(words,c,folder)
    save(folder/'settings.json',c);save(folder/'plan.json',plan)
    shutil.copytree(E/'fonts',folder/'fonts')
    listing=cache/'join.txt'
    listing.write_text(''.join(f"file '{n}'\n" for n in parts),encoding='ascii')
    visual=cache/(key(['1.2',events,parts,c['mode'],(folder/'captions.ass').read_text(encoding='utf8'),stage])+'.mp4')
    if not visual.exists():
        tmp=visual.with_suffix('.building.mp4')
        video_args=['-c:v','copy'] if c['mode']=='off' else ['-vf','ass=captions.ass:fontsdir=fonts','-c:v','libx264','-crf',16 if stage=='final' else 19,'-preset','veryfast']
        routing=['-map','0:v:0']
        if events:
            routing=visuals.filters(events,width,h,cache,c['mode']!='off')
            video_args=['-c:v','libx264','-preset','veryfast','-crf',16 if stage=='final' else 19,'-pix_fmt','yuv420p']
        ff('-f','concat','-safe',1,'-i',listing,*routing,'-map','0:a:0',*video_args,*tags,'-af','highpass=f=65,acompressor=threshold=0.12:ratio=2:attack=10:release=120:makeup=1.35','-c:a','aac','-b:a','192k',tmp,cwd=folder)
        tmp.rename(visual)
    path=folder/(stage+'.mp4')
    music=c['music']
    if music=='off' or not any(sound for _,sound in meta.values()):shutil.copyfile(visual,path)
    else:
        if music=='bach':
            from bed import generate
            song=cache/'bach.wav'
            generate(song)
        else:song=media('Music',music)
        def rms(src):
            m=re.search(r'mean_volume: (-?[\d.]+) dB',ff('-i',src,'-vn','-af','volumedetect','-f','null','-'))
            check(m and float(m[1])>-80,'Silent audio. Disable music or check inputs.')
            return float(m[1])
        gain=min(12,rms(visual)-rms(song)+c['music_db'])
        mix=f'[1:a]volume={gain}dB,afade=t=in:d=0.2,afade=t=out:st={max(pos-1,0)}:d=1[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94:level=false:latency=true[a]'
        ff('-i',visual,'-stream_loop','-1','-i',song,'-filter_complex',mix,'-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',path)
    duration,audio=info(path)
    log=ff('-xerror','-i',path,'-vf','blackdetect=d=0.03:pic_th=0.98:pix_th=0.06','-af','volumedetect','-f','null','-')
    qa=dict(expected=round(pos,3),duration=duration,audio=audio,captions=len(words),clips=len(parts),warnings=[s for s in log.splitlines() if 'black_start' in s],volume=[s for s in log.splitlines() if 'volume:' in s])
    if abs(duration-pos)>.18 or not audio:qa['warnings'].append('Check duration or audio')
    save(folder/'qa.json',qa)
    save(d/'state.json',dict(stage=stage,version=folder.name,review_required=True))
    print(path,qa)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['doctor','new','status','settings','analyze','reference','visuals','preview','final','restore'])
    parser.add_argument('project',nargs='?',default='project-01')
    parser.add_argument('--manual',action='store_true')
    parser.add_argument('--approved',action='store_true')
    parser.add_argument('--version')
    a=parser.parse_args()
    check(re.fullmatch('[a-zA-Z0-9_-]{1,48}',a.project),'Simple project ID required')
    d=E/'projects'/a.project
    if a.action=='doctor':return doctor()
    if a.action=='settings':print(json.dumps(config(d),ensure_ascii=False,indent=2));return
    if a.action=='status':
        for p in (E/'projects').glob('*/project.json'):print(p.parent.name,read(p.parent/'state.json',{}))
        return
    if a.action=='new':
        d.mkdir(parents=True,exist_ok=False)
        save(d/'project.json',dict(files=files('Raw')))
        save(d/'state.json',{'stage':'new'})
        print(d);return
    check((d/'project.json').is_file(),'Create project with new first')
    cache=E/'cache'/d.name;cache.mkdir(parents=True,exist_ok=True)
    c=config(d)
    if a.action=='visuals':
        events=visuals.resolve(read(d/'plan.json'),c)
        print(json.dumps(dict(images=visuals.names(),events=events),ensure_ascii=False,indent=2))
        return
    if a.action=='reference':return references(d,c)
    if a.action=='analyze':return analyze(d,c,cache,a.manual)
    if a.action=='restore':
        check(re.fullmatch('v[0-9]+',a.version or '') and a.approved,'Specify --version v001 --approved')
        src=ROOT/'Out'/d.name/a.version
        check((src/'qa.json').exists(),'No completed version')
        bak=d/datetime.datetime.now().strftime('backup-%Y%m%d-%H%M%S')
        bak.mkdir()
        for name in ['plan.json','project.json']:shutil.copyfile(d/name,bak/name)
        save(d/'plan.json',read(src/'plan.json'));save(d/'project.json',read(src/'settings.json'))
        save(d/'state.json',{'stage':'restored','version':a.version});return
    check(a.approved,'Get explicit approval from the user first')
    if a.action=='final':
        previews=[f.parent for f in (ROOT/'Out'/d.name).glob('v*/preview.mp4') if (f.parent/'qa.json').exists()]
        check(any(read(f/'plan.json')==read(d/'plan.json') and read(f/'settings.json')==c and read(f/'visuals.json',[])==visuals.resolve(read(d/'plan.json'),c) for f in previews),'Preview these settings before final export')
    compose(d,c,cache,a.action)
if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    try:main()
    except Exception as exc:
        print('ERROR:',exc,file=sys.stderr);sys.exit(1)




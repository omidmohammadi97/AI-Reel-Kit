"""Validated, local media cues in seconds on the edited timeline, at 30 fps."""
from pathlib import Path
import math, json, hashlib, re, unicodedata
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
IMAGES=ROOT/'image'
LIB=ROOT/'.editor'/'visuals'
TYPES={'.png','.jpg','.jpeg','.webp','.svg'}
KEYS={'bear':['خرس','bear'],'time':['زمان','ساعت','وقت','deadline','time','hours','clock'],'security':['امنیت','امنیتی','محدودیت‌های فنی','قفل','security','lock','firewall']}
MODES=('off','auto','animation','cinematic','mixed')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def names():
    return sorted(f.name for f in IMAGES.iterdir() if f.suffix.lower() in TYPES and f.is_file() and f.resolve().parent==IMAGES and not f.is_symlink())
def norm(s):
    s=unicodedata.normalize('NFKC',s).casefold().replace('ي','ی').replace('ك','ک')
    return ' '.join(re.findall(r'[^\W_]+',s))
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def raster(path,cache,sha):
    need(path.stat().st_size<=4_000_000,'SVG is too large. Export a transparent PNG.')
    dst=cache/('svg-'+sha+'.png')
    if dst.exists():return dst
    import resvg_py
    xml=path.read_text(encoding='utf-8-sig')
    need(not re.search(r'<!DOCTYPE|<!ENTITY|@import|\\|<\?xml-stylesheet',xml,re.I),'Only self-contained SVG shapes are supported.')
    root=ET.fromstring(xml)
    need(root.tag.split('}')[-1]=='svg','Invalid SVG root')
    for el in root.iter():
        need(el.tag.split('}')[-1].lower() not in ('script','image','foreignobject','iframe','audio','video','feimage','style','animate','set','animatetransform'),'Export static outlined SVG or transparent PNG.')
        for k,v in el.attrib.items():
            name=k.split('}')[-1].lower()
            need(not name.startswith('on') and not (name in ('href','src','base') and not v.startswith('#')),'External SVG references are not allowed.')
            need(not re.search(r'url\s*\(\s*(?!#)|@import|\\',v,re.I),'External SVG URLs are not supported.')
    # Fit the longer edge, constraining extreme aspect ratios before decoding.
    box=re.split(r'[,\s]+',root.get('viewBox','').strip())
    if len(box)==4:
        w,h=map(float,box[-2:])
    else:
        w,h=[float(root.get(k,'0').removesuffix('px')) for k in ('width','height')]
    need(w>0 and h>0 and .025<=w/h<=40,'SVG needs a valid viewBox or dimensions.')
    root.set('width',str(round(1800*w/max(w,h))))
    root.set('height',str(round(1800*h/max(w,h))))
    if len(box)!=4:root.set('viewBox',f'0 0 {w} {h}')
    png=resvg_py.svg_to_bytes(svg_string=ET.tostring(root,encoding='unicode'),skip_system_fonts=True)
    dst.write_bytes(png)
    return dst

def timeline(plan,c):
    words=[];pos=0
    for cut in plan['clips']:
        a,b=float(cut['start']),float(cut['end'])
        for word in plan['words'][cut['file']]:
            if a<=(word['start']+word['end'])/2<b:
                words.append((pos+max(0,word['start']-a)/c['speed'],word['text']))
        pos+=round((b-a)*30/c['speed'])/30
    return words,pos

def suggest(words,opt):
    lex=[]
    for name in names():
        stem=norm(Path(name).stem)
        tags=opt.get('keywords',{}).get(name,[])
        need(isinstance(tags,list),'keywords maps a filename to a list of phrases')
        lex.append((name,None,[stem]+tags))
    if opt.get('builtins',True):
        lex.extend((None,key,values) for key,values in KEYS.items())
    hits=[]
    for name,key,tags in lex:
        query=[norm(q) for q in tags if len(norm(q))>1]
        for j,(t,w) in enumerate(words):
            fragment=norm(' '.join(s for _,s in words[j:j+6]))+' '
            if any(fragment.startswith(q+' ') for q in query):
                typ=opt['mode']
                if typ in ('auto','mixed'):
                    typ='animation' if name and Path(name).suffix.lower() in {'.svg','.png','.webp'} else 'cinematic'
                hits.append({'file':name,'builtin':key,'at':max(0,t-.14),'type':typ})
                break
    return hits

def resolve(plan,c):
    opt=c['visuals']; mode=opt['mode']
    need(mode in MODES,'Invalid visual mode')
    if mode=='off':return []
    words,total=timeline(plan,c)
    explicit=opt.get('events',[])
    need(isinstance(explicit,list),'events must be an array')
    candidates=explicit or suggest(words,opt)
    if opt.get('subtle') and not explicit:
        candidates=[dict(e,type='animation',size=.16,duration=1.4) for e in candidates
                    if e['builtin'] or Path(e['file']).suffix.lower() in {'.png','.webp','.svg'}]
    limit=opt.get('max_events',3)
    need(isinstance(limit,int) and 1<=limit<=16,'max_events must be 1..16')
    need(not explicit or len(explicit)<=limit,'Raise max_events or reduce the number of cues')
    used=[]
    for cue in candidates:
        if len(used)>=limit:break
        name=cue.get('file');key=cue.get('builtin')
        need(bool(name)!=bool(key),'Specify a single file or builtin')
        typ=cue.get('type',mode)
        if typ in ('auto','mixed'):typ='animation' if name and Path(name).suffix.lower() in {'.png','.webp','.svg'} else 'cinematic'
        need(typ in ('animation','cinematic'),'Unknown cue type')
        default=1.8 if typ=='cinematic' else 2
        duration=float(cue.get('duration',default))
        need(.4<=duration<=5,'Duration must be between 0.4 and 5 seconds')
        start=round(float(cue['at'])*30)
        stop=min(round(total*30),start+round(duration*30))
        if not explicit and (stop-start<12 or any(start<b['end']+90 and stop+90>b['start'] for b in used)):continue
        need(start>=0 and stop-start>=12 and not any(start<b['end'] and stop>b['start'] for b in used),'Overlapping cue or cue outside the edit')
        if name:
            need(name in names(),'Select an existing PNG, JPEG, WebP or SVG directly inside image/')
            path=IMAGES/name
        else:
            need(key in KEYS and opt.get('builtins',True),'Unknown or disabled builtin')
            path=LIB/(key+('.mp4' if typ=='cinematic' else '.mov'))
        side=cue.get('side','left')
        need(side in ('left','right'),'Choose left or right')
        size=float(cue.get('size',.25))
        need(.1<=size<=.38,'Overlay width must be 0.10–0.38')
        used.append(dict(file=name,builtin=key,asset=path.name,type=typ,start=start,end=stop,side=side,size=size,sha256=digest(path)))
    ordered=sorted(used,key=lambda x:x['start'])
    if mode=='mixed' and not explicit and len(ordered)>1 and len({e['type'] for e in ordered})==1:
        for index,e in enumerate(ordered[1::2]):
            e['type']='animation' if e['type']=='cinematic' else 'cinematic'
            if e['builtin']:
                file=LIB/(e['builtin']+('.mov' if e['type']=='animation' else '.mp4'))
                e.update(asset=file.name,sha256=digest(file))
    return ordered

def filters(events,width,height,cache,caption):
    ins=[]; graph=[];prev='0:v:0'
    for i,e in enumerate(events,1):
        path=(IMAGES if e['file'] else LIB)/e['asset']
        need(e['sha256']==digest(path),'Visual changed. Preview again.')
        if path.suffix.lower()=='.svg':path=raster(path,cache,e['sha256'])
        ins+=['-i',path]
        n=e['end']-e['start']; start=e['start'];end=e['end']
        stamp=f'settb=1/30,setpts=PTS-STARTPTS+{start}'
        incoming=f'[{i}:v:0]'
        if e['file']:
            incoming+='trim=end_frame=1,setpts=PTS-STARTPTS,'
        else:
            length=54 if e['type']=='cinematic' else 60
            incoming+=f'setpts=(PTS-STARTPTS)*{n}/{length},fps=30,tpad=stop_mode=clone:stop_duration=0.1,trim=end_frame={n},'
        if e['type']=='animation':
            sz=2*round(width*e['size']/2)
            effect=f'format=rgba,scale={sz}:{sz}:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1,'
            if e['file']:
                effect+=f'loop=loop={n-1}:size=1:start=0,settb=1/30,setpts=N,fade=t=in:s=0:n=5:alpha=1,fade=t=out:s={n-6}:n=5:alpha=1,'
            graph.append(incoming+effect+stamp+f'[img{i}]')
            x='W*0.095' if e['side']=='left' else 'W*0.85-w'
            y=f'H*0.205-h/2+H*0.035*pow(max(0,1-(n-{start})/8),3)+H*0.005*sin((n-{start})/6)'
        else:
            x=y='0'
            if e['file']:
                # Two plates retain the entire supplied photo, including wide logos.
                graph.append(incoming+f'format=rgba,split=2[bg{i}][fg{i}]')
                graph.append(f'[bg{i}]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1,format=yuv420p,gblur=sigma=30,eq=brightness=-0.16:saturation=0.68[blur{i}]')
                graph.append(f'[fg{i}]scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1[front{i}]')
                graph.append(f"[blur{i}][front{i}]overlay=(W-w)/2:(H-h)*0.38,scale={2*width}:-2,zoompan=z='1+0.078*(1-pow(1-on/{n},2))':x='iw/2-iw/zoom/2':y='ih*0.4-ih/zoom*0.4':d={n}:s={width}x{height}:fps=30,vignette=PI/6,setsar=1,{stamp}[img{i}]")
            else:
                graph.append(incoming+f'scale={width}:{height}:flags=lanczos,setsar=1,{stamp}[img{i}]')
        graph.append(f"[{prev}][img{i}]overlay=x='{x}':y='{y}':eof_action=pass:repeatlast=0:enable='between(t,{start/30-.0001},{end/30-.0001})'[v{i}]")
        prev=f'v{i}'
    graph.append(f'[{prev}]'+('ass=captions.ass:fontsdir=fonts' if caption else 'null')+'[video]')
    return ins+['-filter_complex_threads',2,'-filter_complex',';'.join(graph),'-map','[video]']


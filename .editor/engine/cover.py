"""Local cover builder. The agent chooses expressions, titles and accents."""
import argparse, base64, json, os, re, statistics, subprocess, sys, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from reel import ROOT, E, FF, info, media, read, save, fingerprint, check, ff, files
import post, visuals
STYLES=('cinema','bold','sticker')
CFG=E/'config'/'cover.json'
def run(*a):
    return subprocess.check_output([FF,'-nostdin','-v','error',*map(str,a)])
def jpeg(f,t):
    return run('-ss',f'{t:.5f}','-i',f,'-frames:v','1','-vf','scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1','-q:v','1','-f','image2pipe','-c:v','mjpeg','pipe:1')
def rank(item):
    f,t=item
    w=144
    pix=run('-ss',t,'-i',f,'-frames:v','1','-vf','scale=144:256:force_original_aspect_ratio=increase,crop=144:256,format=gray','-f','rawvideo','-pix_fmt','gray','pipe:1')
    if len(pix)!=w*256:return -1
    mid=pix[w*36:w*204]
    mean=statistics.fmean(mid)
    contrast=statistics.pstdev(mid)
    edges=sum(min(64,abs(4*pix[k]-pix[k-1]-pix[k+1]-pix[k-w]-pix[k+w])) for y in range(52,176,2) for k in range(y*w+28,y*w+116,2))/2728
    return (edges+.07*contrast)*max(.08,1-abs(mean-123)/158) if contrast>3 else 0
def selection(project,version,inputs):
    d=E/'projects'/project; folder=d
    if version:
        check(re.fullmatch('v[0-9]+',version) and not inputs,'Choose version or raw input')
        folder=ROOT/'Out'/project/version
        check((folder/'qa.json').is_file(),'No completed version')
    if not inputs and (folder/'plan.json').is_file():
        plan=read(folder/'plan.json')
        clips=plan['clips']
        for name in set(c['file'] for c in clips):
            check(fingerprint(media('Raw',name))==plan['sources'][name],'Source changed. Select raw input explicitly.')
        return clips,post.source(project,version,optional=True)
    names=inputs or read(d/'project.json',{}).get('files') or files('Raw')
    return [dict(file=n,start=0,end=info(media('Raw',n))[0]) for n in names],''
def scan(project,version,inputs,count,cache):
    clips,words=selection(project,version,inputs)
    check(clips,'Add video to Raw first')
    duration=sum(c['end']-c['start'] for c in clips)
    def sample(t):
        for c in clips:
            if t<c['end']-c['start']:
                return media('Raw',c['file']),round(c['start']+t,4)
            t-=c['end']-c['start']
    samples=[sample(duration*(i+.5)/count) for i in range(count)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        scores=list(pool.map(rank,samples))
    # One per time bucket, best overall first. Never choose solely from a single intro.
    picks=[max(range(j,min(j+count//8,count)),key=lambda i:scores[i]) for j in range(0,count,count//8)]
    picks=sorted((i for i in picks if scores[i]>=0),key=lambda i:-scores[i])
    check(picks,'No decodable frames')
    candidates=[]
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        for index,i in enumerate(picks,1):
            f,t=samples[i]
            (Path(tmp)/f'{index:02}.jpg').write_bytes(jpeg(f,t))
            candidates.append(dict(frame=index,file=f.name,seconds=t,source=fingerprint(f),score=round(scores[i],2)))
        sheet=cache/'selection.jpg'
        run('-y','-start_number','1','-i',Path(tmp)/'%02d.jpg','-vf','scale=252:448,tile=4x2:padding=5:color=0x202124','-frames:v','1','-q:v','2',sheet)
    save(cache/'selection.json',dict(version=version,frames=candidates,transcript=words))
    print(sheet,cache/'selection.json',sep='\n')
    print('Read left to right, then top to bottom. Check eyes and title space.')
def browser():
    for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
        if not os.getenv(k):continue
        for path in ('Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'):
            exe=Path(os.environ[k])/path
            if exe.is_file():return str(exe)
    raise ValueError('Chrome or Edge required for local typography.')
def graphic(name,cache):
    if not name:return ''
    if name in visuals.KEYS:
        path=E/'visuals'/(name+'.mov')
        return run('-ss','0.78','-i',path,'-frames:v',1,'-f','image2pipe','-c:v','png','-pix_fmt','rgba','pipe:1')
    check(name in visuals.names(),'Choose an existing file in image/ or a built-in sticker')
    path=media('image',name)
    if path.suffix.lower()=='.svg':path=visuals.raster(path,cache,visuals.digest(path))
    return run('-i',path,'-frames:v',1,'-vf','scale=480:480:force_original_aspect_ratio=decrease','-f','image2pipe','-c:v','png','-pix_fmt','rgba','pipe:1')
def create(project,cfg,cache,opts):
    state=read(cache/'selection.json')
    layout=(E/'engine'/'cover.html').read_text(encoding='utf8')
    exe=browser()
    out=ROOT/'Out'/project/'covers'
    out.mkdir(exist_ok=True,parents=True)
    number=1+max([int(x.name) for x in out.iterdir() if x.name.isdigit()] or [0])
    dest=out/f'{number:03}'; dest.mkdir()
    specs=opts.get('designs',[opts])
    check(1<=len(specs)<=6,'Select 1–6 designs')
    for idx,spec in enumerate(specs,1):
        c={**cfg,**spec}
        style=c['style']
        check(style in STYLES and c['position'] in ['top','bottom'],'Invalid style or title position')
        check(c['side'] in ['left','right'],'Invalid sticker side')
        check(re.fullmatch(r'#[a-fA-F0-9]{6}',c['accent']),'Color must be #RRGGBB')
        title=c['title'].strip().splitlines()
        check(1<=len(title)<=2 and all(0<len(line.strip())<=30 for line in title),'Use 1 or 2 short lines')
        check(len(c['emoji'])<=12 and not(c['emoji'] and c['sticker']),'Use a single emoji or sticker')
        check(1<=c['frame']<=len(state['frames']),'Frame out of range')
        pick=state['frames'][c['frame']-1]
        f=media('Raw',pick['file'])
        check(fingerprint(f)==pick['source'],'Video changed. Rescan.')
        t=c.get('seconds',pick['seconds'])
        check(isinstance(t,(int,float)) and 0<=t<info(f)[0],'Invalid source timestamp')
        data=jpeg(f,t)
        check(data,'No video frame at that time')
        g=graphic(c['sticker'],cache)
        design=dict(style=style,position=c['position'],side=c['side'],accent=c['accent'],title=title,emoji=c['emoji'],zoom=c['zoom'])
        check(1<=c['zoom']<=1.55,'Use zoom 1–1.55')
        payload=json.dumps(design,ensure_ascii=True).replace('<',r'\u003c')
        def enc(data):return base64.b64encode(data).decode('ascii')
        page=layout.replace('@FONT@',enc((E/'fonts/Vazirmatn-Bold.ttf').read_bytes())).replace('@PHOTO@',enc(data)).replace('@STICKER@',enc(g) if g else '').replace('@OPTIONS@',payload)
        png=dest/f'{idx:02}-{style}.png'
        with tempfile.TemporaryDirectory(dir=cache) as temp:
            path=Path(temp)/'cover.html'
            path.write_text(page,encoding='utf8')
            subprocess.run([exe,'--headless','--disable-extensions','--disable-background-networking','--no-first-run','--no-default-browser-check','--hide-scrollbars','--force-device-scale-factor=1','--window-size=1080,1920','--virtual-time-budget=3000','--user-data-dir='+str(Path(temp)/'profile'),'--screenshot='+str(png),path.as_uri()],capture_output=True,timeout=60,check=True)
        check(png.is_file() and png.stat().st_size>10000,'Empty browser render. Check local browser.')
        ff('-i',png,'-frames:v',1,'-q:v',1,png.with_suffix('.jpg'))
        save(png.with_suffix('.json'),dict(settings=c,file=f.name,source_time=t,version=state['version']))
        print(png)
    images=sorted(dest.glob('*.png'))
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        for j,p in enumerate(images,1):
            (Path(temp)/f'{j}.png').write_bytes(p.read_bytes())
        for name,flt in [('square-check','crop=1080:1080:0:420,scale=360:360'),('compare','scale=324:576')]:
            if name=='compare' and len(images)==1:continue
            ff('-start_number',1,'-i',Path(temp)/'%d.png','-vf',flt+f',tile={len(images)}x1:padding=5:color=0x242428','-frames:v',1,'-q:v',1,dest/(name+'.jpg'))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('project')
    parser.add_argument('--version')
    parser.add_argument('--raw',action='append')
    parser.add_argument('--samples',type=int,choices=[8,16,24,32,48,64],default=32)
    parser.add_argument('--render',action='store_true')
    a=parser.parse_args()
    check(re.fullmatch('[a-zA-Z0-9_-]{1,48}',a.project),'Invalid project')
    cache=E/'cache'/a.project/'cover';cache.mkdir(parents=True,exist_ok=True)
    if not a.render:return scan(a.project,a.version,a.raw,a.samples,cache)
    check(not a.raw and not a.version,'Scan before rendering')
    d=E/'projects'/a.project
    cfg=read(CFG)
    for file in (E/'config'/'preferences.json',d/'project.json'):
        cfg.update(read(file,{}).get('cover',{}))
    create(a.project,cfg,cache,read(d/'cover.json'))
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:main()
    except Exception as exc:
        print('Cover error:',exc,file=sys.stderr)
        sys.exit(1)

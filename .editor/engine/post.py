"""Post copy assistant. No model calls, no upload, no changes to video state."""
import argparse, html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EDITOR = ROOT / ".editor"
def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
def require(ok, message):
    if not ok:
        raise ValueError(message)
def source(project, version=None, *, optional=False):
    state = EDITOR / "projects" / project
    output = ROOT / "Out" / project
    if version:
        require(re.fullmatch(r"v[0-9]+",version),"Bad version")
        folder = output / version
        require((folder/"qa.json").is_file(),"Not a completed video version")
    else:
        folder = state
    plan = folder / "plan.json"
    lines = []
    if plan.is_file():
        data = load(plan)
        for clip in data["clips"]:
            words = data["words"].get(clip["file"],[])
            line = " ".join(w["text"].strip() for w in words
                if clip["start"] <= (w["start"]+w["end"])/2 < clip["end"]).strip()
            if line:
                lines.append(line)
    if not lines and (folder/"subtitles.srt").is_file():
        text = (folder/"subtitles.srt").read_text(encoding="utf-8-sig")
        lines = [" ".join(x.splitlines()[2:]) for x in re.split(r"\n\s*\n",text.strip()) if "-->" in x]
    if not optional:require(any(lines),"No usable transcript. Supply an approved summary or SRT in chat.")
    return "\n".join(lines)

def settings(project):
    c = load(EDITOR/"config"/"post.json")
    for p in (EDITOR/"config"/"preferences.json", EDITOR/"projects"/project/"project.json"):
        if p.exists():
            c.update(load(p).get("post",{}))
    require(isinstance(c["hashtag_count"],int) and 0<=c["hashtag_count"]<=10,"Choose 0–10 tags")
    return c

def publish_files(project, data, cfg):
    labels = {"short":"کوتاه","story":"روایی","discussion":"گفت‌وگو"}
    cards = []
    for name in labels:
        obj = data.get(name,{})
        body = obj.get("body","").strip()
        require(body and "#" not in body, "Put the caption in body and hashtags in tags")
        tags=[]
        for t in obj.get("tags",[]):
            tag = re.sub(r"\s+","_",t.strip().lstrip("#"))
            require(re.fullmatch(r"[\w\u200c]+",tag),"Invalid hashtag")
            if tag.casefold() not in [x.casefold() for x in tags]:
                tags.append(tag)
        tail = " ".join("#"+t for t in tags[:cfg["hashtag_count"]])
        cards.append((name,body+("\n\n"+tail if tail else "")))
    require(len({x[1] for x in cards})==3,"Provide three distinct captions")
    base=ROOT/"Out"/project/"posts"
    base.mkdir(parents=True,exist_ok=True)
    number=1+max([int(x.name) for x in base.iterdir() if x.name.isdigit()] or [0])
    dest=base/f"{number:03}"
    dest.mkdir()
    view="""<!doctype html><html dir="rtl" lang="fa"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>کپشن‌های ریلز</title>
<style>body{background:#f6f5ee;color:#15362d;margin:6vh auto;width:min(92%,700px);font:16px/2 Tahoma,sans-serif}
article{background:white;border:1px solid #d5dacd;border-radius:20px;margin:20px 0;padding:24px}
h1,h2{margin:0}p{white-space:pre-wrap;overflow-wrap:anywhere;user-select:all}
button{color:white;background:#09644f;padding:10px 24px;border:0;border-radius:10px;font:inherit;cursor:pointer}
small{margin:14px;color:#425853}</style><main><h1>کپشن‌های ریلز</h1>"""
    for name,caption in cards:
        (dest/(name+".txt")).write_text(caption,encoding="utf8")
        view+=f'<article><h2>{labels[name]}</h2><p dir="auto">{html.escape(caption)}</p><button>کپی کپشن</button><small>{len(caption)} نویسه</small></article>'
    view+="""</main><script>for(const b of document.querySelectorAll('button'))b.onclick=async()=>{
const p=b.previousElementSibling;
try{await navigator.clipboard.writeText(p.textContent);b.textContent='کپی شد'}
catch{const s=getSelection();s.selectAllChildren(p);b.textContent='متن انتخاب شد، Ctrl+C بزنید'}
}</script></html>"""
    (dest/"index.html").write_text(view,encoding="utf8")
    print(dest/"index.html")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("project")
    parser.add_argument("--version")
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,48}",args.project),"Invalid project ID")
    cfg=settings(args.project)
    if args.save:
        draft=EDITOR/"projects"/args.project/"post-draft.json"
        publish_files(args.project,load(draft),cfg)
    else:
        print(json.dumps({"settings":cfg,"transcript":source(args.project,args.version)},ensure_ascii=False))
if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    try:main()
    except (ValueError,KeyError,OSError,TypeError,AttributeError) as err:
        raise SystemExit("Post error: "+str(err))


import os, uuid, json, shutil, tempfile, threading, traceback
from pathlib import Path
from typing import Any
import zstandard as zstd
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE=Path(__file__).parent
MAX_UPLOAD=400*1024*1024
jobs: dict[str,dict[str,Any]]={}
lock=threading.Lock()
app=FastAPI(title="RoundSense CS2 Analyzer",version="0.1.0")
app.mount("/static",StaticFiles(directory=BASE/"static"),name="static")

@app.get("/")
def home(): return FileResponse(BASE/"static"/"index.html")

@app.get("/healthz")
def health(): return {"ok":True,"app":"RoundSense"}

def safe(v):
    if v is None: return None
    if hasattr(v,"item"):
        try: v=v.item()
        except Exception: pass
    if isinstance(v,float) and (v!=v or abs(v)==float("inf")): return None
    return v if isinstance(v,(str,int,float,bool)) else str(v)

def rows(frame,limit=None):
    if frame is None: return []
    if limit: frame=frame.head(limit)
    try: return [{str(k):safe(v) for k,v in row.items()} for row in frame.to_dicts()]
    except Exception: return []

def parse_job(jid,path,workdir):
    try:
        with lock: jobs[jid].update(status="parsing",message="Demo verileri okunuyor…")
        from awpy import Demo
        d=Demo(path)
        d.parse()
        with lock: jobs[jid]["message"]="Round, oyuncu ve olay verileri çıkarılıyor…"
        result={
          "header":{str(k):safe(v) for k,v in (d.header or {}).items()},
          "tick_rate":float(getattr(d,"tick_rate",64) or 64),
          "rounds":rows(d.rounds),"kills":rows(d.kills),"players":rows(d.players),
          "stats":rows(d.stats),"damages":rows(d.damages,2500),
          "grenades":rows(d.grenades,5000),"smokes":rows(d.smokes,1000),
          "fires":rows(d.fires,1000),"snapshots":rows(d.snapshots(seconds=0.5),120000),
          "voice":{"available":False,"message":"FACEIT ses kanalları ayrı çıkarma adımında doğrulanacak; round/tick eşlemesi sonraki aşamada bağlanacak."}
        }
        with lock: jobs[jid].update(status="done",message="Analiz tamamlandı.",result=result)
    except Exception as e:
        with lock: jobs[jid].update(status="error",message=f"{type(e).__name__}: {e}",detail=traceback.format_exc()[-4000:])
    finally: shutil.rmtree(workdir,ignore_errors=True)

@app.post("/api/demos")
async def upload(file:UploadFile=File(...)):
    name=(file.filename or "match.dem").lower()
    if not (name.endswith(".dem") or name.endswith(".dem.zst") or name.endswith(".dem.gz")):
        raise HTTPException(400,"Yalnızca .dem, .dem.zst veya .dem.gz desteklenir.")
    jid=uuid.uuid4().hex; wd=tempfile.mkdtemp(prefix="roundsense-"); src=Path(wd)/Path(name).name
    total=0
    try:
        with src.open("wb") as out:
            while True:
                chunk=await file.read(1024*1024)
                if not chunk: break
                total+=len(chunk)
                if total>MAX_UPLOAD: raise HTTPException(413,"Dosya sınırı 400 MB.")
                out.write(chunk)
    except Exception:
        shutil.rmtree(wd,ignore_errors=True); raise
    finally: await file.close()
    dem=src
    try:
        if name.endswith(".dem.zst"):
            dem=Path(wd)/"match.dem"
            with src.open("rb") as a,dem.open("wb") as b: zstd.ZstdDecompressor().copy_stream(a,b)
        elif name.endswith(".dem.gz"):
            import gzip
            dem=Path(wd)/"match.dem"
            with gzip.open(src,"rb") as a,dem.open("wb") as b: shutil.copyfileobj(a,b)
    except Exception as e:
        shutil.rmtree(wd,ignore_errors=True); raise HTTPException(400,f"Arşiv açılamadı: {e}")
    with lock: jobs[jid]={"status":"queued","message":"Demo sıraya alındı.","result":None}
    threading.Thread(target=parse_job,args=(jid,str(dem),wd),daemon=True).start()
    return {"job_id":jid,"filename":Path(name).name,"bytes":total}

@app.get("/api/demos/{jid}")
def result(jid:str):
    with lock:
        j=jobs.get(jid)
        if not j: raise HTTPException(404,"Analiz bulunamadı veya sunucu yeniden başladı.")
        return {k:v for k,v in j.items() if k!="detail"}

@app.get("/api/demos/{jid}/status")
def status(jid:str):
    with lock:
        j=jobs.get(jid)
        if not j: raise HTTPException(404,"Analiz bulunamadı.")
        return {k:v for k,v in j.items() if k not in ("result","detail")}

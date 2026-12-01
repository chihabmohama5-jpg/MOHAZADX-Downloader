import os, uuid, threading, shutil
from flask import Flask, render_template, request, jsonify, send_file, abort
import yt_dlp

app = Flask(__name__)
ROOT=os.path.dirname(os.path.abspath(__file__))
DOWNLOADS=os.path.join(ROOT,"downloads")
os.makedirs(DOWNLOADS,exist_ok=True)
jobs={}
lock=threading.Lock()

def run_job(job_id, url):
    folder=os.path.join(DOWNLOADS,job_id)
    os.makedirs(folder,exist_ok=True)
    def hook(d):
        with lock:
            if d.get("status")=="downloading":
                jobs[job_id]["status"]="downloading"
                jobs[job_id]["progress"]=d.get("_percent_str","").strip()
                jobs[job_id]["filename"]=os.path.basename(d.get("filename",""))
            elif d.get("status")=="finished":
                jobs[job_id]["progress"]="100%"
    opts={
        "outtmpl":os.path.join(folder,"%(title).100s [%(id)s].%(ext)s"),
        "format":"best[ext=mp4]/best",
        "noplaylist":False,
        "ignoreerrors":True,
        "restrictfilenames":True,
        "progress_hooks":[hook],
        "quiet":True,
        "no_warnings":True,
        "extract_flat":False,
        "playlistend":200,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
        names=[f for f in os.listdir(folder) if os.path.isfile(os.path.join(folder,f))]
        if not names:
            raise RuntimeError("لم يتم العثور على فيديوهات قابلة للتنزيل. قد يكون الرابط غير مدعوم أو يتطلب صلاحية.")
        archive=os.path.join(DOWNLOADS,job_id+".zip")
        shutil.make_archive(archive[:-4],"zip",folder)
        with lock:
            jobs[job_id].update(status="done",count=len(names),zip="/download/"+job_id)
    except Exception as e:
        with lock:
            jobs[job_id].update(status="error",error=str(e)[:350])

@app.route("/")
def index():
    return render_template("index.html")

@app.post("/api/download")
def start():
    url=(request.json or {}).get("url","").strip()
    if not url.startswith(("https://www.tiktok.com/","https://tiktok.com/","https://vm.tiktok.com/")):
        return jsonify(error="أدخل رابط TikTok صحيحاً يبدأ بـ https://"),400
    job_id=uuid.uuid4().hex[:12]
    with lock: jobs[job_id]={"status":"queued","progress":"0%","count":0}
    threading.Thread(target=run_job,args=(job_id,url),daemon=True).start()
    return jsonify(job=job_id)

@app.get("/api/status/<job_id>")
def status(job_id):
    with lock: data=jobs.get(job_id)
    if not data: abort(404)
    return jsonify(data)

@app.get("/download/<job_id>")
def download(job_id):
    path=os.path.join(DOWNLOADS,job_id+".zip")
    if not os.path.isfile(path): abort(404)
    return send_file(path,as_attachment=True,download_name="MOHAZADX-videos.zip")

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))

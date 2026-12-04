import argparse
import hashlib
import os
import socket
import threading
import uuid
import base64
import json
import struct
from datetime import datetime
from flask import Flask, jsonify, request

from processors import OPS
from protocol import (
    BUF_SIZE,
    MAX_FILE,
    ProtoErr,
    check_filename,
    file_hash,
    recv_msg,
    send_msg,
)

app = Flask(__name__) # Flask uygulamasını oluştururuz.

jobs = {} # Oluşturulan işlerin bilgilerini ID üzerinden saklarız.
jobs_lock = threading.Lock()  # İş bilgilerine aynı anda erişilirken çakışma yaşanmasını önleriz
log_lock = threading.Lock()
ws_clients = set()
ws_lock = threading.Lock()
ws_hist = []

cfg = {
    "data_dir": "data",
    "rpc_host": "127.0.0.1",
    "rpc_port": 5002,
}


def log_it(m, ji="-"):  # Oluşan olayları log dosyasına kaydetmek için kullanıyoruz.
    r = cfg["data_dir"] # Log dosyasının tutulacağı klasörü alıyoruz.
    os.makedirs(r, exist_ok=True) # Klasör yoksa oluşturuyoruz.
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S") 
    ln = f"[{ts}] [SERVER] [{ji}] {m}" # Log mesajını tarih ve iş ID bilgisiyle hazırlıyoruz.
    with log_lock:  # Aynı anda log yazılmasını önlemek için kilit kullanıyoruz.
        print(ln, flush=True)
        with open(os.path.join(r, "server.log"), "a", encoding="utf-8") as f:
            print(ln, file=f)


def api_err(c, m, sc, ex=None): # API üzerinden hata mesajı döndürmek için kullanıyoruz.
    bd = {"error": {"code": c, "message": m}} # Hata kodunu ve mesajını sözlükte tutuyoruz.
    if ex: # Ek bilgi gönderilmiş mi gönderilmemiş mi diye kontrol ediyoruz.
        bd.update(ex) # Ek bilgileri hata sözlüğüne ekliyoruz.
    return jsonify(bd), sc 


def safe_send(conn, dt):  # Soket üzerinden güvenli şekilde mesaj göndermek için kullanıyoruz.
    try:
        send_msg(conn, dt)  # Hazırlanan mesajı karşı tarafa gönderiyoruz.
    except Exception: 
        pass
def ws_pack(txt):  # WebSocket üzerinden göndereceğimiz mesajı hazırlamak için fonksiyon oluştururuz.
    b = txt.encode("utf-8")
    n = len(b)
    if n < 126:  # Mesajın uzunluğu 126 bytedan küçük mü diye? kontrol ederiz.
        hd = bytes([0x81, n])
    elif n < 65536:  # Mesajın uzunluğu 65536 bytedan küçükse kontrol ederiz.
        hd = struct.pack("!BBH", 0x81, 126, n)
    else: # Mesaj daha büyükse buraya gireriz.
        hd = struct.pack("!BBQ", 0x81, 127, n)
    return hd + b


def get_stats():  # Sistemdeki işlerin genel durumunu öğrenmek için fonksiyon oluştururuz.
    with jobs_lock:
        vals = list(jobs.values())
    st = {  # İşlerle ilgili istatistikleri burada toplarız.
        "total": len(vals),
        "active": sum(1 for j in vals if j["status"] in ("WAITING_FOR_UPLOAD", "READY", "PROCESSING")),
        "completed": sum(1 for j in vals if j["status"] == "COMPLETED"),
        "failed": sum(1 for j in vals if j["status"] == "FAILED"),
    }
    return st


def ws_push(ev, ji, msg):   # Sistemde gerçekleşen olayları bağlı istemcilere göndermek için fonksiyon oluştururuz.
    item = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "event": ev,
        "job_id": ji,
        "message": msg,
    }
    pkt = json.dumps({"type": "event", "stats": get_stats(), "item": item}) # Olay bilgilerini ve güncel istatistikleri JSON formatına çeviririz.
    raw = ws_pack(pkt) # Hazırladığımız mesajı WebSocket üzerinden gönderilecek hale getiririz.
    dead = []
    with ws_lock:
        ws_hist.append(item)
        if len(ws_hist) > 50:  # Olay geçmişinde 50 kayıttan fazla var mı? diye kontrol ederiz.
            ws_hist.pop(0)
        for c in list(ws_clients):
            try:
                c.sendall(raw)
            except Exception:
                dead.append(c)
        for c in dead:
            ws_clients.discard(c)


def handle_ws(conn): # WebSocket bağlantısı kuran istemcilerin işlemlerini yönetiriz.
    try:
        req = conn.recv(4096).decode("utf-8", errors="ignore") # İstemciden gelen bağlantı isteğini okuyup metne çeviririz.
        key = None
        for ln in req.splitlines():
            if ln.lower().startswith("sec-websocket-key:"): # WebSocket bağlantı anahtarının bulunduğu satırı ararız.
                key = ln.split(":", 1)[1].strip()
                break
        if not key:  # İstek içerisinde WebSocket anahtarı yoksa kontrol ederiz.
            return

        acc = base64.b64encode( # WebSocket bağlantısında kullanılacak kabul anahtarını Base64 formatına çeviririz.
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()
        ).decode()

        hs = (  # İstemciye göndereceğimiz bağlantı yanıtını hazırlarız.
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {acc}\r\n\r\n"
        )
        conn.sendall(hs.encode("utf-8"))

        with ws_lock:
            ws_clients.add(conn)
            snap = json.dumps({"type": "init", "stats": get_stats(), "history": list(ws_hist)})  # Yeni istemciye göndermek için güncel istatistikleri ve olay geçmişini hazırlarız.
        conn.sendall(ws_pack(snap))

        while True:
            d = conn.recv(1024)
            if not d or (d[0] & 0x0F) == 8:  # İstemci kapatma mesajı gönderdiyse kontrol ederiz.
                break
    except Exception:
        pass
    finally:  # Bağlantı sona erdiğinde bu bölüm mutlaka çalışır
        with ws_lock:
            ws_clients.discard(conn)
        conn.close()


def run_ws_srv(host, port): # WebSocket sunucusunu başlatmak için fonksiyon oluştururuz.
    sv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sv.bind((host, port))
    sv.listen(16)
    log_it(f"WebSocket monitor listening on {host}:{port}")
    try:
        while True:
            conn, _ = sv.accept()
            threading.Thread(target=handle_ws, args=(conn,), daemon=True).start()
    finally:
        sv.close()

@app.errorhandler(404)  # 404 hatası oluştuğunda bu fonksiyonun çalışmasını sağlıyoruz.
def handle_404(e): # Bulunamayan adresler için hata fonksiyonunu tanımlıyorum.
    return api_err("NOT_FOUND", "Endpoint not found.", 404) # Bulunamadığında 404 hatası döndürüyoruz.


@app.errorhandler(405) # 405 hatası oluştuğunda bu fonksiyonu çalıştırıyoruz
def handle_405(e):  # Yanlış HTTP yöntemi kullanıldığında çalışıyoruz.
    return api_err("METHOD_NOT_ALLOWED", "HTTP method not allowed.", 405)


@app.errorhandler(500) # 500 hatası oluştuğunda bu fonksiyonu çalıştırıyoruz.
def handle_500(e): # Sunucu hatalarını karşılamak için fonksiyon tanımlıyoruz.
    log_it(f"server error: {e!r}")
    return api_err("INTERNAL_ERROR", "Internal server error.", 500)  # Sunucu hatasını kullanıcıya döndürüyoruz.


@app.route("/api/operations", methods=["GET"])  # İşlemleri listelemek için GET adresi oluşturuyoruz.
def get_ops(): # Kullanılabilir işlemleri döndüren fonksiyonu tanımlıyoruz.
    ls = [] # İşlem bilgilerini burada topluyoruz.
    for nm, inf in OPS.items():  # İşlem sözlüğündeki bütün işlemleri dolaşıyoruz.
        ls.append({
            "name": nm,
            "extension": inf["ext"],
            "description": inf["desc"],
        })
    return jsonify({"operations": ls}), 200


@app.route("/api/jobs", methods=["POST"]) # Yeni iş oluşturmak için POST adresi oluşturuyoruz.
def create_job(): # Yeni iş oluşturma fonksiyonunu tanımlıyoruz
    rq = request.get_json(silent=True) # İstek ile gönderilen JSON verisini alıyoruz
    if not isinstance(rq, dict): # Gelen verinin sözlük olup olmadığını kontrol ediyoruz
        return api_err("INVALID_JSON", "Request body must be valid JSON object.", 400)

    op = rq.get("operation")  # İstenen işlem adını alıyoruz.
    fn = rq.get("filename") # İşlemde kullanılacak dosyanın adını alıyoruz

    if not isinstance(op, str) or op not in OPS:  # İşlem adı geçerli mi diye kontrol ediyoruz.
        return api_err("UNKNOWN_OPERATION", "Requested operation is not supported.", 400)

    ok, m = check_filename(fn, OPS[op]["ext"]) # Dosya adını ve uzantısını kontrol ediyoruz.
    if not ok: # Dosya adı geçerli değilse kontrol ediyoruz.
        return api_err("INVALID_FILENAME", m, 400)

    ji = uuid.uuid4().hex[:12]  # Yeni iş için benzersiz bir ID oluşturuyoruz.
    with jobs_lock:
        jobs[ji] = {   # Yeni işin bilgilerini sözlüğe ekliyoruz.
            "job_id": ji, # ID bilgisini kaydediyoruz
            "operation": op,  # İşlemin adını kaydediyoruz.
            "filename": fn,  # Dosyanın adını kaydediyoruz.
            "status": "WAITING_FOR_UPLOAD", # başlangıç durumunu belirliyoruz.
            "error": None,
            "result": None,
            "report_filename": None,
            "busy": False,
        }

    log_it(f"job created op={op} file={fn}", ji)
    ws_push("JOB_CREATED", ji, f"op={op} file={fn}")
    return jsonify({"job_id": ji, "status": "WAITING_FOR_UPLOAD"}), 201


@app.route("/api/jobs/<ji>", methods=["GET"])  # İş bilgilerini sorgulamak için GET adresi oluşturuyoruz.
def get_job(ji): # İş bilgilerini getiren fonksiyonu tanımlıyoruz.
    with jobs_lock:  # İş bilgilerine erişirken kilit kullanıyoruz.
        jb = jobs.get(ji) # Verilen ID'ye ait işi sözlükten alıyoruz.
        if not jb: # Böyle bir iş bulunamadıysa kontrol ediyoruz.
            return api_err("JOB_NOT_FOUND", "Job not found.", 404)
        rv = { # Kullanıcıya gönderilecek bilgileri hazırlıyoruz.
            "job_id": jb["job_id"],
            "operation": jb["operation"],
            "filename": jb["filename"],
            "status": jb["status"],
            "error": jb["error"] if jb["status"] == "FAILED" else None,
        }
    return jsonify(rv), 200


def run_rpc_bg(ji, op, fn):   # İşlemi arka planda çalıştırmak için kullanıyoruz.
    qi = uuid.uuid4().hex[:12] # RPC isteği için benzerssiz bir ID oluşturuyorum.
    sr = f"jobs/{ji}/{fn}" # İşlem yapılacak dosyanın yolunu belirliyoruz.
    rq = {  # Worker'a göndereceğimiz bilgileri hazırlıyoruz.
        "request_id": qi,
        "job_id": ji,
        "operation": op,
        "input_file": sr,
    }

    log_it(f"rpc start req={qi} op={op}", ji) 
    sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # TCP bağlantısı oluşturuyoruz.
    try:
        sk.connect((cfg["rpc_host"], cfg["rpc_port"]))  # Worker sunucusuna bağlanıyoruz.
        send_msg(sk, rq)  # Hazırladığımız isteği Worker'a gönderiyoruz.
        rs = recv_msg(sk) # Worker'dan gelen cevabı alıyoruz.

        if rs.get("request_id") != qi: # Gelen cevabın doğru isteğe ait olup olmadığını kontrol ediyoruz.
            raise ProtoErr("RPC_MISMATCH", "RPC response request_id mismatch.")

        if rs.get("ok"):  # Worker işlemi başarılı tamamladıysa kontrol ediyoruz.
            with jobs_lock: # İş bilgilerini güncellerken kilit kullanıyoruz.
                jb = jobs[ji] # İlgili işin bilgilerini alıyorum.
                jb["status"] = "COMPLETED"
                jb["result"] = rs.get("result")
                jb["report_filename"] = rs.get("report_filename")
                jb["error"] = None
            log_it(f"job completed report={rs.get('report_filename')}", ji)
            ws_push("COMPLETED", ji, f"report={rs.get('report_filename')}")
        else:
            er = rs.get("error") or {"code": "WORKER_ERROR", "message": "Worker returned an error."}  # Gelen hata bilgisini alıyoruz.
            with jobs_lock: # İş bilgilerini güncellerken kilit kullanıyoruz.
                jb = jobs[ji]
                jb["status"] = "FAILED"
                jb["error"] = er
            log_it(f"job failed: {er.get('code')} - {er.get('message')}", ji)  # Başarısız işlemi log dosyasına yazıyoruz.
            ws_push("FAILED", ji, f"{er.get('code')} - {er.get('message')}")
    except Exception as e:
        er = {"code": "RPC_ERROR", "message": f"RPC communication failed: {e}"}
        with jobs_lock:
            jb = jobs[ji]
            jb["status"] = "FAILED"
            jb["error"] = er
        log_it(f"rpc error: {e!r}", ji)
        ws_push("FAILED", ji, f"{er.get('code')} - {er.get('message')}")
    finally:
        sk.close() # İşlem bitince soket bağlantısını kapatıyoruz.


@app.route("/api/jobs/<ji>/run", methods=["POST"]) # Bir işi başlatmak için POST adresi oluşturuyoruz.
def run_job(ji):  # İş başlatma fonksiyonunu tanımlıyoruz.
    with jobs_lock:
        jb = jobs.get(ji)  # Verilen ID'ye ait işi buluyoruz.
        if not jb:
            return api_err("JOB_NOT_FOUND", "Job not found.", 404)
        if jb["status"] != "READY": # İşin çalışmaya hazrı olup olmadığını kontrol ediyoruz.
            return api_err(  # İş hazır değilse hata döndürüyoruz.
                "JOB_NOT_READY" ,
                "The job must be READY before processing.",
                409,
                {"job_id": ji, "status": jb["status"]},
            )
        jb["status"] = "PROCESSING"
        op = jb["operation"]
        fn = jb["filename"]

    th = threading.Thread(target=run_rpc_bg, args=(ji, op, fn), daemon=True)  # İşlemi arka planda çalıştıracak thread oluşturuyoruz.
    th.start()
    ws_push("PROCESSING", ji, f"op={op}")
    return jsonify({"job_id": ji, "status": "PROCESSING"}), 202


@app.route("/api/jobs/<ji>/result", methods=["GET"])  # İşlem sonucunu almak için GET adresi oluşturuyoruz.
def get_result(ji): # İşlem sonucunu getiren fonksiyonu tanımlıyoruz.
    with jobs_lock:
        jb = jobs.get(ji)
        if not jb:
            return api_err("JOB_NOT_FOUND", "Job not found.", 404)
        st = jb["status"]  # İşin mevcut durumunu alıyoruz.
        if st == "COMPLETED":
            return jsonify({ # Sonuç bilgilerini JSON olarak hazırlıyoruz.
                "job_id": ji,
                "status": "COMPLETED",
                "result": jb["result"],
                "report_filename": jb["report_filename"],
            }), 200
        if st == "PROCESSING":
            return jsonify({"job_id": ji, "status": "PROCESSING"}), 202 # İşlemin devam ettiğini bildiriyoruz.
        if st in ("WAITING_FOR_UPLOAD", "READY"):
            return api_err(  # Sonucun henüz hazır olmadığını bildiriyoruz.
                "RESULT_NOT_READY",
                "Job has not finished processing yet.",
                409,
                {"job_id": ji, "status": st},
            )
        er = jb["error"] or {"code": "JOB_FAILED", "message": "Job failed."}  # Hata bilgisini alıyoruz.
        return api_err(
            er.get("code", "JOB_FAILED"),  # Hata kodunu alıyoruz
            er.get("message", "Job failed."), # Hata mesajını alıyoruz.
            422,
            {"job_id": ji, "status": "FAILED"},  # İşin başarısız olduğunu belirtiyoruz.
        )


def handle_upload(conn, addr, rq): # İstemciden gelen dosya yükleme isteğini yönetiyoruz
    ji = rq.get("job_id")  # İsteğin hangi işe ait olduğunu anlıyoruz.
    fn = rq.get("filename") # Yüklenecek dosyanın adını alıyoruz.
    sz = rq.get("size") # Dosyanın boyutunu alıyoruz.
    sh = rq.get("sha256")  #  SHA-256 özet değerini alıyoruz.

    if not isinstance(ji, str) or not isinstance(fn, str) or not isinstance(sh, str): # Gerekli alanların metin olup olmadığını kontrol ediyoruz.
        safe_send(conn, {"ok": False, "error": {"code": "INVALID_UPLOAD", "message": "Missing upload fields."}})
        return

    if not isinstance(sz, int) or isinstance(sz, bool) or sz < 0:  # Dosya boyutunun geçerli bir tam sayı olup olmadığını kontrol ediyoruz.
        safe_send(conn, {"ok": False, "error": {"code": "INVALID_SIZE", "message": "Invalid file size."}})
        return

    if sz > MAX_FILE: # Dosyanın izin verilen maksimum boyutu aşıp aşmadığını kontrol ediyoruz.
        log_it(f"upload rejected size={sz} > 10MiB", ji)  # Büyük dosya yükleme girisimini kayıt altına alıyoruz.
        safe_send(conn, {"ok": False, "error": {"code": "FILE_TOO_LARGE", "message": "File exceeds 10 MiB limit."}})
        return

    with jobs_lock:# İş bilgilerine erişirken başka thread'lerin araya girmesini önlüyoruz.
        jb = jobs.get(ji)  # İlgili işin bilgilerini sözlükten alıyoruz.
        if not jb: # İş bulunamadıysa kontrol ediyoruz.
            safe_send(conn, {"ok": False, "error": {"code": "JOB_NOT_FOUND", "message": "Job not found."}})
            return
        if jb["status"] != "WAITING_FOR_UPLOAD" or jb["busy"]:  # İşin yükleme bekleyip beklemediğini ve meşgul olup olmadığını kontrol ediyoruz.
            safe_send(conn, {"ok": False, "error": {"code": "INVALID_STATE", "message": "Job is not waiting for upload."}})
            return
        if jb["filename"] != fn:  # Gelen dosya adının iş oluşturulurken belirtilen adla aynı olup olmadığını kontrol ediyoruz.
            log_it(f"upload rejected filename mismatch: {fn}", ji)
            safe_send(conn, {"ok": False, "error": {"code": "FILENAME_MISMATCH", "message": "Filename does not match job."}})
            return
        jb["busy"] = True # Aynı işe birden yükleme olmasın diye meşgul olarak işaretliyoruz.

    jr = os.path.join(cfg["data_dir"], "jobs", ji) # Dosyanın kaydedileceği iş klasörünün yolunu oluşturuyoruz.
    os.makedirs(jr, exist_ok=True)  # Klasör yoksa oluşturuyoruz.
    fp = os.path.join(jr, fn)  # Dosyanın tam kayıt yolunu oluşturuyoruz.

    hs = hashlib.sha256()  # Dosyanın değerini hesaplamak için nesne oluşuturuyoruz.
    gt = 0   # Şu ana kadar alınan veri miktarını sıfırlıyoruz.
    try:
        with open(fp, "wb") as f:
            while gt < sz:  # Dosyanın tamamı alınana kadar döngüyü sürdürüyoruz.
                ch = conn.recv(min(BUF_SIZE, sz - gt))  # Soketten belirlenen miktarda veri alıyoruz.
                if not ch:  # Bağlantıdan veri gelmediyse kontrol ediyoruz.
                    raise EOFError("client disconnected during upload")
                f.write(ch)
                hs.update(ch)
                gt += len(ch)   # Alınan toplam veri miktarını güncelliyoruz.

        if hs.hexdigest() != sh.lower():  # Hesaplanan SHA-256 değeri ile istemciden gelen değeri karşılaştırıyoruz.
            os.remove(fp)  # Değerler uyuşmuyorsa yüklenen dosyayı siliyoruz.
            with jobs_lock:
                jobs[ji]["busy"] = False
            log_it("upload rejected sha256 mismatch", ji)
            safe_send(conn, {"ok": False, "error": {"code": "HASH_MISMATCH", "message": "SHA-256 verification failed."}})
            return

        with jobs_lock:
            jobs[ji]["status"] = "READY"  # Dosya başarıyla yüklendiği için işi hazır duruma getiriyoruz.
            jobs[ji]["busy"] = False # İşin meşgul durumunu kaldırıyoruz.

        log_it(f"upload ok file={fn} size={sz}", ji)
        ws_push("UPLOAD_OK", ji, f"file={fn} size={sz}")
        safe_send(conn, {"ok": True, "job_id": ji, "status": "READY"})
    except EOFError:
        if os.path.exists(fp):  # Kısmen yüklenmiş dosyanın mevcut olup olmadığını kontrol ediyoruz.
            os.remove(fp)
        with jobs_lock:
            jobs[ji]["busy"] = False
        log_it(f"upload interrupted by disconnect {addr}", ji)
    except Exception as e:
        if os.path.exists(fp): #Dosya oluşmuşsa kontrol ediyoruz.
            os.remove(fp)
        with jobs_lock:
            jobs[ji]["busy"] = False
        log_it(f"upload error {addr}: {e!r}", ji)
        safe_send(conn, {"ok": False, "error": {"code": "UPLOAD_FAILED", "message": "File upload failed."}})


def handle_download(conn, addr, rq): # İstemciden gelen dosya indirme isteğini yönetiyoruz.
    ji = rq.get("job_id") # İndirilecek raporun ait olduğu işin ID'sini alııyoruz.
    rn = rq.get("report_filename")  # İndirilecek raporun dosya adını alıyoruz.

    if not isinstance(ji, str) or not isinstance(rn, str):   # Gerekli alanların metin olup olmadığını kontrol ediyoruz.
        safe_send(conn, {"ok": False, "error": {"code": "INVALID_DOWNLOAD", "message": "Missing download fields."}})
        return

    with jobs_lock:
        jb = jobs.get(ji) # İlgili işin bilgilerini alıyoruz.
        if not jb or jb["status"] != "COMPLETED" or jb["report_filename"] != rn: # İşin tamamlanıp tamamlanmadığını ve rapor adını kontrol ediyoruz.
            safe_send(conn, {"ok": False, "error": {"code": "REPORT_NOT_FOUND", "message": "Report is not available."}})
            return

    rp = os.path.join(cfg["data_dir"], "jobs", ji, rn)   # İndirilecek raporun dosya yolunu oluşturuyoruz.
    if not os.path.isfile(rp):  # Rapor dosyasının gerçekten mevcut olup olmadığını kontrol ediyoruz.
        safe_send(conn, {"ok": False, "error": {"code": "REPORT_NOT_FOUND", "message": "Report file missing."}})
        return

    sh, sz = file_hash(rp) # Raporun SHA-256 değerini ve boyutunu hesaplıyoruz.
    send_msg(conn, {"ok": True, "filename": rn, "size": sz, "sha256": sh})

    with open(rp, "rb") as f:
        while True:
            ch = f.read(BUF_SIZE)  # Dosyadan belirlenen boyutta veri okuyoruz.
            if not ch: # Okunacak veri kalmadıysa kontrol ediyoruz.
                break
            conn.sendall(ch)

    log_it(f"report downloaded file={rn} size={sz}", ji)
    ws_push("DOWNLOADED", ji, f"file={rn}")

def handle_tcp(conn, addr): # TCP bağlantısından gelen istemci isteklerini yönetecek fonksiyonu tanımlıyoruz.
    try:
        rq = recv_msg(conn)  # İstemciden gelen mesajı alıyoruz.
        ac = rq.get("action")  # Gelen mesaj içerisindeki işlem türünü alıyoruz.
        if ac == "UPLOAD": # İşlem türü dosya yükleme ise bu koşula giriyoruz.
            handle_upload(conn, addr, rq)
        elif ac == "DOWNLOAD":  # İşlem türü dosya indirme ise bu koşula giriyoruz.
            handle_download(conn, addr, rq)
        else: # Gelen işlem türü desteklenmiyorsa bu koşula giriyoruz.
            safe_send(conn, {"ok": False, "error": {"code": "INVALID_ACTION", "message": "Unknown TCP action."}})
    except ProtoErr as e:  # Protokol ile ilgili bir hata oluşursa bu bloğa giriyoruz.
        log_it(f"tcp proto err {addr}: {e.code} - {e.msg}")
        safe_send(conn, {"ok": False, "error": {"code": e.code, "message": e.msg}})
    except EOFError:
        log_it(f"tcp client disconnected {addr}")
    except Exception as e:
        log_it(f"tcp error {addr}: {e!r}")
    finally:  # Hata oluşsa da oluşmasa da çalışmasını istediğimiz kodları bu blokta tutuyoruz.
        conn.close()


def run_file_srv(host, port): # Dosya transfer sunucusunu çalıştıracak fonksiyonu tanımlıyoruz.
    sv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # IPv4 ve TCP protokolünü kullanacak bir sunucu soketi oluşturuyoruz.
    sv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1) # Sunucuyu yeniden başlattığımızda aynı portu tekrar kullanabilmemizi sağlıyoruz.
    sv.bind((host, port)) # Sunucuyu belirtilen IP adresine ve porta bağlıyoruz.
    sv.listen(32)
    log_it(f"file transfer listening on {host}:{port}")

    try:
        while True: # Sunucunun sürekli yeni istemci bağlantılarını kabul etmesini sağlıyoruz.
            conn, addr = sv.accept()
            th = threading.Thread(target=handle_tcp, args=(conn, addr), daemon=True)
            th.start()
    finally: # Sunucu çalışması sona erdiğinde bu bloğun çalışmasını sağlıyoruz.
        sv.close()


if __name__ == "__main__":
    ps = argparse.ArgumentParser()  # Komut satırından program ayarlarını alabilmek için argüman ayrıştırıcısı oluşuturuyoruz.
    ps.add_argument("--host", default="127.0.0.1")  # Sunucunun çalışacağı IP adresini belirliyoruz ve varsayılan olarak localhost kullanıyoruz.
    ps.add_argument("--api-port", type=int, default=5000)  # REST API sunucusunun portunu belirliyoruz ve varsayılan olarak 5000 kullanıyoruz.
    ps.add_argument("--file-port", type=int, default=5001)  # Dosya transfer sunucusunun portunu belirliyoruz ve varsayılan olarak 5001 kullanıyoruz.
    ps.add_argument("--rpc-host", default="127.0.0.1")  # RPC sunucusunun IP adresini belirliyoruz ve varsayılan olarak localhost kullanıyoruz.
    ps.add_argument("--rpc-port", type=int, default=5002) # RPC sunucusunun portunu belirliyoruz ve varsayılan olarak 5002 kullanıyoruz.
    ps.add_argument("--ws-port", type=int, default=5003)# 5003'ü kullanıyoruz.
    ps.add_argument("--data-dir", default="data")  # Dosyaların saklanacağı ana klasörün adını belirliyoruz.

    ar = ps.parse_args()  # Komut satırından girilen argümanları okuyarak ar değişkenine aktarıyoruz.

    cfg["data_dir"] = ar.data_dir  # Veri klasörünün yolunu yapılandırma sözlüğüne kaydediyoruz.
    cfg["rpc_host"] = ar.rpc_host  # RPC sunucusunun adresini yapılandırma sözlüğüne kaydediyoruz.
    cfg["rpc_port"] = ar.rpc_port  # RPC sunucusunun portunu yapılandırma sözlüğüne kaydediyoruz.
    os.makedirs(os.path.join(ar.data_dir, "jobs"), exist_ok=True)  

    ft = threading.Thread(target=run_file_srv, args=(ar.host, ar.file_port), daemon=True) 
    ft.start()  
    
    wt = threading.Thread(target=run_ws_srv, args=(ar.host, ar.ws_port), daemon=True)  
    wt.start()

    log_it(f"REST API listening on {ar.host}:{ar.api_port}")  
    app.run(host=ar.host, port=ar.api_port, threaded=True, use_reloader=False)  
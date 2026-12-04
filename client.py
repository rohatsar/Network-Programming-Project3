import argparse
import hashlib
import json
import os
import socket
import time
import urllib.error
import urllib.request

from protocol import BUF_SIZE, file_hash, recv_msg, send_msg


def http_req(method, url, body=None):  # Sunucuya HTTP isteği göndermek için bu fonksiyonu oluşturdum.
    data = json.dumps(body).encode("utf-8") if body is not None else None  # Gönderilecek veri varsa JSON formatına çevirip byte türüne dönüştürüyoruz.
    hdrs = {"Content-Type": "application/json"} if data is not None else {}  # Veri gönderirken içerik türünü belirtiriz.
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method) # İstek için gerekli bilgileri burada toplarız.
    try:
        with urllib.request.urlopen(req, timeout=15) as resp: # Sunucuya isteği gönderiyorum ve en fazla 15 saniye yanıt bekliyorum.
            raw = resp.read().decode("utf-8")  # Sunucudan gelen yanıtı okuyup metin haline getiriyorum.
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as e:  # Sunucu HTTP hatası döndürürse buraya giriyorum.
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": {"code": "HTTP_ERROR", "message": raw}}


def tcp_upload(host, port, ji, fpath):  # Dosyayı TCP bağlantısı üzerinden sunucuya göndermek için fonksiyon oluştururuz.
    fn = os.path.basename(fpath)  # Dosya adını alırız.
    sh, sz = file_hash(fpath)  # Dosyanın SHA-256 özetini ve boyutunu alırız.
    hdr = {  # Sunucuya göndereceğimiz dosya bilgilerini burada toplarız.
        "action": "UPLOAD",
        "job_id": ji,
        "filename": fn,
        "size": sz,
        "sha256": sh,
    }

    sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # TCP bağlantısı kurmak için soket oluştururuz.
    try:
        sk.connect((host, port))
        send_msg(sk, hdr)
        with open(fpath, "rb") as f:
            while True:
                r = f.read(BUF_SIZE)  # Dosyadan belirlenen boyutta bir parça okuruz.
                if not r: # Okunacak başka veri kalmadıysa döngüyü bitiririz.
                    break
                sk.sendall(r)
        rs = recv_msg(sk)   # Sunucudan dosya yükleme işleminin sonucunu alırız.
        return rs
    finally:
        sk.close()


def tcp_download(host, port, ji, rn, out_dir):  # Sunucudaki rapor dosyasını bilgisayara indirmek için fonksiyon oluştururuz.
    os.makedirs(out_dir, exist_ok=True)
    req = {   # Sunucuya göndereceğimiz indirme isteğini hazırlarız.
        "action": "DOWNLOAD",
        "job_id": ji,
        "report_filename": rn,
    }

    sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sk.connect((host, port))
        send_msg(sk, req)
        rs = recv_msg(sk)
        if not rs.get("ok"):  # Sunucu indirme isteğini kabul etmediyse devam etttirmeyiz.
            return rs, None

        sz = rs["size"]  # İndirilecek dosyanın boyutunu alırız.
        sh = rs["sha256"]  # Dosyanın beklenen SHA-256 özetini alırız.
        out_path = os.path.join(out_dir, f"{ji}_{rn}")  # Dosyanın kaydedileceği yolu oluştururuz.

        hs = hashlib.sha256()
        gt = 0
        with open(out_path, "wb") as f:
            while gt < sz: # Dosyanın hepsi gelene kadar veri almaya devam ederiz
                r = sk.recv(min(BUF_SIZE, sz - gt))
                if not r:
                    raise EOFError("Connection closed during download.")
                f.write(r)
                hs.update(r)
                gt += len(r)

        if hs.hexdigest() != sh.lower():  # İndirilen dosyanın özeti beklenen değerle aynı mı değil mi diye kontrol ederiz.
            os.remove(out_path)
            return {"ok": False, "error": {"code": "HASH_MISMATCH", "message": "Downloaded report hash mismatch."}}, None # Dosyanın doğrulanamadığını belirtiriz.

        return rs, out_path
    finally:
        sk.close()


def run_flow(a):  # Programın bütün işlemlerini belirli bir sıra şeklinde yürütürüz.
    base = f"http://{a.host}:{a.api_port}"

    sc, ops = http_req("GET", f"{base}/api/operations")  # Sunucuda kullanılabilen işlem türlerini öğreniriz.
    print(f"[1] GET /api/operations -> HTTP {sc}")
    print(json.dumps(ops, indent=2, ensure_ascii=False))
    if a.list:  # Kullanıcı sadece işlem listesini görmek istediyse kontrol ederiz.
        return

    if not a.op or not a.file:  # İşlem türü veya dosya yolu girilmemiş mi kontrol ederiz.
        print("Error: --op and --file are required unless --list is used.")
        return

    if not os.path.isfile(a.file):   # Girilen dosya yolu gerçekten bir dosyaya ait mi? değil mi? diye kontrol ederiz.
        print(f"Error: File not found: {a.file}")
        return

    fn = os.path.basename(a.file)
    sc, r = http_req("POST", f"{base}/api/jobs", {"operation": a.op, "filename": fn})# Sunucuda yeni bir iş oluşturulması için istek göndeririz.
    print(f"\n[2] POST /api/jobs -> HTTP {sc}")
    print(json.dumps(r, indent=2, ensure_ascii=False))
    if sc != 201: # Yeni iş başarıyla oluşturulmadıysa kontrol ederiz.
        return

    ji = r["job_id"] # Sunucunun oluşturduğu iş numarasını alırız.

    rs = tcp_upload(a.host, a.file_port, ji, a.file) # Dosyayı TCP bağlantısı üzerinden sunucuya göndeririz.
    print(f"\n[3] TCP UPLOAD ({fn}) ->")
    print(json.dumps(rs, indent=2, ensure_ascii=False))
    if not rs.get("ok"): # Dosya yükleme işlemi başarılı mı? başarısız mı? diye kontrol ederiz.
        return

    sc, r = http_req("POST", f"{base}/api/jobs/{ji}/run")
    print(f"\n[4] POST /api/jobs/{ji}/run -> HTTP {sc}")
    print(json.dumps(r, indent=2, ensure_ascii=False))
    if sc != 202:
        return

    print(f"\n[5] Polling /api/jobs/{ji} ...")
    while True:
        sc, st = http_req("GET", f"{base}/api/jobs/{ji}")
        print(f"    status={st.get('status')} (HTTP {sc})")
        if st.get("status") in ("COMPLETED", "FAILED"): # İş tamamlandı mı? ya da başarısız mı? diye kontrol ederiz.
            break
        time.sleep(0.3)

    sc, res = http_req("GET", f"{base}/api/jobs/{ji}/result")
    print(f"\n[6] GET /api/jobs/{ji}/result -> HTTP {sc}")
    print(json.dumps(res, indent=2, ensure_ascii=False))
 
    if sc == 200 and res.get("report_filename"):  # Sonuç başarılıysa ve rapor dosyası varsa kontrol ederiz.
        rn = res["report_filename"] # Sunucunun oluşturduğu rapor dosyasının adını alırız.
        dl_rs, saved = tcp_download(a.host, a.file_port, ji, rn, a.out_dir)  # Hazırlanan raporu TCP üzerinden bilgisayara indiririz.
        print(f"\n[7] TCP DOWNLOAD ({rn}) ->")
        print(json.dumps(dl_rs, indent=2, ensure_ascii=False))
        if saved:
            print(f"Saved report to: {saved}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()  # Terminalden gelecek parametreleri karşılamak için parser oluştururuz.
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--api-port", type=int, default=5000)
    p.add_argument("--file-port", type=int, default=5001)
    p.add_argument("--list", action="store_true")
    p.add_argument("--op", help="text_report or csv_summary")
    p.add_argument("--file", help="Path to input file")
    p.add_argument("--out-dir", default="downloads")
    args = p.parse_args()
    run_flow(args)  # Aldığımız parametrelerle ana işlem fonksiyonunu çalıştırırız.
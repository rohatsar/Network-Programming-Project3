import argparse
import json
import os
import socket
import threading
from datetime import datetime

from processors import OPS
from protocol import ProtoErr, recv_msg, send_msg

lock = threading.Lock() # Log dosyasına aynı anda yazılmasını önlemek için kilit oluşturur.


def log_it(d, msg, jid="-"):  # Worker içerisinde gerçekleşen olayları log dosyasına kaydeder.
    os.makedirs(d, exist_ok=True) # Veri klasörü yoksa oluşturur.
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [WORKER] [{jid}] {msg}"  # Log kaydında kullanılacak metni hazırlarız.
    with lock: # Aynı anda birden fazla thread'in log yazmasını engelleriz
        print(line, flush=True)
        with open(os.path.join(d, "worker.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")


def err_res(rid, code, msg): # Hata durumunda istemciye gönderilecek yanıtı hazırlarız
    return {"request_id": rid, "ok": False, "error": {"code": code, "message": msg}}


def safe_send(conn, payload):  # İstemciye güvenli şekilde yanıt göndermek için kullanırız.
    try:
        send_msg(conn, payload) # Hazırlanan mesajı bağlantı üzerinden göndeririz.
    except Exception:
        pass


def check_path(r, rs, sr): # İstenen dosyanın izin verilen dizinde olup olmadığını kontrol ederiz
    if not isinstance(rs, str) or not isinstance(sr, str) or not rs or not sr: # Dosya geçerli mi diye bakarız.
        return None, None
    if "/" in rs or "\\" in rs or rs in (".", ".."): # ID içerisinde klasör değiştirmeye yarayan ifadeleri kontrol ederiz
        return None, None

   
    jr = os.path.realpath(os.path.join(r, "jobs", rs)) # İlgili işin klasörünün tam yolunu oluştururuz
    fr = os.path.realpath(os.path.join(r, sr)) # İstenen dosyanın tam yolunu oluştururuz
    try:
        if os.path.commonpath([jr, fr]) != jr or fr == jr:   # Dosyanın ilgili job klasörünün içinde var mı yok mu diye kontrol ederiz.
            return None, None # Dosya izin verilen klasörün dışındaysa işlemi durdururuz
    except ValueError:  
        return None, None # Karşılaştırma yapılamazsa geçersiz yol döndürürüz.
    return jr, fr # Kontrol başarılıysa klasör ve dosyanın tam yolunu döndürürüz


def handle(conn, addr, r): # Bağlanan her istemcinin isteğini işleyen fonksiyonu yarattık.
    qi = None  # İstek numarasını başlangıçta boş tutarız.
    ji = "-" # Job ID henüz alınmadığı için varsayılan değer veririz
    try:
        rq = recv_msg(conn) # İstemciden gelen mesajı alırız.
        if not isinstance(rq, dict):  # Gelen mesajın sözlük formatında olup olmadığını kontrol ederiz
            safe_send(conn, err_res(None, "INVALID_RPC_REQUEST", "Request must be an object.")) # Mesaj uygun değilse hata yanıtı göndeririz.
            return

        qi = rq.get("request_id")  # İstek numarasını mesaj içinden alırız.
        rj = rq.get("job_id") # İşlem için gönderilen Job ID bilgisini alırız.
        ji = rj if isinstance(rj, str) and rj else "-" # Job ID geçerliyse kullanır, değilse varsayılan değeri koruruz.
        op = rq.get("operation") # Yapılacak işlem türünü alırız.
        sr = rq.get("input_file")  # İşlemde kullanılacak dosyanın yolunu alırız.
 
        log_it(r, f"req={qi} op={op} file={sr}", ji) # Gelen isteğin bilgilerini log dosyasına kaydederiz.


        if not all([qi, rj, op, sr]):  # Gerekli istek alanlarının boş olup olmadığını kontrol ederiz.
            safe_send(conn, err_res(qi, "INVALID_RPC_REQUEST", "Missing RPC fields."))  # Eksik bilgi varsa hata mesajı göndeririz.
            return

        if op not in OPS: # İstenen işlem türünün desteklenen işlemler arasında var mı yok mu diye kontrol ederiz.
            log_it(r, f"blocked op: {op}", ji) # Desteklenmeyen işlem isteğini log dosyasına yazarız.
            safe_send(conn, err_res(qi, "UNKNOWN_OPERATION", f"Unknown operation: {op}")) # Bilinmeyen işlem için hata yanıtı göndeririz
            return 

        jr, ir = check_path(r, rj, sr) # İstenen dosyanın yolunu güvenlik kontrolünden geçiririz.
        if not ir or not os.path.isfile(ir):  # Dosya yolu geçersizse veya belirtilen konumda dosya yoksa kontrol ederiz.
            log_it(r, f"bad path: {sr}", ji) # Geçersiz dosya yolunu log dosyasına kaydederiz.
            safe_send(conn, err_res(qi, "INVALID_PATH", "Input file not found or not allowed.")) # İstemciye dosya yolu hatası göndeririz.
            return

        po = OPS[op] # İstenen işlem türüne ait bilgileri OPS sözlüğünden alırız.
        pn = po["report"] # Oluşturulacak raporun dosya adını alırız.
        pp = os.path.join(jr, pn) # Raporun kaydedileceği tam dosya yolunu oluştururuz.

        try:
            rs = po["fn"](ir)   # Seçilen işlem fonksiyonunu çalıştırır ve sonucunu alırız.
            with open(pp, "w", encoding="utf-8") as f:
                json.dump(rs, f, ensure_ascii=False, indent=2)
        except Exception as e: # İşlem veya rapor oluşturma sırasında meydana gelen hataları yakalarız.
            if os.path.exists(pp):  # Hata durumunda rapor dosyasının oluşup oluşmadığını kontrol ederiz.
                os.remove(pp) # Yarım kalan veya geçer rapor dosyalarını sileriz.
            if isinstance(e, ValueError): # Hatanın işlem fonksiyonlarından gelen ValueError olup olmadığını kontrol ederiz.
               
                if "|" in str(e):  # Hata mesajında ayırıcı karakter var mı diye bakarız.
                    c, m = str(e).split("|", 1)
                else:
                    c, m = "PROCESSING_ERROR", str(e)  # Ayırıcı yoksa genel işlem hatası kodu kullanırız.
                log_it(r, f"fail: {c} - {m}", ji)  # İşlem sırasında oluşan hatayı log dosyasına kaydederiz.

            else:
                
                c, m = "INTERNAL_ERROR", "Worker failed while processing file."  # İstemciye gönderilecek genel hata bilgilerini belirleriz.
                log_it(r, f"unexpected error: {e!r}", ji) 
            safe_send(conn, err_res(qi, c, m)) # Hazırlanan hata yanıtını istemciye göndeririz.
            return

        log_it(r, f"done report={pn}", ji) # Rapor başarıyla oluşturulduğunda log kaydını ekleriz.
        safe_send(conn, { # İşlemin başarılı olduğunu belirten yanıtı istemciye göndeririz.
            "request_id": qi,
            "ok": True,
            "result": rs,
            "report_filename": pn
        })
    except ProtoErr as e:  # Mesajlaşma protokolü sırasında oluşan özel hataları yakalarız.
        log_it(r, f"proto err {addr}: {e.code} - {e.msg}", ji)
        safe_send(conn, err_res(qi, e.code, e.msg))
    except EOFError: # İstemci mesajı tamamlamadan bağlantıyı kapatırsa bu durumu yakalarız.
        log_it(r, f"client disconnected {addr}", ji)
    except Exception as e:  # Diğer beklenmeyen bağlantı hatalarını yakalarız.
        log_it(r, f"conn err {addr}: {e!r}", ji)
    finally:
        conn.close()


def run_worker(host, port, d):  # Worker sunucusunu belirtilen adres ve port üzerinden başlatırız.
    os.makedirs(os.path.join(d, "jobs"), exist_ok=True) # İşlere ait klasörlerin tutulacağı dizini oluştururuz.
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM) # TCP bağlantısı için bir sunucu soketi oluştururuz.
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # Sunucu yeniden başlatıldığında portun tekrar kullanılmasını sağlarız.
    srv.bind((host, port)) # Sunucuyu belirtilen IP adresine ve porta bağlarız.
    srv.listen(16)  # Gelen bağlantıları dinlemeye başlar ve bekleyen bağlantı sınırını belirleriz.

    log_it(d, f"listening {host}:{port} (DATA_DIR={os.path.abspath(d)})")

    try:
        while True: # Sunucunun sürekli yeni bağlantıları kabul etmesini sağlarız
            conn, addr = srv.accept() 
            t = threading.Thread(target=handle, args=(conn, addr, d), daemon=True)  # İstemcinin isteğini ayrı bir thread üzerinden işleyecek yapı oluştururuz.
            t.start()
    except KeyboardInterrupt:  # Terminalden Ctrl+C ile durdurma işlemini yakalarız.
        log_it(d, "worker stopped")
    finally:
        srv.close() # Sunucu soketini kapatarak bağlantı kabul işlemini sonlandırırız.


if __name__ == "__main__":
    p = argparse.ArgumentParser()  # Terminalden alınacak parametreleri yönetmek için nesne oluştururuz.
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=5002)
    p.add_argument("--data-dir", default="data")
    a = p.parse_args() # Terminalden girilen parametreleri alırız.
    run_worker(a.host, a.port, a.data_dir)

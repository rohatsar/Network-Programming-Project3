import hashlib
import json
import struct

MAX_CTRL = 64 * 1024 # Kontrol mesajları için en fazla 64 KB sınır koyuyoruz. 
MAX_FILE = 10 * 1024 * 1024 # Dosya boyutunu en fazla 10 MB sınır koyuyoruz.
BUF_SIZE = 64 * 1024 # Dosyayı okurkende 64 KB veri alıyoruz.


class ProtoErr(Exception): # Protokol sırasında hataları ayrı tutarız.
    def __init__(self, code, msg): # Hata kodunu ve açıklamasını alıyoruz.
        super().__init__(msg)
        self.code = code
        self.msg = msg


def read_n(sock, n): # Soketten istenen miktarda veri okumak için kullanıyoruz.
    buf = bytearray() # Gelen verileri biriktiririz
    while len(buf) < n: # İstenen byte miktarına kadar döngüyü döndürüyoruz.
        r = sock.recv(n - len(buf)) # Eksik kalan miktar kadar veri alıyoruz.
        if not r: # Bağlantı kapandıysa okumayı durduruyoruz.
            raise EOFError("connection closed") 
        buf.extend(r) # Gelen veriyi mevcut verilerin sonuna ekliyorıuz
    return bytes(buf) # Biriken veriyi bytes olarak döndürüyoruz.


def send_msg(sock, data): # JSON formatında mesaj göndermek için kullanıyoruz.
    rs = json.dumps(data, ensure_ascii=False).encode("utf-8") 
    if len(rs) > MAX_CTRL: # Mesajın izin verilen boyutu aşıp aşmadığına bakıyoruz.
        raise ProtoErr("MESSAGE_TOO_LARGE", "Control message exceeds 64 KiB limit.") # Limiti aşarsa hata mesajı veririz.
    sock.sendall(struct.pack("!I", len(rs)) + rs) # Önce mesaj uzunluğunu sonrada mesajın kendsini gönderiyoruz


def recv_msg(sock): # JSON formatında mesaj almak için kullanıyoruz.
    sr = read_n(sock, 4) # Mesajı ilk 4 byte okutuyoruz.
    (size,) = struct.unpack("!I", sr) # Uzunluk bilgisini sayıya çeviriyoruz.
    if size == 0 or size > MAX_CTRL: # Mesaj boyutu bu aralıkta var mı yok mu diye kontrol ederiz
        raise ProtoErr("INVALID_FRAME_SIZE", f"Invalid frame length: {size}") 

    raw = read_n(sock, size) # Belirtilen uzunluk mesajı kadar okuyoruz.
    try:
        r = json.loads(raw.decode("utf-8")) # Gelen byte verisini JSON formatında çözüyoruz.
    except (UnicodeDecodeError, json.JSONDecodeError): # Veri eğer çözülmezse bu hataları yakalarız.
        raise ProtoErr("INVALID_JSON", "Malformed JSON payload.") 

    if not isinstance(r, dict): # Gelen JSON verisini sözlük olup olmadığını kontrol ederiz.
        raise ProtoErr("INVALID_JSON", "JSON payload must be an object.")
    return r # Kontrolden geçen mesajı döndürüyoruz.


def check_filename(name, ext=None): # Dosya adının uygulunğunu kontrol ettiriyoruz.
    if not isinstance(name, str) or not name: # Dosya adının metin olup olmadığını ve boşluğunu kontrol ediyoruz.
        return False, "Filename cannot be empty."

    raw_name = name.encode("utf-8") # Dosya adını byte formatına çeviriyoruz.
    if len(raw_name) < 1 or len(raw_name) > 255: 
        return False, "Filename must be between 1 and 255 UTF-8 bytes."

    if name in (".", "..") or "/" in name or "\\" in name: # Dosya yolu içeren ya da geçersiz isimleri kontrol ediyoruz.
        return False, "Filename must be a valid basename without path separators."

    if ext and not name.lower().endswith(ext.lower()): # Bizden istenilen uzantıyla dosyanın uzantısını kıyaslıyoruz.
        return False, f"File extension must be {ext}." 

    return True, None # Bütün kontroller geçerse başarılı sonucu döndürürüz.


def file_hash(path): # Dosyanın hash değerini hesaplamak için kullanıyoruz.
    h = hashlib.sha256() # Hash hesaplaması için nesne oluşturuyoruz.
    total = 0 # Okunan byte miktarını burada tutturuyoruz.
    with open(path, "rb") as f: 
        while True:
            r = f.read(BUF_SIZE) # Dosyada belirlediğimiz boyutta veri okuyoruz.
            if not r: # Eğer okunacak veri kalmaz ise döngüyü bitiririz.
                break
            h.update(r) # Okuduğumuz parçayı hash hesaplamasına ekliyoruz
            total += len(r) # Okunan parçanın boyutunu toplam miktarına ekliyoruz.
    return h.hexdigest(), total # Hem hash değerini hemde dosyanın toplam boyutunu döndürüyoruz.
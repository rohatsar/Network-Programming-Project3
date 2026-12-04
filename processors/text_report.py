def run_text_report(path): # Metin dosyasının verilerini ortaya koymak için kullanıyoruz.
    try:
        with open(path, "r", encoding="utf-8") as f:
            txt = f.read() # Dosyanın içindeki bütün metni okuyoruz.
    except UnicodeDecodeError: 
        raise ValueError("INVALID_UTF8|File is not valid UTF-8 text.")

    r = { # Metin dosyasına ait bilgileri sözlükte topluyoruz.
        "character_count": len(txt), 
        "word_count": len(txt.split()),
        "line_count": len(txt.splitlines()),
    }
    return r 
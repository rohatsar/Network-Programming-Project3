import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def run_csv_summary(path): # CSV dosyasının sütunlarını analiz ediyoruz.
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f) # Dosyayı satır satır okumak için kullanıyoruz.
            rows = [r for r in reader if len(r) > 0] # Boş satırları atlayarak listeye alıyoruz.
    except UnicodeDecodeError: # UTF-8 formatında değilse hatayı yakalarız
        raise ValueError("INVALID_UTF8|CSV file is not valid UTF-8.")
    except csv.Error as e: # CSV okunurken hata oluşursa yakalıyoruz.
        raise ValueError(f"INVALID_CSV|CSV parse error: {e}")

    if not rows: # Dosyada hiç veri yoksa kontrol ediyoruz
        raise ValueError("INVALID_CSV|CSV file has no header row.")

    headers = [r.strip() for r in rows[0]]  # İlk satırı sütun isimleri olarak alıyoruz
    if any(r == "" for r in headers): # Sütun isimlerinden biri boş mu diye bakıyoruz.
        raise ValueError("INVALID_CSV|Header contains empty column name.")
    if len(set(headers)) != len(headers):   # Aynı isimde birden fazla sütun var mı yok mu diye kontrol ediyoruz
        raise ValueError("INVALID_CSV|Header contains duplicate column names.")

    data_rows = rows[1:] # Başlık satırından sonraki verileri alıyoruz.
    col_cnt = len(headers) # Toplam sütun sayısını buluyoruz.

    for idx, r in enumerate(data_rows, start=2): # Veri satırlarını başlık satırından itibaren numaralandırıyoruz.
        if len(r) != col_cnt:
            raise ValueError(f"INVALID_CSV|Row {idx} has {len(r)} fields, expected {col_cnt}.")

    cols = [] # Sütun sonuçlarını burada tutuyoruz.
    for i, name in enumerate(headers): # Her sütunu tek tek dolaşıyoruz.
        vals = [] # Sütundaki boş olmayan değerleri burada topluyoruz.
        for r in data_rows: # Veri satırlarını tek tek geziyoruz.
            rs = r[i].strip()
            if rs != "":
                vals.append(rs)

        if not vals:  # Sütunda hiç dolu değer yoksa kontrol ediyoruz.
            cols.append({"name": name, "non_empty_count": 0})
            continue

        nums = []
        is_num = True # Başlangıçta sütunun sayısal olduğunu kabul ediyoruz.
        for r in vals:  # Sütundaki değerleri tek tek kontrol ediyoruz.
            try:
                rs = Decimal(r)
                if not rs.is_finite():  # Sonsuz veya geçersiz sayısal değerleri kontrol ediyoruz.
                    is_num = False # Değer yanlışsa sütunu sayısal kabul etmiyoruz.
                    break
                nums.append(rs)
            except InvalidOperation:  # Değer sayıya çevrilemiyorsa hatayı yakalıyoruz.
                is_num = False
                break

        if is_num: # Sütundaki bütün değerler sayısalsa hesaplama yapıyoruz.
            avg = (sum(nums) / Decimal(len(nums))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            cols.append({  # Sayısal sütunun sonuçlarını sözlüğe ekliyoruz.
                "name": name,
                "value_count": len(nums),
                "min": float(min(nums)),
                "max": float(max(nums)),
                "mean": float(avg),
            })
        else:
            cols.append({  # Sayısal olmayan sütunun bilgilerini ekliyoruz.
                "name": name,
                "non_empty_count": len(vals),
            })

    return {  # Hazırlanan CSV özetini döndürüyoruz.
        "data_row_count": len(data_rows),
        "columns": cols,
    }
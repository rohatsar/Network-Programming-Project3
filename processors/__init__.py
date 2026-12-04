from .text_report import run_text_report # Text raporu oluşturacak fonksiyonu alıyoruz.
from .csv_summary import run_csv_summary # CSV özetini oluşturacak fonksiyonunu da alıyoruz.

OPS = { # Kullanabileceğimiz işlemleri bu sözlükte tutuyoruz.
    "text_report": {
        "ext": ".txt",
        "desc": "Text file statistics",
        "fn": run_text_report,
        "report": "text_report.json",
    },
    "csv_summary": {
        "ext": ".csv",
        "desc": "CSV column summary",
        "fn": run_csv_summary,
        "report": "csv_summary.json",
    },
}
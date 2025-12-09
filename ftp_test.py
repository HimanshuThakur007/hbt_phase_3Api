from ftplib import FTP_TLS, FTP, all_errors
import os

host = os.getenv("FTP_HOST") or "ftp.market99.org.in"
user = os.getenv("FTP_USER") or "report@market99.org.in"
passwd = os.getenv("FTP_PASS") or "Report@m99#"
port = os.getenv("FTP_PORT")
use_ftps = os.getenv("FTP_USE_FTPS", "True").lower() in ("true", "1", "yes")

print("host", host, "user", user, "port", port, "use_ftps", use_ftps)

try:
    if use_ftps:
        ft = FTP_TLS(timeout=30)
        if port:
            ft.connect(host=host, port=int(port), timeout=30)
        else:
            ft.connect(host=host, timeout=30)
    else:
        ft = FTP(timeout=30)
        if port:
            ft.connect(host=host, port=int(port), timeout=30)
        else:
            ft.connect(host=host, timeout=30)
    print("Connected. Trying login...")
    ft.login(user=user, passwd=passwd)
    try:
        ft.prot_p()
    except Exception as e:
        print("prot_p:", e)
    print("Login succeeded. Welcome:", ft.getwelcome())
    ft.quit()
except all_errors as e:
    print("Failed:", e)

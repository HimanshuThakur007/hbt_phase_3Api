#!/usr/bin/env python3
"""
Verbose FTP/FTPS authentication tester.

Saves full diagnostics for combinations of:
 - use_ftps: True/False
 - ports: [None(default), 21, 990]
 - username variants: exact, local-part, domain\local, percent-encoded

Run:
  python3 ftp_test_verbose.py
Or set FTP_* env to override values:
  FTP_HOST=... FTP_USER=... FTP_PASS=... python3 ftp_test_verbose.py
"""

import os
import sys
import socket
import traceback
from ftplib import FTP, FTP_TLS, all_errors

HOST = os.getenv("FTP_HOST", "ftp.market99.org.in")
USER_RAW = os.getenv("FTP_USER", "report@market99.org.in")
PASS = os.getenv("FTP_PASS", "Report@m99")
PORT_ENV = os.getenv("FTP_PORT")  # optional
try:
    PORT_ENV = int(PORT_ENV) if PORT_ENV else None
except Exception:
    PORT_ENV = None

TIMEOUT = int(os.getenv("FTP_TIMEOUT", "30"))


def make_username_variants(u):
    variants = []
    if not u:
        return variants
    u = u.strip()
    variants.append(u)
    if "@" in u:
        local, domain = u.split("@", 1)
        if local and local not in variants:
            variants.append(local)
        backslash = f"{domain}\\{local}"
        if backslash not in variants:
            variants.append(backslash)
        pct = u.replace("@", "%40")
        if pct not in variants:
            variants.append(pct)
    return variants


def try_connect_and_auth(use_ftps, port, username):
    port_desc = f"{port}" if port else "default"
    mode = "FTPS" if use_ftps else "FTP"
    banner = f"[{mode} port={port_desc} user={username}]"
    out = {"banner": banner, "success": False,
           "error": None, "welcome": None, "details": []}
    try:
        if use_ftps:
            ftp = FTP_TLS(timeout=TIMEOUT)
        else:
            ftp = FTP(timeout=TIMEOUT)

        # connect
        if port:
            ftp.connect(host=HOST, port=port, timeout=TIMEOUT)
        else:
            ftp.connect(host=HOST, timeout=TIMEOUT)

        out["details"].append(
            f"CONNECTED: socket to {HOST}:{port or '(default)'}")

        # print raw welcome if available
        try:
            w = ftp.getwelcome()
            out["welcome"] = w
            out["details"].append(f"WELCOME: {w}")
        except Exception as e:
            out["details"].append(f"getwelcome() failed: {e}")

        # attempt login sequence
        if use_ftps:
            # try normal login first
            try:
                ftp.login(user=username, passwd=PASS)
                out["details"].append("LOGIN: initial login() succeeded")
            except Exception as e1:
                out["details"].append(
                    f"LOGIN: initial login() failed: {repr(e1)}")
                # try auth() then login, but catch "already using tls"
                try:
                    try:
                        ftp.auth()
                        out["details"].append("AUTH: auth() succeeded")
                    except Exception as e_auth:
                        out["details"].append(
                            f"AUTH: auth() raised: {repr(e_auth)}")
                        lower = str(e_auth).lower()
                        if "already using tls" in lower or "already using ssl" in lower:
                            out["details"].append(
                                "AUTH: message indicates TLS already active -> ignoring")
                        else:
                            raise
                    # retry login
                    ftp.login(user=username, passwd=PASS)
                    out["details"].append(
                        "LOGIN: login() after auth() succeeded")
                except Exception as e2:
                    out["error"] = f"login after auth failed: {repr(e2)}"
                    raise e2
            # try to protect data channel
            try:
                ftp.prot_p()
                out["details"].append("PROT: prot_p() succeeded")
            except Exception as e:
                out["details"].append(f"PROT: prot_p() raised: {repr(e)}")
        else:
            # plain FTP login
            ftp.login(user=username, passwd=PASS)
            out["details"].append("LOGIN: plain FTP login() succeeded")

        out["success"] = True

        try:
            ftp.quit()
        except Exception:
            pass

    except all_errors as e:
        out["error"] = repr(e)
        try:
            ftp.quit()
        except Exception:
            pass
    except Exception as e:
        out["error"] = repr(e)
        try:
            ftp.quit()
        except Exception:
            pass
    return out


def main():
    print(
        f"HOST={HOST!r} USER_RAW={USER_RAW!r} PORT_ENV={PORT_ENV} TIMEOUT={TIMEOUT}\n")
    variants = make_username_variants(USER_RAW)
    print("Username variants to try:", variants)
    ports_to_try = [PORT_ENV] if PORT_ENV else [None, 21, 990]
    modes = [True, False]  # True => FTPS, False => plain FTP

    results = []
    for use_ftps in modes:
        for port in ports_to_try:
            for u in variants:
                print(
                    f"\nTRY: mode={'FTPS' if use_ftps else 'FTP'} port={port or 'default'} user={u}")
                r = try_connect_and_auth(use_ftps, port, u)
                for d in r.get("details", []):
                    print("  >", d)
                if r.get("welcome"):
                    print("  > raw welcome:", r["welcome"])
                if r["success"]:
                    print("  => SUCCESS with user:", u)
                    results.append(r)
                    # stop on first success
                    print("\n*** SUCCESS - stopping further attempts ***\n")
                    return
                else:
                    print("  => FAILED:", r.get("error"))
                    results.append(r)

    print("\nAll attempts finished. Summary of failures:")
    for i, r in enumerate(results, 1):
        print(
            f"{i}. {r['banner']} success={r['success']} error={r.get('error')}")
    print("\nIf all attempts failed, next steps:")
    print(" - Verify username/password by retyping into .env (avoid copy/paste)")
    print(" - Try setting FTP_PORT=990 (implicit FTPS) or FTP_PORT=21 (explicit) and re-run this script")
    print(" - Ask provider whether username should be local-part only or include domain")
    print(" - Ask provider whether your server IP is whitelisted / account enabled")


if __name__ == '__main__':
    main()

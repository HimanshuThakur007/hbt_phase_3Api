# import os
# import io
# import csv
# import json
# import re
# from ftplib import FTP, all_errors
# from datetime import datetime, timezone, timedelta
# from flask import Blueprint, request, jsonify, current_app
# from sqlalchemy import text
# from sqlalchemy.exc import SQLAlchemyError
# from sqlalchemy import inspect
# from app import db
# from app.models import FtpFetchLog
# from datetime import timedelta, datetime
# ftp_bp = Blueprint("ftp_bp", __name__)

# # default download directory (can be overridden in app config via FTP_DOWNLOAD_DIR)
# DEFAULT_DOWNLOAD_DIR = os.getenv("FTP_DOWNLOAD_DIR", "downloads")


# # ---------- Helpers ----------
# def _now_kolkata():
#     return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)


# def _normalize_date_header(name: str) -> str:
   
#     if name is None:
#         return None
#     s = str(name).strip()
#     date_pattern = r"^\d{1,4}[-_/]\d{1,2}[-_/]\d{1,4}$"
#     if re.fullmatch(date_pattern, s):
#         s = re.sub(r"[-/]", "_", s)
#         return s
#     return None


# def _sanitize_colname(name: str) -> str:
#     if name is None:
#         return "col"

#     date_fixed = _normalize_date_header(name)
#     if date_fixed:
#         return date_fixed

#     s = str(name).strip()

#     s = re.sub(r"\s+", " ", s)
#     s = s.replace(" ", "_")
#     s = re.sub(r"[^\w]", "_", s)
#     s = s.lower()
#     s = re.sub(r"_+", "_", s)
#     s = s.strip("_")
#     if s == "":
#         return "col"
#     return s[:63]


# def _find_csv_start(text: str) -> str:
    
#     lines = text.splitlines()
#     for i, line in enumerate(lines):
#         if not line or line.strip() == "":
#             continue
#         lower = line.lower()
#         if "changed database context" in lower or lower.startswith("warning") or lower.startswith("note"):
#             continue
#         if "," in line:
#             parts = [p for p in line.split(",") if p.strip() != ""]
#             if len(parts) >= 2:
#                 return "\n".join(lines[i:])
#     return text


# def _derive_table_name_from_prefix(prefix: str) -> str:
#     if not prefix:
#         prefix = "feed"
#     base = re.sub(r"[^\w]", "_", prefix).strip("_").lower()
#     table_name = f"warehouse_{base}"
#     table_name = re.sub(r"_+", "_", table_name)
#     return table_name[:64]


# def _ensure_table_and_columns(table_name: str, headers: list):
    
#     engine = db.engine
#     inspector = inspect(engine)
#     sanitized_map = [(h, _sanitize_colname(h)) for h in headers]

#     if not inspector.has_table(table_name):
#         cols_sql = ["`id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY"]
#         for orig, col in sanitized_map:
#             cols_sql.append(f"`{col}` LONGTEXT NULL")
#         create_sql = f"CREATE TABLE `{table_name}` ({', '.join(cols_sql)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
#         with engine.connect() as conn:
#             conn.execute(text(create_sql))
#         return sanitized_map

#     existing = {c["name"].lower() for c in inspector.get_columns(table_name)}
#     alter_parts = []
#     for orig, col in sanitized_map:
#         if col.lower() not in existing:
#             alter_parts.append(f"ADD COLUMN `{col}` LONGTEXT NULL")
#     if alter_parts:
#         alter_sql = f"ALTER TABLE `{table_name}` {', '.join(alter_parts)};"
#         with engine.connect() as conn:
#             conn.execute(text(alter_sql))
#     return sanitized_map


# def _is_preamble_row_values(values: list) -> bool:
    
#     if not values:
#         return True
#     non_empty = [v for v in values if v is not None and str(v).strip() != ""]
#     if not non_empty:
#         return True
#     return all(bool(re.fullmatch(r"-{1,}", str(v).strip())) for v in non_empty)


# def _clean_item_value(val: str) -> str:
   
#     if val is None:
#         return ""
#     s = str(val).strip()
#     if s == "":
#         return ""
#     parts = re.split(r"\s*-{2,}\s*|\s*—{2,}\s*|\s*-{3,}\s*", s)
#     cleaned = parts[0].strip() if parts else s
#     cleaned = re.sub(r"^-+|-+$", "", cleaned).strip()
#     return cleaned


# def _clean_global_hbt_class(val: str) -> str:
#     if val is None:
#         return ""
#     s = str(val).strip()
#     if s == "":
#         return ""
#     s = re.sub(r"\.{2,}", ".", s)
#     s = re.sub(r"\s*\.+\s*$", "", s)
#     s = re.sub(r"\s*\.{3,}\s*", " ", s)
#     s = s.strip()
#     if re.fullmatch(r"\.*", s or ""):
#         return ""
#     return s


# def _normalize_cell_value(val):
    
#     if val is None:
#         return None
#     s = str(val)
#     # remove BOM and invisible whitespace if present
#     s = s.replace("\ufeff", "").replace("\u200b", "")
#     s = s.strip()
#     # collapse internal whitespace runs to single space
#     s = re.sub(r"\s+", " ", s)
#     if s == "":
#         return None
#     return s


# def _insert_rows(table_name: str, headers: list, rows: list):
   
#     if not rows:
#         return 0
#     engine = db.engine
#     sanitized = [_sanitize_colname(h) for h in headers]
#     cols = ", ".join(f"`{c}`" for c in sanitized)
#     placeholders = ", ".join(f":{c}" for c in sanitized)
#     insert_sql = f"INSERT INTO `{table_name}` ({cols}) VALUES ({placeholders})"

#     payload = []
#     item_like_indices = [i for i, h in enumerate(headers) if re.search(r"item|item_code|itemcode|sku", h, re.I)]
#     global_hbt_indices = [i for i, h in enumerate(headers) if re.search(r"global.*hbt.*class|global_hbt_class", h, re.I)]

#     for r in rows:
#         row_dict = {}
#         for i, (orig, san) in enumerate(zip(headers, sanitized)):
#             val = r.get(orig)
#             # normalize/trimming happens here defensively
#             norm = _normalize_cell_value(val)
#             if norm is None:
#                 row_dict[san] = None
#                 continue

#             # cleaning logic preserved
#             if i in item_like_indices:
#                 cleaned = _clean_item_value(norm)
#                 row_dict[san] = cleaned if cleaned != "" else None
#             elif i in global_hbt_indices:
#                 cleaned = _clean_global_hbt_class(norm)
#                 row_dict[san] = cleaned if cleaned != "" else None
#             else:
#                 row_dict[san] = norm
#         # Skip empty row (all values None or blank)
#         non_empty_vals = [v for v in row_dict.values() if v is not None and str(v).strip() != ""]
#         if not non_empty_vals:
#             continue
#         payload.append(row_dict)

#     if not payload:
#         return 0

#     # Execute insert but ignore DB-returned rowcount entirely
#     with engine.begin() as conn:
#         conn.execute(text(insert_sql), payload)

#     return len(payload)


# def _ensure_download_dir():
#     d = current_app.config.get("FTP_DOWNLOAD_DIR") or DEFAULT_DOWNLOAD_DIR
#     if not os.path.isabs(d):
#         d = os.path.join(os.getcwd(), d)
#     os.makedirs(d, exist_ok=True)
#     return d


# # ---------- Routes ----------
# @ftp_bp.route("/fetch-ftp-data", methods=["POST"])
# def fetch_ftp_data():

#     inspector = inspect(db.engine)
#     if not inspector.has_table("ftp_fetch_logs"):
#         db.create_all()

#     body = request.get_json(silent=True) or {}
#     filename_prefix = body.get("filename_prefix", "HBT_Data_WH_")
#     created_by = body.get("created_by")

#     date_str = _now_kolkata().strftime("%Y%m%d")

#     ftp_host = current_app.config.get("FTP_HOST")
#     ftp_user = current_app.config.get("FTP_USER")
#     ftp_pass = current_app.config.get("FTP_PASS")

#     log = FtpFetchLog(
#         filename=None,
#         requested_date=date_str,
#         fetched_at=datetime.utcnow(),
#         status="started",
#         message="Starting fetch",
#         created_by=created_by,
#         extra=json.dumps({"prefix": filename_prefix}),
#     )
#     db.session.add(log)
#     db.session.commit()

#     try:
#         if not ftp_host or not ftp_user:
#             raise RuntimeError("FTP credentials missing in app config.")

#         ftp = FTP(ftp_host, timeout=30)
#         ftp.login(ftp_user, ftp_pass)

#         files = ftp.nlst()
#         target_prefix = f"{filename_prefix}{date_str}"
#         matched = [f for f in files if f.startswith(target_prefix)]

#         if not matched:
#             log.status = "not_found"
#             log.message = f"No file starting with '{target_prefix}' found on FTP (checked {len(files)} files)."
#             db.session.add(log)
#             db.session.commit()
#             ftp.quit()
#             return jsonify({"status": "not_found", "message": log.message}), 404

#         filename = matched[0]
#         table_name = _derive_table_name_from_prefix(filename_prefix)

#         # If feed table exists, drop it to replace previous import
#         with db.engine.connect() as conn:
#             conn.execute(text(f"DROP TABLE IF EXISTS `{table_name}`;"))

#         # -------------------------------
#         # Ensure download directory & remove old files
#         # -------------------------------
#         download_dir = _ensure_download_dir()
#         for f in os.listdir(download_dir):
#             f_path = os.path.join(download_dir, f)
#             if os.path.isfile(f_path):
#                 os.remove(f_path)

#         local_path = os.path.join(download_dir, filename)

#         # Download the file
#         with open(local_path, "wb") as f:
#             def _write_chunk(chunk):
#                 f.write(chunk)
#             ftp.retrbinary(f"RETR {filename}", _write_chunk)

#         ftp.quit()

#         # Load file from disk and parse
#         with open(local_path, "rb") as fb:
#             raw_bytes = fb.read()
#         try:
#             raw_text = raw_bytes.decode("utf-8")
#         except UnicodeDecodeError:
#             raw_text = raw_bytes.decode("latin-1")

#         csv_text = _find_csv_start(raw_text)
#         csv_io = io.StringIO(csv_text)
#         reader = csv.DictReader(csv_io)

#         raw_headers = reader.fieldnames or []

#         # Build keep_indices for columns with non-empty header after strip and normalized header names
#         keep_indices = []
#         cleaned_headers = []
#         for idx, h in enumerate(raw_headers):
#             if h is None:
#                 continue
#             h_stripped = str(h).strip()
#             if h_stripped == "":
#                 continue
#             date_norm = _normalize_date_header(h_stripped)
#             cleaned = date_norm if date_norm else re.sub(r"\s+", " ", h_stripped).strip()
#             cleaned_headers.append(cleaned)
#             keep_indices.append(idx)

#         # Read all rows from reader and normalize cell values
#         raw_rows = list(reader)

#         # Build filtered rows dicts containing only kept columns
#         rows = []
#         for raw_row in raw_rows:
#             new_row = {}
#             for target_pos, src_idx in enumerate(keep_indices):
#                 orig_header = raw_headers[src_idx]
#                 val = raw_row.get(orig_header) if orig_header else None
#                 norm = _normalize_cell_value(val)
#                 new_row[cleaned_headers[target_pos]] = norm
#             rows.append(new_row)

#         # -------------------------------
#         # REMOVE LAST ROW FROM CSV + DB INSERT PROCESS
#         # -------------------------------
#         if rows:
#             rows = rows[:-1]

#         # remove any preamble row (first row if it looks like preamble)
#         if rows and _is_preamble_row_values(list(rows[0].values())):
#             rows = rows[1:]

#         # filter out dashed/preamble rows and fully empty rows
#         filtered_rows = []
#         for r in rows:
#             non_empty_vals = [v for v in r.values() if v is not None and str(v).strip() != ""]
#             if not non_empty_vals:
#                 continue
#             if _is_preamble_row_values([v for v in r.values()]):
#                 continue
#             filtered_rows.append(r)
#         rows = filtered_rows

#         if not cleaned_headers:
#             log.status = "error"
#             log.message = "No usable headers found in CSV after stripping whitespace."
#             db.session.add(log)
#             db.session.commit()
#             return jsonify({"status": "error", "message": log.message}), 400

#         # Create concrete table and columns and insert rows
#         _ensure_table_and_columns(table_name, cleaned_headers)
#         inserted = _insert_rows(table_name, cleaned_headers, rows)

#         log.filename = filename
#         log.status = "success"
#         log.message = f"Fetched and saved {inserted} rows into table '{table_name}'. Local path: {local_path}"
#         log.rows_saved = inserted
#         db.session.add(log)
#         db.session.commit()

#         return jsonify({
#             "status": "success",
#             "filename": filename,
#             "local_path": local_path,
#             "rows_saved": inserted,
#             "table": table_name,
#             "log_id": log.id
#         }), 201

#     except all_errors as e:
#         db.session.rollback()
#         try:
#             log.status = "error"
#             log.message = f"FTP/network error: {str(e)}"
#             db.session.add(log)
#             db.session.commit()
#         except Exception:
#             db.session.rollback()
#         return jsonify({"status": "error", "message": str(e)}), 500

#     except SQLAlchemyError as e:
#         db.session.rollback()
#         try:
#             log.status = "error"
#             log.message = f"Database error: {str(e)}"
#             db.session.add(log)
#             db.session.commit()
#         except Exception:
#             db.session.rollback()
#         return jsonify({"status": "error", "message": str(e)}), 500

#     except Exception as e:
#         db.session.rollback()
#         try:
#             log.status = "error"
#             log.message = f"Error: {str(e)}"
#             db.session.add(log)
#             db.session.commit()
#         except Exception:
#             db.session.rollback()
#         return jsonify({"status": "error", "message": str(e)}), 500


# IST_OFFSET = timedelta(hours=5, minutes=30)

# def to_ist(dt):
#     if not dt:
#         return None
#     return dt + IST_OFFSET

# def format_dt(dt, include_time=True):
#     if not dt:
#         return None
#     dt_ist = to_ist(dt)
#     if include_time:
#         return dt_ist.strftime("%d-%m-%Y %H:%M:%S")
#     return dt_ist.strftime("%d-%m-%Y")


# @ftp_bp.route("/ftp-fetch-logs", methods=["GET"])
# def ftp_fetch_logs():
#     limit = int(request.args.get("limit", 50))

#     logs = (
#         FtpFetchLog.query
#         .order_by(FtpFetchLog.fetched_at.desc())
#         .limit(limit)
#         .all()
#     )

#     out = []
#     for l in logs:
#         # safe json parse
#         try:
#             extra_data = json.loads(l.extra) if l.extra else None
#         except Exception:
#             extra_data = l.extra

#         # Convert requested_date (YYYYMMDD) to dd-mm-yyyy
#         if l.requested_date:
#             try:
#                 req_date_obj = datetime.strptime(l.requested_date, "%Y%m%d")
#                 requested_date = req_date_obj.strftime("%d-%m-%Y")
#             except Exception:
#                 requested_date = l.requested_date
#         else:
#             requested_date = None

#         out.append({
#             "id": l.id,
#             "filename": l.filename,
#             "requested_date": requested_date,
#             "start_time": format_dt(l.start_time),
#             "end_time": format_dt(l.end_time),
#             "fetched_at": format_dt(l.fetched_at),
#             "status": l.status,
#             "message": l.message,
#             "rows_saved": l.rows_saved,
#             "extra": extra_data,
#         })

#     return jsonify({
#         "status": "success",
#         "count": len(out),
#         "logs": out
#     }), 200


import os
import io
import csv
import json
import re
from ftplib import FTP, all_errors
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, jsonify, current_app
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import inspect
from app import db
from app.models import FtpFetchLog

ftp_bp = Blueprint("ftp_bp", __name__)

# default download directory (can be overridden in app config via FTP_DOWNLOAD_DIR)
DEFAULT_DOWNLOAD_DIR = os.getenv("FTP_DOWNLOAD_DIR", "downloads")


# ---------- Helpers ----------
def _now_kolkata():
    return datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)


def _normalize_date_header(name: str) -> str:
    if name is None:
        return None
    s = str(name).strip()
    date_pattern = r"^\d{1,4}[-_/]\d{1,2}[-_/]\d{1,4}$"
    if re.fullmatch(date_pattern, s):
        s = re.sub(r"[-/]", "_", s)
        return s
    return None


def _sanitize_colname(name: str) -> str:
    if name is None:
        return "col"

    date_fixed = _normalize_date_header(name)
    if date_fixed:
        return date_fixed

    s = str(name).strip()

    s = re.sub(r"\s+", " ", s)
    s = s.replace(" ", "_")
    s = re.sub(r"[^\w]", "_", s)
    s = s.lower()
    s = re.sub(r"_+", "_", s)
    s = s.strip("_")
    if s == "":
        return "col"
    return s[:63]


def _find_csv_start(text: str) -> str:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if not line or line.strip() == "":
            continue
        lower = line.lower()
        if "changed database context" in lower or lower.startswith("warning") or lower.startswith("note"):
            continue
        if "," in line:
            parts = [p for p in line.split(",") if p.strip() != ""]
            if len(parts) >= 2:
                return "\n".join(lines[i:])
    return text


def _derive_table_name_from_prefix(prefix: str) -> str:
    if not prefix:
        prefix = "feed"
    base = re.sub(r"[^\w]", "_", prefix).strip("_").lower()
    table_name = f"warehouse_{base}"
    table_name = re.sub(r"_+", "_", table_name)
    return table_name[:64]


def _ensure_table_and_columns(table_name: str, headers: list):
    engine = db.engine
    inspector = inspect(engine)
    sanitized_map = [(h, _sanitize_colname(h)) for h in headers]

    if not inspector.has_table(table_name):
        cols_sql = ["`id` INT NOT NULL AUTO_INCREMENT PRIMARY KEY"]
        for orig, col in sanitized_map:
            cols_sql.append(f"`{col}` LONGTEXT NULL")
        create_sql = f"CREATE TABLE `{table_name}` ({', '.join(cols_sql)}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
        with engine.connect() as conn:
            conn.execute(text(create_sql))
        return sanitized_map

    existing = {c["name"].lower() for c in inspector.get_columns(table_name)}
    alter_parts = []
    for orig, col in sanitized_map:
        if col.lower() not in existing:
            alter_parts.append(f"ADD COLUMN `{col}` LONGTEXT NULL")
    if alter_parts:
        alter_sql = f"ALTER TABLE `{table_name}` {', '.join(alter_parts)};"
        with engine.connect() as conn:
            conn.execute(text(alter_sql))
    return sanitized_map


def _is_preamble_row_values(values: list) -> bool:
    if not values:
        return True
    non_empty = [v for v in values if v is not None and str(v).strip() != ""]
    if not non_empty:
        return True
    return all(bool(re.fullmatch(r"-{1,}", str(v).strip())) for v in non_empty)


def _clean_item_value(val: str) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s == "":
        return ""
    parts = re.split(r"\s*-{2,}\s*|\s*—{2,}\s*|\s*-{3,}\s*", s)
    cleaned = parts[0].strip() if parts else s
    cleaned = re.sub(r"^-+|-+$", "", cleaned).strip()
    return cleaned


def _clean_global_hbt_class(val: str) -> str:
    if val is None:
        return ""
    s = str(val).strip()
    if s == "":
        return ""
    s = re.sub(r"\.{2,}", ".", s)
    s = re.sub(r"\s*\.+\s*$", "", s)
    s = re.sub(r"\s*\.{3,}\s*", " ", s)
    s = s.strip()
    if re.fullmatch(r"\.*", s or ""):
        return ""
    return s


def _normalize_cell_value(val):
    if val is None:
        return None
    s = str(val)
    # remove BOM and invisible whitespace if present
    s = s.replace("\ufeff", "").replace("\u200b", "")
    s = s.strip()
    # collapse internal whitespace runs to single space
    s = re.sub(r"\s+", " ", s)
    if s == "":
        return None
    return s


def _insert_rows(table_name: str, headers: list, rows: list):
    if not rows:
        return 0
    engine = db.engine
    sanitized = [_sanitize_colname(h) for h in headers]
    cols = ", ".join(f"`{c}`" for c in sanitized)
    placeholders = ", ".join(f":{c}" for c in sanitized)
    insert_sql = f"INSERT INTO `{table_name}` ({cols}) VALUES ({placeholders})"

    payload = []
    item_like_indices = [i for i, h in enumerate(headers) if re.search(r"item|item_code|itemcode|sku", h, re.I)]
    global_hbt_indices = [i for i, h in enumerate(headers) if re.search(r"global.*hbt.*class|global_hbt_class", h, re.I)]

    for r in rows:
        row_dict = {}
        for i, (orig, san) in enumerate(zip(headers, sanitized)):
            val = r.get(orig)
            # normalize/trimming happens here defensively
            norm = _normalize_cell_value(val)
            if norm is None:
                row_dict[san] = None
                continue

            # cleaning logic preserved
            if i in item_like_indices:
                cleaned = _clean_item_value(norm)
                row_dict[san] = cleaned if cleaned != "" else None
            elif i in global_hbt_indices:
                cleaned = _clean_global_hbt_class(norm)
                row_dict[san] = cleaned if cleaned != "" else None
            else:
                row_dict[san] = norm
        # Skip empty row (all values None or blank)
        non_empty_vals = [v for v in row_dict.values() if v is not None and str(v).strip() != ""]
        if not non_empty_vals:
            continue
        payload.append(row_dict)

    if not payload:
        return 0

    # Execute insert but ignore DB-returned rowcount entirely
    with engine.begin() as conn:
        conn.execute(text(insert_sql), payload)

    return len(payload)


def _ensure_download_dir():
    d = current_app.config.get("FTP_DOWNLOAD_DIR") or DEFAULT_DOWNLOAD_DIR
    if not os.path.isabs(d):
        d = os.path.join(os.getcwd(), d)
    os.makedirs(d, exist_ok=True)
    return d


# ---------- Routes ----------
@ftp_bp.route("/fetch-ftp-data", methods=["POST"])
def fetch_ftp_data():

    inspector = inspect(db.engine)
    if not inspector.has_table("ftp_fetch_logs"):
        db.create_all()

    body = request.get_json(silent=True) or {}
    filename_prefix = body.get("filename_prefix", "HBT_Data_WH_")
    created_by = body.get("created_by")

    date_str = _now_kolkata().strftime("%Y%m%d")

    ftp_host = current_app.config.get("FTP_HOST")
    ftp_user = current_app.config.get("FTP_USER")
    ftp_pass = current_app.config.get("FTP_PASS")

    log = FtpFetchLog(
        filename=None,
        requested_date=date_str,
        fetched_at=datetime.utcnow(),
        status="started",
        message="Starting fetch",
        created_by=created_by,
        extra=json.dumps({"prefix": filename_prefix}),
    )
    db.session.add(log)
    db.session.commit()

    try:
        if not ftp_host or not ftp_user:
            raise RuntimeError("FTP credentials missing in app config.")

        ftp = FTP(ftp_host, timeout=30)
        ftp.login(ftp_user, ftp_pass)

        files = ftp.nlst()
        target_prefix = f"{filename_prefix}{date_str}"
        matched = [f for f in files if f.startswith(target_prefix)]

        if not matched:
            log.status = "not_found"
            log.message = f"No file starting with '{target_prefix}' found on FTP (checked {len(files)} files)."
            db.session.add(log)
            db.session.commit()
            ftp.quit()
            return jsonify({"status": "not_found", "message": log.message}), 404

        filename = matched[0]
        table_name = _derive_table_name_from_prefix(filename_prefix)

        # If feed table exists, drop it to replace previous import
        with db.engine.connect() as conn:
            conn.execute(text(f"DROP TABLE IF EXISTS `{table_name}`;"))

        # -------------------------------
        # Ensure download directory & remove old files
        # -------------------------------
        download_dir = _ensure_download_dir()
        for f in os.listdir(download_dir):
            f_path = os.path.join(download_dir, f)
            if os.path.isfile(f_path):
                os.remove(f_path)

        local_path = os.path.join(download_dir, filename)

        # Download the file
        with open(local_path, "wb") as f:
            def _write_chunk(chunk):
                f.write(chunk)
            ftp.retrbinary(f"RETR {filename}", _write_chunk)

        ftp.quit()

        # Load file from disk and parse
        with open(local_path, "rb") as fb:
            raw_bytes = fb.read()
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw_text = raw_bytes.decode("latin-1")

        csv_text = _find_csv_start(raw_text)
        csv_io = io.StringIO(csv_text)
        reader = csv.DictReader(csv_io)

        raw_headers = reader.fieldnames or []

        # Build keep_indices for columns with non-empty header after strip and normalized header names
        keep_indices = []
        cleaned_headers = []
        for idx, h in enumerate(raw_headers):
            if h is None:
                continue
            h_stripped = str(h).strip()
            if h_stripped == "":
                continue
            date_norm = _normalize_date_header(h_stripped)
            cleaned = date_norm if date_norm else re.sub(r"\s+", " ", h_stripped).strip()
            cleaned_headers.append(cleaned)
            keep_indices.append(idx)

        # -------------------------------
        # TRUNCATE COLUMNS AFTER 'po_qty' (inclusive)
        # -------------------------------
        po_idx = None
        for i, hh in enumerate(cleaned_headers):
            if str(hh).strip().lower() == "po_qty":
                po_idx = i
                break
        if po_idx is not None:
            cleaned_headers = cleaned_headers[:po_idx + 1]
            keep_indices = keep_indices[:po_idx + 1]

        # Read all rows from reader and normalize cell values
        raw_rows = list(reader)

        # Build filtered rows dicts containing only kept columns
        rows = []
        for raw_row in raw_rows:
            new_row = {}
            for target_pos, src_idx in enumerate(keep_indices):
                orig_header = raw_headers[src_idx]
                val = raw_row.get(orig_header) if orig_header else None
                norm = _normalize_cell_value(val)
                new_row[cleaned_headers[target_pos]] = norm
            rows.append(new_row)

        # -------------------------------
        # REMOVE LAST ROW FROM CSV + DB INSERT PROCESS
        # -------------------------------
        if rows:
            rows = rows[:-1]

        # remove any preamble row (first row if it looks like preamble)
        if rows and _is_preamble_row_values(list(rows[0].values())):
            rows = rows[1:]

        # filter out dashed/preamble rows and fully empty rows
        filtered_rows = []
        for r in rows:
            non_empty_vals = [v for v in r.values() if v is not None and str(v).strip() != ""]
            if not non_empty_vals:
                continue
            if _is_preamble_row_values([v for v in r.values()]):
                continue
            filtered_rows.append(r)
        rows = filtered_rows

        if not cleaned_headers:
            log.status = "error"
            log.message = "No usable headers found in CSV after stripping whitespace."
            db.session.add(log)
            db.session.commit()
            return jsonify({"status": "error", "message": log.message}), 400

        # Create concrete table and columns and insert rows
        _ensure_table_and_columns(table_name, cleaned_headers)
        inserted = _insert_rows(table_name, cleaned_headers, rows)

        log.filename = filename
        log.status = "success"
        log.message = f"Fetched and saved {inserted} rows into table '{table_name}'. Local path: {local_path}"
        log.rows_saved = inserted
        db.session.add(log)
        db.session.commit()

        return jsonify({
            "status": "success",
            "filename": filename,
            "local_path": local_path,
            "rows_saved": inserted,
            "table": table_name,
            "log_id": log.id
        }), 201

    except all_errors as e:
        db.session.rollback()
        try:
            log.status = "error"
            log.message = f"FTP/network error: {str(e)}"
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

    except SQLAlchemyError as e:
        db.session.rollback()
        try:
            log.status = "error"
            log.message = f"Database error: {str(e)}"
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500

    except Exception as e:
        db.session.rollback()
        try:
            log.status = "error"
            log.message = f"Error: {str(e)}"
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
        return jsonify({"status": "error", "message": str(e)}), 500


IST_OFFSET = timedelta(hours=5, minutes=30)

def to_ist(dt):
    if not dt:
        return None
    return dt + IST_OFFSET


def format_dt(dt, include_time=True):
    if not dt:
        return None
    dt_ist = to_ist(dt)
    if include_time:
        return dt_ist.strftime("%d-%m-%Y %H:%M:%S")
    return dt_ist.strftime("%d-%m-%Y")


@ftp_bp.route("/ftp-fetch-logs", methods=["GET"])
def ftp_fetch_logs():
    limit = int(request.args.get("limit", 50))

    logs = (
        FtpFetchLog.query
        .order_by(FtpFetchLog.fetched_at.desc())
        .limit(limit)
        .all()
    )

    out = []
    for l in logs:
        # safe json parse
        try:
            extra_data = json.loads(l.extra) if l.extra else None
        except Exception:
            extra_data = l.extra

        # Convert requested_date (YYYYMMDD) to dd-mm-yyyy
        if l.requested_date:
            try:
                req_date_obj = datetime.strptime(l.requested_date, "%Y%m%d")
                requested_date = req_date_obj.strftime("%d-%m-%Y")
            except Exception:
                requested_date = l.requested_date
        else:
            requested_date = None

        out.append({
            "id": l.id,
            "filename": l.filename,
            "requested_date": requested_date,
            "start_time": format_dt(l.start_time),
            "end_time": format_dt(l.end_time),
            "fetched_at": format_dt(l.fetched_at),
            "status": l.status,
            "message": l.message,
            "rows_saved": l.rows_saved,
            "extra": extra_data,
        })

    return jsonify({
        "status": "success",
        "count": len(out),
        "logs": out
    }), 200

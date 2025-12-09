# # app/schemes_routes.py
# from copy import deepcopy
# from datetime import datetime, timezone
# from zoneinfo import ZoneInfo
# from typing import Any, Dict, List, Optional, Tuple

# from flask import Blueprint, current_app, jsonify, request
# from sqlalchemy import inspect

# from app import db
# from app.models import Scheme

# scheme_bp = Blueprint("scheme_bp", __name__)

# DISPLAY_TZ = ZoneInfo("Asia/Kolkata")

# # UI -> backend filter key mapping (used to also include backend keys if UI keys provided)
# FILTER_KEY_MAP = {
#     "stockBucket": "Stock_Bucket",
#     "saleBucket": "Sales_Bucket",
#     "transitQty": "Transit_Qty",
#     "branches": "Branches",
#     "states": "States",
#     "localHbtClass": "Local_HBT",
#     "globalHbtClass": "Global_HBT",
#     "localimport": "Local_Import",
# }

# # Known canonical backend keys we might expect
# KNOWN_BACKEND_KEYS = {
#     "Stock_Bucket", "Sales_Bucket", "Transit_Qty",
#     "Branches", "States", "Local_HBT", "Global_HBT", "Local_Import"
# }


# def _has_dynamic_data_column() -> bool:
#     try:
#         inspector = inspect(db.engine)
#         cols = [c["name"] for c in inspector.get_columns(Scheme.__tablename__)]
#         return "dynamic_data" in cols
#     except Exception:
#         current_app.logger.exception("Failed to inspect DB for dynamic_data column")
#         return False


# def _get_body_value_case_insensitive(body: Dict[str, Any], *variants: str) -> Any:
#     if not isinstance(body, dict):
#         return None
#     for k in variants:
#         if k in body:
#             return body.get(k)
#     lower_map = {kk.lower(): kk for kk in body.keys()}
#     for k in variants:
#         lk = k.lower()
#         if lk in lower_map:
#             return body.get(lower_map[lk])
#     return None


# def _format_datetime_local(dt: Optional[datetime]) -> Optional[str]:
#     if dt is None:
#         return None
#     if dt.tzinfo is None:
#         dt = dt.replace(tzinfo=timezone.utc)
#     local_dt = dt.astimezone(DISPLAY_TZ)
#     return local_dt.strftime("%Y-%m-%d %H:%M:%S %z")


# def _scheme_row_to_dict(row: Scheme) -> Dict[str, Any]:
#     try:
#         new_scheme_type_val = int(row.new_scheme_type) if row.new_scheme_type is not None else None
#     except (ValueError, TypeError):
#         new_scheme_type_val = None

#     try:
#         new_scheme_group_val = int(row.new_scheme_group) if row.new_scheme_group is not None else None
#     except (ValueError, TypeError):
#         new_scheme_group_val = None

#     old_scheme_type_val = getattr(row, "oldschemeType", None)
#     old_scheme_group_val = getattr(row, "old_scheme_group", None)

#     created_local = _format_datetime_local(getattr(row, "created_at", None))
#     modified_local = _format_datetime_local(getattr(row, "modified_at", None))

#     data: Dict[str, Any] = {}
#     if getattr(row, "dynamic_data", None) and isinstance(row.dynamic_data, dict):
#         data.update(deepcopy(row.dynamic_data))

#     data.update({
#         "id": row.id,
#         "itemCode": row.itemCode,
#         "branchCode": row.BranchCode,
#         "stock": row.stock,
#         "old_scheme_type": old_scheme_type_val,
#         "old_scheme_group": old_scheme_group_val,
#         "new_scheme_type": new_scheme_type_val,
#         "new_scheme_group": new_scheme_group_val,
#         "scheme_start_day": row.scheme_start_day.isoformat() if getattr(row, "scheme_start_day", None) else None,
#         "scheme_end_day": row.scheme_end_day.isoformat() if getattr(row, "scheme_end_day", None) else None,
#         "display_type": getattr(row, "display_type", None),
#         "created_at_local": created_local,
#         "modified_at_local": modified_local,
#     })
#     return data


# def _parse_and_validate_item(raw: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
#     if not isinstance(raw, dict):
#         return None, "Item must be an object."

#     known_keys = {
#         "itemCode", "itemcode", "Item_Code", "ItemCode",
#         "BranchCode", "branchCode", "branchcode", "Branch_Code",
#         "stock", "Stock", "qty",
#         "oldschemeType", "oldSchemeType", "old_scheme_type",
#         "oldschemeGroup", "old_scheme_group", "oldSchemeGroup",
#         "newschemeType", "newSchemeType", "new_scheme_type",
#         "newschemeGroup", "newSchemeGroup", "new_scheme_group",
#         "schemestartday", "schemeStartDay", "scheme_start_day", "startDate",
#         "schemeendday", "schemeEndDay", "scheme_end_day", "endDate",
#         "Displaytype", "displayType", "display_type",
#     }

#     dynamic_data = {k: v for k, v in raw.items() if k not in known_keys}

#     item_code = _get_body_value_case_insensitive(raw, "itemCode", "itemcode", "Item_Code", "ItemCode")
#     branch_code = _get_body_value_case_insensitive(raw, "BranchCode", "branchCode", "branchcode", "Branch_Code")
#     stock = _get_body_value_case_insensitive(raw, "stock", "Stock", "qty")

#     old_scheme_type = _get_body_value_case_insensitive(raw, "oldschemeType", "oldSchemeType", "old_scheme_type")
#     old_scheme_group = _get_body_value_case_insensitive(raw, "oldschemeGroup", "old_scheme_group", "oldSchemeGroup")

#     new_scheme_type = _get_body_value_case_insensitive(raw, "newschemeType", "newSchemeType", "new_scheme_type")
#     new_scheme_group = _get_body_value_case_insensitive(raw, "newschemeGroup", "newSchemeGroup", "new_scheme_group")

#     scheme_start_day_str = _get_body_value_case_insensitive(
#         raw, "schemestartday", "schemeStartDay", "scheme_start_day", "startDate"
#     )
#     scheme_end_day_str = _get_body_value_case_insensitive(
#         raw, "schemeendday", "schemeEndDay", "scheme_end_day", "endDate"
#     )

#     display_type = _get_body_value_case_insensitive(raw, "Displaytype", "displayType", "display_type")

#     if item_code is None or str(item_code).strip() == "":
#         return None, "Missing required field: itemCode"

#     display_provided = not (display_type is None or str(display_type).strip() == "")
#     new_type_provided = not (new_scheme_type is None or str(new_scheme_type).strip() == "")
#     new_group_provided = not (new_scheme_group is None or str(new_scheme_group).strip() == "")
#     start_provided = not (scheme_start_day_str is None or str(scheme_start_day_str).strip() == "")
#     end_provided = not (scheme_end_day_str is None or str(scheme_end_day_str).strip() == "")

#     if not display_provided:
#         missing = []
#         if not new_type_provided:
#             missing.append("newschemeType")
#         if not new_group_provided:
#             missing.append("newschemeGroup")
#         if not start_provided:
#             missing.append("schemestartday")
#         if not end_provided:
#             missing.append("schemeendday")
#         if missing:
#             return None, f"Missing required fields when Displaytype is not provided: {', '.join(missing)}"

#     scheme_start_day = None
#     scheme_end_day = None
#     if start_provided:
#         try:
#             scheme_start_day = datetime.strptime(str(scheme_start_day_str), "%Y-%m-%d").date()
#         except (ValueError, TypeError):
#             return None, "Invalid date format for schemestartday. Use YYYY-MM-DD."
#     if end_provided:
#         try:
#             scheme_end_day = datetime.strptime(str(scheme_end_day_str), "%Y-%m-%d").date()
#         except (ValueError, TypeError):
#             return None, "Invalid date format for schemeendday. Use YYYY-MM-DD."

#     try:
#         branch_code_val = "" if branch_code is None or str(branch_code).strip() == "" else str(branch_code).strip()
#     except Exception:
#         return None, "Invalid BranchCode value."

#     try:
#         stock_val = int(stock) if stock is not None and str(stock).strip() != "" else None
#     except (ValueError, TypeError):
#         return None, "Invalid numeric value for stock."

#     new_scheme_type_val = None
#     new_scheme_group_val = None
#     if new_type_provided:
#         try:
#             new_scheme_type_val = int(new_scheme_type)
#         except (ValueError, TypeError):
#             return None, "Invalid numeric value for newschemeType (must be integer)."
#     if new_group_provided:
#         try:
#             new_scheme_group_val = int(new_scheme_group)
#         except (ValueError, TypeError):
#             return None, "Invalid numeric value for newschemeGroup (must be integer)."

#     old_scheme_type_val = None
#     if old_scheme_type is not None and str(old_scheme_type).strip() != "":
#         old_scheme_type_val = str(old_scheme_type).strip()

#     old_scheme_group_val = None
#     if old_scheme_group is not None and str(old_scheme_group).strip() != "":
#         old_scheme_group_val = str(old_scheme_group).strip()

#     parsed = {
#         "itemCode": str(item_code).strip(),
#         "BranchCode": branch_code_val,
#         "stock": stock_val,
#         "oldschemeType": old_scheme_type_val,
#         "old_scheme_group": old_scheme_group_val,
#         "newschemeType": new_scheme_type_val,
#         "newschemeGroup": new_scheme_group_val,
#         "schemestartday": scheme_start_day,
#         "schemeendday": scheme_end_day,
#         "Displaytype": None if not display_provided else str(display_type).strip(),
#         "dynamic_data": dynamic_data or None,
#     }
#     return parsed, None


# def _to_scalar_for_filter(v: Any) -> str:
#     if v is None:
#         return ""
#     if isinstance(v, (str, int, float, bool)):
#         return str(v).strip()
#     if isinstance(v, dict):
#         if "value" in v and v["value"] is not None:
#             return str(v["value"]).strip()
#         if "label" in v and v["label"] is not None:
#             return str(v["label"]).strip()
#         try:
#             import json
#             return json.dumps(v, ensure_ascii=False)
#         except Exception:
#             return str(v)
#     if isinstance(v, (list, tuple)):
#         items = []
#         for x in v:
#             s = _to_scalar_for_filter(x)
#             if s:
#                 items.append(s)
#         dedup = []
#         seen = set()
#         for it in items:
#             if it not in seen:
#                 seen.add(it)
#                 dedup.append(it)
#         return ",".join(dedup)
#     return str(v).strip()


# def _format_filters_for_save(filters: Optional[Dict[str, Any]]) -> Dict[str, str]:
#     """
#     Preserve every incoming filter key (including backend-shaped keys and UI keys).
#     Also add backend-mapped keys for any UI keys present.
#     """
#     out: Dict[str, str] = {}
#     if filters is None or not isinstance(filters, dict):
#         return out

#     # 1) preserve incoming keys (normalize values)
#     for k, v in filters.items():
#         if k == "_meta":
#             try:
#                 import json
#                 out["_meta"] = json.dumps(v, ensure_ascii=False) if v is not None else ""
#             except Exception:
#                 out["_meta"] = str(v) if v is not None else ""
#             continue
#         out[k] = _to_scalar_for_filter(v)

#     # 2) if UI keys are present, also set backend-mapped keys (do not remove original keys)
#     for ui_k, backend_k in FILTER_KEY_MAP.items():
#         if ui_k in filters:
#             out[backend_k] = _to_scalar_for_filter(filters.get(ui_k))

#     return out


# def _inject_filters_into_saved_rows(saved_rows: List[Dict[str, Any]], filters_map: Dict[str, str]) -> List[Dict[str, Any]]:
#     if not filters_map:
#         return saved_rows
#     out = []
#     for r in saved_rows:
#         rr = deepcopy(r)
#         rr["_applied_filters"] = deepcopy(filters_map)
#         out.append(rr)
#     return out


# @scheme_bp.route("/save-scheme", methods=["POST"])
# def save_scheme():
#     body = request.get_json(silent=True)
#     if body is None:
#         return jsonify({"status": "error", "message": "Invalid JSON body."}), 400

#     incoming_filters = None
#     if isinstance(body, dict) and "schemes" in body and isinstance(body["schemes"], list):
#         items: List[Dict[str, Any]] = body["schemes"]
#         incoming_filters = body.get("filters") or body.get("activeFilters") or None
#     else:
#         if isinstance(body, list):
#             items = body
#         elif isinstance(body, dict):
#             items = [body]
#         else:
#             return jsonify({"status": "error", "message": "Expected JSON object or array."}), 400

#     # produce full filters map (preserves all incoming keys)
#     formatted_filters = _format_filters_for_save(incoming_filters)

#     try:
#         if not db.engine.has_table(Scheme.__tablename__):
#             current_app.logger.info(f"Table '{Scheme.__tablename__}' not found — creating tables.")
#             db.create_all()
#     except Exception:
#         try:
#             db.create_all()
#         except Exception as create_err:
#             current_app.logger.exception("Failed to ensure DB tables")
#             return jsonify({"status": "error", "message": f"Failed to ensure DB tables: {str(create_err)}"}), 500

#     parsed_items: List[Dict[str, Any]] = []
#     validation_errors: List[Dict[str, Any]] = []

#     for idx, raw_item in enumerate(items):
#         parsed, err = _parse_and_validate_item(raw_item)
#         if err:
#             validation_errors.append({"index": idx, "error": err, "input": raw_item})
#         else:
#             parsed_items.append(parsed)

#     if not parsed_items:
#         return jsonify({"status": "error", "message": "No valid items to save.", "errors": validation_errors}), 400

#     per_item_errors: List[Dict[str, Any]] = []
#     per_item_actions: List[Dict[str, Any]] = []

#     dynamic_exists = _has_dynamic_data_column()

#     try:
#         for parsed in parsed_items:
#             try:
#                 item_code = parsed["itemCode"]
#                 branch_code_val = parsed.get("BranchCode") or ""

#                 existing = Scheme.query.filter_by(itemCode=item_code, BranchCode=branch_code_val).first()
#                 now_dt = datetime.now(timezone.utc)

#                 if existing:
#                     existing.stock = parsed.get("stock")
#                     existing.oldschemeType = parsed.get("oldschemeType")
#                     existing.old_scheme_group = parsed.get("old_scheme_group")
#                     existing.new_scheme_type = parsed.get("newschemeType")
#                     existing.new_scheme_group = parsed.get("newschemeGroup")
#                     existing.scheme_start_day = parsed.get("schemestartday")
#                     existing.scheme_end_day = parsed.get("schemeendday")
#                     existing.display_type = parsed.get("Displaytype")

#                     incoming_dynamic = parsed.get("dynamic_data")
#                     if dynamic_exists:
#                         if existing.dynamic_data is None or not isinstance(existing.dynamic_data, dict):
#                             existing.dynamic_data = {}
#                         if incoming_dynamic and isinstance(incoming_dynamic, dict):
#                             existing.dynamic_data.update(incoming_dynamic)
#                         # write full formatted filters into DB dynamic_data
#                         existing.dynamic_data["_applied_filters"] = deepcopy(formatted_filters)
#                     else:
#                         if formatted_filters:
#                             current_app.logger.warning("dynamic_data column missing; skipping persisting filters for item %s", item_code)

#                     try:
#                         existing.modified_at = now_dt
#                     except Exception:
#                         pass

#                     db.session.add(existing)
#                     db.session.flush()
#                     per_item_actions.append({"itemCode": item_code, "BranchCode": branch_code_val, "action": "updated", "id": existing.id})
#                 else:
#                     obj = Scheme(
#                         itemCode=parsed["itemCode"],
#                         BranchCode=branch_code_val,
#                         stock=parsed.get("stock"),
#                         oldschemeType=parsed.get("oldschemeType"),
#                         old_scheme_group=parsed.get("old_scheme_group"),
#                         new_scheme_type=parsed.get("newschemeType"),
#                         new_scheme_group=parsed.get("newschemeGroup"),
#                         scheme_start_day=parsed.get("schemestartday"),
#                         scheme_end_day=parsed.get("schemeendday"),
#                         display_type=parsed.get("Displaytype"),
#                         dynamic_data=parsed.get("dynamic_data") if dynamic_exists else None,
#                     )

#                     if dynamic_exists:
#                         if obj.dynamic_data and isinstance(obj.dynamic_data, dict):
#                             obj.dynamic_data["_applied_filters"] = deepcopy(formatted_filters)
#                         else:
#                             obj.dynamic_data = {"_applied_filters": deepcopy(formatted_filters)}
#                     else:
#                         if formatted_filters:
#                             current_app.logger.warning("dynamic_data column missing; skipping saving filters for item %s", item_code)

#                     try:
#                         obj.created_at = now_dt
#                     except Exception:
#                         pass

#                     db.session.add(obj)
#                     db.session.flush()
#                     per_item_actions.append({"itemCode": item_code, "BranchCode": branch_code_val, "action": "created", "id": getattr(obj, "id", None)})
#             except Exception as prepare_err:
#                 per_item_errors.append({"itemCode": parsed.get("itemCode"), "error": f"prepare_error: {str(prepare_err)}"})
#                 current_app.logger.exception(f"Failed to prepare upsert for item {parsed.get('itemCode')}: {prepare_err}")

#         db.session.flush()

#         # collect final ids deterministically by querying DB for each parsed item
#         final_ids: List[int] = []
#         for parsed in parsed_items:
#             item_code = parsed["itemCode"]
#             branch_code_val = parsed.get("BranchCode") or ""
#             row = Scheme.query.filter_by(itemCode=item_code, BranchCode=branch_code_val).first()
#             if row and getattr(row, "id", None) is not None:
#                 final_ids.append(row.id)

#         db.session.commit()

#         saved_count = len(final_ids)
#         saved_rows: List[Dict[str, Any]] = []
#         if final_ids:
#             saved_query = Scheme.query.filter(Scheme.id.in_(final_ids)).all()
#             saved_rows = [_scheme_row_to_dict(r) for r in saved_query]

#         # **Important:** always overwrite returned saved_rows' _applied_filters with the full formatted_filters
#         # This ensures the client sees exactly the filters submitted (no partial data).
#         for idx in range(len(saved_rows)):
#             saved_rows[idx]["_applied_filters"] = deepcopy(formatted_filters)

#         # Build response in desired shape
#         response_payload = {
#             "message": f"Processed {saved_count} scheme(s).",
#             "saved_count": saved_count,
#             "saved_ids": final_ids,
#             "saved_rows": saved_rows,
#             "status": "success" if saved_count > 0 else "error",
#         }
#         status_code = 201 if saved_count > 0 else 400
#         return jsonify(response_payload), status_code
#     except Exception as e:
#         db.session.rollback()
#         current_app.logger.exception("Database error while bulk upserting schemes")
#         return jsonify({
#             "status": "error",
#             "message": f"Failed to save schemes due to DB error: {str(e)}",
#             "errors": (validation_errors + per_item_errors) if 'validation_errors' in locals() else []
#         }), 500


# @scheme_bp.route("/search-scheme", methods=["GET"])
# def search_scheme():
#     try:
#         try:
#             if not db.engine.has_table(Scheme.__tablename__):
#                 db.create_all()
#         except Exception:
#             pass

#         results = Scheme.query.order_by(Scheme.id.desc()).all()
#         data = [_scheme_row_to_dict(r) for r in results]
#         return jsonify({"status": "success", "count": len(data), "data": data}), 200
#     except Exception as e:
#         current_app.logger.exception("Failed to fetch schemes")
#         return jsonify({"status": "error", "message": str(e)}), 500


# app/schemes_routes.py (excerpt - replace the matching functions/helpers)

# app/schemes_routes.py

from copy import deepcopy
from datetime import datetime, timezone, date
import json
import requests
from zoneinfo import ZoneInfo
from typing import Any, Dict, List, Optional, Tuple

from app.models import M99SchemeType
from flask import Blueprint, current_app, jsonify, request
from sqlalchemy import inspect

from app import db
from app.models import Scheme

scheme_bp = Blueprint("scheme_bp", __name__)

DISPLAY_TZ = ZoneInfo("Asia/Kolkata")

# UI -> backend filter key mapping (used to also include backend keys if UI keys provided)
FILTER_KEY_MAP = {
    "stockBucket": "Stock_Bucket",
    "saleBucket": "Sales_Bucket",
    "transitQty": "Transit_Qty",
    "branches": "Branches",
    "states": "States",
    "localHbtClass": "Local_HBT",
    "globalHbtClass": "Global_HBT",
    "localimport": "Local_Import",
}

KNOWN_BACKEND_KEYS = {
    "Stock_Bucket", "Sales_Bucket", "Transit_Qty",
    "Branches", "States", "Local_HBT", "Global_HBT", "Local_Import"
}


def _has_dynamic_data_column() -> bool:
    try:
        inspector = inspect(db.engine)
        cols = [c["name"] for c in inspector.get_columns(Scheme.__tablename__)]
        return "dynamic_data" in cols
    except Exception:
        current_app.logger.exception(
            "Failed to inspect DB for dynamic_data column")
        return False


def _get_body_value_case_insensitive(body: Dict[str, Any], *variants: str) -> Any:
    if not isinstance(body, dict):
        return None
    for k in variants:
        if k in body:
            return body.get(k)
    lower_map = {kk.lower(): kk for kk in body.keys()}
    for k in variants:
        lk = k.lower()
        if lk in lower_map:
            return body.get(lower_map[lk])
    return None


def _format_datetime_local(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone(DISPLAY_TZ)
    return local_dt.strftime("%Y-%m-%d %H:%M:%S %z")


def _scheme_row_to_dict(row: Scheme) -> Dict[str, Any]:
    try:
        new_scheme_type_val = int(
            row.new_scheme_type) if row.new_scheme_type is not None else None
    except (ValueError, TypeError):
        new_scheme_type_val = None

    try:
        new_scheme_group_val = int(
            row.new_scheme_group) if row.new_scheme_group is not None else None
    except (ValueError, TypeError):
        new_scheme_group_val = None

    old_scheme_type_val = getattr(row, "oldschemeType", None)
    old_scheme_group_val = getattr(row, "old_scheme_group", None)

    created_local = _format_datetime_local(getattr(row, "created_at", None))
    modified_local = _format_datetime_local(getattr(row, "modified_at", None))

    data: Dict[str, Any] = {}
    if getattr(row, "dynamic_data", None) and isinstance(row.dynamic_data, dict):
        data.update(deepcopy(row.dynamic_data))

    # include explicit columns, without stock
    data.update({
        "id": row.id,
        "itemCode": row.itemCode,
        "itemName": getattr(row, "item_name", None),
        "branchCode": getattr(row, "branchCode", None),
        "branchName": getattr(row, "branch_name", None),
        "department": getattr(row, "department", None),
        "category": getattr(row, "category", None),
        "subcategory": getattr(row, "subcategory", None),

        # stock removed intentionally
        "saleQty": getattr(row, "sale_qty", None),
        "saleValue": getattr(row, "sale_value", None),
        "strStk": getattr(row, "str_stk", None),
        "strStkSpValue": getattr(row, "str_stk_sp_value", None),

        "oldschemeType": old_scheme_type_val,
        "oldschemeGroup": old_scheme_group_val,
        "newschemeType": new_scheme_type_val,
        "newschemeGroup": new_scheme_group_val,

        "schemeStartDay": row.scheme_start_day.isoformat() if getattr(row, "scheme_start_day", None) else None,
        "schemeEndDay": row.scheme_end_day.isoformat() if getattr(row, "scheme_end_day", None) else None,
        "displayType": getattr(row, "display_type", None),

        "created_at_local": created_local,
        "modified_at_local": modified_local,
    })
    return data


def _parse_and_validate_item(raw: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not isinstance(raw, dict):
        return None, "Item must be an object."

    # known incoming keys we want to treat as explicit columns (various casing)
    known_keys = {
        "itemCode", "itemcode", "Item_Code", "ItemCode",
        "itemName", "item_name", "itemname",
        "branchCode", "BranchCode", "branchcode", "Branch_Code",
        "branchName", "branch_name", "branchname",
        "saleQty", "sale_qty", "saleqty",
        "saleValue", "sale_value", "salevalue",
        "strStk", "str_stk", "strstk",
        "strStkSpValue", "str_stk_sp_value", "strstkspvalue",
        "oldschemeType", "oldSchemeType", "old_scheme_type",
        "oldschemeGroup", "old_scheme_group", "oldSchemeGroup",
        "newschemeType", "newSchemeType", "new_scheme_type",
        "newschemeGroup", "newSchemeGroup", "new_scheme_group",
        "schemestartday", "schemeStartDay", "scheme_start_day", "startDate",
        "schemeendday", "schemeEndDay", "scheme_end_day", "endDate",
        "Displaytype", "displayType", "display_type",
        "department", "category", "subcategory",
    }

    # dynamic_data = anything unknown
    dynamic_data = {k: v for k, v in raw.items() if k not in known_keys}

    item_code = _get_body_value_case_insensitive(
        raw, "itemCode", "itemcode", "Item_Code", "ItemCode")
    item_name = _get_body_value_case_insensitive(
        raw, "itemName", "item_name", "itemname")

    branch_code = _get_body_value_case_insensitive(
        raw, "branchCode", "BranchCode", "branchcode", "Branch_Code")
    branch_name = _get_body_value_case_insensitive(
        raw, "branchName", "branch_name", "branchname")

    sale_qty = _get_body_value_case_insensitive(
        raw, "saleQty", "sale_qty", "saleqty")
    sale_value = _get_body_value_case_insensitive(
        raw, "saleValue", "sale_value", "salevalue")

    str_stk = _get_body_value_case_insensitive(
        raw, "strStk", "str_stk", "strstk")
    str_stk_sp_value = _get_body_value_case_insensitive(
        raw, "strStkSpValue", "str_stk_sp_value", "strstkspvalue")

    department = _get_body_value_case_insensitive(raw, "department")
    category = _get_body_value_case_insensitive(raw, "category")
    subcategory = _get_body_value_case_insensitive(raw, "subcategory")

    old_scheme_type = _get_body_value_case_insensitive(
        raw, "oldschemeType", "oldSchemeType", "old_scheme_type")
    old_scheme_group = _get_body_value_case_insensitive(
        raw, "oldschemeGroup", "old_scheme_group", "oldSchemeGroup")

    new_scheme_type = _get_body_value_case_insensitive(
        raw, "newschemeType", "newSchemeType", "new_scheme_type")
    new_scheme_group = _get_body_value_case_insensitive(
        raw, "newschemeGroup", "newSchemeGroup", "new_scheme_group")

    scheme_start_day_str = _get_body_value_case_insensitive(
        raw, "schemestartday", "schemeStartDay", "scheme_start_day", "startDate"
    )
    scheme_end_day_str = _get_body_value_case_insensitive(
        raw, "schemeendday", "schemeEndDay", "scheme_end_day", "endDate"
    )

    display_type = _get_body_value_case_insensitive(
        raw, "Displaytype", "displayType", "display_type")

    if item_code is None or str(item_code).strip() == "":
        return None, "Missing required field: itemCode"

    display_provided = not (
        display_type is None or str(display_type).strip() == "")
    new_type_provided = not (
        new_scheme_type is None or str(new_scheme_type).strip() == "")
    new_group_provided = not (
        new_scheme_group is None or str(new_scheme_group).strip() == "")
    start_provided = not (scheme_start_day_str is None or str(
        scheme_start_day_str).strip() == "")
    end_provided = not (scheme_end_day_str is None or str(
        scheme_end_day_str).strip() == "")

    if not display_provided:
        missing = []
        if not new_type_provided:
            missing.append("newschemeType")
        if not new_group_provided:
            missing.append("newschemeGroup")
        if not start_provided:
            missing.append("schemestartday")
        if not end_provided:
            missing.append("schemeendday")
        if missing:
            return None, f"Missing required fields when Displaytype is not provided: {', '.join(missing)}"

    # parse dates
    scheme_start_day = None
    scheme_end_day = None
    if start_provided:
        try:
            scheme_start_day = datetime.strptime(
                str(scheme_start_day_str), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None, "Invalid date format for schemestartday. Use YYYY-MM-DD."
    if end_provided:
        try:
            scheme_end_day = datetime.strptime(
                str(scheme_end_day_str), "%Y-%m-%d").date()
        except (ValueError, TypeError):
            return None, "Invalid date format for schemeendday. Use YYYY-MM-DD."

    # branch code string normalization
    try:
        branch_code_val = "" if branch_code is None or str(
            branch_code).strip() == "" else str(branch_code).strip()
    except Exception:
        return None, "Invalid branchCode value."

    # numeric conversions with validation (for sale/str fields)
    try:
        sale_qty_val = int(sale_qty) if sale_qty is not None and str(
            sale_qty).strip() != "" else None
    except (ValueError, TypeError):
        return None, "Invalid numeric value for saleQty."

    try:
        sale_value_val = float(sale_value) if sale_value is not None and str(
            sale_value).strip() != "" else None
    except (ValueError, TypeError):
        return None, "Invalid numeric value for saleValue."

    try:
        str_stk_val = int(str_stk) if str_stk is not None and str(
            str_stk).strip() != "" else None
    except (ValueError, TypeError):
        return None, "Invalid numeric value for strStk."

    try:
        str_stk_sp_value_val = float(str_stk_sp_value) if str_stk_sp_value is not None and str(
            str_stk_sp_value).strip() != "" else None
    except (ValueError, TypeError):
        return None, "Invalid numeric value for strStkSpValue."

    new_scheme_type_val = None
    new_scheme_group_val = None
    if new_type_provided:
        try:
            new_scheme_type_val = int(new_scheme_type)
        except (ValueError, TypeError):
            return None, "Invalid numeric value for newschemeType (must be integer)."
    if new_group_provided:
        try:
            new_scheme_group_val = int(new_scheme_group)
        except (ValueError, TypeError):
            return None, "Invalid numeric value for newschemeGroup (must be integer)."

    old_scheme_type_val = None
    if old_scheme_type is not None and str(old_scheme_type).strip() != "":
        old_scheme_type_val = str(old_scheme_type).strip()

    old_scheme_group_val = None
    if old_scheme_group is not None and str(old_scheme_group).strip() != "":
        old_scheme_group_val = str(old_scheme_group).strip()

    parsed = {
        "itemCode": str(item_code).strip(),
        "itemName": str(item_name).strip() if item_name is not None and str(item_name).strip() != "" else None,
        "branchCode": branch_code_val,
        "branchName": str(branch_name).strip() if branch_name is not None and str(branch_name).strip() != "" else None,
        "department": str(department).strip() if department is not None and str(department).strip() != "" else None,
        "category": str(category).strip() if category is not None and str(category).strip() != "" else None,
        "subcategory": str(subcategory).strip() if subcategory is not None and str(subcategory).strip() != "" else None,

        # stock removed intentionally
        "saleQty": sale_qty_val,
        "saleValue": sale_value_val,
        "strStk": str_stk_val,
        "strStkSpValue": str_stk_sp_value_val,

        "oldschemeType": old_scheme_type_val,
        "old_scheme_group": old_scheme_group_val,
        "newschemeType": new_scheme_type_val,
        "newschemeGroup": new_scheme_group_val,
        "schemestartday": scheme_start_day,
        "schemeendday": scheme_end_day,
        "Displaytype": None if not display_provided else str(display_type).strip(),
        "dynamic_data": dynamic_data or None,
    }
    return parsed, None


def _to_scalar_for_filter(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, (str, int, float, bool)):
        return str(v).strip()
    if isinstance(v, dict):
        if "value" in v and v["value"] is not None:
            return str(v["value"]).strip()
        if "label" in v and v["label"] is not None:
            return str(v["label"]).strip()
        try:
            import json
            return json.dumps(v, ensure_ascii=False)
        except Exception:
            return str(v)
    if isinstance(v, (list, tuple)):
        items = []
        for x in v:
            s = _to_scalar_for_filter(x)
            if s:
                items.append(s)
        dedup = []
        seen = set()
        for it in items:
            if it not in seen:
                seen.add(it)
                dedup.append(it)
        return ",".join(dedup)
    return str(v).strip()


def _format_filters_for_save(filters: Optional[Dict[str, Any]]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    if filters is None or not isinstance(filters, dict):
        return out

    for k, v in filters.items():
        if k == "_meta":
            try:
                import json
                out["_meta"] = json.dumps(
                    v, ensure_ascii=False) if v is not None else ""
            except Exception:
                out["_meta"] = str(v) if v is not None else ""
            continue
        out[k] = _to_scalar_for_filter(v)

    for ui_k, backend_k in FILTER_KEY_MAP.items():
        if ui_k in filters:
            out[backend_k] = _to_scalar_for_filter(filters.get(ui_k))

    return out


def _inject_filters_into_saved_rows(saved_rows: List[Dict[str, Any]], filters_map: Dict[str, str]) -> List[Dict[str, Any]]:
    if not filters_map:
        return saved_rows
    out = []
    for r in saved_rows:
        rr = deepcopy(r)
        rr["_applied_filters"] = deepcopy(filters_map)
        out.append(rr)
    return out


def _call_hbt_exclusion_api(items: List[Dict[str, Any]], app_context):
    """
    Calls the external HBT Exclusion API with the provided items.
    This function is designed to be called in a background thread.
    """
    with app_context:
        api_url = current_app.config.get("HBT_EXCLUSION_API_URL")

        access_key = current_app.config.get("HBT_EXCLUSION_API_KEY")

        if not api_url or not access_key:
            current_app.logger.error(
                "HBT Exclusion API URL or Access Key is not configured. Skipping exclusion call.")
            return

        exclusion_data = []
        for item in items:
            new_scheme_type_id = item.get("newschemeType")
            start_date: Optional[date] = item.get("schemestartday")
            end_date: Optional[date] = item.get("schemeendday")

            # Fetch the label for the scheme type ID
            new_scheme_type_label = str(new_scheme_type_id)  # Fallback to ID
            if new_scheme_type_id is not None:
                try:
                    scheme_type_obj = M99SchemeType.query.filter_by(
                        id=new_scheme_type_id).first()
                    if scheme_type_obj and scheme_type_obj.schemeType:
                        new_scheme_type_label = scheme_type_obj.schemeType.strip()
                except Exception as e:
                    current_app.logger.warning(
                        f"Could not fetch scheme type label for ID {new_scheme_type_id}: {e}")

            exclusion_data.append({
                "branchcode": item.get("branchCode", ""),
                "itemcode": item.get("itemCode", ""),
                "remarks": f"Scheme '{new_scheme_type_label}' - 'system'",
                "from_date": start_date.isoformat() if start_date else None,
                "to_date": end_date.isoformat() if end_date else None,
            })

        if not exclusion_data:
            current_app.logger.info("No data to send to HBT Exclusion API.")
            return

        payload = {
            "access_key": access_key,
            "data": exclusion_data
        }

        current_app.logger.info(
            f"HBT Exclusion API Payload: {json.dumps(payload, indent=2)}")

        try:
            current_app.logger.info(
                f"Calling HBT Exclusion API with {len(exclusion_data)} items.")
            response = requests.post(api_url, json=payload, timeout=30)
            response.raise_for_status()
            current_app.logger.info(
                f"HBT Exclusion API call successful. Status: {response.status_code}")
        except requests.exceptions.RequestException as e:
            current_app.logger.error(f"HBT Exclusion API call failed: {e}")


@scheme_bp.route("/save-scheme", methods=["POST"])
def save_scheme():
    body = request.get_json(silent=True)
    if body is None:
        return jsonify({"status": "error", "message": "Invalid JSON body."}), 400

    incoming_filters = None
    if isinstance(body, dict) and "schemes" in body and isinstance(body["schemes"], list):
        items: List[Dict[str, Any]] = body["schemes"]
        incoming_filters = body.get(
            "filters") or body.get("activeFilters") or None
    else:
        if isinstance(body, list):
            items = body
        elif isinstance(body, dict):
            items = [body]
        else:
            return jsonify({"status": "error", "message": "Expected JSON object or array."}), 400

    formatted_filters = _format_filters_for_save(incoming_filters)

    try:
        if not db.engine.has_table(Scheme.__tablename__):
            current_app.logger.info(
                f"Table '{Scheme.__tablename__}' not found — creating tables.")
            db.create_all()
    except Exception:
        try:
            db.create_all()
        except Exception as create_err:
            current_app.logger.exception("Failed to ensure DB tables")
            return jsonify({"status": "error", "message": f"Failed to ensure DB tables: {str(create_err)}"}), 500

    parsed_items: List[Dict[str, Any]] = []
    validation_errors: List[Dict[str, Any]] = []

    for idx, raw_item in enumerate(items):
        parsed, err = _parse_and_validate_item(raw_item)
        if err:
            validation_errors.append(
                {"index": idx, "error": err, "input": raw_item})
        else:
            parsed_items.append(parsed)

    if not parsed_items:
        return jsonify({"status": "error", "message": "No valid items to save.", "errors": validation_errors}), 400

    per_item_errors: List[Dict[str, Any]] = []
    per_item_actions: List[Dict[str, Any]] = []

    dynamic_exists = _has_dynamic_data_column()

    try:
        for parsed in parsed_items:
            try:
                item_code = parsed["itemCode"]
                branch_code_val = parsed.get("branchCode") or ""

                existing = Scheme.query.filter_by(
                    itemCode=item_code, branchCode=branch_code_val).first()
                now_dt = datetime.now(timezone.utc)

                if existing:
                    # update explicit columns (no stock)
                    existing.item_name = parsed.get("itemName")
                    existing.branch_name = parsed.get("branchName")
                    existing.department = parsed.get("department")
                    existing.category = parsed.get("category")
                    existing.subcategory = parsed.get("subcategory")

                    existing.sale_qty = parsed.get("saleQty")
                    existing.sale_value = parsed.get("saleValue")
                    existing.str_stk = parsed.get("strStk")
                    existing.str_stk_sp_value = parsed.get("strStkSpValue")

                    existing.oldschemeType = parsed.get("oldschemeType")
                    existing.old_scheme_group = parsed.get("old_scheme_group")
                    existing.new_scheme_type = parsed.get("newschemeType")
                    existing.new_scheme_group = parsed.get("newschemeGroup")
                    existing.scheme_start_day = parsed.get("schemestartday")
                    existing.scheme_end_day = parsed.get("schemeendday")
                    existing.display_type = parsed.get("Displaytype")

                    incoming_dynamic = parsed.get("dynamic_data")
                    if dynamic_exists:
                        if existing.dynamic_data is None or not isinstance(existing.dynamic_data, dict):
                            existing.dynamic_data = {}
                        if incoming_dynamic and isinstance(incoming_dynamic, dict):
                            existing.dynamic_data.update(incoming_dynamic)
                        existing.dynamic_data["_applied_filters"] = deepcopy(
                            formatted_filters)
                    else:
                        if formatted_filters:
                            current_app.logger.warning(
                                "dynamic_data column missing; skipping persisting filters for item %s", item_code)

                    try:
                        existing.modified_at = now_dt
                    except Exception:
                        pass

                    db.session.add(existing)
                    db.session.flush()
                    per_item_actions.append(
                        {"itemCode": item_code, "branchCode": branch_code_val, "action": "updated", "id": existing.id})
                else:
                    obj = Scheme(
                        itemCode=parsed["itemCode"],
                        item_name=parsed.get("itemName"),
                        branchCode=branch_code_val,
                        branch_name=parsed.get("branchName"),

                        department=parsed.get("department"),
                        category=parsed.get("category"),
                        subcategory=parsed.get("subcategory"),

                        sale_qty=parsed.get("saleQty"),
                        sale_value=parsed.get("saleValue"),
                        str_stk=parsed.get("strStk"),
                        str_stk_sp_value=parsed.get("strStkSpValue"),

                        oldschemeType=parsed.get("oldschemeType"),
                        old_scheme_group=parsed.get("old_scheme_group"),
                        new_scheme_type=parsed.get("newschemeType"),
                        new_scheme_group=parsed.get("newschemeGroup"),
                        scheme_start_day=parsed.get("schemestartday"),
                        scheme_end_day=parsed.get("schemeendday"),
                        display_type=parsed.get("Displaytype"),
                        dynamic_data=parsed.get(
                            "dynamic_data") if dynamic_exists else None,
                    )

                    if dynamic_exists:
                        if obj.dynamic_data and isinstance(obj.dynamic_data, dict):
                            obj.dynamic_data["_applied_filters"] = deepcopy(
                                formatted_filters)
                        else:
                            obj.dynamic_data = {
                                "_applied_filters": deepcopy(formatted_filters)}
                    else:
                        if formatted_filters:
                            current_app.logger.warning(
                                "dynamic_data column missing; skipping saving filters for item %s", item_code)

                    try:
                        obj.created_at = now_dt
                    except Exception:
                        pass

                    db.session.add(obj)
                    db.session.flush()
                    per_item_actions.append(
                        {"itemCode": item_code, "branchCode": branch_code_val, "action": "created", "id": getattr(obj, "id", None)})
            except Exception as prepare_err:
                per_item_errors.append({"itemCode": parsed.get(
                    "itemCode"), "error": f"prepare_error: {str(prepare_err)}"})
                current_app.logger.exception(
                    f"Failed to prepare upsert for item {parsed.get('itemCode')}: {prepare_err}")

        db.session.flush()

        final_ids: List[int] = []
        for parsed in parsed_items:
            item_code = parsed["itemCode"]
            branch_code_val = parsed.get("branchCode") or ""
            row = Scheme.query.filter_by(
                itemCode=item_code, branchCode=branch_code_val).first()
            if row and getattr(row, "id", None) is not None:
                final_ids.append(row.id)

        db.session.commit()

        # --- Automatically call HBT Exclusion API in the background ---
        if parsed_items:
            from threading import Thread
            # Pass the current app context to the thread to allow access to config and logger
            thread = Thread(target=_call_hbt_exclusion_api, args=(
                deepcopy(parsed_items), current_app.app_context()))
            thread.start()

        saved_count = len(final_ids)
        saved_rows: List[Dict[str, Any]] = []
        if final_ids:
            saved_query = Scheme.query.filter(Scheme.id.in_(final_ids)).all()
            saved_rows = [_scheme_row_to_dict(r) for r in saved_query]

        for idx in range(len(saved_rows)):
            saved_rows[idx]["_applied_filters"] = deepcopy(formatted_filters)

        response_payload = {
            "message": f"Processed {saved_count} scheme(s).",
            "saved_count": saved_count,
            "saved_ids": final_ids,
            "saved_rows": saved_rows,
            "status": "success" if saved_count > 0 else "error",
        }
        status_code = 201 if saved_count > 0 else 400
        return jsonify(response_payload), status_code
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(
            "Database error while bulk upserting schemes")
        return jsonify({
            "status": "error",
            "message": f"Failed to save schemes due to DB error: {str(e)}",
            "errors": (validation_errors + per_item_errors) if 'validation_errors' in locals() else []
        }), 500


@scheme_bp.route("/search-scheme", methods=["GET"])
def search_scheme():
    try:
        try:
            if not db.engine.has_table(Scheme.__tablename__):
                db.create_all()
        except Exception:
            pass

        results = Scheme.query.order_by(Scheme.id.desc()).all()
        data = [_scheme_row_to_dict(r) for r in results]
        return jsonify({"status": "success", "count": len(data), "data": data}), 200
    except Exception as e:
        current_app.logger.exception("Failed to fetch schemes")
        return jsonify({"status": "error", "message": str(e)}), 500

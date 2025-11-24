# app/routes/branch.py
# from flask import Blueprint, jsonify, current_app, request
# from .. import db
# from ..models import BranchMaster
# from ..services.external_api import fetch_branches_from_api
# from ..utils.helpers import parse_datetime, parse_date, safe_int

# branch_bp = Blueprint("branch", __name__)

# @branch_bp.route("/sync-branches", methods=["POST"])
# def sync_branches():
#     """
#     Fetches branch master data from an external API and upserts into the branch_master table.
#     """
#     body = request.get_json(silent=True) or {}
#     branch_code = body.get("branch_code", "")

#     try:
#         records = fetch_branches_from_api(branch_code=branch_code)
#     except Exception as e:
#         current_app.logger.exception("Branch Master external API failed")
#         return jsonify({"status": "error", "message": str(e)}), 500

#     if not records:
#         return jsonify({"status": "ok", "message": "No data received from API."}), 200

#     count = 0
#     BATCH_SIZE = 500  # Commit after every 500 records

#     for record_data in records:
#         record_id = record_data.get('id')
#         if not record_id:
#             continue

#         # Create a copy to modify and process
#         processed_data = record_data.copy()

#         # Handle type conversions for dates/times
#         processed_data['Gst_date'] = parse_date(record_data.get('Gst_date'))
#         processed_data['clsDate'] = parse_date(record_data.get('clsDate'))
#         processed_data['opnDate'] = parse_date(record_data.get('opnDate'))
#         processed_data['date_time'] = parse_datetime(record_data.get('date_time'))

#         # Create a new model instance and merge it into the session.
#         db.session.merge(BranchMaster(**processed_data))
#         count += 1

#         if count % BATCH_SIZE == 0:
#             db.session.commit()
#             current_app.logger.info(f"Committed batch of {BATCH_SIZE} Branch records.")

#     db.session.commit()  # Commit any remaining records

#     return jsonify({
#         "status": "ok",
#         "total_processed": count
#     }), 200

from flask import Blueprint, jsonify, current_app, request
from .. import db
from ..models import BranchMaster
from ..services.external_api import fetch_branches_from_api
from ..utils.helpers import parse_datetime, parse_date, safe_int
from sqlalchemy.exc import SQLAlchemyError
import re

branch_bp = Blueprint("branch", __name__)


def camel_to_snake(name: str) -> str:
    """Convert camelCase or PascalCase to snake_case (basic)."""
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    s2 = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1)
    return s2.replace("-", "_").lower()


@branch_bp.route("/sync-branches", methods=["POST"])
def sync_branches():
    """
    Fetches branch master data from an external API and upserts into the branch_master table.
    This function:
      - fetches records from external API,
      - normalizes date/datetime fields,
      - maps incoming keys to model columns (with camel->snake fallback),
      - uses db.session.merge for upsert semantics,
      - commits in batches.
    """
    body = request.get_json(silent=True) or {}
    branch_code = body.get("branch_code", "")

    try:
        records = fetch_branches_from_api(branch_code=branch_code)
    except Exception as e:
        current_app.logger.exception("Branch Master external API failed")
        return jsonify({"status": "error", "message": str(e)}), 500

    if not records:
        return jsonify({"status": "ok", "message": "No data received from API."}), 200

    # Allowed model columns (read at runtime so code adapts to model schema)
    allowed_columns = {col.name for col in BranchMaster.__table__.columns}

    count = 0
    BATCH_SIZE = 500  # Commit after every 500 records
    errors = []

    for idx, record_data in enumerate(records, start=1):
        # record_data is expected to be a dict
        if not isinstance(record_data, dict):
            current_app.logger.warning(f"Skipping non-dict record at index {idx}")
            continue

        # Basic required key check — if your model requires a particular PK (like 'id' or 'branchCode'), ensure it's present.
        # We'll attempt to allow both 'id' or other key presence. If there's no usable key we'll still try to merge,
        # but merge is safer when primary key is present.
        record_id = record_data.get("id") or record_data.get("ID") or record_data.get("branchCode") or record_data.get("BranchCode")
        if not record_id:
            # Not fatal — log & continue (or change to continue if you want to skip)
            current_app.logger.debug(f"Record at index {idx} has no obvious id/branchCode; attempting upsert anyway.")

        # copy & preprocess
        processed_data = record_data.copy()

        # Parse known date fields if present in the incoming JSON (keep originals otherwise)
        # Adjust keys below if your API uses different field names
        if "Gst_date" in processed_data:
            processed_data["Gst_date"] = parse_date(processed_data.get("Gst_date"))
        if "clsDate" in processed_data:
            processed_data["clsDate"] = parse_date(processed_data.get("clsDate"))
        if "opnDate" in processed_data:
            processed_data["opnDate"] = parse_date(processed_data.get("opnDate"))
        if "date_time" in processed_data:
            processed_data["date_time"] = parse_datetime(processed_data.get("date_time"))

        # Build a cleaned dict containing only allowed columns. Try exact key, then camel->snake fallback.
        cleaned = {}
        for k, v in processed_data.items():
            if k in allowed_columns:
                cleaned[k] = v
                continue

            # try snake_case fallback
            k_snake = camel_to_snake(k)
            if k_snake in allowed_columns:
                cleaned[k_snake] = v
                continue

            # try uppercase/lowercase variants (some APIs use different casing)
            k_lower = k.lower()
            if k_lower in allowed_columns:
                cleaned[k_lower] = v
                continue

            # else: key is not in model -> ignore
            # (If you want to capture unknown fields, consider storing them in a json/text 'extra' column)
            # current_app.logger.debug(f"Ignoring unknown branch field: {k}")

        if not cleaned:
            current_app.logger.debug(f"No mappable fields for record index {idx}; skipping.")
            continue

        # Optionally ensure the primary key or unique identifier is present in cleaned dict.
        # If BranchMaster primary key is 'id' or 'branchCode', ensure it's present so merge works as expected.
        # Example: if model primary key is 'branchCode' but incoming used 'BranchCode', camel->snake will map it.
        try:
            db.session.merge(BranchMaster(**cleaned))
            count += 1
        except SQLAlchemyError as err:
            db.session.rollback()
            msg = f"DB error on record index {idx}: {err}"
            current_app.logger.exception(msg)
            errors.append({"index": idx, "error": str(err), "record": record_data})
            continue

        if count % BATCH_SIZE == 0:
            try:
                db.session.commit()
                current_app.logger.info(f"Committed batch of {BATCH_SIZE} Branch records.")
            except SQLAlchemyError as err:
                db.session.rollback()
                current_app.logger.exception(f"Failed to commit batch at record {idx}: {err}")
                errors.append({"index": idx, "error": str(err)})
                # continue processing further records

    # final commit
    try:
        db.session.commit()
    except SQLAlchemyError as err:
        db.session.rollback()
        current_app.logger.exception(f"Final commit failed: {err}")
        errors.append({"final_commit_error": str(err)})

    resp = {"status": "ok", "total_processed": count}
    if errors:
        resp["errors"] = errors
        resp["status"] = "partial_success" if count > 0 else "error"

    return jsonify(resp), 200 if count > 0 else 500

@branch_bp.route("/get-branches", methods=["GET"])
def get_branches():
    """
    Fetch all branches from the branch_master table.
    Returns data in { "value": branchCode, "label": branchName } format.
    """
    try:
        branches = BranchMaster.query.with_entities(
            BranchMaster.branchCode,
            BranchMaster.branchName
        ).distinct().all()

        branch_list = [
            {"value": branch.branchCode, "label": branch.branchName}
            for branch in branches
            if branch.branchCode and branch.branchName
        ]

        return jsonify({
            "status": "ok",
            "total": len(branch_list),
            "data": branch_list
        }), 200

    except Exception as e:
        current_app.logger.exception("Failed to fetch branches")
        return jsonify({"status": "error", "message": str(e)}), 500

@branch_bp.route("/get-states", methods=["GET"])
def get_states():
    try:
        state_filter = request.args.get("state", "").strip().lower()

        # helper to try several attribute names
        def _first_attr(obj, names):
            for n in names:
                if hasattr(obj, n):
                    v = getattr(obj, n)
                    if v is not None and (not isinstance(v, str) or v.strip() != ""):
                        return v
            return None

        # fetch all BranchMaster rows (branch master size is usually manageable)
        rows = BranchMaster.query.all()

        seen = set()
        results = []
        # candidate attribute names for value and label
        value_attrs = ["stateCode", "state_code", "stateId", "state", "stateid"]
        label_attrs = ["stateName", "state_name", "state", "stateNameDisplay", "stateDisplay"]

        for r in rows:
            val = _first_attr(r, value_attrs)
            lab = _first_attr(r, label_attrs)

            # fallback: if label is missing but value exists, use value as label
            if lab is None and isinstance(val, (str, int)):
                lab = val

            # if both still None, skip
            if val is None and lab is None:
                continue

            # normalize to strings
            val_str = str(val).strip() if val is not None else None
            lab_str = str(lab).strip() if lab is not None else None

            if not val_str and not lab_str:
                continue

            # apply optional filter if provided (match against either)
            if state_filter:
                matches = False
                if val_str and state_filter == val_str.lower():
                    matches = True
                if lab_str and state_filter == lab_str.lower():
                    matches = True
                if not matches:
                    continue

            key = (val_str.lower() if val_str else "", lab_str.lower() if lab_str else "")
            if key in seen:
                continue
            seen.add(key)

            results.append({"value": val_str, "label": lab_str})

        # Optionally sort alphabetically by label
        results.sort(key=lambda x: (x["label"] or "").lower())

        return jsonify({
            "status": "ok",
            "total": len(results),
            "data": results
        }), 200

    except Exception as e:
        current_app.logger.exception("Failed to fetch states")
        return jsonify({"status": "error", "message": str(e)}), 500
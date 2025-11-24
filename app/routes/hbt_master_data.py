from flask import Blueprint, jsonify, current_app, request, Response, stream_with_context
from .. import db
from ..services.external_api import fetch_hbt_master_data
from ..utils.helpers import parse_date, safe_int, safe_float
from datetime import date, datetime
from sqlalchemy import func, case, String, cast, func as sa_func, desc,text,literal,Table,MetaData,select, inspect,Float
from sqlalchemy.sql import func as sql_func
from sqlalchemy.orm import aliased
import threading
import time as py_time_module
import copy
import json
from sqlalchemy import String, cast, func as sa_func
from sqlalchemy.sql import func as sql_func  
from ..models import HBT_Master_Data, BranchMaster, Item, Scheme
from datetime import date, datetime, time, timedelta
from sqlalchemy import Integer
hbt_master_data_bp = Blueprint("hbt_master_data", __name__)

# Scheduler control flag to avoid starting multiple scheduler threads
_hbt_sync_scheduler_started = False
import uuid
import time as py_time
import datetime as dt
# ------------------------ Helper Functions ------------------------

def model_columns_set(model):
    return set(c.key for c in model.__table__.columns)


def find_matching_col(in_key: str, cols_set: set):
    if in_key in cols_set:
        return in_key
    lower = in_key.lower()
    for c in cols_set:
        if c.lower() == lower:
            return c
    normalized = in_key.replace("-", "_").replace(" ", "_")
    for c in cols_set:
        if c.lower() == normalized.lower():
            return c
    return None

def normalize_list_input(raw):
    if raw is None:
        return None, None
    if isinstance(raw, (list, tuple)):
        parsed = [str(x).strip() for x in raw if str(x).strip() != ""]
        return parsed if parsed else None, ",".join(parsed) if parsed else None
    raw_str = str(raw).strip()
    if raw_str == "":
        return None, None
    parsed = [p.strip() for p in raw_str.split(",") if p.strip() != ""]
    return parsed if parsed else None, ",".join(parsed) if parsed else None

# ------------------------ HBT Summary Department Wise ------------------------

@hbt_master_data_bp.route("/hbt-summary-department", methods=["POST"])

def hbt_summary_department():
    summary_date = date.today()  # Always current server date
    try:
        body = request.get_json(silent=True) or {}

        raw_branch_input = body.get("branchCode")
        raw_state_input = body.get("state")
        raw_local_hbt = body.get("Local_HBT")
        raw_global_hbt = body.get("Global_HBT")
        raw_stock_bucket = body.get("Stock_Bucket")
        raw_sales_bucket = body.get("Sales_Bucket")
        raw_transit_qty = body.get("Transit_Qty")
        raw_local_import = body.get("Local_Import")

        # current server date (today)
        summary_date = date.today()
        # Create datetime range for today's date
        start_dt = datetime.combine(summary_date, time.min)
        end_dt = start_dt + timedelta(days=1)

        # normalize inputs (use your module-level normalize_list_input)
        branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
        states, orig_state_input = normalize_list_input(raw_state_input)
        local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
        global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
        stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
        sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
        transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
        # New: normalize Local_Import
        local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

        # --- Build base query ---
        summary_query = db.session.query(
            Item.department.label("department"),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Total_Sale_Val, 0)), 0).label('total_sale_value'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Total_Sale_Qty, 0)), 0).label('total_sale_quantity'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Total_Stock, 0)), 0).label('total_stock'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.UnAssigned_Pend_DO_Qty, 0)), 0).label('pending_do_quantity'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Total_Transit_Qtys, 0)), 0).label('total_transit_quantity'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Site_Qtys, 0)), 0).label('total_site_quantity'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Str_Stk_Sp_Value, 0)), 0).label('total_str_stk_sp_value'),
            func.coalesce(func.sum(func.coalesce(HBT_Master_Data.Ttl_Mrgn, 0)), 0).label('total_ttl_mrgn_value')
        ).select_from(HBT_Master_Data).outerjoin(
            Item,
            func.lower(HBT_Master_Data.Item_Code) == func.lower(Item.item_code)
        ).outerjoin(
            BranchMaster,
            BranchMaster.branchCode == HBT_Master_Data.Branch_Code
        ).filter(
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt
        )

        # --- Exclude NULL / empty department rows BEFORE grouping ---
        summary_query = summary_query.filter(
            func.length(func.trim(cast(Item.department, String))) > 0
        )

        # --- Apply branchCode filter (string-safe) ---
        if branch_codes:
            branch_codes_str = [str(x).strip() for x in branch_codes if str(x).strip() != ""]
            if branch_codes_str:
                summary_query = summary_query.filter(
                    func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_str)
                )

        # --- Apply state filter ---
        if states:
            summary_query = summary_query.filter(BranchMaster.state.in_(states))

        # --- Apply Local_HBT / Global_HBT / Stock_Bucket / Sales_Bucket / Transit_Qty filters ---
        if local_hbts:
            summary_query = summary_query.filter(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            summary_query = summary_query.filter(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            summary_query = summary_query.filter(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            summary_query = summary_query.filter(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
            if transit_strs:
                summary_query = summary_query.filter(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

        # --- NEW: Apply Local_Import filter (via joined Item.exp_imp_sur) ---
        if local_imports:
            local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
            if local_imports_clean:
                summary_query = summary_query.filter(Item.exp_imp_sur.in_(local_imports_clean))

        summary_query = summary_query.group_by(
            Item.department
        ).order_by(
            Item.department
        )

        results = summary_query.all()

        # Compute totals across all departments (for contribution calculation)
        total_site_all = sum([float(getattr(r, 'total_site_quantity') or 0) for r in results])
        total_str_stk_sp_value_all = sum([float(getattr(r, 'total_str_stk_sp_value') or 0) for r in results])

        summaries = []
        for row in results:
            # department should already be non-empty due to filter, but guard anyway
            department_name = (row.department or "").strip()
            if not department_name:
                # skip just in case
                continue

            dept_site_qty = float(row.total_site_quantity or 0.0)
            dept_str_stk_val = float(row.total_str_stk_sp_value or 0.0)

            # calculate contribution percentages (guard against division by zero)
            stock_qty_contri = (dept_site_qty / total_site_all) * 100.0 if total_site_all else 0.0
            stock_val_contri = (dept_str_stk_val / total_str_stk_sp_value_all) * 100.0 if total_str_stk_sp_value_all else 0.0

            try:
                summaries.append({
                    "department": str(department_name),
                    "total_sale_value": float(row.total_sale_value or 0.0),
                    "total_sale_quantity": int(float(row.total_sale_quantity or 0)),
                    "total_stock": int(float(row.total_stock or 0)),
                    "pending_do_quantity": int(float(row.pending_do_quantity or 0)),
                    "total_transit_quantity": int(float(row.total_transit_quantity or 0)),
                    "total_site_quantity": int(float(dept_site_qty or 0)),
                    "total_str_stk_sp_value": float(dept_str_stk_val or 0.0),
                    "total_ttl_mrgn_value": float(row.total_ttl_mrgn_value or 0.0),
                    "stock_qty_contri": round(float(stock_qty_contri or 0.0), 2),
                    "stock_val_contri": round(float(stock_val_contri or 0.0), 2)
                })
            except (ValueError, TypeError, AttributeError) as e:
                current_app.logger.error(f"Error processing row for department {department_name}: {str(e)}")
                continue  # Skip this row and continue with the next one

        # debug logging
        current_app.logger.info({
            "endpoint": "hbt-summary-department",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input,
                "state": orig_state_input,
                "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input,
                "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input,
                "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "result_count": len(summaries),
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all
            }
        })

        return jsonify({
            "status": "ok",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input,
                "state": orig_state_input,
                "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input,
                "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input,
                "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all
            },
            "summaries": summaries
        }), 200
    except Exception as e:
        current_app.logger.exception(f"Error generating HBT department summary for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500
   
# ------------------------ HBT Summary Brach wise------------------------

@hbt_master_data_bp.route("/hbt-summary", methods=["POST"])
def hbt_summary():

    body = request.get_json(silent=True) or {}
    branch_code_str = body.get("branchCode")
    state_str = body.get("state")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")

    orig_branch_code_input = branch_code_str if branch_code_str and str(branch_code_str).strip() != "" else None
    orig_state_input = state_str if state_str and str(state_str).strip() != "" else None

    summary_date = date.today()
    start_dt = datetime.combine(summary_date, time.min)
    end_dt = start_dt + timedelta(days=1)

    branch_codes, orig_branch_code_input = normalize_list_input(branch_code_str) if branch_code_str else (None, orig_branch_code_input)
    states, orig_state_input = normalize_list_input(state_str) if state_str else (None, orig_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    try:
        summary_query = db.session.query(
            HBT_Master_Data.Branch_Code,
            BranchMaster.branchName.label("branch_name"),
            BranchMaster.state.label("state"),
            func.coalesce(func.sum(HBT_Master_Data.Total_Sale_Val), 0).label('total_sale_value'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Sale_Qty), 0).label('total_sale_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Stock), 0).label('total_stock'),
            func.coalesce(func.sum(HBT_Master_Data.UnAssigned_Pend_DO_Qty), 0).label('pending_do_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Transit_Qtys), 0).label('total_transit_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Site_Qtys), 0).label('total_site_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Str_Stk_Sp_Value), 0).label('total_str_stk_sp_value'),
            func.coalesce(func.sum(HBT_Master_Data.Ttl_Mrgn), 0).label('total_ttl_mrgn_value')
        ).outerjoin(
            BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code
        ).outerjoin(
            Item, Item.item_code == HBT_Master_Data.Item_Code
        ).filter(
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt
        )

        if branch_codes:
            branch_codes_str = [str(x).strip() for x in branch_codes if str(x).strip() != ""]
            if branch_codes_str:
                summary_query = summary_query.filter(
                    func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_str)
                )

        if states:
            summary_query = summary_query.filter(BranchMaster.state.in_(states))
        if local_hbts:
            summary_query = summary_query.filter(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            summary_query = summary_query.filter(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            summary_query = summary_query.filter(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            summary_query = summary_query.filter(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
            if transit_strs:
                summary_query = summary_query.filter(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))
        if local_imports:
            local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
            if local_imports_clean:
                summary_query = summary_query.filter(Item.exp_imp_sur.in_(local_imports_clean))

        summary_query = summary_query.group_by(
            HBT_Master_Data.Branch_Code, BranchMaster.branchName, BranchMaster.state
        ).order_by(HBT_Master_Data.Branch_Code)

        results = summary_query.all()

        total_site_all = sum([float(getattr(r, 'total_site_quantity') or 0) for r in results])
        total_str_stk_sp_value_all = sum([float(getattr(r, 'total_str_stk_sp_value') or 0) for r in results])

        summaries = []
        for row in results:
            branch_site_qty = float(row.total_site_quantity or 0.0)
            branch_str_stk_val = float(row.total_str_stk_sp_value or 0.0)

            stock_qty_contri = (branch_site_qty / total_site_all * 100.0) if total_site_all else 0.0
            stock_val_contri = (branch_str_stk_val / total_str_stk_sp_value_all * 100.0) if total_str_stk_sp_value_all else 0.0

            summaries.append({
                "branch_code": row.Branch_Code,
                "branch_name": row.branch_name if hasattr(row, "branch_name") else None,
                "state": row.state if hasattr(row, "state") else None,
                "total_sale_value": float(row.total_sale_value or 0.0),
                "total_sale_quantity": int(row.total_sale_quantity or 0),
                "total_stock": int(row.total_stock or 0),
                "pending_do_quantity": int(row.pending_do_quantity or 0),
                "total_transit_quantity": int(row.total_transit_quantity or 0),
                "total_site_quantity": int(branch_site_qty),
                "total_str_stk_sp_value": float(branch_str_stk_val),
                "total_ttl_mrgn_value": float(row.total_ttl_mrgn_value or 0.0),
                "stock_qty_contri": round(stock_qty_contri, 2),
                "stock_val_contri": round(stock_val_contri, 2)
            })

        current_app.logger.info({
            "endpoint": "hbt-summary",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input,
                "state": orig_state_input,
                "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input,
                "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input,
                "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "result_count": len(summaries),
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all
            }
        })

        return jsonify({
            "status": "ok",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input,
                "state": orig_state_input,
                "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input,
                "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input,
                "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all
            },
            "summaries": summaries
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT summary for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

# -------------------------HBT- Summary-Items-----------------------------


def safe_round(value, digits=2):
    """
    Round a float but ensure very small non-zero values are displayed as the smallest
    unit (e.g. 0.01 for digits=2) instead of 0.00. Preserves sign.
    """
    try:
        if value is None:
            return 0.0
        v = float(value)
    except (TypeError, ValueError):
        return 0.0

    if v == 0.0:
        return 0.0

    rounded = round(v, digits)
    if 0 < abs(rounded) < (10 ** -digits):
        return (10 ** -digits) if v > 0 else -(10 ** -digits)
    return rounded


@hbt_master_data_bp.route("/hbt-summary-item", methods=["POST"])
def hbt_summary_item():
    from sqlalchemy import literal, case

    body = request.get_json(silent=True) or {}

    raw_branch_input = body.get("branchCode")
    raw_state_input = body.get("state")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")

    orig_branch_code_input = raw_branch_input if raw_branch_input is not None and str(raw_branch_input).strip() != "" else None
    orig_state_input = raw_state_input if raw_state_input is not None and str(raw_state_input).strip() != "" else None

    summary_date = date.today()
    start_dt = datetime.combine(summary_date, time.min)
    end_dt = start_dt + timedelta(days=1)

    branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
    states, orig_state_input = normalize_list_input(raw_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    try:
        # Dynamically and safely select columns, falling back to an empty literal
        def get_col(model, names, label):
            for name in names:
                if hasattr(model, name):
                    return getattr(model, name).label(label)
            return literal("").label(label)

        category_col = get_col(Item, ["category", "Category"], "category")
        subcategory_col = get_col(Item, ["subcategory", "sub_category", "SubCategory"], "subcategory")
        item_desc_col = get_col(Item, ["item_desc", "description", "item_description", "Item_Desc"], "item_desc")
        active_inactive_col = get_col(Item, ["active_inactive", "is_active", "active", "status", "Active_Inactive"], "active_inactive")
        
        # Scheme columns can exist in two tables, check HBT first
        scheme_type_col = get_col(HBT_Master_Data, ["Scheme_Type", "scheme_type", "SchemeType", "schemeType"], "scheme_type")
        if not hasattr(scheme_type_col.element, 'table') or scheme_type_col.element.table.name != HBT_Master_Data.__tablename__:
             scheme_type_col = get_col(Item, ["scheme_type", "Scheme_Type"], "scheme_type")

        scheme_group_col = get_col(HBT_Master_Data, ["Scheme_Group", "scheme_group", "SchemeGroup", "schemeGroup"], "scheme_group")
        if not hasattr(scheme_group_col.element, 'table') or scheme_group_col.element.table.name != HBT_Master_Data.__tablename__:
            scheme_group_col = get_col(Item, ["scheme_group", "Scheme_Group"], "scheme_group")

        # 1. Create the base aggregation query as a subquery
        item_agg_subquery = db.session.query(
            func.trim(cast(HBT_Master_Data.Item_Code, String)).label("item_code"),
            Item.item_name.label("item_name"),
            Item.department.label("department"),
            category_col,
            subcategory_col,
            item_desc_col,
            active_inactive_col,
            scheme_type_col,
            scheme_group_col,
            func.count(func.distinct(HBT_Master_Data.Branch_Code)).label('branch_count'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Sale_Val), 0).label('total_sale_value'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Sale_Qty), 0).label('total_sale_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Stock), 0).label('total_stock'),
            func.coalesce(func.sum(HBT_Master_Data.UnAssigned_Pend_DO_Qty), 0).label('pending_do_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Total_Transit_Qtys), 0).label('total_transit_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Site_Qtys), 0).label('total_site_quantity'),
            func.coalesce(func.sum(HBT_Master_Data.Str_Stk_Sp_Value), 0).label('total_str_stk_sp_value'),
            func.coalesce(func.sum(HBT_Master_Data.Ttl_Mrgn), 0).label('total_ttl_mrgn_value')
        ).select_from(HBT_Master_Data).outerjoin(
            Item, func.lower(HBT_Master_Data.Item_Code) == func.lower(Item.item_code)
        ).outerjoin(
            BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code
        ).filter(
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt,
            func.length(func.trim(cast(HBT_Master_Data.Item_Code, String))) > 0
        )

        # Apply all filters to the subquery before grouping
        if branch_codes:
            item_agg_subquery = item_agg_subquery.filter(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes))
        if states:
            item_agg_subquery = item_agg_subquery.filter(func.coalesce(BranchMaster.state, "").in_(states))
        if local_hbts:
            item_agg_subquery = item_agg_subquery.filter(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            item_agg_subquery = item_agg_subquery.filter(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            item_agg_subquery = item_agg_subquery.filter(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            item_agg_subquery = item_agg_subquery.filter(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            item_agg_subquery = item_agg_subquery.filter(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_qtys))
        if local_imports:
            item_agg_subquery = item_agg_subquery.filter(func.coalesce(Item.exp_imp_sur, "").in_(local_imports))

        # Group and create the subquery object
        item_agg_subquery = item_agg_subquery.group_by(
            HBT_Master_Data.Item_Code, Item.item_name, Item.department,
            category_col, subcategory_col, item_desc_col, active_inactive_col,
            scheme_type_col, scheme_group_col
        ).subquery()

        # 2. Query from the subquery and use window functions for totals and contributions
        total_site_all_window = func.sum(item_agg_subquery.c.total_site_quantity).over()
        total_str_stk_sp_value_all_window = func.sum(item_agg_subquery.c.total_str_stk_sp_value).over()

        summary_query = db.session.query(
            item_agg_subquery,
            case(
                (total_site_all_window == 0, 0.0),
                else_=(item_agg_subquery.c.total_site_quantity * 100.0 / total_site_all_window)
            ).label('stock_qty_contri'),
            case(
                (total_str_stk_sp_value_all_window == 0, 0.0),
                else_=(item_agg_subquery.c.total_str_stk_sp_value * 100.0 / total_str_stk_sp_value_all_window)
            ).label('stock_val_contri'),
            total_site_all_window.label('total_site_all'),
            total_str_stk_sp_value_all_window.label('total_str_stk_sp_value_all')
        ).order_by(item_agg_subquery.c.item_code)

        results = summary_query.all()

        total_site_all = float(results[0].total_site_all) if results else 0.0
        total_str_stk_sp_value_all = float(results[0].total_str_stk_sp_value_all) if results else 0.0

        summaries = []
        for row in results:
            try:
                summaries.append({
                    "item_code": str(row.item_code or "").strip(),
                    "item_name": (row.item_name or "").strip() or None,
                    "department": (row.department or "").strip() or None,
                    "category": (getattr(row, "category", None) or "").strip() or None,
                    "subcategory": (getattr(row, "subcategory", None) or "").strip() or None,
                    "item_desc": (getattr(row, "item_desc", None) or "").strip() or None,
                    "active_inactive": (str(row.active_inactive).strip() if row.active_inactive is not None else None) or None,
                    "scheme_type": (row.scheme_type or "").strip() or None,
                    "scheme_group": (row.scheme_group or "").strip() or None,
                    "branch_count": int(row.branch_count or 0),
                    "total_sale_value": float(row.total_sale_value or 0.0),
                    "total_sale_quantity": int(row.total_sale_quantity or 0),
                    "total_stock": int(row.total_stock or 0),
                    "pending_do_quantity": int(row.pending_do_quantity or 0),
                    "total_transit_quantity": int(row.total_transit_quantity or 0),
                    "total_site_quantity": int(row.total_site_quantity or 0),
                    "total_str_stk_sp_value": float(row.total_str_stk_sp_value or 0.0),
                    "total_ttl_mrgn_value": float(row.total_ttl_mrgn_value or 0.0),
                    "stock_qty_contri": safe_round(row.stock_qty_contri, 2),
                    "stock_val_contri": safe_round(row.stock_val_contri, 2)
                })
            except (ValueError, TypeError, AttributeError) as e:
                current_app.logger.error(f"Error processing row for item {row.item_code}: {str(e)}")
                continue

        unique_item_count = len(summaries)

        current_app.logger.info({
            "endpoint": "hbt-summary-item",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input, "state": orig_state_input, "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input, "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input, "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "result_count": unique_item_count,
            "totals": {"total_site_all": total_site_all, "total_str_stk_sp_value_all": total_str_stk_sp_value_all}
        })

        return jsonify({
            "status": "ok",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input, "state": orig_state_input, "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input, "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input, "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input
            },
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all,
                "unique_item_count": unique_item_count
            },
            "summaries": summaries
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT item summary for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

# ------------------------ HBT Sync ------------------------

BULK_BATCH_SIZE = 5000
STAGING_TABLE_PREFIX = "hbt_master_data_staging_"

@hbt_master_data_bp.route("/sync-hbt-master-data", methods=["POST"])
def sync_hbt_master_data():
    body = request.get_json(silent=True) or {}
    input_branch_code = body.get("branchCode")

    # 1️⃣ Get branch list
    try:
        branch_query = db.session.query(BranchMaster.branchCode).filter(BranchMaster.branchCode.isnot(None))
        branches = [b.branchCode for b in branch_query.all()]
        if not branches:
            return jsonify({"status": "error", "message": "No branches found in BranchMaster table."}), 404
        branch_codes = [input_branch_code] if input_branch_code else branches
    except Exception as e:
        current_app.logger.exception("Failed to query BranchMaster table.")
        return jsonify({"status": "error", "message": f"Failed to query branches: {e}"}), 500

    cols = model_columns_set(HBT_Master_Data)
    today_date = date.today()

    # Get date columns to handle '0' values from the API
    date_columns = {c.name for c in HBT_Master_Data.__table__.columns if isinstance(c.type, (db.Date, db.DateTime))}

    # detect process_date column
    def detect_date_column(cols_set):
        lower_map = {c.lower(): c for c in cols_set}
        for key in ("process_date", "processdate", "processed_date", "processeddate", "date", "entry_date"):
            if key in lower_map:
                return lower_map[key]
        for c in cols_set:
            low = c.lower()
            if "process" in low and "date" in low:
                return c
        return None

    date_col = detect_date_column(cols)
    total_saved = total_processed = total_skipped = 0

    engine = db.engine
    metadata = MetaData()

    # ✨ Check and create HBT_Master_Data if it doesn't exist
    try:
        inspector = inspect(engine)
        if not inspector.has_table(HBT_Master_Data.__tablename__):
            current_app.logger.info(f"Table '{HBT_Master_Data.__tablename__}' not found. Creating it.")
            HBT_Master_Data.__table__.create(bind=engine)
            current_app.logger.info(f"Table '{HBT_Master_Data.__tablename__}' created successfully.")
    except Exception as e:
        current_app.logger.exception(f"Failed to create table '{HBT_Master_Data.__tablename__}'.")
        return jsonify({"status": "error", "message": f"Failed to create main table: {e}"}), 500

    # 2️⃣ Process each branch
    for branch_code in branch_codes:
        staging_table_name = f"{STAGING_TABLE_PREFIX}{int(py_time.time())}_{uuid.uuid4().hex[:8]}"

        try:
            current_app.logger.info(f"[SYNC] Starting safe staging sync for branch: {branch_code}")

            # --- Create staging table ---
            with engine.begin() as conn:
                create_sql = text(f"CREATE TABLE `{staging_table_name}` LIKE `{HBT_Master_Data.__tablename__}`;")
                conn.execute(create_sql)
            current_app.logger.info(f"[SYNC] Created staging table {staging_table_name}")

            # --- Reflect tables ---
            metadata.clear()
            with engine.connect() as conn:
                metadata.reflect(bind=conn, only=[HBT_Master_Data.__tablename__])
                main_table = Table(HBT_Master_Data.__tablename__, metadata, autoload_with=conn)
                staging_table = Table(staging_table_name, metadata, autoload_with=conn)

            staging_col_names = [c.name for c in staging_table.columns]

            # --- Fetch data ---
            records = fetch_hbt_master_data(branch_code=branch_code)
            if not records:
                current_app.logger.info(f"[SYNC] No records for branch {branch_code}. Dropping staging.")
                with engine.begin() as conn:
                    conn.execute(text(f"DROP TABLE IF EXISTS `{staging_table_name}`;"))
                continue

            # --- Bulk insert into staging ---
            buffer = []
            with engine.begin() as conn:
                for rec in records:
                    rec_copy = copy.deepcopy(rec)
                    row = {}
                    for key, val in rec_copy.items():
                        matched = find_matching_col(key, cols)
                        if matched and matched in staging_col_names:
                            # Fix for API returning '0' for some date fields
                            if matched in date_columns and val == '0':
                                row[matched] = None
                            else:
                                row[matched] = val
                    row["Branch_Code"] = row.get("Branch_Code") or branch_code
                    if date_col and date_col in staging_col_names and date_col not in row:
                        row[date_col] = today_date

                    if row:
                        buffer.append(row)

                    if len(buffer) >= BULK_BATCH_SIZE:
                        conn.execute(staging_table.insert(), buffer)
                        total_saved += len(buffer)
                        buffer = []

                if buffer:
                    conn.execute(staging_table.insert(), buffer)
                    total_saved += len(buffer)

            total_processed += len(records)
            current_app.logger.info(f"[SYNC] Inserted {len(records)} rows into staging for branch {branch_code}")

            # --- Atomic swap (delete old + insert new) ---
            with engine.begin() as conn:
                conn.execute(
                    text(f"DELETE FROM `{HBT_Master_Data.__tablename__}` WHERE Branch_Code = :branch"),
                    {"branch": branch_code}
                )

                main_cols = [c.name for c in main_table.columns]
                common_cols = [c for c in staging_col_names if c in main_cols]
                if not common_cols:
                    raise RuntimeError("No matching columns between main and staging table")

                col_str = ", ".join([f"`{c}`" for c in common_cols])
                insert_sql = text(
                    f"INSERT INTO `{HBT_Master_Data.__tablename__}` ({col_str}) "
                    f"SELECT {col_str} FROM `{staging_table_name}` WHERE Branch_Code = :branch"
                )
                conn.execute(insert_sql, {"branch": branch_code})

            current_app.logger.info(f"[SYNC] Swap complete for branch {branch_code}")

        except Exception as e:
            current_app.logger.exception(f"[SYNC] Error syncing branch {branch_code}: {e}")
            total_skipped += 1

        finally:
            # --- Drop staging table safely ---
            try:
                with engine.begin() as conn:
                    conn.execute(text(f"DROP TABLE IF EXISTS `{staging_table_name}`;"))
                current_app.logger.info(f"[SYNC] Dropped staging {staging_table_name}")
            except Exception as e:
                current_app.logger.warning(f"[SYNC] Failed to drop staging {staging_table_name}: {e}")

    try:
        db.session.commit()
    except Exception:
        current_app.logger.exception("[SYNC] Final commit failed")
        db.session.rollback()
        return jsonify({"status": "error", "message": "Final commit failed"}), 500

    return jsonify({
        "status": "ok",
        "total_processed": total_processed,
        "new_records": total_saved,
        "skipped": total_skipped
    }), 200

# ------------------------ HBT Subcategory Summary ------------------------

@hbt_master_data_bp.route("/hbt-summary-subcategory", methods=["POST"])
def hbt_summary_subcategory():
    body = request.get_json(silent=True) or {}
    current_date_str = body.get("current_date")

    if current_date_str:
        summary_date = parse_date(current_date_str)
        if not summary_date:
            return jsonify({"status": "error", "message": "Invalid date format for current_date. Use YYYY-MM-DD."}), 400
    else:
        latest_date_query = db.session.query(func.max(HBT_Master_Data.process_date)).scalar()
        summary_date = latest_date_query or date.today()

    try:
        # Query grouped by department, sub_category, item_status, exp_imp_sur
        q = db.session.query(
            Item.department.label("department"),
            Item.sub_category.label("sub_category"),
            Item.status.label("item_status"),
            Item.exp_imp_sur.label("exp_imp_sur"),
            func.coalesce(func.sum(HBT_Master_Data.Total_Stock), 0).label("total_stock_qty"),
            func.coalesce(func.sum(HBT_Master_Data.Total_Sale_Val), 0).label("total_stock_value"),
            func.coalesce(func.sum(HBT_Master_Data.Stock_Days_Diff), 0).label("stk_age_qty_120"),
        ).join(
            Item,
            func.lower(HBT_Master_Data.Item_Code) == func.lower(Item.item_code)
        ).filter(
            func.date(HBT_Master_Data.process_date) == summary_date
        ).group_by(
            Item.department, Item.sub_category, Item.status, Item.exp_imp_sur
        ).order_by(
            Item.department, Item.sub_category
        )

        rows = q.all()

        # Pivot the data
        pivoted = {}
        for r in rows:
            key = (r.department, r.sub_category, r.item_status)
            if key not in pivoted:
                pivoted[key] = {
                    "department": r.department,
                    "sub_category": r.sub_category,
                    "item_status": r.item_status,
                    # Initialize all Local/Import columns
                    "> 120 Stk Age Qty Local": 0,
                    "> 120 Stk Age Qty Import": 0,
                    "> 150 Stk Age Qty Local": 0,
                    "> 150 Stk Age Qty Import": 0,
                    "> 180 Stk Age Qty Local": 0,
                    "> 180 Stk Age Qty Import": 0,
                    "> 120 Stk Age Val Local": 0.0,
                    "> 120 Stk Age Val Import": 0.0,
                    "> 150 Stk Age Val Local": 0.0,
                    "> 150 Stk Age Val Import": 0.0,
                    "> 180 Stk Age Val Local": 0.0,
                    "> 180 Stk Age Val Import": 0.0,
                }

            suffix = "Local" if r.exp_imp_sur.lower() == "local" else "Import"

            pivoted[key][f"> 120 Stk Age Qty {suffix}"] += int(r.stk_age_qty_120 or 0)
            pivoted[key][f"> 120 Stk Age Val {suffix}"] += float(r.total_stock_value or 0.0)
            # You can similarly compute >150 and >180 if you have corresponding fields

        return jsonify({
            "status": "ok",
            "summary_date": summary_date.isoformat() if hasattr(summary_date, "isoformat") else str(summary_date),
            "summaries": list(pivoted.values())
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT subcategory summary for date {summary_date}")
        return jsonify({"status": "error", "message": str(e)}), 500

# ======================get sync data=================== 

@hbt_master_data_bp.route("/get-hbtsync-data", methods=["POST"])
def get_hbtsync_data():

    CHUNK_SIZE = 1000
    body = request.get_json(silent=True) or {}

    # Client filters
    raw_branch_input = body.get("branchCode")
    raw_state_input = body.get("state")
    input_department = body.get("department")
    input_item_code = body.get("itemCode")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")

    # Always use today's date
    summary_date = date.today()
    start_dt = datetime.combine(summary_date, time.min)
    end_dt = start_dt + timedelta(days=1)

    # Normalize filters (uses your module-level helper)
    branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
    states, orig_state_input = normalize_list_input(raw_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    try:
        q = db.session.query(
            HBT_Master_Data,
            Item,
            BranchMaster
        ).outerjoin(
            Item, func.lower(HBT_Master_Data.Item_Code) == func.lower(Item.item_code)
        ).outerjoin(
            BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code
        ).filter(
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt
        ).enable_eagerloads(False)

        # --- Filters ---
        if branch_codes:
            branch_codes_str = [str(x).strip() for x in branch_codes if str(x).strip()]
            q = q.filter(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_str))

        if input_department:
            q = q.filter(Item.department == input_department)

        if states:
            lower_states = [s.lower() for s in states]
            q = q.filter(func.lower(func.coalesce(BranchMaster.state, "")).in_(lower_states))

        if local_hbts:
            q = q.filter(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            q = q.filter(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            q = q.filter(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            q = q.filter(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip()]
            q = q.filter(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

        # --- Local_Import filter via Item.exp_imp_sur ---
        if local_imports:
            local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
            if local_imports_clean:
                q = q.filter(Item.exp_imp_sur.in_(local_imports_clean))

        if input_item_code:
            q = q.filter(func.lower(HBT_Master_Data.Item_Code) == func.lower(input_item_code))
            q = q.order_by(HBT_Master_Data.Branch_Code, HBT_Master_Data.Item_Code)
        else:
            q = q.order_by(HBT_Master_Data.Branch_Code)

        q = q.yield_per(CHUNK_SIZE)

        # --- Convert row to dict (exact key names) ---
        def row_to_dict(hbt, item, branch):
            def _get(obj, attr, default=None):
                return getattr(obj, attr, default) if obj is not None else default

            department = _get(item, "department", None) or _get(hbt, "item_department", None)

            # --- Item Name ---
            item_name = None
            for attr in ("item_name", "Item_Name", "itemname", "description_name", "ItemName"):
                val = _get(item, attr, None)
                if val not in (None, ""):
                    item_name = val
                    break

            # --- Category ---
            category = None
            for attr in ("category", "Category", "item_category", "item_cat", "cat"):
                val = _get(item, attr, None)
                if val not in (None, ""):
                    category = val
                    break

            # --- Subcategory ---
            subcategory = None
            for attr in ("subcategory", "sub_category", "SubCategory", "subcat", "sub_category_name"):
                val = _get(item, attr, None)
                if val not in (None, ""):
                    subcategory = val
                    break

            # --- Description (take only before '#') ---
            description = None
            for attr in ("item_desc", "description", "item_description", "Item_Desc", "desc"):
                val = _get(item, attr, None)
                if val not in (None, ""):
                    # Split by '#' and take the part before it; trim whitespace
                    try:
                        description = str(val).split("#")[0].strip()
                    except Exception:
                        # Fallback to original string in unlikely case of failure
                        description = str(val)
                    break

            # --- Status ---
            status = None
            for attr in ("status", "active_inactive", "is_active", "active", "Active_Inactive", "is_active_flag"):
                val = _get(item, attr, None)
                if val not in (None, ""):
                    status = val
                    break

            return {
                "Branch_Name": _get(branch, "branchName", None),
                "Branch_Code": _get(hbt, "Branch_Code", None) or _get(branch, "branchCode", None),
                "Item_Code": _get(hbt, "Item_Code", None),
                "Item_Name": item_name,
                "Department": department,
                 "category": category,
                "subcategory": subcategory,
                "description": description,
                "status": status,
                "Site_Qtys": _get(hbt, "Site_Qtys", None),
                "Total_Sale_Qty": _get(hbt, "Total_Sale_Qty", None),
                "Total_Sale_Val": _get(hbt, "Total_Sale_Val", None),
                "Local_HBT_Class": _get(hbt, "Local_HBT_Class", None),
                "Global_HBT_Class": _get(hbt, "Global_HBT_Class", None),
                "Stock_Remarks": _get(hbt, "Stock_Remarks", None),
                "Stock_Days_Diff": _get(hbt, "Stock_Days_Diff", None),
                "Stock_Bucket": _get(hbt, "Stock_Bucket", None),
                "Sales_Bucket": _get(hbt, "Sales_Bucket", None),
                "Str_Stk_Sp_Value": _get(hbt, "Str_Stk_Sp_Value", None),
                "Tax_Per_Qty": _get(hbt, "Tax_Per_Qty", None),
                "Mrgn_Per_Qty": _get(hbt, "Mrgn_Per_Qty", None),
                "Ttl_Mrgn": _get(hbt, "Ttl_Mrgn", None),
                "scheme_type": _get(hbt, "scheme_type", None),
                "scheme_group": _get(hbt, "scheme_group", None),
                "state": _get(branch, "state", None),
                "exp_imp_sur": _get(item, "exp_imp_sur", None),
               
            }

        # --- Stream JSON (unchanged) ---
        @stream_with_context
        def generate():
            if input_item_code:
                yield "["
                first_branch_obj = True
                current_branch = None
                current_items = []
                current_branch_name = None
                try:
                    for hbt, item, branch in q:
                        branch_code = getattr(hbt, "Branch_Code", None) or getattr(branch, "branchCode", None)
                        branch_name = getattr(branch, "branchName", None)
                        if current_branch is None:
                            current_branch = branch_code
                            current_branch_name = branch_name
                        if branch_code != current_branch:
                            branch_obj = {
                                "Branch_Code": current_branch,
                                "Branch_Name": current_branch_name,
                                "Items": current_items,
                            }
                            if not first_branch_obj:
                                yield ","
                            else:
                                first_branch_obj = False
                            yield json.dumps(branch_obj, default=str)
                            current_branch = branch_code
                            current_branch_name = branch_name
                            current_items = []
                        current_items.append(row_to_dict(hbt, item, branch))
                    if current_branch is not None:
                        branch_obj = {
                            "Branch_Code": current_branch,
                            "Branch_Name": current_branch_name,
                            "Items": current_items,
                        }
                        if not first_branch_obj:
                            yield ","
                        yield json.dumps(branch_obj, default=str)
                except Exception:
                    current_app.logger.exception("Error streaming HBT data (itemCode flow)")
                    raise
                yield "]"
            else:
                yield "["
                first = True
                try:
                    for hbt, item, branch in q:
                        obj = row_to_dict(hbt, item, branch)
                        if not first:
                            yield ","
                        else:
                            first = False
                        yield json.dumps(obj, default=str)
                except Exception:
                    current_app.logger.exception("Error streaming HBT data (flat-list flow)")
                    raise
                yield "]"

        applied_filters = {
            "branchCode": raw_branch_input,
            "state": raw_state_input,
            "department": input_department,
            "itemCode": input_item_code,
            "Local_HBT": raw_local_hbt,
            "Global_HBT": raw_global_hbt,
            "Stock_Bucket": raw_stock_bucket,
            "Sales_Bucket": raw_sales_bucket,
            "Transit_Qty": raw_transit_qty,
            "Local_Import": raw_local_import,
            "current_date": summary_date.isoformat(),
        }

        headers = {
            "X-Stream-By": "hbt-master-data",
            "X-Applied-Filters": json.dumps(applied_filters),
        }

        current_app.logger.info({"endpoint": "get-hbtsync-data", "applied_filters": applied_filters})

        return Response(generate(), mimetype="application/json", headers=headers)

    except Exception as e:
        current_app.logger.exception(f"Error preparing HBT sync data: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


# ------------------------ HBT Dropdowns ------------------------
import re

@hbt_master_data_bp.route(
    "/hbt-dropdowns",
    methods=["GET"],
    endpoint="hbt_dropdowns_unique"
)
def hbt_dropdowns():
    try:
        # Queries from HBT_Master_Data
        local_hbt_query = db.session.query(HBT_Master_Data.Local_HBT_Class).distinct().all()
        global_hbt_query = db.session.query(HBT_Master_Data.Global_HBT_Class).distinct().all()
        stock_bucket_query = db.session.query(HBT_Master_Data.Stock_Bucket).distinct().all()
        sales_bucket_query = db.session.query(HBT_Master_Data.Sales_Bucket).distinct().all()
        transit_qty_query = db.session.query(HBT_Master_Data.Total_Transit_Qtys).distinct().all()

        # Try ORM first, fallback to raw SQL
        try:
            items_exp_imp_query = db.session.query(Item.exp_imp_sur).distinct().all()
        except Exception as orm_err:
            current_app.logger.warning(
                f"ORM query for Item.exp_imp_sur failed: {orm_err}. Falling back to raw SQL."
            )
            items_exp_imp_query = db.session.execute(
                text("SELECT DISTINCT exp_imp_sur FROM items WHERE exp_imp_sur IS NOT NULL")
            ).fetchall()

        def extract_value(row):
            """
            Safely extract a single scalar value from:
              - single-element tuple/list like ('X',)
              - SQLAlchemy Row-like (iterable)
              - plain scalar value
              - stringified tuple like "('X',)"
            Returns cleaned string or None.
            """
            if row is None:
                return None

            # 1) If it's already a scalar string/number, try to use it directly.
            if isinstance(row, (str, int, float)):
                s = str(row).strip()
            else:
                # 2) Try to iterate and take the first element (works for tuples, lists, Row)
                try:
                    it = iter(row)
                    first = next(it)
                    s = "" if first is None else str(first).strip()
                except Exception:
                    # Fallback: stringify the object
                    s = str(row).strip()

            if not s:
                return None

            # 3) If we got a string that looks like "('X',)" or "('X')" — extract the quoted text
            #    Also supports double quotes ("X")
            m = re.search(r"""['"]([^'"]+)['"]""", s)
            if m:
                s = m.group(1).strip()

            # 4) Normalize common "none" variants
            if s.lower() in ("", "none", "null"):
                return None

            return s

        def clean_list(data):
            """
            Convert query results to a deduped, sorted list of cleaned strings.
            Accepts SQLAlchemy result rows, tuples, or raw query results.
            """
            cleaned_set = set()
            for row in data:
                v = extract_value(row)
                if v:
                    cleaned_set.add(v)
            return sorted(cleaned_set)

        # Cleaned lists
        local_hbt_class = clean_list(local_hbt_query)
        global_hbt_class = clean_list(global_hbt_query)
        stock_bucket = clean_list(stock_bucket_query)
        sales_bucket = clean_list(sales_bucket_query)
        transit_qty = clean_list(transit_qty_query)
        local_imports = clean_list(items_exp_imp_query)

        # Build dropdown objects but only include non-empty lists
        raw_dropdowns = {
            "Local_HBT": [{"label": v, "value": v} for v in local_hbt_class],
            "Global_HBT": [{"label": v, "value": v} for v in global_hbt_class],
            "Stock_Bucket": [{"label": v, "value": v} for v in stock_bucket],
            "Sales_Bucket": [{"label": v, "value": v} for v in sales_bucket],
            "Transit_Qty": [{"label": v, "value": v} for v in transit_qty],
            "Local_Import": [{"label": v, "value": v} for v in local_imports],
        }

        # Filter out keys whose list is empty
        dropdowns = {k: v for k, v in raw_dropdowns.items() if v}

        # Optional filtering via ?keys=Local_HBT,Global_HBT,...
        keys_q = request.args.get("keys")
        if keys_q:
            requested = [k.strip() for k in keys_q.split(",") if k.strip()]
            # Return only requested keys that actually exist in dropdowns (and are non-empty)
            filtered = {k: dropdowns[k] for k in requested if k in dropdowns}
            return jsonify({"status": "ok", "dropdowns": filtered}), 200

        return jsonify({"status": "ok", "dropdowns": dropdowns}), 200

    except Exception as e:
        current_app.logger.exception(f"Error fetching HBT dropdowns: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

# =====================hbt-dashboard-metrics===================

@hbt_master_data_bp.route("/hbt-dashboard", methods=["POST"])
def hbt_dashboard():
    body = request.get_json(silent=True) or {}

    # --- Inputs ---
    raw_branch_input = body.get("branchCode")
    raw_state_input = body.get("state")
    input_department = body.get("department")
    input_item_code = body.get("itemCode")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")

    try:
        sample_size = int(body.get("sample_size", 200))
    except Exception:
        sample_size = 200

    # normalize inputs
    branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
    states, orig_state_input = normalize_list_input(raw_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    summary_date = dt.date.today()
    start_dt = dt.datetime.combine(summary_date, dt.time.min)
    end_dt = start_dt + dt.timedelta(days=1)

    # cleaned lists for filtering
    branch_codes_str = [str(x).strip() for x in (branch_codes or []) if str(x).strip()] or None
    lower_states = [s.lower() for s in (states or [])] if states else None
    transit_strs = [str(x).strip() for x in (transit_qtys or []) if str(x).strip()] or None
    local_imports_clean = [str(x).strip() for x in (local_imports or []) if str(x).strip()] or None

    # classification lists
    local_vals_lower = [v.lower() for v in ["local", "l", "domestic", "indigenous"]]
    import_vals_lower = [v.lower() for v in ["import", "i", "imported", "imp"]]

    try:
        # Aliases for joins
        ItemAlias = aliased(Item)
        BranchAlias = aliased(BranchMaster)

        # 1. Base query on HBT_Master_Data with preliminary filters
        base_q = db.session.query(HBT_Master_Data).filter(
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt
        )
        if branch_codes_str:
            base_q = base_q.filter(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_str))
        if local_hbts:
            base_q = base_q.filter(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            base_q = base_q.filter(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            base_q = base_q.filter(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            base_q = base_q.filter(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_strs:
            base_q = base_q.filter(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))
        if input_item_code:
            base_q = base_q.filter(func.lower(HBT_Master_Data.Item_Code) == func.lower(input_item_code))

        hb_subq = base_q.subquery('hb_subq')

        # 2. Create a single, comprehensive subquery with all joins and dependent filters
        q = db.session.query(
            hb_subq,
            ItemAlias.item_code.label('item_alias_item_code'),
            ItemAlias.department,
            ItemAlias.exp_imp_sur,
            BranchAlias.state
        ).select_from(hb_subq)
        
        q = q.outerjoin(ItemAlias, func.lower(hb_subq.c.Item_Code) == func.lower(ItemAlias.item_code))
        q = q.outerjoin(BranchAlias, BranchAlias.branchCode == hb_subq.c.Branch_Code)

        if lower_states:
            q = q.filter(func.lower(func.coalesce(BranchAlias.state, "")).in_(lower_states))
        if input_department:
            q = q.filter(ItemAlias.department == input_department)
        if local_imports_clean:
            q = q.filter(func.coalesce(ItemAlias.exp_imp_sur, "").in_(local_imports_clean))

        final_subq = q.subquery('final_subq')

        # 3. Run all aggregations on the final subquery
        
        # --- Main Aggregations ---
        agg_q = db.session.query(
            func.count(func.distinct(func.lower(final_subq.c.Item_Code))).label("total_items_hbt"),
            func.coalesce(func.sum(cast(final_subq.c.Total_Stock, db.Integer)), 0).label("total_stock"),
            func.coalesce(func.sum(cast(final_subq.c.Total_Sale_Qty, db.Integer)), 0).label("total_sales"),
            func.coalesce(func.sum(cast(final_subq.c.Total_Sale_Val, db.Float)), 0.0).label("total_sale_value"),
            func.coalesce(func.sum(cast(final_subq.c.Str_Stk_Sp_Value, db.Float)), 0.0).label("total_str_stk_sp_value"),
            func.coalesce(func.avg(final_subq.c.Global_Contribution_Percentage), 0.0).label("avg_contrib"),
            func.coalesce(func.avg(final_subq.c.Current_stk_days), 0.0).label("avg_stock_days"),
            func.coalesce(func.avg(final_subq.c.Avg_30_days_sale_qty), 0.0).label("avg_daily_sale"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(local_vals_lower), cast(final_subq.c.Total_Stock, db.Integer)), else_=0)), 0).label("total_local_stock"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(import_vals_lower), cast(final_subq.c.Total_Stock, db.Integer)), else_=0)), 0).label("total_import_stock"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(local_vals_lower), cast(final_subq.c.Total_Sale_Qty, db.Integer)), else_=0)), 0).label("total_local_sales"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(import_vals_lower), cast(final_subq.c.Total_Sale_Qty, db.Integer)), else_=0)), 0).label("total_import_sales")
        ).select_from(final_subq)
        
        agg_row = agg_q.one()
        
        # --- Total Items (from Item table perspective) ---
        total_items_q = db.session.query(func.count(func.distinct(func.lower(final_subq.c.item_alias_item_code)))).filter(final_subq.c.item_alias_item_code.isnot(None))
        total_items = total_items_q.scalar() or 0

        # --- Remarks ---
        remarks_q = db.session.query(
            func.sum(case((func.upper(func.coalesce(final_subq.c.REMARKS, "")) == "EXCESS STOCK", 1), else_=0)).label("excess"),
            func.sum(case((func.upper(func.coalesce(final_subq.c.REMARKS, "")) == "LOW STOCK", 1), else_=0)).label("low")
        ).select_from(final_subq)
        remarks_row = remarks_q.one()
        excess = int(remarks_row.excess or 0)
        low = int(remarks_row.low or 0)
        optimal = max(0, total_items - excess - low)

        # --- Stock Buckets ---
        desired_stock_order = ["0-15 Days","16-30 Days","31-60 Days","61-90 Days","91-120 Days","121-150 Days","151-180 Days","181-360 Days","360+ Days"]
        order_case = case(*[(func.lower(func.coalesce(final_subq.c.Stock_Bucket, "")) == label.lower(), idx) for idx, label in enumerate(desired_stock_order)], else_=len(desired_stock_order))

        sb_q = db.session.query(
            final_subq.c.Stock_Bucket.label("bucket"),
            func.coalesce(func.sum(cast(final_subq.c.Total_Stock, db.Integer)), 0).label("bucket_total_stock"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(local_vals_lower), cast(final_subq.c.Total_Stock, db.Integer)), else_=0)), 0).label("local_stock"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(import_vals_lower), cast(final_subq.c.Total_Stock, db.Integer)), else_=0)), 0).label("import_stock")
        ).select_from(final_subq).group_by(final_subq.c.Stock_Bucket).order_by(order_case, func.coalesce(final_subq.c.Stock_Bucket, ""))
        
        stock_bucket_data = [{"name": r.bucket or "Unknown", "value": int(r.bucket_total_stock or 0), "local": int(r.local_stock or 0), "import": int(r.import_stock or 0)} for r in sb_q.all()]

        # --- SP Per Bucket ---
        sp_q = db.session.query(
            final_subq.c.Stock_Bucket.label("bucket"),
            func.coalesce(func.sum(cast(final_subq.c.Str_Stk_Sp_Value, db.Float)), 0.0).label("bucket_sp_total"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(local_vals_lower), cast(final_subq.c.Str_Stk_Sp_Value, db.Float)), else_=0.0)), 0.0).label("bucket_sp_local"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(import_vals_lower), cast(final_subq.c.Str_Stk_Sp_Value, db.Float)), else_=0.0)), 0.0).label("bucket_sp_import")
        ).select_from(final_subq).group_by(final_subq.c.Stock_Bucket).order_by(order_case, func.coalesce(final_subq.c.Stock_Bucket, ""))

        sp_bucket_data = [{"name": r.bucket or "Unknown", "sp_value": int(round(float(r.bucket_sp_total or 0.0))), "sp_local": int(round(float(r.bucket_sp_local or 0.0))), "sp_import": int(round(float(r.bucket_sp_import or 0.0)))} for r in sp_q.all()]
        
        total_sp_val = sum(b['sp_value'] for b in sp_bucket_data)
        local_sp_val = sum(b['sp_local'] for b in sp_bucket_data)
        import_sp_val = sum(b['sp_import'] for b in sp_bucket_data)
        sp_bucket_data.append({"name": "spBucket", "value": total_sp_val, "local": local_sp_val, "import": import_sp_val})

        # --- Sales Buckets ---
        sbu_q = db.session.query(
            final_subq.c.Sales_Bucket.label("bucket"),
            func.coalesce(func.sum(cast(final_subq.c.Total_Sale_Qty, db.Integer)), 0).label("bucket_total_sales"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(local_vals_lower), cast(final_subq.c.Total_Sale_Qty, db.Integer)), else_=0)), 0).label("local_sales"),
            func.coalesce(func.sum(case((func.lower(func.coalesce(final_subq.c.exp_imp_sur, "")).in_(import_vals_lower), cast(final_subq.c.Total_Sale_Qty, db.Integer)), else_=0)), 0).label("import_sales")
        ).select_from(final_subq).group_by(final_subq.c.Sales_Bucket)
        
        sales_bucket_data = [{"name": r.bucket or "Unknown", "value": int(r.bucket_total_sales or 0), "local": int(r.local_sales or 0), "import": int(r.import_sales or 0)} for r in sbu_q.all()]

        # --- Department Data ---
        dept_q = db.session.query(
            final_subq.c.department.label("dept"),
            func.count(func.distinct(func.lower(final_subq.c.Item_Code))).label("unique_items")
        ).select_from(final_subq).filter(
            final_subq.c.department != None,
            func.trim(func.coalesce(final_subq.c.department, "")) != "",
            func.lower(func.coalesce(func.trim(final_subq.c.department), "")) != "unknown",
            func.lower(func.coalesce(func.trim(final_subq.c.department), "")) != "n/a"
        ).group_by(final_subq.c.department)
        
        dept_data = [{"name": r.dept, "value": int(r.unique_items or 0), "percentage": round((int(r.unique_items or 0) / total_items) * 100, 2) if total_items > 0 else 0.0} for r in dept_q.all()]

        # --- Build result ---
        applied_filters = {
            "branchCode": orig_branch_code_input, "state": orig_state_input, "department": input_department,
            "itemCode": input_item_code, "Local_HBT": orig_local_hbt_input, "Global_HBT": orig_global_hbt_input,
            "Stock_Bucket": orig_stock_bucket_input, "Sales_Bucket": orig_sales_bucket_input,
            "Transit_Qty": orig_transit_qty_input, "Local_Import": orig_local_import_input,
            "current_date": summary_date.isoformat(), "sample_size": sample_size
        }

        result = {
            "status": "ok",
            "summary_date": summary_date.isoformat(),
            "applied_filters": applied_filters,
            "totals": {
                "total_items": total_items,
                "total_items_hbt": int(agg_row.total_items_hbt or 0),
                "total_stock": int(agg_row.total_stock or 0),
                "total_sales": int(agg_row.total_sales or 0),
                "total_sale_value": round(float(agg_row.total_sale_value or 0.0), 2),
                "total_str_stk_sp_value": round(float(agg_row.total_str_stk_sp_value or 0.0), 2),
                "avg_contrib": round(float(agg_row.avg_contrib or 0.0), 2),
                "total_local_stock": int(agg_row.total_local_stock or 0),
                "total_import_stock": int(agg_row.total_import_stock or 0),
                "total_local_sales": int(agg_row.total_local_sales or 0),
                "total_import_sales": int(agg_row.total_import_sales or 0)
            },
            "kpis": {
                "excess": excess, "low": low, "optimal": optimal,
                "avg_stock_days": round(float(agg_row.avg_stock_days or 0.0), 2),
                "avg_daily_sale": round(float(agg_row.avg_daily_sale or 0.0), 2)
            },
            "stockBucketData": stock_bucket_data,
            "spBucketData": sp_bucket_data,
            "salesBucketData": sales_bucket_data,
            "deptData": dept_data,
        }

        current_app.logger.info({
            "endpoint": "hbt-dashboard", "applied_filters": applied_filters,
            "result_counts": {"items_total": total_items, "stock_buckets": len(stock_bucket_data), "sales_buckets": len(sales_bucket_data), "departments": len(dept_data)}
        })
        return jsonify(result), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT dashboard for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

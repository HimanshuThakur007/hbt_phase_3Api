# # app/routes/hbt_schemes_data.py

# from copy import deepcopy
# from flask import Blueprint, jsonify, current_app, request
# from .. import db
# from ..models import HBT_Master_Data, Item, Scheme, BranchMaster, M99SchemeType, M99SchmCampGrp
# from sqlalchemy import func, String, cast, Integer, Float, case, literal, and_
# from datetime import date, datetime, time, timedelta

# hbt_schemes_data_bp = Blueprint("hbt_schemes_data", __name__)


# def normalize_list_input(raw):
#     """
#     Accepts None, list/tuple, or comma-separated string.
#     Returns (parsed_list_or_None, joined_string_or_None)
#     """
#     if raw is None:
#         return None, None
#     if isinstance(raw, (list, tuple)):
#         parsed = [str(x).strip() for x in raw if str(x).strip() != ""]
#         return (parsed if parsed else None, ",".join(parsed) if parsed else None)
#     s = str(raw).strip()
#     if s == "":
#         return None, None
#     parts = [p.strip() for p in s.split(",") if p.strip() != ""]
#     return (parts if parts else None, ",".join(parts) if parts else None)


# @hbt_schemes_data_bp.route("/hbt-summary-item-schemes", methods=["POST"])
# def hbt_summary_item_schemes():

#     def safe_round(value, digits=2):
#         try:
#             if value is None:
#                 return 0.0
#             v = float(value)
#         except (TypeError, ValueError):
#             return 0.0

#         if v == 0.0:
#             return 0.0

#         rounded = round(v, digits)
#         if 0 < abs(rounded) < (10 ** -digits):
#             return (10 ** -digits) if v > 0 else -(10 ** -digits)
#         return rounded

#     body = request.get_json(silent=True) or {}

#     raw_branch_input = body.get("branchCode")
#     raw_state_input = body.get("state")
#     raw_local_hbt = body.get("Local_HBT")
#     raw_global_hbt = body.get("Global_HBT")
#     raw_stock_bucket = body.get("Stock_Bucket")
#     raw_sales_bucket = body.get("Sales_Bucket")
#     raw_transit_qty = body.get("Transit_Qty")
#     raw_local_import = body.get("Local_Import")

#     # preserve original inputs for echoing back
#     orig_branch_code_input = raw_branch_input if raw_branch_input is not None and str(raw_branch_input).strip() != "" else None
#     orig_state_input = raw_state_input if raw_state_input is not None and str(raw_state_input).strip() != "" else None

#     # Use today's date
#     summary_date = date.today()
#     start_dt = datetime.combine(summary_date, time.min)
#     end_dt = start_dt + timedelta(days=1)

#     # normalize list inputs
#     branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
#     states, orig_state_input = normalize_list_input(raw_state_input)
#     local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
#     global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
#     stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
#     sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
#     transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
#     local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

#     # cleaned branch list for use in filters/subqueries
#     branch_codes_clean = [str(x).strip() for x in branch_codes if str(x).strip() != ""] if branch_codes else []

#     try:
#         # --- safe column selection (same as before) ---
#         if hasattr(Item, "category"):
#             category_col = Item.category.label("category")
#         elif hasattr(Item, "Category"):
#             category_col = Item.Category.label("category")
#         else:
#             category_col = literal("").label("category")

#         if hasattr(Item, "subcategory"):
#             subcategory_col = Item.subcategory.label("subcategory")
#         elif hasattr(Item, "sub_category"):
#             subcategory_col = Item.sub_category.label("subcategory")
#         elif hasattr(Item, "SubCategory"):
#             subcategory_col = Item.SubCategory.label("subcategory")
#         else:
#             subcategory_col = literal("").label("subcategory")

#         if hasattr(Item, "item_desc"):
#             item_desc_col = Item.item_desc.label("item_desc")
#         elif hasattr(Item, "description"):
#             item_desc_col = Item.description.label("item_desc")
#         else:
#             item_desc_col = literal("").label("item_desc")

#         if hasattr(Item, "active_inactive"):
#             active_inactive_col = Item.active_inactive.label("active_inactive")
#         elif hasattr(Item, "is_active"):
#             active_inactive_col = Item.is_active.label("active_inactive")
#         elif hasattr(Item, "status"):
#             active_inactive_col = Item.status.label("active_inactive")
#         else:
#             active_inactive_col = literal("").label("active_inactive")

#         if hasattr(HBT_Master_Data, "scheme_type"):
#             scheme_type_col = HBT_Master_Data.scheme_type.label("scheme_type")
#         else:
#             scheme_type_col = literal("").label("scheme_type")
#         if hasattr(HBT_Master_Data, "scheme_group"):
#             scheme_group_col = HBT_Master_Data.scheme_group.label("scheme_group")
#         else:
#             scheme_group_col = literal("").label("scheme_group")

#         # --- Pre-aggregate schemes: branch-specific and empty-branch separately ---
#         scheme_item_key = func.lower(func.trim(cast(Scheme.itemCode, String)))

#         # branch-specific: branchCode NOT empty. If branch_codes_clean provided, restrict to them.
#         # NOTE: Scheme.stock no longer exists — use count of scheme rows as indicator of pending schemes.
#         branch_scheme_q = (
#             db.session.query(
#                 scheme_item_key.label("item_key"),
#                 func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
#                 func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
#                 func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
#                 func.count(Scheme.id).label("row_count"),
#                 func.max(Scheme.modified_at).label("max_modified_at")
#             )
#             .filter(func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") != "")
#         )

#         if branch_codes_clean:
#             branch_scheme_q = branch_scheme_q.filter(func.trim(cast(Scheme.branchCode, String)).in_(branch_codes_clean))

#         branch_scheme_q = branch_scheme_q.group_by(scheme_item_key).subquery()

#         # empty-branch: branchCode is empty or NULL
#         empty_scheme_q = (
#             db.session.query(
#                 scheme_item_key.label("item_key"),
#                 func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
#                 func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
#                 func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
#                 func.count(Scheme.id).label("row_count"),
#                 func.max(Scheme.modified_at).label("max_modified_at")
#             )
#             .filter(func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") == "")
#             .group_by(scheme_item_key)
#             .subquery()
#         )

#         # --- NEW: only include items that exist in schemes table ---
#         schemes_items_q = db.session.query(scheme_item_key.label("item_key")).distinct().subquery()

#         # normalized keys (reused)
#         hbt_item_key = func.lower(func.trim(cast(HBT_Master_Data.Item_Code, String)))
#         item_item_key = func.lower(func.trim(cast(Item.item_code, String)))

#         # Aggregates used per item
#         total_stock_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Stock, Integer)), 0)
#         total_sale_val_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Val, Float)), 0)
#         total_sale_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Qty, Integer)), 0)
#         pending_do_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.UnAssigned_Pend_DO_Qty, Integer)), 0)
#         total_transit_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Transit_Qtys, Integer)), 0)
#         total_site_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Integer)), 0)
#         total_str_stk_sp_value_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0)
#         total_ttl_mrgn_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Ttl_Mrgn, Float)), 0)

#         # any_value wrappers for branch-specific and empty aggregates
#         branch_pending_any = func.coalesce(func.any_value(branch_scheme_q.c.pending_stock), 0)
#         empty_pending_any = func.coalesce(func.any_value(empty_scheme_q.c.pending_stock), 0)

#         # --------- CHANGED: pending_stock shows ONLY items that have empty branchCode in Scheme ----------
#         # If there are Scheme rows with empty branchCode for the item, show HBT total_stock_sum, otherwise 0.
#         # Note: branch/empty pending_stock are counts of matching Scheme rows (non-zero => schemes exist).
#         pending_stock_expr = case(
#             (empty_pending_any > 0, total_stock_sum),
#             else_=literal(0)
#         )

#         # stock difference logic: no negatives when pending_stock == 0
#         # Because pending_stock_expr is either total_stock_sum or 0, keep difference 0 to avoid nonsensical subtraction.
#         stock_difference_expr = literal(0)

#         # ------------------- Build reusable filters -------------------
#         filters = [
#             HBT_Master_Data.process_date >= start_dt,
#             HBT_Master_Data.process_date < end_dt,
#             func.length(func.trim(cast(HBT_Master_Data.Item_Code, String))) > 0,
#         ]

#         if branch_codes_clean:
#             filters.append(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_clean))

#         if states:
#             states_list = [str(s).strip() for s in states if str(s).strip() != ""]
#             if states_list:
#                 filters.append(func.coalesce(BranchMaster.state, "").in_(states_list))

#         if local_hbts:
#             filters.append(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
#         if global_hbts:
#             filters.append(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
#         if stock_buckets:
#             filters.append(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
#         if sales_buckets:
#             filters.append(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
#         if transit_qtys:
#             transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
#             if transit_strs:
#                 filters.append(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

#         if local_imports:
#             local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
#             if local_imports_clean:
#                 filters.append(func.coalesce(Item.exp_imp_sur, "").in_(local_imports_clean))

#         # ------------------- Main summary query (grouped per item) -------------------
#         # JOIN to schemes_items_q ensures only items present in the schemes table are returned
#         summary_q = (
#             db.session.query(
#                 func.trim(cast(HBT_Master_Data.Item_Code, String)).label("item_code"),
#                 func.any_value(Item.item_name).label("item_name"),
#                 func.any_value(Item.department).label("department"),
#                 category_col,
#                 subcategory_col,
#                 item_desc_col,
#                 active_inactive_col,
#                 scheme_type_col,
#                 scheme_group_col,

#                 total_sale_val_sum.label("total_sale_value"),
#                 total_sale_qty_sum.label("total_sale_quantity"),
#                 total_stock_sum.label("total_stock"),

#                 pending_stock_expr.label("pending_stock"),
#                 stock_difference_expr.label("stock_difference"),

#                 pending_do_qty_sum.label("pending_do_quantity"),
#                 total_transit_qty_sum.label("total_transit_quantity"),
#                 total_site_qty_sum.label("total_site_quantity"),
#                 total_str_stk_sp_value_sum.label("total_str_stk_sp_value"),
#                 total_ttl_mrgn_sum.label("total_ttl_mrgn_value"),

#                 func.any_value(branch_scheme_q.c.newscheme_type_id).label("branch_newscheme_type_id"),
#                 func.any_value(branch_scheme_q.c.newscheme_group_id).label("branch_newscheme_group_id"),
#                 func.any_value(empty_scheme_q.c.newscheme_type_id).label("empty_newscheme_type_id"),
#                 func.any_value(empty_scheme_q.c.newscheme_group_id).label("empty_newscheme_group_id"),
#             )
#             .select_from(HBT_Master_Data)
#             .join(schemes_items_q, hbt_item_key == schemes_items_q.c.item_key)   # <-- only items present in schemes
#             .outerjoin(Item, hbt_item_key == item_item_key)
#             .outerjoin(branch_scheme_q, hbt_item_key == branch_scheme_q.c.item_key)
#             .outerjoin(empty_scheme_q, hbt_item_key == empty_scheme_q.c.item_key)
#             .outerjoin(BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code)
#             .filter(*filters)
#             .group_by(
#                 func.trim(cast(HBT_Master_Data.Item_Code, String)),
#                 func.any_value(Item.item_name),
#                 func.any_value(Item.department),
#                 category_col,
#                 subcategory_col,
#                 item_desc_col,
#                 active_inactive_col,
#                 scheme_type_col,
#                 scheme_group_col
#             )
#             .order_by(func.trim(cast(HBT_Master_Data.Item_Code, String)))
#         )

#         # ------------------- TOTALS computed in DB (much faster than summing in Python) ---
#         totals_q = (
#             db.session.query(
#                 func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Float)), 0).label("total_site_all"),
#                 func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0).label("total_str_stk_sp_value_all"),
#             )
#             .select_from(HBT_Master_Data)
#             .join(schemes_items_q, hbt_item_key == schemes_items_q.c.item_key)   # <-- totals only for items present in schemes
#             .outerjoin(Item, hbt_item_key == item_item_key)
#             .outerjoin(BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code)
#             .filter(*filters)
#         )

#         # Execute totals first (cheap row) and then iterate over summary rows
#         totals_row = totals_q.first() or (0, 0)
#         total_site_all = float(getattr(totals_row, "total_site_all", 0.0) or 0.0)
#         total_str_stk_sp_value_all = float(getattr(totals_row, "total_str_stk_sp_value_all", 0.0) or 0.0)

#         # Fetch summary rows
#         results = summary_q.all()

#         # gather possible newscheme ids from both branch-specific and empty aggregates
#         type_ids = set()
#         group_ids = set()
#         for r in results:
#             for attr in ("branch_newscheme_type_id", "empty_newscheme_type_id"):
#                 val = getattr(r, attr, None)
#                 if val is not None:
#                     type_ids.add(val)
#             for attr in ("branch_newscheme_group_id", "empty_newscheme_group_id"):
#                 val = getattr(r, attr, None)
#                 if val is not None:
#                     group_ids.add(val)

#         type_map = {}
#         group_map = {}
#         if type_ids:
#             types_q = M99SchemeType.query.filter(M99SchemeType.id.in_(list(type_ids))).all()
#             type_map = {t.id: (t.schemeType.strip() if t.schemeType else None) for t in types_q}
#         if group_ids:
#             groups_q = M99SchmCampGrp.query.filter(M99SchmCampGrp.id.in_(list(group_ids))).all()
#             group_map = {g.id: (g.schmCampGrp.strip() if g.schmCampGrp else None) for g in groups_q}

#         summaries = []
#         for row in results:
#             item_code = (row.item_code or "").strip()
#             item_name = (row.item_name or "").strip() if getattr(row, "item_name", None) else None
#             department = (row.department or "").strip() if getattr(row, "department", None) else None
#             category = (getattr(row, "category", None) or "").strip() or None
#             subcategory = (getattr(row, "subcategory", None) or "").strip() or None
#             item_desc = (getattr(row, "item_desc", None) or "").strip() or None
#             active_inactive = getattr(row, "active_inactive", None)
#             if isinstance(active_inactive, str):
#                 active_inactive = active_inactive.strip() or None

#             scheme_type = getattr(row, "scheme_type", None)
#             if isinstance(scheme_type, str):
#                 scheme_type = scheme_type.strip() or None
#             scheme_group = getattr(row, "scheme_group", None)
#             if isinstance(scheme_group, str):
#                 scheme_group = scheme_group.strip() or None

#             # Determine which newscheme id to display:
#             # prefer branch-specific id if branch-specific pending exists, else fallback to empty branch id
#             branch_nid = getattr(row, "branch_newscheme_type_id", None)
#             empty_nid = getattr(row, "empty_newscheme_type_id", None)
#             chosen_type_id = branch_nid if (getattr(row, "pending_stock", 0) and branch_nid) else empty_nid
#             newscheme_type_label = type_map.get(chosen_type_id) if chosen_type_id is not None else None

#             branch_ngid = getattr(row, "branch_newscheme_group_id", None)
#             empty_ngid = getattr(row, "empty_newscheme_group_id", None)
#             chosen_group_id = branch_ngid if (getattr(row, "pending_stock", 0) and branch_ngid) else empty_ngid
#             newscheme_group_label = group_map.get(chosen_group_id) if chosen_group_id is not None else None

#             item_site_qty = float(row.total_site_quantity or 0.0)
#             item_str_sp_value = float(row.total_str_stk_sp_value or 0.0)  # renamed local var (removed 'stock')

#             stock_qty_contri = (item_site_qty / total_site_all * 100.0) if total_site_all else 0.0
#             stock_val_contri = (item_str_sp_value / total_str_stk_sp_value_all * 100.0) if total_str_stk_sp_value_all else 0.0

#             try:
#                 # cast pending_stock & stock_difference carefully to ints (they are expressions)
#                 pending_stock_val = int(getattr(row, "pending_stock") or 0)
#                 stock_difference_val = int(getattr(row, "stock_difference") or 0)

#                 summaries.append({
#                     "item_code": str(item_code),
#                     "item_name": item_name,
#                     "department": department,
#                     "category": category,
#                     "subcategory": subcategory,
#                     "item_desc": item_desc,
#                     "active_inactive": active_inactive,
#                     "scheme_type": scheme_type,
#                     "scheme_group": scheme_group,
#                     "total_sale_value": float(getattr(row, "total_sale_value") or 0.0),
#                     "total_sale_quantity": int(getattr(row, "total_sale_quantity") or 0),
#                     "total_stock": int(getattr(row, "total_stock") or 0),
#                     "pending_stock": pending_stock_val,
#                     "stock_difference": stock_difference_val,
#                     "newSchemeType": newscheme_type_label,
#                     "newSchemeGroup": newscheme_group_label,
#                     "pending_do_quantity": int(getattr(row, "pending_do_quantity") or 0),
#                     "total_transit_quantity": int(getattr(row, "total_transit_quantity") or 0),
#                     "total_site_quantity": int(item_site_qty),
#                     # renamed output key: removed 'stock' from the name
#                     "strSpValue": float(item_str_sp_value),
#                     "total_ttl_mrgn_value": float(getattr(row, "total_ttl_mrgn_value") or 0.0),
#                     "stock_qty_contri": safe_round(stock_qty_contri, 2),
#                     "stock_val_contri": safe_round(stock_val_contri, 2)
#                 })
#             except (ValueError, TypeError, AttributeError) as e:
#                 current_app.logger.error(f"Error processing row for item {item_code}: {str(e)}")
#                 continue

#         unique_item_count = len(summaries)

#         current_app.logger.info({
#             "endpoint": "hbt-summary-item-schemes",
#             "summary_date": summary_date.isoformat(),
#             "applied_filters": {
#                 "branchCode": orig_branch_code_input,
#                 "state": orig_state_input,
#                 "Local_HBT": orig_local_hbt_input,
#                 "Global_HBT": orig_global_hbt_input,
#                 "Stock_Bucket": orig_stock_bucket_input,
#                 "Sales_Bucket": orig_sales_bucket_input,
#                 "Transit_Qty": orig_transit_qty_input,
#                 "Local_Import": orig_local_import_input
#             },
#             "result_count": unique_item_count
#         })

#         return jsonify({
#             "status": "ok",
#             "summary_date": summary_date.isoformat(),
#             "applied_filters": {
#                 "branchCode": orig_branch_code_input,
#                 "state": orig_state_input,
#                 "Local_HBT": orig_local_hbt_input,
#                 "Global_HBT": orig_global_hbt_input,
#                 "Stock_Bucket": orig_stock_bucket_input,
#                 "Sales_Bucket": orig_sales_bucket_input,
#                 "Transit_Qty": orig_transit_qty_input,
#                 "Local_Import": orig_local_import_input
#             },
#             "totals": {
#                 "total_site_all": total_site_all,
#                 "total_str_stk_sp_value_all": total_str_stk_sp_value_all,
#                 "unique_item_count": unique_item_count
#             },
#             "summaries": summaries
#         }), 200

#     except Exception as e:
#         current_app.logger.exception(f"Error generating HBT item wise summary for date {summary_date}: {e}")
#         return jsonify({"status": "error", "message": str(e)}), 500


# # =================================branch-wise-scheme-stock-summary========================

# @hbt_schemes_data_bp.route("/hbt-summary-branch-schemes", methods=["POST"])
# def hbt_summary_branch_schemes():

#     def safe_round(value, digits=2):
#         try:
#             if value is None:
#                 return 0.0
#             v = float(value)
#         except (TypeError, ValueError):
#             return 0.0

#         if v == 0.0:
#             return 0.0

#         rounded = round(v, digits)
#         if 0 < abs(rounded) < (10 ** -digits):
#             return (10 ** -digits) if v > 0 else -(10 ** -digits)
#         return rounded

#     body = request.get_json(silent=True) or {}

#     raw_branch_input = body.get("branchCode")
#     raw_state_input = body.get("state")
#     raw_local_hbt = body.get("Local_HBT")
#     raw_global_hbt = body.get("Global_HBT")
#     raw_stock_bucket = body.get("Stock_Bucket")
#     raw_sales_bucket = body.get("Sales_Bucket")
#     raw_transit_qty = body.get("Transit_Qty")
#     raw_local_import = body.get("Local_Import")

#     # preserve original inputs for echoing back
#     orig_branch_code_input = raw_branch_input if raw_branch_input is not None and str(raw_branch_input).strip() != "" else None
#     orig_state_input = raw_state_input if raw_state_input is not None and str(raw_state_input).strip() != "" else None

#     # Use today's date
#     summary_date = date.today()
#     start_dt = datetime.combine(summary_date, time.min)
#     end_dt = start_dt + timedelta(days=1)

#     # normalize list inputs
#     branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
#     states, orig_state_input = normalize_list_input(raw_state_input)
#     local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
#     global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
#     stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
#     sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
#     transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
#     local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

#     # cleaned branch list for use in filters/subqueries
#     branch_codes_clean = [str(x).strip() for x in branch_codes if str(x).strip() != ""] if branch_codes else []

#     try:
#         # --- safe column selection (same as before) ---
#         if hasattr(Item, "category"):
#             category_col = Item.category.label("category")
#         elif hasattr(Item, "Category"):
#             category_col = Item.Category.label("category")
#         else:
#             category_col = literal("").label("category")

#         if hasattr(Item, "subcategory"):
#             subcategory_col = Item.subcategory.label("subcategory")
#         elif hasattr(Item, "sub_category"):
#             subcategory_col = Item.sub_category.label("subcategory")
#         elif hasattr(Item, "SubCategory"):
#             subcategory_col = Item.SubCategory.label("subcategory")
#         else:
#             subcategory_col = literal("").label("subcategory")

#         if hasattr(Item, "item_desc"):
#             item_desc_col = Item.item_desc.label("item_desc")
#         elif hasattr(Item, "description"):
#             item_desc_col = Item.description.label("item_desc")
#         else:
#             item_desc_col = literal("").label("item_desc")

#         if hasattr(Item, "active_inactive"):
#             active_inactive_col = Item.active_inactive.label("active_inactive")
#         elif hasattr(Item, "is_active"):
#             active_inactive_col = Item.is_active.label("active_inactive")
#         elif hasattr(Item, "status"):
#             active_inactive_col = Item.status.label("active_inactive")
#         else:
#             active_inactive_col = literal("").label("active_inactive")

#         # Branch name: try common variants on the BranchMaster model
#         if hasattr(BranchMaster, "branchName"):
#             branch_name_col = BranchMaster.branchName.label("branch_name")
#         elif hasattr(BranchMaster, "BranchName"):
#             branch_name_col = BranchMaster.BranchName.label("branch_name")
#         elif hasattr(BranchMaster, "branch_name"):
#             branch_name_col = BranchMaster.branch_name.label("branch_name")
#         elif hasattr(BranchMaster, "name"):
#             branch_name_col = BranchMaster.name.label("branch_name")
#         else:
#             branch_name_col = literal("").label("branch_name")

#         # scheme_type/group on HBT (kept for compatibility)
#         if hasattr(HBT_Master_Data, "scheme_type"):
#             scheme_type_col = HBT_Master_Data.scheme_type.label("scheme_type")
#         else:
#             scheme_type_col = literal("").label("scheme_type")
#         if hasattr(HBT_Master_Data, "scheme_group"):
#             scheme_group_col = HBT_Master_Data.scheme_group.label("scheme_group")
#         else:
#             scheme_group_col = literal("").label("scheme_group")

#         # --- Pre-aggregate schemes: branch-specific per (item, branch) only ---
#         scheme_item_key = func.lower(func.trim(cast(Scheme.itemCode, String)))
#         scheme_branch_key = func.lower(func.trim(cast(Scheme.branchCode, String)))

#         # Only include Scheme rows where branchCode is present (non-empty).
#         branch_scheme_q = (
#             db.session.query(
#                 scheme_item_key.label("item_key"),
#                 scheme_branch_key.label("branch_key"),
#                 func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
#                 func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
#                 func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
#                 func.count(Scheme.id).label("row_count"),
#                 func.max(Scheme.modified_at).label("max_modified_at")
#             )
#             .filter(
#                 func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") != "",
#                 func.coalesce(func.trim(cast(Scheme.itemCode, String)), "") != ""
#             )
#         )

#         # If client supplied branch filter(s), restrict the branch aggregation to those branches.
#         if branch_codes_clean:
#             branch_scheme_q = branch_scheme_q.filter(func.trim(cast(Scheme.branchCode, String)).in_(branch_codes_clean))

#         branch_scheme_q = branch_scheme_q.group_by(scheme_item_key, scheme_branch_key).subquery()

#         # normalized keys (for joins)
#         hbt_item_key = func.lower(func.trim(cast(HBT_Master_Data.Item_Code, String)))
#         hbt_branch_key = func.lower(func.trim(cast(HBT_Master_Data.Branch_Code, String)))
#         item_item_key = func.lower(func.trim(cast(Item.item_code, String)))

#         # Aggregates used per (item,branch)
#         total_stock_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Stock, Integer)), 0)
#         total_sale_val_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Val, Float)), 0)
#         total_sale_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Qty, Integer)), 0)
#         pending_do_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.UnAssigned_Pend_DO_Qty, Integer)), 0)
#         total_transit_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Transit_Qtys, Integer)), 0)
#         total_site_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Integer)), 0)
#         total_str_stk_sp_value_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0)
#         total_ttl_mrgn_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Ttl_Mrgn, Float)), 0)

#         # any_value wrapper for branch-specific pending (now per item+branch)
#         branch_pending_any = func.coalesce(func.any_value(branch_scheme_q.c.pending_stock), 0)

#         # pending_stock logic: only branch-specific schemes count here
#         pending_stock_expr = branch_pending_any

#         # stock difference: pending - total_stock (no negative when pending==0)
#         stock_difference_expr = case(
#             (pending_stock_expr == 0, 0),
#             else_=(pending_stock_expr - total_stock_sum)
#         )

#         # ------------------- Build reusable filters -------------------
#         filters = [
#             HBT_Master_Data.process_date >= start_dt,
#             HBT_Master_Data.process_date < end_dt,
#             func.length(func.trim(cast(HBT_Master_Data.Item_Code, String))) > 0,
#         ]

#         # If branch filter provided, restrict HBT rows to those branches as well
#         if branch_codes_clean:
#             filters.append(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_clean))

#         if states:
#             states_list = [str(s).strip() for s in states if str(s).strip() != ""]
#             if states_list:
#                 filters.append(func.coalesce(BranchMaster.state, "").in_(states_list))

#         if local_hbts:
#             filters.append(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
#         if global_hbts:
#             filters.append(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
#         if stock_buckets:
#             filters.append(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
#         if sales_buckets:
#             filters.append(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
#         if transit_qtys:
#             transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
#             if transit_strs:
#                 filters.append(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

#         if local_imports:
#             local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
#             if local_imports_clean:
#                 filters.append(func.coalesce(Item.exp_imp_sur, "").in_(local_imports_clean))

#         # ------------------- Main summary query (grouped per item+branch) -------------------
#         # Join HBT -> branch_scheme_q on both item and branch keys (AND). We use INNER JOIN to only return items that have branch-specific schemes.
#         join_condition = and_(
#             hbt_item_key == branch_scheme_q.c.item_key,
#             hbt_branch_key == branch_scheme_q.c.branch_key
#         )

#         summary_q = (
#             db.session.query(
#                 func.trim(cast(HBT_Master_Data.Item_Code, String)).label("item_code"),
#                 func.trim(cast(HBT_Master_Data.Branch_Code, String)).label("branch_code"),
#                 branch_name_col,
#                 func.any_value(Item.item_name).label("item_name"),
#                 func.any_value(Item.department).label("department"),
#                 category_col,
#                 subcategory_col,
#                 item_desc_col,
#                 active_inactive_col,
#                 scheme_type_col,
#                 scheme_group_col,

#                 total_sale_val_sum.label("total_sale_value"),
#                 total_sale_qty_sum.label("total_sale_quantity"),
#                 total_stock_sum.label("total_stock"),

#                 pending_stock_expr.label("pending_stock"),
#                 stock_difference_expr.label("stock_difference"),

#                 pending_do_qty_sum.label("pending_do_quantity"),
#                 total_transit_qty_sum.label("total_transit_quantity"),
#                 total_site_qty_sum.label("total_site_quantity"),
#                 total_str_stk_sp_value_sum.label("total_str_stk_sp_value"),
#                 total_ttl_mrgn_sum.label("total_ttl_mrgn_value"),

#                 func.any_value(branch_scheme_q.c.newscheme_type_id).label("newscheme_type_id"),
#                 func.any_value(branch_scheme_q.c.newscheme_group_id).label("newscheme_group_id"),
#             )
#             .select_from(HBT_Master_Data)
#             .join(branch_scheme_q, join_condition)           # INNER JOIN -> only item+branch combos that have branch-specific schemes
#             .outerjoin(Item, hbt_item_key == item_item_key)
#             .outerjoin(BranchMaster, func.trim(cast(BranchMaster.branchCode, String)) == func.trim(cast(HBT_Master_Data.Branch_Code, String)))
#             .filter(*filters)
#             .group_by(
#                 func.trim(cast(HBT_Master_Data.Item_Code, String)),
#                 func.trim(cast(HBT_Master_Data.Branch_Code, String)),
#                 branch_name_col,
#                 func.any_value(Item.item_name),
#                 func.any_value(Item.department),
#                 category_col,
#                 subcategory_col,
#                 item_desc_col,
#                 active_inactive_col,
#                 scheme_type_col,
#                 scheme_group_col
#             )
#             .order_by(func.trim(cast(HBT_Master_Data.Item_Code, String)), func.trim(cast(HBT_Master_Data.Branch_Code, String)))
#         )

#         # ------------------- TOTALS computed in DB for the item+branch set -------------------
#         totals_q = (
#             db.session.query(
#                 func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Float)), 0).label("total_site_all"),
#                 func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0).label("total_str_stk_sp_value_all"),
#             )
#             .select_from(HBT_Master_Data)
#             .join(branch_scheme_q, and_(hbt_item_key == branch_scheme_q.c.item_key, hbt_branch_key == branch_scheme_q.c.branch_key))
#             .outerjoin(Item, hbt_item_key == item_item_key)
#             .outerjoin(BranchMaster, func.trim(cast(BranchMaster.branchCode, String)) == func.trim(cast(HBT_Master_Data.Branch_Code, String)))
#             .filter(*filters)
#         )

#         # Execute totals first and then summary rows
#         totals_row = totals_q.first() or (0, 0)
#         total_site_all = float(getattr(totals_row, "total_site_all", 0.0) or 0.0)
#         total_str_stk_sp_value_all = float(getattr(totals_row, "total_str_stk_sp_value_all", 0.0) or 0.0)

#         results = summary_q.all()

#         # gather newscheme ids
#         type_ids = {getattr(r, "newscheme_type_id") for r in results if getattr(r, "newscheme_type_id") is not None}
#         group_ids = {getattr(r, "newscheme_group_id") for r in results if getattr(r, "newscheme_group_id") is not None}

#         type_map = {}
#         group_map = {}
#         if type_ids:
#             types_q = M99SchemeType.query.filter(M99SchemeType.id.in_(list(type_ids))).all()
#             type_map = {t.id: (t.schemeType.strip() if t.schemeType else None) for t in types_q}
#         if group_ids:
#             groups_q = M99SchmCampGrp.query.filter(M99SchmCampGrp.id.in_(list(group_ids))).all()
#             group_map = {g.id: (g.schmCampGrp.strip() if g.schmCampGrp else None) for g in groups_q}

#         summaries = []
#         for row in results:
#             item_code = (row.item_code or "").strip()
#             branch_code = (row.branch_code or "").strip()
#             branch_name = (row.branch_name or "").strip() if getattr(row, "branch_name", None) else None

#             item_name = (row.item_name or "").strip() if getattr(row, "item_name", None) else None
#             department = (row.department or "").strip() if getattr(row, "department", None) else None
#             category = (getattr(row, "category", None) or "").strip() or None
#             subcategory = (getattr(row, "subcategory", None) or "").strip() or None
#             item_desc = (getattr(row, "item_desc", None) or "").strip() or None
#             active_inactive = getattr(row, "active_inactive", None)
#             if isinstance(active_inactive, str):
#                 active_inactive = active_inactive.strip() or None

#             scheme_type = getattr(row, "scheme_type", None)
#             if isinstance(scheme_type, str):
#                 scheme_type = scheme_type.strip() or None
#             scheme_group = getattr(row, "scheme_group", None)
#             if isinstance(scheme_group, str):
#                 scheme_group = scheme_group.strip() or None

#             nid = getattr(row, "newscheme_type_id", None)
#             ngid = getattr(row, "newscheme_group_id", None)
#             newscheme_type_label = type_map.get(nid) if nid is not None else None
#             newscheme_group_label = group_map.get(ngid) if ngid is not None else None

#             item_site_qty = float(row.total_site_quantity or 0.0)
#             item_str_sp_value = float(row.total_str_stk_sp_value or 0.0)  # renamed local var (removed 'stock')

#             stock_qty_contri = (item_site_qty / total_site_all * 100.0) if total_site_all else 0.0
#             stock_val_contri = (item_str_sp_value / total_str_stk_sp_value_all * 100.0) if total_str_stk_sp_value_all else 0.0

#             try:
#                 pending_stock_val = int(getattr(row, "pending_stock") or 0)
#                 stock_difference_val = int(getattr(row, "stock_difference") or 0)

#                 summaries.append({
#                     "item_code": item_code,
#                     "branch_code": branch_code,
#                     "branch_name": branch_name,
#                     "item_name": item_name,
#                     "department": department,
#                     "category": category,
#                     "subcategory": subcategory,
#                     "item_desc": item_desc,
#                     "active_inactive": active_inactive,
#                     "scheme_type": scheme_type,
#                     "scheme_group": scheme_group,
#                     "total_sale_value": float(getattr(row, "total_sale_value") or 0.0),
#                     "total_sale_quantity": int(getattr(row, "total_sale_quantity") or 0),
#                     "total_stock": int(getattr(row, "total_stock") or 0),
#                     "pending_stock": pending_stock_val,
#                     "stock_difference": stock_difference_val,
#                     "newSchemeType": newscheme_type_label,
#                     "newSchemeGroup": newscheme_group_label,
#                     "pending_do_quantity": int(getattr(row, "pending_do_quantity") or 0),
#                     "total_transit_quantity": int(getattr(row, "total_transit_quantity") or 0),
#                     "total_site_quantity": int(item_site_qty),
#                     # renamed output key: removed 'stock' from the name
#                     "strSpValue": float(item_str_sp_value),
#                     "total_ttl_mrgn_value": float(getattr(row, "total_ttl_mrgn_value") or 0.0),
#                     "stock_qty_contri": safe_round(stock_qty_contri, 2),
#                     "stock_val_contri": safe_round(stock_val_contri, 2)
#                 })
#             except (ValueError, TypeError, AttributeError) as e:
#                 current_app.logger.error(f"Error processing row for item {item_code} / branch {branch_code}: {str(e)}")
#                 continue

#         unique_item_count = len(summaries)

#         current_app.logger.info({
#             "endpoint": "hbt-summary-branch-schemes",
#             "summary_date": summary_date.isoformat(),
#             "applied_filters": {
#                 "branchCode": orig_branch_code_input,
#                 "state": orig_state_input,
#                 "Local_HBT": orig_local_hbt_input,
#                 "Global_HBT": orig_global_hbt_input,
#                 "Stock_Bucket": orig_stock_bucket_input,
#                 "Sales_Bucket": orig_sales_bucket_input,
#                 "Transit_Qty": orig_transit_qty_input,
#                 "Local_Import": orig_local_import_input
#             },
#             "result_count": unique_item_count
#         })

#         return jsonify({
#             "status": "ok",
#             "summary_date": summary_date.isoformat(),
#             "applied_filters": {
#                 "branchCode": orig_branch_code_input,
#                 "state": orig_state_input,
#                 "Local_HBT": orig_local_hbt_input,
#                 "Global_HBT": orig_global_hbt_input,
#                 "Stock_Bucket": orig_stock_bucket_input,
#                 "Sales_Bucket": orig_sales_bucket_input,
#                 "Transit_Qty": orig_transit_qty_input,
#                 "Local_Import": orig_local_import_input
#             },
#             "totals": {
#                 "total_site_all": total_site_all,
#                 "total_str_stk_sp_value_all": total_str_stk_sp_value_all,
#                 "unique_item_count": unique_item_count
#             },
#             "summaries": summaries
#         }), 200

#     except Exception as e:
#         current_app.logger.exception(f"Error generating HBT branch wise stock summary for date {summary_date}: {e}")
#         return jsonify({"status": "error", "message": str(e)}), 500


# app/routes/hbt_schemes_data.py

from copy import deepcopy
from flask import Blueprint, jsonify, current_app, request
from .. import db
from ..models import HBT_Master_Data, Item, Scheme, BranchMaster, M99SchemeType, M99SchmCampGrp
from sqlalchemy import func, String, cast, Integer, Float, case, literal, and_
from datetime import date, datetime, time, timedelta

hbt_schemes_data_bp = Blueprint("hbt_schemes_data", __name__)


def normalize_list_input(raw):
    """
    Accepts None, list/tuple, or comma-separated string.
    Returns (parsed_list_or_None, joined_string_or_None)
    """
    if raw is None:
        return None, None
    if isinstance(raw, (list, tuple)):
        parsed = [str(x).strip() for x in raw if str(x).strip() != ""]
        return (parsed if parsed else None, ",".join(parsed) if parsed else None)
    s = str(raw).strip()
    if s == "":
        return None, None
    parts = [p.strip() for p in s.split(",") if p.strip() != ""]
    return (parts if parts else None, ",".join(parts) if parts else None)


@hbt_schemes_data_bp.route("/hbt-summary-item-schemes", methods=["POST"])
def hbt_summary_item_schemes():

    def safe_round(value, digits=2):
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

    body = request.get_json(silent=True) or {}

    raw_branch_input = body.get("branchCode")
    raw_state_input = body.get("state")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")
    raw_dynamic_data = body.get("dynamic_data")

    # preserve original inputs for echoing back
    orig_branch_code_input = raw_branch_input if raw_branch_input is not None and str(raw_branch_input).strip() != "" else None
    orig_state_input = raw_state_input if raw_state_input is not None and str(raw_state_input).strip() != "" else None
    orig_dynamic_data_input = raw_dynamic_data if isinstance(raw_dynamic_data, dict) and raw_dynamic_data else None

    # Use today's date
    summary_date = date.today()
    start_dt = datetime.combine(summary_date, time.min)
    end_dt = start_dt + timedelta(days=1)

    # normalize list inputs
    branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
    states, orig_state_input = normalize_list_input(raw_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    # cleaned branch list for use in filters/subqueries
    branch_codes_clean = [str(x).strip() for x in branch_codes if str(x).strip() != ""] if branch_codes else []

    try:
        # --- safe column selection (same as before) ---
        if hasattr(Item, "category"):
            category_col = Item.category.label("category")
        elif hasattr(Item, "Category"):
            category_col = Item.Category.label("category")
        else:
            category_col = literal("").label("category")

        if hasattr(Item, "subcategory"):
            subcategory_col = Item.subcategory.label("subcategory")
        elif hasattr(Item, "sub_category"):
            subcategory_col = Item.sub_category.label("subcategory")
        elif hasattr(Item, "SubCategory"):
            subcategory_col = Item.SubCategory.label("subcategory")
        else:
            subcategory_col = literal("").label("subcategory")

        if hasattr(Item, "item_desc"):
            item_desc_col = Item.item_desc.label("item_desc")
        elif hasattr(Item, "description"):
            item_desc_col = Item.description.label("item_desc")
        else:
            item_desc_col = literal("").label("item_desc")

        if hasattr(Item, "active_inactive"):
            active_inactive_col = Item.active_inactive.label("active_inactive")
        elif hasattr(Item, "is_active"):
            active_inactive_col = Item.is_active.label("active_inactive")
        elif hasattr(Item, "status"):
            active_inactive_col = Item.status.label("active_inactive")
        else:
            active_inactive_col = literal("").label("active_inactive")

        if hasattr(HBT_Master_Data, "scheme_type"):
            scheme_type_col = HBT_Master_Data.scheme_type.label("scheme_type")
        else:
            scheme_type_col = literal("").label("scheme_type")
        if hasattr(HBT_Master_Data, "scheme_group"):
            scheme_group_col = HBT_Master_Data.scheme_group.label("scheme_group")
        else:
            scheme_group_col = literal("").label("scheme_group")

        # --- Pre-aggregate schemes: branch-specific and empty-branch separately ---
        scheme_item_key = func.lower(func.trim(cast(Scheme.itemCode, String)))

        # branch-specific: branchCode NOT empty. If branch_codes_clean provided, restrict to them.
        # NOTE: Scheme.stock no longer exists — use count of scheme rows as indicator of pending schemes.
        branch_scheme_q = (
            db.session.query(
                scheme_item_key.label("item_key"),
                func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
                func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
                func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
                func.count(Scheme.id).label("row_count"),
                func.max(Scheme.modified_at).label("max_modified_at"),
                func.any_value(Scheme.dynamic_data).label("branch_dynamic_data")  # <- added dynamic data
            )
            .filter(func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") != "")
        )

        if branch_codes_clean:
            branch_scheme_q = branch_scheme_q.filter(func.trim(cast(Scheme.branchCode, String)).in_(branch_codes_clean))

        if orig_dynamic_data_input:
            for key, value in orig_dynamic_data_input.items():
                # Use SQL-level JSON indexing if DB supports it; this was present in your earlier code
                branch_scheme_q = branch_scheme_q.filter(Scheme.dynamic_data[key] == value)

        branch_scheme_q = branch_scheme_q.group_by(scheme_item_key).subquery()

        # empty-branch: branchCode is empty or NULL
        empty_scheme_q = (
            db.session.query(
                scheme_item_key.label("item_key"),
                func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
                func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
                func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
                func.count(Scheme.id).label("row_count"),
                func.max(Scheme.modified_at).label("max_modified_at"),
                func.any_value(Scheme.dynamic_data).label("empty_dynamic_data")  # <- added dynamic data
            )
            .filter(func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") == "")
            .group_by(scheme_item_key)
            .subquery()
        )

        if orig_dynamic_data_input:
            for key, value in orig_dynamic_data_input.items():
                empty_scheme_q = empty_scheme_q.filter(Scheme.dynamic_data[key] == value)

        # --- NEW: only include items that exist in schemes table ---
        schemes_items_q = db.session.query(scheme_item_key.label("item_key")).distinct().subquery()

        # normalized keys (reused)
        hbt_item_key = func.lower(func.trim(cast(HBT_Master_Data.Item_Code, String)))
        item_item_key = func.lower(func.trim(cast(Item.item_code, String)))

        # Aggregates used per item
        total_stock_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Stock, Integer)), 0)
        total_sale_val_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Val, Float)), 0)
        total_sale_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Qty, Integer)), 0)
        pending_do_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.UnAssigned_Pend_DO_Qty, Integer)), 0)
        total_transit_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Transit_Qtys, Integer)), 0)
        total_site_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Integer)), 0)
        total_str_stk_sp_value_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0)
        total_ttl_mrgn_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Ttl_Mrgn, Float)), 0)

        # any_value wrappers for branch-specific and empty aggregates
        branch_pending_any = func.coalesce(func.any_value(branch_scheme_q.c.pending_stock), 0)
        empty_pending_any = func.coalesce(func.any_value(empty_scheme_q.c.pending_stock), 0)

        # --------- CHANGED: pending_stock shows ONLY items that have empty branchCode in Scheme ----------
        # If there are Scheme rows with empty branchCode for the item, show HBT total_stock_sum, otherwise 0.
        # Note: branch/empty pending_stock are counts of matching Scheme rows (non-zero => schemes exist).
        pending_stock_expr = case(
            (empty_pending_any > 0, total_stock_sum),
            else_=literal(0)
        )

        # stock difference logic: no negatives when pending_stock == 0
        # Because pending_stock_expr is either total_stock_sum or 0, keep difference 0 to avoid nonsensical subtraction.
        stock_difference_expr = literal(0)

        # ------------------- Build reusable filters -------------------
        filters = [
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt,
            func.length(func.trim(cast(HBT_Master_Data.Item_Code, String))) > 0,
        ]

        if branch_codes_clean:
            filters.append(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_clean))

        if states:
            states_list = [str(s).strip() for s in states if str(s).strip() != ""]
            if states_list:
                filters.append(func.coalesce(BranchMaster.state, "").in_(states_list))

        if local_hbts:
            filters.append(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            filters.append(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            filters.append(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            filters.append(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
            if transit_strs:
                filters.append(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

        if local_imports:
            local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
            if local_imports_clean:
                filters.append(func.coalesce(Item.exp_imp_sur, "").in_(local_imports_clean))

        # ------------------- Main summary query (grouped per item) -------------------
        # JOIN to schemes_items_q ensures only items present in the schemes table are returned
        summary_q = (
            db.session.query(
                func.trim(cast(HBT_Master_Data.Item_Code, String)).label("item_code"),
                func.any_value(Item.item_name).label("item_name"),
                func.any_value(Item.department).label("department"),
                category_col,
                subcategory_col,
                item_desc_col,
                active_inactive_col,
                scheme_type_col,
                scheme_group_col,

                total_sale_val_sum.label("total_sale_value"),
                total_sale_qty_sum.label("total_sale_quantity"),
                total_stock_sum.label("total_stock"),

                pending_stock_expr.label("pending_stock"),
                stock_difference_expr.label("stock_difference"),

                pending_do_qty_sum.label("pending_do_quantity"),
                total_transit_qty_sum.label("total_transit_quantity"),
                total_site_qty_sum.label("total_site_quantity"),
                total_str_stk_sp_value_sum.label("total_str_stk_sp_value"),
                total_ttl_mrgn_sum.label("total_ttl_mrgn_value"),

                func.any_value(branch_scheme_q.c.newscheme_type_id).label("branch_newscheme_type_id"),
                func.any_value(branch_scheme_q.c.newscheme_group_id).label("branch_newscheme_group_id"),
                func.any_value(empty_scheme_q.c.newscheme_type_id).label("empty_newscheme_type_id"),
                func.any_value(empty_scheme_q.c.newscheme_group_id).label("empty_newscheme_group_id"),

                # dynamic_data from the scheme aggregations:
                func.any_value(branch_scheme_q.c.branch_dynamic_data).label("branch_dynamic_data"),
                func.any_value(empty_scheme_q.c.empty_dynamic_data).label("empty_dynamic_data"),
            )
            .select_from(HBT_Master_Data)
            .join(schemes_items_q, hbt_item_key == schemes_items_q.c.item_key)   # <-- only items present in schemes
            .outerjoin(Item, hbt_item_key == item_item_key)
            .outerjoin(branch_scheme_q, hbt_item_key == branch_scheme_q.c.item_key)
            .outerjoin(empty_scheme_q, hbt_item_key == empty_scheme_q.c.item_key)
            .outerjoin(BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code)
            .filter(*filters)
            .group_by(
                func.trim(cast(HBT_Master_Data.Item_Code, String)),
                func.any_value(Item.item_name),
                func.any_value(Item.department),
                category_col,
                subcategory_col,
                item_desc_col,
                active_inactive_col,
                scheme_type_col,
                scheme_group_col
            )
            .order_by(func.trim(cast(HBT_Master_Data.Item_Code, String)))
        )

        # ------------------- TOTALS computed in DB (much faster than summing in Python) ---
        totals_q = (
            db.session.query(
                func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Float)), 0).label("total_site_all"),
                func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0).label("total_str_stk_sp_value_all"),
            )
            .select_from(HBT_Master_Data)
            .join(schemes_items_q, hbt_item_key == schemes_items_q.c.item_key)   # <-- totals only for items present in schemes
            .outerjoin(Item, hbt_item_key == item_item_key)
            .outerjoin(BranchMaster, BranchMaster.branchCode == HBT_Master_Data.Branch_Code)
            .filter(*filters)
        )

        # Execute totals first (cheap row) and then iterate over summary rows
        totals_row = totals_q.first() or (0, 0)
        total_site_all = float(getattr(totals_row, "total_site_all", 0.0) or 0.0)
        total_str_stk_sp_value_all = float(getattr(totals_row, "total_str_stk_sp_value_all", 0.0) or 0.0)

        # Fetch summary rows
        results = summary_q.all()

        # gather possible newscheme ids from both branch-specific and empty aggregates
        type_ids = set()
        group_ids = set()
        for r in results:
            for attr in ("branch_newscheme_type_id", "empty_newscheme_type_id"):
                val = getattr(r, attr, None)
                if val is not None:
                    type_ids.add(val)
            for attr in ("branch_newscheme_group_id", "empty_newscheme_group_id"):
                val = getattr(r, attr, None)
                if val is not None:
                    group_ids.add(val)

        type_map = {}
        group_map = {}
        if type_ids:
            types_q = M99SchemeType.query.filter(M99SchemeType.id.in_(list(type_ids))).all()
            type_map = {t.id: (t.schemeType.strip() if t.schemeType else None) for t in types_q}
        if group_ids:
            groups_q = M99SchmCampGrp.query.filter(M99SchmCampGrp.id.in_(list(group_ids))).all()
            group_map = {g.id: (g.schmCampGrp.strip() if g.schmCampGrp else None) for g in groups_q}

        summaries = []
        for row in results:
            item_code = (row.item_code or "").strip()
            item_name = (row.item_name or "").strip() if getattr(row, "item_name", None) else None
            department = (row.department or "").strip() if getattr(row, "department", None) else None
            category = (getattr(row, "category", None) or "").strip() or None
            subcategory = (getattr(row, "subcategory", None) or "").strip() or None
            item_desc = (getattr(row, "item_desc", None) or "").strip() or None
            active_inactive = getattr(row, "active_inactive", None)
            if isinstance(active_inactive, str):
                active_inactive = active_inactive.strip() or None

            scheme_type = getattr(row, "scheme_type", None)
            if isinstance(scheme_type, str):
                scheme_type = scheme_type.strip() or None
            scheme_group = getattr(row, "scheme_group", None)
            if isinstance(scheme_group, str):
                scheme_group = scheme_group.strip() or None

            # Determine which newscheme id to display:
            # prefer branch-specific id if branch-specific pending exists, else fallback to empty branch id
            branch_nid = getattr(row, "branch_newscheme_type_id", None)
            empty_nid = getattr(row, "empty_newscheme_type_id", None)
            chosen_type_id = branch_nid if (getattr(row, "pending_stock", 0) and branch_nid) else empty_nid
            newscheme_type_label = type_map.get(chosen_type_id) if chosen_type_id is not None else None

            branch_ngid = getattr(row, "branch_newscheme_group_id", None)
            empty_ngid = getattr(row, "empty_newscheme_group_id", None)
            chosen_group_id = branch_ngid if (getattr(row, "pending_stock", 0) and branch_ngid) else empty_ngid
            newscheme_group_label = group_map.get(chosen_group_id) if chosen_group_id is not None else None

            # choose dynamic data: prefer branch_dynamic_data when pending exists, else empty_dynamic_data
            branch_dyn = getattr(row, "branch_dynamic_data", None)
            empty_dyn = getattr(row, "empty_dynamic_data", None)
            chosen_dynamic = None
            try:
                # prefer branch dynamic if branch pending exists
                if getattr(row, "pending_stock", 0) and branch_dyn:
                    chosen_dynamic = branch_dyn
                elif empty_dyn:
                    chosen_dynamic = empty_dyn
            except Exception:
                chosen_dynamic = branch_dyn or empty_dyn or None

            item_site_qty = float(row.total_site_quantity or 0.0)
            item_str_sp_value = float(row.total_str_stk_sp_value or 0.0)  # renamed local var (removed 'stock')

            stock_qty_contri = (item_site_qty / total_site_all * 100.0) if total_site_all else 0.0
            stock_val_contri = (item_str_sp_value / total_str_stk_sp_value_all * 100.0) if total_str_stk_sp_value_all else 0.0

            try:
                # cast pending_stock & stock_difference carefully to ints (they are expressions)
                pending_stock_val = int(getattr(row, "pending_stock") or 0)
                stock_difference_val = int(getattr(row, "stock_difference") or 0)

                summaries.append({
                    "item_code": str(item_code),
                    "item_name": item_name,
                    "department": department,
                    "category": category,
                    "subcategory": subcategory,
                    "item_desc": item_desc,
                    "active_inactive": active_inactive,
                    "scheme_type": scheme_type,
                    "scheme_group": scheme_group,
                    "total_sale_value": float(getattr(row, "total_sale_value") or 0.0),
                    "total_sale_quantity": int(getattr(row, "total_sale_quantity") or 0),
                    "total_stock": int(getattr(row, "total_stock") or 0),
                    "pending_stock": pending_stock_val,
                    "stock_difference": stock_difference_val,
                    "newSchemeType": newscheme_type_label,
                    "newSchemeGroup": newscheme_group_label,
                    "pending_do_quantity": int(getattr(row, "pending_do_quantity") or 0),
                    "total_transit_quantity": int(getattr(row, "total_transit_quantity") or 0),
                    "total_site_quantity": int(item_site_qty),
                    # renamed output key: removed 'stock' from the name
                    "strSpValue": float(item_str_sp_value),
                    "total_ttl_mrgn_value": float(getattr(row, "total_ttl_mrgn_value") or 0.0),
                    "stock_qty_contri": safe_round(stock_qty_contri, 2),
                    "stock_val_contri": safe_round(stock_val_contri, 2),
                    # include chosen dynamic_data from Scheme table (may be None)
                    "scheme_dynamic_data": deepcopy(chosen_dynamic) if chosen_dynamic is not None else None
                })
            except (ValueError, TypeError, AttributeError) as e:
                current_app.logger.error(f"Error processing row for item {item_code}: {str(e)}")
                continue

        unique_item_count = len(summaries)

        current_app.logger.info({
            "endpoint": "hbt-summary-item-schemes",
            "summary_date": summary_date.isoformat(),
            "applied_filters": {
                "branchCode": orig_branch_code_input,
                "state": orig_state_input,
                "Local_HBT": orig_local_hbt_input,
                "Global_HBT": orig_global_hbt_input,
                "Stock_Bucket": orig_stock_bucket_input,
                "Sales_Bucket": orig_sales_bucket_input,
                "Transit_Qty": orig_transit_qty_input,
                "Local_Import": orig_local_import_input,
                "dynamic_data": orig_dynamic_data_input
            },
            "result_count": unique_item_count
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
                "Local_Import": orig_local_import_input,
                "dynamic_data": orig_dynamic_data_input
            },
            "totals": {
                "total_site_all": total_site_all,
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all,
                "unique_item_count": unique_item_count
            },
            "summaries": summaries
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT item wise summary for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


# =================================branch-wise-scheme-stock-summary========================

@hbt_schemes_data_bp.route("/hbt-summary-branch-schemes", methods=["POST"])
def hbt_summary_branch_schemes():

    def safe_round(value, digits=2):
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

    body = request.get_json(silent=True) or {}

    raw_branch_input = body.get("branchCode")
    raw_state_input = body.get("state")
    raw_local_hbt = body.get("Local_HBT")
    raw_global_hbt = body.get("Global_HBT")
    raw_stock_bucket = body.get("Stock_Bucket")
    raw_sales_bucket = body.get("Sales_Bucket")
    raw_transit_qty = body.get("Transit_Qty")
    raw_local_import = body.get("Local_Import")

    # preserve original inputs for echoing back
    orig_branch_code_input = raw_branch_input if raw_branch_input is not None and str(raw_branch_input).strip() != "" else None
    orig_state_input = raw_state_input if raw_state_input is not None and str(raw_state_input).strip() != "" else None

    # Use today's date
    summary_date = date.today()
    start_dt = datetime.combine(summary_date, time.min)
    end_dt = start_dt + timedelta(days=1)

    # normalize list inputs
    branch_codes, orig_branch_code_input = normalize_list_input(raw_branch_input)
    states, orig_state_input = normalize_list_input(raw_state_input)
    local_hbts, orig_local_hbt_input = normalize_list_input(raw_local_hbt)
    global_hbts, orig_global_hbt_input = normalize_list_input(raw_global_hbt)
    stock_buckets, orig_stock_bucket_input = normalize_list_input(raw_stock_bucket)
    sales_buckets, orig_sales_bucket_input = normalize_list_input(raw_sales_bucket)
    transit_qtys, orig_transit_qty_input = normalize_list_input(raw_transit_qty)
    local_imports, orig_local_import_input = normalize_list_input(raw_local_import)

    # cleaned branch list for use in filters/subqueries
    branch_codes_clean = [str(x).strip() for x in branch_codes if str(x).strip() != ""] if branch_codes else []

    try:
        # --- safe column selection (same as before) ---
        if hasattr(Item, "category"):
            category_col = Item.category.label("category")
        elif hasattr(Item, "Category"):
            category_col = Item.Category.label("category")
        else:
            category_col = literal("").label("category")

        if hasattr(Item, "subcategory"):
            subcategory_col = Item.subcategory.label("subcategory")
        elif hasattr(Item, "sub_category"):
            subcategory_col = Item.sub_category.label("subcategory")
        elif hasattr(Item, "SubCategory"):
            subcategory_col = Item.SubCategory.label("subcategory")
        else:
            subcategory_col = literal("").label("subcategory")

        if hasattr(Item, "item_desc"):
            item_desc_col = Item.item_desc.label("item_desc")
        elif hasattr(Item, "description"):
            item_desc_col = Item.description.label("item_desc")
        else:
            item_desc_col = literal("").label("item_desc")

        if hasattr(Item, "active_inactive"):
            active_inactive_col = Item.active_inactive.label("active_inactive")
        elif hasattr(Item, "is_active"):
            active_inactive_col = Item.is_active.label("active_inactive")
        elif hasattr(Item, "status"):
            active_inactive_col = Item.status.label("active_inactive")
        else:
            active_inactive_col = literal("").label("active_inactive")

        # Branch name: try common variants on the BranchMaster model
        if hasattr(BranchMaster, "branchName"):
            branch_name_col = BranchMaster.branchName.label("branch_name")
        elif hasattr(BranchMaster, "BranchName"):
            branch_name_col = BranchMaster.BranchName.label("branch_name")
        elif hasattr(BranchMaster, "branch_name"):
            branch_name_col = BranchMaster.branch_name.label("branch_name")
        elif hasattr(BranchMaster, "name"):
            branch_name_col = BranchMaster.name.label("branch_name")
        else:
            branch_name_col = literal("").label("branch_name")

        # scheme_type/group on HBT (kept for compatibility)
        if hasattr(HBT_Master_Data, "scheme_type"):
            scheme_type_col = HBT_Master_Data.scheme_type.label("scheme_type")
        else:
            scheme_type_col = literal("").label("scheme_type")
        if hasattr(HBT_Master_Data, "scheme_group"):
            scheme_group_col = HBT_Master_Data.scheme_group.label("scheme_group")
        else:
            scheme_group_col = literal("").label("scheme_group")

        # --- Pre-aggregate schemes: branch-specific per (item, branch) only ---
        scheme_item_key = func.lower(func.trim(cast(Scheme.itemCode, String)))
        scheme_branch_key = func.lower(func.trim(cast(Scheme.branchCode, String)))

        # Only include Scheme rows where branchCode is present (non-empty).
        branch_scheme_q = (
            db.session.query(
                scheme_item_key.label("item_key"),
                scheme_branch_key.label("branch_key"),
                func.coalesce(func.count(Scheme.id), 0).label("pending_stock"),
                func.any_value(Scheme.new_scheme_type).label("newscheme_type_id"),
                func.any_value(Scheme.new_scheme_group).label("newscheme_group_id"),
                func.count(Scheme.id).label("row_count"),
                func.max(Scheme.modified_at).label("max_modified_at"),
                func.any_value(Scheme.dynamic_data).label("branch_dynamic_data")  # <- added dynamic data
            )
            .filter(
                func.coalesce(func.trim(cast(Scheme.branchCode, String)), "") != "",
                func.coalesce(func.trim(cast(Scheme.itemCode, String)), "") != ""
            )
        )

        # If client supplied branch filter(s), restrict the branch aggregation to those branches.
        if branch_codes_clean:
            branch_scheme_q = branch_scheme_q.filter(func.trim(cast(Scheme.branchCode, String)).in_(branch_codes_clean))

        branch_scheme_q = branch_scheme_q.group_by(scheme_item_key, scheme_branch_key).subquery()

        # normalized keys (for joins)
        hbt_item_key = func.lower(func.trim(cast(HBT_Master_Data.Item_Code, String)))
        hbt_branch_key = func.lower(func.trim(cast(HBT_Master_Data.Branch_Code, String)))
        item_item_key = func.lower(func.trim(cast(Item.item_code, String)))

        # Aggregates used per (item,branch)
        total_stock_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Stock, Integer)), 0)
        total_sale_val_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Val, Float)), 0)
        total_sale_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Sale_Qty, Integer)), 0)
        pending_do_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.UnAssigned_Pend_DO_Qty, Integer)), 0)
        total_transit_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Total_Transit_Qtys, Integer)), 0)
        total_site_qty_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Integer)), 0)
        total_str_stk_sp_value_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0)
        total_ttl_mrgn_sum = func.coalesce(func.sum(cast(HBT_Master_Data.Ttl_Mrgn, Float)), 0)

        # any_value wrapper for branch-specific pending (now per item+branch)
        branch_pending_any = func.coalesce(func.any_value(branch_scheme_q.c.pending_stock), 0)

        # pending_stock logic: only branch-specific schemes count here
        pending_stock_expr = branch_pending_any

        # stock difference: pending - total_stock (no negative when pending==0)
        stock_difference_expr = case(
            (pending_stock_expr == 0, 0),
            else_=(pending_stock_expr - total_stock_sum)
        )

        # ------------------- Build reusable filters -------------------
        filters = [
            HBT_Master_Data.process_date >= start_dt,
            HBT_Master_Data.process_date < end_dt,
            func.length(func.trim(cast(HBT_Master_Data.Item_Code, String))) > 0,
        ]

        # If branch filter provided, restrict HBT rows to those branches as well
        if branch_codes_clean:
            filters.append(func.trim(cast(HBT_Master_Data.Branch_Code, String)).in_(branch_codes_clean))

        if states:
            states_list = [str(s).strip() for s in states if str(s).strip() != ""]
            if states_list:
                filters.append(func.coalesce(BranchMaster.state, "").in_(states_list))

        if local_hbts:
            filters.append(HBT_Master_Data.Local_HBT_Class.in_(local_hbts))
        if global_hbts:
            filters.append(HBT_Master_Data.Global_HBT_Class.in_(global_hbts))
        if stock_buckets:
            filters.append(HBT_Master_Data.Stock_Bucket.in_(stock_buckets))
        if sales_buckets:
            filters.append(HBT_Master_Data.Sales_Bucket.in_(sales_buckets))
        if transit_qtys:
            transit_strs = [str(x).strip() for x in transit_qtys if str(x).strip() != ""]
            if transit_strs:
                filters.append(func.trim(cast(HBT_Master_Data.Total_Transit_Qtys, String)).in_(transit_strs))

        if local_imports:
            local_imports_clean = [str(x).strip() for x in local_imports if str(x).strip() != ""]
            if local_imports_clean:
                filters.append(func.coalesce(Item.exp_imp_sur, "").in_(local_imports_clean))

        # ------------------- Main summary query (grouped per item+branch) -------------------
        # Join HBT -> branch_scheme_q on both item and branch keys (AND). We use INNER JOIN to only return items that have branch-specific schemes.
        join_condition = and_(
            hbt_item_key == branch_scheme_q.c.item_key,
            hbt_branch_key == branch_scheme_q.c.branch_key
        )

        summary_q = (
            db.session.query(
                func.trim(cast(HBT_Master_Data.Item_Code, String)).label("item_code"),
                func.trim(cast(HBT_Master_Data.Branch_Code, String)).label("branch_code"),
                branch_name_col,
                func.any_value(Item.item_name).label("item_name"),
                func.any_value(Item.department).label("department"),
                category_col,
                subcategory_col,
                item_desc_col,
                active_inactive_col,
                scheme_type_col,
                scheme_group_col,

                total_sale_val_sum.label("total_sale_value"),
                total_sale_qty_sum.label("total_sale_quantity"),
                total_stock_sum.label("total_stock"),

                pending_stock_expr.label("pending_stock"),
                stock_difference_expr.label("stock_difference"),

                pending_do_qty_sum.label("pending_do_quantity"),
                total_transit_qty_sum.label("total_transit_quantity"),
                total_site_qty_sum.label("total_site_quantity"),
                total_str_stk_sp_value_sum.label("total_str_stk_sp_value"),
                total_ttl_mrgn_sum.label("total_ttl_mrgn_value"),

                func.any_value(branch_scheme_q.c.newscheme_type_id).label("newscheme_type_id"),
                func.any_value(branch_scheme_q.c.newscheme_group_id).label("newscheme_group_id"),

                # include branch dynamic data for branch-level results
                func.any_value(branch_scheme_q.c.branch_dynamic_data).label("branch_dynamic_data"),
            )
            .select_from(HBT_Master_Data)
            .join(branch_scheme_q, join_condition)           # INNER JOIN -> only item+branch combos that have branch-specific schemes
            .outerjoin(Item, hbt_item_key == item_item_key)
            .outerjoin(BranchMaster, func.trim(cast(BranchMaster.branchCode, String)) == func.trim(cast(HBT_Master_Data.Branch_Code, String)))
            .filter(*filters)
            .group_by(
                func.trim(cast(HBT_Master_Data.Item_Code, String)),
                func.trim(cast(HBT_Master_Data.Branch_Code, String)),
                branch_name_col,
                func.any_value(Item.item_name),
                func.any_value(Item.department),
                category_col,
                subcategory_col,
                item_desc_col,
                active_inactive_col,
                scheme_type_col,
                scheme_group_col
            )
            .order_by(func.trim(cast(HBT_Master_Data.Item_Code, String)), func.trim(cast(HBT_Master_Data.Branch_Code, String)))
        )

        # ------------------- TOTALS computed in DB for the item+branch set -------------------
        totals_q = (
            db.session.query(
                func.coalesce(func.sum(cast(HBT_Master_Data.Site_Qtys, Float)), 0).label("total_site_all"),
                func.coalesce(func.sum(cast(HBT_Master_Data.Str_Stk_Sp_Value, Float)), 0).label("total_str_stk_sp_value_all"),
            )
            .select_from(HBT_Master_Data)
            .join(branch_scheme_q, and_(hbt_item_key == branch_scheme_q.c.item_key, hbt_branch_key == branch_scheme_q.c.branch_key))
            .outerjoin(Item, hbt_item_key == item_item_key)
            .outerjoin(BranchMaster, func.trim(cast(BranchMaster.branchCode, String)) == func.trim(cast(HBT_Master_Data.Branch_Code, String)))
            .filter(*filters)
        )

        # Execute totals first and then summary rows
        totals_row = totals_q.first() or (0, 0)
        total_site_all = float(getattr(totals_row, "total_site_all", 0.0) or 0.0)
        total_str_stk_sp_value_all = float(getattr(totals_row, "total_str_stk_sp_value_all", 0.0) or 0.0)

        results = summary_q.all()

        # gather newscheme ids
        type_ids = {getattr(r, "newscheme_type_id") for r in results if getattr(r, "newscheme_type_id") is not None}
        group_ids = {getattr(r, "newscheme_group_id") for r in results if getattr(r, "newscheme_group_id") is not None}

        type_map = {}
        group_map = {}
        if type_ids:
            types_q = M99SchemeType.query.filter(M99SchemeType.id.in_(list(type_ids))).all()
            type_map = {t.id: (t.schemeType.strip() if t.schemeType else None) for t in types_q}
        if group_ids:
            groups_q = M99SchmCampGrp.query.filter(M99SchmCampGrp.id.in_(list(group_ids))).all()
            group_map = {g.id: (g.schmCampGrp.strip() if g.schmCampGrp else None) for g in groups_q}

        summaries = []
        for row in results:
            item_code = (row.item_code or "").strip()
            branch_code = (row.branch_code or "").strip()
            branch_name = (row.branch_name or "").strip() if getattr(row, "branch_name", None) else None

            item_name = (row.item_name or "").strip() if getattr(row, "item_name", None) else None
            department = (row.department or "").strip() if getattr(row, "department", None) else None
            category = (getattr(row, "category", None) or "").strip() or None
            subcategory = (getattr(row, "subcategory", None) or "").strip() or None
            item_desc = (getattr(row, "item_desc", None) or "").strip() or None
            active_inactive = getattr(row, "active_inactive", None)
            if isinstance(active_inactive, str):
                active_inactive = active_inactive.strip() or None

            scheme_type = getattr(row, "scheme_type", None)
            if isinstance(scheme_type, str):
                scheme_type = scheme_type.strip() or None
            scheme_group = getattr(row, "scheme_group", None)
            if isinstance(scheme_group, str):
                scheme_group = scheme_group.strip() or None

            nid = getattr(row, "newscheme_type_id", None)
            ngid = getattr(row, "newscheme_group_id", None)
            newscheme_type_label = type_map.get(nid) if nid is not None else None
            newscheme_group_label = group_map.get(ngid) if ngid is not None else None

            # branch-level dynamic_data (direct from branch_scheme_q)
            branch_dynamic = getattr(row, "branch_dynamic_data", None)
            chosen_dynamic = deepcopy(branch_dynamic) if branch_dynamic is not None else None

            item_site_qty = float(row.total_site_quantity or 0.0)
            item_str_sp_value = float(row.total_str_stk_sp_value or 0.0)  # renamed local var (removed 'stock')

            stock_qty_contri = (item_site_qty / total_site_all * 100.0) if total_site_all else 0.0
            stock_val_contri = (item_str_sp_value / total_str_stk_sp_value_all * 100.0) if total_str_stk_sp_value_all else 0.0

            try:
                pending_stock_val = int(getattr(row, "pending_stock") or 0)
                stock_difference_val = int(getattr(row, "stock_difference") or 0)

                summaries.append({
                    "item_code": item_code,
                    "branch_code": branch_code,
                    "branch_name": branch_name,
                    "item_name": item_name,
                    "department": department,
                    "category": category,
                    "subcategory": subcategory,
                    "item_desc": item_desc,
                    "active_inactive": active_inactive,
                    "scheme_type": scheme_type,
                    "scheme_group": scheme_group,
                    "total_sale_value": float(getattr(row, "total_sale_value") or 0.0),
                    "total_sale_quantity": int(getattr(row, "total_sale_quantity") or 0),
                    "total_stock": int(getattr(row, "total_stock") or 0),
                    "pending_stock": pending_stock_val,
                    "stock_difference": stock_difference_val,
                    "newSchemeType": newscheme_type_label,
                    "newSchemeGroup": newscheme_group_label,
                    "pending_do_quantity": int(getattr(row, "pending_do_quantity") or 0),
                    "total_transit_quantity": int(getattr(row, "total_transit_quantity") or 0),
                    "total_site_quantity": int(item_site_qty),
                    # renamed output key: removed 'stock' from the name
                    "strSpValue": float(item_str_sp_value),
                    "total_ttl_mrgn_value": float(getattr(row, "total_ttl_mrgn_value") or 0.0),
                    "stock_qty_contri": safe_round(stock_qty_contri, 2),
                    "stock_val_contri": safe_round(stock_val_contri, 2),
                    # include branch dynamic data
                    "scheme_dynamic_data": chosen_dynamic
                })
            except (ValueError, TypeError, AttributeError) as e:
                current_app.logger.error(f"Error processing row for item {item_code} / branch {branch_code}: {str(e)}")
                continue

        unique_item_count = len(summaries)

        current_app.logger.info({
            "endpoint": "hbt-summary-branch-schemes",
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
            "result_count": unique_item_count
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
                "total_str_stk_sp_value_all": total_str_stk_sp_value_all,
                "unique_item_count": unique_item_count
            },
            "summaries": summaries
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error generating HBT branch wise stock summary for date {summary_date}: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

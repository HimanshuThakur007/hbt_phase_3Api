# app/routes/items.py
from flask import Blueprint, request, jsonify, current_app
from .. import db
from ..models import Item
from ..services.external_api import fetch_items_from_market99
from datetime import datetime
import dateutil.parser

items_bp = Blueprint("items", __name__)

def parse_datetime(val):
    if not val:
        return None
    try:
        return dateutil.parser.parse(val)
    except Exception:
        return None

def safe_float(val):
    try:
        return float(val)
    except Exception:
        return None

def safe_int(val):
    try:
        return int(val)
    except Exception:
        return None

@items_bp.route("/sync-items", methods=["POST"])
def sync_items():
    """
    Body: {"item_code": ""} or {"item_code":"MM11"}
    Fetches from external API and upserts into items table using itemCode as unique key.
    """
    body = request.get_json(silent=True) or {}
    item_code = body.get("item_code", "")

    try:
        items = fetch_items_from_market99(item_code=item_code)
    except Exception as e:
        current_app.logger.exception("external api failed")
        return jsonify({"status":"error", "message": str(e)}), 500

    saved = 0
    updated = 0
    skipped = 0
    for obj in items:
        # normalize keys (handles both camelCase and other variants)
        ext_id = obj.get("id") or obj.get("ext_id")
        code = obj.get("itemCode") or obj.get("item_code") or obj.get("ItemCode")
        if not code:
            skipped += 1
            continue

        # find existing row by item_code
        existing = Item.query.filter_by(item_code=code).first()
        if existing:
            # update fields
            existing.ext_id = safe_int(ext_id) or existing.ext_id
            existing.item_code_prefix = obj.get("itemCodePrefix") or existing.item_code_prefix
            existing.item_name = obj.get("itemName") or existing.item_name
            existing.old_bar_code = obj.get("oldBarCode") or existing.old_bar_code
            existing.item_desc = obj.get("itemDesc") or existing.item_desc
            existing.signage_desc = obj.get("signage_desc") or obj.get("signage_desc") or existing.signage_desc
            existing.print_desc = obj.get("printDesc") or existing.print_desc
            existing.size = obj.get("size") or existing.size
            existing.packing = obj.get("packing") or existing.packing
            existing.inner_packing = obj.get("innerPacking") or existing.inner_packing
            existing.carton_packing = obj.get("cartonPacking") or existing.carton_packing
            existing.shade_name = obj.get("shadeName") or existing.shade_name
            existing.shade_code = obj.get("shadeCode") or existing.shade_code
            existing.supplier_name = obj.get("supplierName") or existing.supplier_name
            existing.supplier_code = obj.get("supplierCode") or existing.supplier_code
            existing.department = obj.get("department") or existing.department
            existing.category = obj.get("category") or existing.category
            existing.sub_category = obj.get("subCategory") or existing.sub_category
            existing.material = obj.get("material") or existing.material
            existing.brand = obj.get("brand") or existing.brand
            existing.sub_class = obj.get("subClass") or existing.sub_class
            existing.price_range = obj.get("priceRange") or existing.price_range
            existing.gst_category = obj.get("gstCategory") or existing.gst_category
            existing.tax_rate = safe_float(obj.get("taxRate")) if obj.get("taxRate") is not None else existing.tax_rate
            existing.power_price = obj.get("powerPrice") or existing.power_price
            existing.active_inactive = obj.get("activeInactive") or existing.active_inactive
            existing.launch_month = obj.get("launchMonth") or existing.launch_month
            existing.basic_rate = safe_float(obj.get("basicRate")) or existing.basic_rate
            existing.purchase_rate = safe_float(obj.get("purchaseRate")) or existing.purchase_rate
            existing.sale_rate = safe_float(obj.get("saleRate")) or existing.sale_rate
            existing.mrp = safe_float(obj.get("mrp")) or existing.mrp
            existing.exp_imp_sur = obj.get("expImpSur") or existing.exp_imp_sur
            existing.item_type = obj.get("itemType") or existing.item_type
            existing.hsn_code = str(obj.get("hsn_code")) if obj.get("hsn_code") is not None else existing.hsn_code
            existing.cbm = obj.get("CBM") or existing.cbm
            existing.store_format = obj.get("STORE_FORMAT") or existing.store_format
            existing.file_name = obj.get("fileName") or existing.file_name
            existing.new_file_name = obj.get("newfileName") or existing.new_file_name
            existing.created_on = parse_datetime(obj.get("created_on")) or existing.created_on
            existing.status = obj.get("status") or existing.status
            existing.status_1 = safe_int(obj.get("status_1")) or existing.status_1
            existing.promo_type = obj.get("promo_type") or existing.promo_type
            existing.wms_dept = obj.get("wms_dept") or existing.wms_dept
            existing.buy_permission = safe_int(obj.get("buy_permission")) or existing.buy_permission
            existing.location_permission = safe_int(obj.get("Location_Permission")) or existing.location_permission
            existing.updated_on = parse_datetime(obj.get("updatedOn")) or existing.updated_on
            existing.updated_by = safe_int(obj.get("updatedBy")) or existing.updated_by
            existing.del_time_by_vendor = safe_int(obj.get("Del_Time_By_Vendor")) or existing.del_time_by_vendor
            existing.grn_make_time = safe_int(obj.get("Grn_Make_Time")) or existing.grn_make_time
            existing.wh_stock_days = safe_int(obj.get("wh_stock_days")) or existing.wh_stock_days

            # always update raw_data to have freshest payload
            # existing.raw_data = obj
            try:
                db.session.add(existing)
                db.session.commit()
                updated += 1
            except Exception as e:
                current_app.logger.exception("Failed updating item %s", code)
                db.session.rollback()
                skipped += 1
        else:
            # create new
            new_item = Item(
                ext_id = safe_int(ext_id),
                item_code = code,
                item_code_prefix = obj.get("itemCodePrefix"),
                item_name = obj.get("itemName"),
                old_bar_code = obj.get("oldBarCode"),
                item_desc = obj.get("itemDesc"),
                signage_desc = obj.get("signage_desc") or obj.get("signageDesc"),
                print_desc = obj.get("printDesc"),
                size = obj.get("size"),
                packing = obj.get("packing"),
                inner_packing = obj.get("innerPacking"),
                carton_packing = obj.get("cartonPacking"),
                shade_name = obj.get("shadeName"),
                shade_code = obj.get("shadeCode"),
                supplier_name = obj.get("supplierName"),
                supplier_code = obj.get("supplierCode"),
                department = obj.get("department"),
                category = obj.get("category"),
                sub_category = obj.get("subCategory"),
                material = obj.get("material"),
                brand = obj.get("brand"),
                sub_class = obj.get("subClass"),
                price_range = obj.get("priceRange"),
                gst_category = obj.get("gstCategory"),
                tax_rate = safe_float(obj.get("taxRate")),
                power_price = obj.get("powerPrice"),
                active_inactive = obj.get("activeInactive"),
                launch_month = obj.get("launchMonth"),
                basic_rate = safe_float(obj.get("basicRate")),
                purchase_rate = safe_float(obj.get("purchaseRate")),
                sale_rate = safe_float(obj.get("saleRate")),
                mrp = safe_float(obj.get("mrp")),
                exp_imp_sur = obj.get("expImpSur"),
                item_type = obj.get("itemType"),
                hsn_code = str(obj.get("hsn_code")) if obj.get("hsn_code") is not None else None,
                cbm = obj.get("CBM"),
                store_format = obj.get("STORE_FORMAT"),
                file_name = obj.get("fileName"),
                new_file_name = obj.get("newfileName"),
                created_on = parse_datetime(obj.get("created_on")),
                status = obj.get("status"),
                status_1 = safe_int(obj.get("status_1")),
                promo_type = obj.get("promo_type"),
                wms_dept = obj.get("wms_dept"),
                buy_permission = safe_int(obj.get("buy_permission")),
                location_permission = safe_int(obj.get("Location_Permission")),
                updated_on = parse_datetime(obj.get("updatedOn")),
                updated_by = safe_int(obj.get("updatedBy")),
                del_time_by_vendor = safe_int(obj.get("Del_Time_By_Vendor")),
                grn_make_time = safe_int(obj.get("Grn_Make_Time")),
                wh_stock_days = safe_int(obj.get("wh_stock_days")),
                # raw_data = obj
            )
            try:
                db.session.add(new_item)
                db.session.commit()
                saved += 1
            except Exception as e:
                current_app.logger.exception("Failed saving new item %s", code)
                db.session.rollback()
                skipped += 1

    return jsonify({
        "status": "ok",
        "saved": saved,
        "updated": updated,
        "skipped": skipped,
        "total_processed": len(items)
    }), 200


@items_bp.route("/items", methods=["GET"])
def list_items():
    fetch_all = request.args.get("all", "false").lower() == "true"
    q = request.args.get("q", "").strip()

    query = Item.query
    if q:
        like = f"%{q}%"
        query = query.filter(db.or_(Item.item_code.ilike(like), Item.item_name.ilike(like)))

    query = query.order_by(Item.id.desc())

    if fetch_all:
        # Return all items without pagination
        items = [i.to_dict() for i in query.all()]
        return jsonify({
            "status": "ok",
            "total": len(items),
            "items": items
        })
    else:
        # Return paginated results
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        items = [i.to_dict() for i in pagination.items]
        return jsonify({
            "status": "ok",
            "page": page, "per_page": per_page,
            "total": pagination.total, "pages": pagination.pages,
            "items": items
        })

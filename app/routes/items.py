# app/routes/items.py
from flask import Blueprint, request, jsonify, current_app
from .. import db
from ..models import Item
from ..services.external_api import fetch_items_from_market99
from datetime import datetime
import dateutil.parser
from sqlalchemy import inspect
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


def ensure_items_table():
    """
    Ensure the 'items' table exists in the database.
    If not present, call db.create_all() to create missing tables.
    This is safe for small apps/dev. In production use migrations.
    """
    try:
        inspector = inspect(db.engine)
        if not inspector.has_table(Item.__tablename__):
            current_app.logger.info(
                "items table missing, creating tables with db.create_all()")
            db.create_all()
    except Exception:
        # If inspector or engine isn't ready for some reason, fall back to create_all()
        current_app.logger.exception(
            "Inspector check failed — attempting db.create_all()")
        try:
            db.create_all()
        except Exception:
            current_app.logger.exception("db.create_all() also failed")


@items_bp.route("/sync-items", methods=["POST"])
def sync_items():
    """
    Body: {"item_code": ""} or {"item_code":"MM11"}
    Fetches from external API and upserts into items table using itemCode as unique key.
    """
    # ensure table exists before doing any query/insert
    ensure_items_table()

    body = request.get_json(silent=True) or {}
    item_code = body.get("item_code", "")

    try:
        items = fetch_items_from_market99(item_code=item_code)
    except Exception as e:
        current_app.logger.exception("external api failed")
        return jsonify({"status": "error", "message": str(e)}), 500

    saved = 0
    updated = 0
    skipped = 0

    for obj in items:
        # normalize keys (handles both camelCase and other variants)
        ext_id = obj.get("id") or obj.get("ext_id")
        code = obj.get("itemCode") or obj.get(
            "item_code") or obj.get("ItemCode")
        if not code:
            skipped += 1
            continue

        # find existing row by item_code
        try:
            existing = Item.query.filter_by(itemCode=code).first()
        except Exception:
            # likely table missing or DB not ready — try to create and retry once
            current_app.logger.exception(
                "Query failed while looking up item; attempting to ensure tables and retry")
            ensure_items_table()
            try:
                existing = Item.query.filter_by(itemCode=code).first()
            except Exception:
                current_app.logger.exception(
                    "Retry failed for item lookup; skipping %s", code)
                skipped += 1
                continue

        if existing:
            # update fields (same as your existing code) ...
            existing.ext_id = safe_int(ext_id) or existing.ext_id
            existing.itemCodePrefix = obj.get(
                "itemCodePrefix") or existing.itemCodePrefix
            existing.itemName = obj.get("itemName") or existing.itemName
            existing.oldBarCode = obj.get("oldBarCode") or existing.oldBarCode
            existing.itemDesc = obj.get("itemDesc") or existing.itemDesc
            existing.signage_desc = obj.get("signage_desc") or obj.get(
                "signage_desc") or existing.signage_desc
            existing.printDesc = obj.get("printDesc") or existing.printDesc
            existing.size = obj.get("size") or existing.size
            existing.packing = obj.get("packing") or existing.packing
            existing.innerPacking = obj.get(
                "innerPacking") or existing.innerPacking
            existing.cartonPacking = obj.get(
                "cartonPacking") or existing.cartonPacking
            existing.shadeName = obj.get("shadeName") or existing.shadeName
            existing.shadeCode = obj.get("shadeCode") or existing.shadeCode
            existing.supplierName = obj.get(
                "supplierName") or existing.supplierName
            existing.supplierCode = obj.get(
                "supplierCode") or existing.supplierCode
            existing.department = obj.get("department") or existing.department
            existing.category = obj.get("category") or existing.category
            existing.subCategory = obj.get(
                "subCategory") or existing.subCategory
            existing.material = obj.get("material") or existing.material
            existing.brand = obj.get("brand") or existing.brand
            existing.subClass = obj.get("subClass") or existing.subClass
            existing.priceRange = obj.get("priceRange") or existing.priceRange
            existing.gstCategory = obj.get(
                "gstCategory") or existing.gstCategory
            existing.taxRate = safe_float(obj.get("taxRate")) if obj.get(
                "taxRate") is not None else existing.taxRate
            existing.powerPrice = obj.get("powerPrice") or existing.powerPrice
            existing.activeInactive = obj.get(
                "activeInactive") or existing.activeInactive
            existing.launchMonth = obj.get(
                "launchMonth") or existing.launchMonth
            existing.basicRate = safe_float(
                obj.get("basicRate")) or existing.basicRate
            existing.purchaseRate = safe_float(
                obj.get("purchaseRate")) or existing.purchaseRate
            existing.saleRate = safe_float(
                obj.get("saleRate")) or existing.saleRate
            existing.mrp = safe_float(obj.get("mrp")) or existing.mrp
            existing.expImpSur = obj.get("expImpSur") or existing.expImpSur
            existing.itemType = obj.get("itemType") or existing.itemType
            existing.hsn_code = str(obj.get("hsn_code")) if obj.get(
                "hsn_code") is not None else existing.hsn_code
            existing.CBM = obj.get("CBM") or existing.CBM
            existing.STORE_FORMAT = obj.get(
                "STORE_FORMAT") or existing.STORE_FORMAT
            existing.fileName = obj.get("fileName") or existing.fileName
            existing.newfileName = obj.get(
                "newfileName") or existing.newfileName
            existing.created_on = parse_datetime(
                obj.get("created_on")) or existing.created_on
            existing.status = obj.get("status") or existing.status
            existing.status_1 = safe_int(
                obj.get("status_1")) or existing.status_1
            existing.promo_type = obj.get("promo_type") or existing.promo_type
            existing.wms_dept = obj.get("wms_dept") or existing.wms_dept
            existing.buy_permission = safe_int(
                obj.get("buy_permission")) or existing.buy_permission
            existing.Location_Permission = safe_int(
                obj.get("Location_Permission")) or existing.Location_Permission
            existing.updatedOn = parse_datetime(
                obj.get("updatedOn")) or existing.updatedOn
            existing.updatedBy = safe_int(
                obj.get("updatedBy")) or existing.updatedBy
            existing.Del_Time_By_Vendor = safe_int(
                obj.get("Del_Time_By_Vendor")) or existing.Del_Time_By_Vendor
            existing.Grn_Make_Time = safe_int(
                obj.get("Grn_Make_Time")) or existing.Grn_Make_Time
            existing.wh_stock_days = safe_int(
                obj.get("wh_stock_days")) or existing.wh_stock_days

            try:
                db.session.add(existing)
                db.session.commit()
                updated += 1
            except Exception:
                current_app.logger.exception("Failed updating item %s", code)
                db.session.rollback()
                skipped += 1
        else:
            # create new (same as your code) ...
            new_item = Item(
                ext_id=safe_int(ext_id),
                itemCode=code,
                itemCodePrefix=obj.get("itemCodePrefix"),
                itemName=obj.get("itemName"),
                oldBarCode=obj.get("oldBarCode"),
                itemDesc=obj.get("itemDesc"),
                signage_desc=obj.get("signage_desc") or obj.get("signageDesc"),
                printDesc=obj.get("printDesc"),
                size=obj.get("size"),
                packing=obj.get("packing"),
                innerPacking=obj.get("innerPacking"),
                cartonPacking=obj.get("cartonPacking"),
                shadeName=obj.get("shadeName"),
                shadeCode=obj.get("shadeCode"),
                supplierName=obj.get("supplierName"),
                supplierCode=obj.get("supplierCode"),
                department=obj.get("department"),
                category=obj.get("category"),
                subCategory=obj.get("subCategory"),
                material=obj.get("material"),
                brand=obj.get("brand"),
                subClass=obj.get("subClass"),
                priceRange=obj.get("priceRange"),
                gstCategory=obj.get("gstCategory"),
                taxRate=safe_float(obj.get("taxRate")),
                powerPrice=obj.get("powerPrice"),
                activeInactive=obj.get("activeInactive"),
                launchMonth=obj.get("launchMonth"),
                basicRate=safe_float(obj.get("basicRate")),
                purchaseRate=safe_float(obj.get("purchaseRate")),
                saleRate=safe_float(obj.get("saleRate")),
                mrp=safe_float(obj.get("mrp")),
                expImpSur=obj.get("expImpSur"),
                itemType=obj.get("itemType"),
                hsn_code=str(obj.get("hsn_code")) if obj.get(
                    "hsn_code") is not None else None,
                CBM=obj.get("CBM"),
                STORE_FORMAT=obj.get("STORE_FORMAT"),
                fileName=obj.get("fileName"),
                newfileName=obj.get("newfileName"),
                created_on=parse_datetime(obj.get("created_on")),
                status=obj.get("status"),
                status_1=safe_int(obj.get("status_1")),
                promo_type=obj.get("promo_type"),
                wms_dept=obj.get("wms_dept"),
                buy_permission=safe_int(obj.get("buy_permission")),
                Location_Permission=safe_int(obj.get("Location_Permission")),
                updatedOn=parse_datetime(obj.get("updatedOn")),
                updatedBy=safe_int(obj.get("updatedBy")),
                Del_Time_By_Vendor=safe_int(obj.get("Del_Time_By_Vendor")),
                Grn_Make_Time=safe_int(obj.get("Grn_Make_Time")),
                wh_stock_days=safe_int(obj.get("wh_stock_days")),
            )
            try:
                db.session.add(new_item)
                db.session.commit()
                saved += 1
            except Exception:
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
    # ensure table exists before attempting to query
    ensure_items_table()

    fetch_all = request.args.get("all", "false").lower() == "true"
    q = request.args.get("q", "").strip()

    query = Item.query
    if q:
        like = f"%{q}%"
        query = query.filter(
            db.or_(Item.itemCode.ilike(like), Item.itemName.ilike(like)))

    query = query.order_by(Item.id.desc())

    if fetch_all:
        items = [i.to_dict() for i in query.all()]
        return jsonify({
            "status": "ok",
            "total": len(items),
            "items": items
        })
    else:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 50))
        pagination = query.paginate(
            page=page, per_page=per_page, error_out=False)
        items = [i.to_dict() for i in pagination.items]
        return jsonify({
            "status": "ok",
            "page": page, "per_page": per_page,
            "total": pagination.total, "pages": pagination.pages,
            "items": items
        })

# app/models.py
from . import db
from datetime import datetime,timezone
from sqlalchemy.dialects.mysql import JSON,DOUBLE
import json

class Item(db.Model):
    __tablename__ = "items"
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)  # local PK
    ext_id = db.Column(db.Integer, nullable=True)                      # maps "id" from external API
    item_code = db.Column(db.String(255), unique=True, nullable=False) # maps "itemCode"
    item_code_prefix = db.Column(db.String(50))
    item_name = db.Column(db.String(512))
    old_bar_code = db.Column(db.String(255))
    item_desc = db.Column(db.Text)
    signage_desc = db.Column(db.Text)
    print_desc = db.Column(db.Text)
    size = db.Column(db.String(100))
    packing = db.Column(db.String(50))
    inner_packing = db.Column(db.String(50))
    carton_packing = db.Column(db.String(50))
    shade_name = db.Column(db.String(255))
    shade_code = db.Column(db.String(255))
    supplier_name = db.Column(db.String(255))
    supplier_code = db.Column(db.String(100))
    department = db.Column(db.String(255))
    category = db.Column(db.String(255))
    sub_category = db.Column("subCategory", db.String(255))
    material = db.Column(db.String(255))
    brand = db.Column(db.String(255))
    sub_class = db.Column("subClass", db.String(255))
    price_range = db.Column(db.String(100))
    gst_category = db.Column(db.String(100))
    tax_rate = db.Column(db.Float)
    power_price = db.Column(db.String(100))
    active_inactive = db.Column(db.String(50))
    launch_month = db.Column(db.String(50))
    basic_rate = db.Column(db.Float)
    purchase_rate = db.Column(db.Float)
    sale_rate = db.Column(db.Float)
    mrp = db.Column(db.Float)
    exp_imp_sur = db.Column(db.String(100))
    item_type = db.Column("itemType", db.String(100))
    hsn_code = db.Column(db.String(50))
    cbm = db.Column("CBM", db.String(100), nullable=True)
    store_format = db.Column("STORE_FORMAT", db.String(255), nullable=True)
    file_name = db.Column(db.String(255), nullable=True)
    new_file_name = db.Column(db.String(255), nullable=True)
    created_on = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(50))
    status_1 = db.Column(db.Integer, nullable=True)
    promo_type = db.Column(db.String(255), nullable=True)
    wms_dept = db.Column(db.String(255), nullable=True)
    buy_permission = db.Column(db.Integer, nullable=True)
    location_permission = db.Column("Location_Permission", db.Integer, nullable=True)
    updated_on = db.Column(db.DateTime, nullable=True)
    updated_by = db.Column(db.Integer, nullable=True)
    del_time_by_vendor = db.Column(db.Integer, nullable=True)
    grn_make_time = db.Column(db.Integer, nullable=True)
    wh_stock_days = db.Column(db.Integer, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "ext_id": self.ext_id,
            "item_code": self.item_code,
            "item_name": self.item_name,
            "category": self.category,
            "mrp": self.mrp,
            "sale_rate": self.sale_rate,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class HBT_Master_Data(db.Model):
    __tablename__ = "hbt_master_data"
# Primary key from API
    id = db.Column(db.Integer, primary_key=True)  # from API

    # Date / Time fields
    process_date = db.Column(db.Date, nullable=True)
    process_time = db.Column(db.Time, nullable=True)
    open_date = db.Column(db.Date, nullable=True)
    uploaded_on = db.Column(db.DateTime, nullable=True)
    updatedOn = db.Column(db.DateTime, nullable=True)
    indent_date = db.Column(db.Date, nullable=True)
    First_Received_Date = db.Column(db.Date, nullable=True)
    Last_Received_Date = db.Column(db.Date, nullable=True)

    # String fields
    active_status = db.Column(db.String(255), nullable=True)
    Branch_Name = db.Column(db.String(255), nullable=True)
    Branch_Code = db.Column(db.Integer, nullable=True)      # changed to Integer
    Item_Code = db.Column(db.String(50), nullable=True)
    Local_Contribution_Rank = db.Column(db.String(50), nullable=True)
    Local_Contribution_Percentage = db.Column(db.String(50), nullable=True)
    Local_HBT_Class = db.Column(db.String(255), nullable=True)
    Global_Contribution_Rank = db.Column(db.String(50), nullable=True)
    Global_Contribution_Percentage = db.Column(db.String(50), nullable=True)
    State_Contribution_Percentage = db.Column(db.String(50), nullable=True)
    Global_HBT_Class = db.Column(db.String(255), nullable=True)
    State_Contribution_Rank = db.Column(db.String(50), nullable=True)
    State_HBT_Class = db.Column(db.String(255), nullable=True)
    Avg_Sales_Val_Per_Day = db.Column(db.String(50), nullable=True)
    Current_stk_days = db.Column(db.String(50), nullable=True)
    min_stk_days_qty = db.Column(db.String(50), nullable=True)
    max_stk_days_qty = db.Column(db.String(50), nullable=True)
    min_stock_days = db.Column(db.String(50), nullable=True)
    max_stock_days = db.Column(db.String(50), nullable=True)
    REMARKS = db.Column(db.String(255), nullable=True)
    MIN_AFTER_STOCk = db.Column(db.String(50), nullable=True)
    MAX_AFTER_STOCk = db.Column(db.String(50), nullable=True)
    MIN_SHORT_STK = db.Column(db.String(50), nullable=True)
    MAX_SHORT_STK = db.Column(db.String(50), nullable=True)
    reason = db.Column(db.String(255), nullable=True)
    indent_day = db.Column(db.String(50), nullable=True)
    indent_code = db.Column(db.String(50), nullable=True)
    wh_dispatch_date = db.Column(db.String(50), nullable=True)
    d_day = db.Column(db.String(50), nullable=True)
    store_reciving_date_hit_date = db.Column(db.String(50), nullable=True)
    r_day = db.Column(db.String(50), nullable=True)
    master_key = db.Column(db.String(255), nullable=True)
    Stock_Remarks = db.Column(db.String(255), nullable=True)
    trend_label = db.Column(db.String(255), nullable=True)
    Stock_Bucket = db.Column(db.String(50), nullable=True)
    Sales_Bucket = db.Column(db.String(50), nullable=True)
    Str_Stk_Sp_Value = db.Column(db.String(50), nullable=True)
    Tax_Per_Qty = db.Column(db.String(50), nullable=True)
    Mrgn_Per_Qty = db.Column(db.String(50), nullable=True)
    Ttl_Mrgn = db.Column(db.String(50), nullable=True)
    scheme_type = db.Column(db.String(255), nullable=True)
    scheme_group = db.Column(db.String(255), nullable=True)
    Store_Size = db.Column(db.String(100), nullable=True)

    # Integer fields
    open_days = db.Column(db.Integer, nullable=True)
    UnAssigned_Pend_DO_Qty = db.Column(db.Integer, nullable=True)
    DO_Pend_Qty = db.Column(db.Integer, nullable=True)
    Total_Transit_Qtys = db.Column(db.Integer, nullable=True)
    Site_Qtys = db.Column(db.Integer, nullable=True)
    Challan_Transit_Qtys = db.Column(db.Integer, nullable=True)
    DO_Transit_Qtys = db.Column(db.Integer, nullable=True)
    GIT_Transit_Qtys = db.Column(db.Integer, nullable=True)
    Total_Stock = db.Column(db.Integer, nullable=True)
    Total_Sale_Qty = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week1 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week2 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week3 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week4 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week5 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week6 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week7 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week8 = db.Column(db.Integer, nullable=True)
    Sale_Qty_Week9 = db.Column(db.Integer, nullable=True)
    first_3_week_qty = db.Column(db.Integer, nullable=True)
    second_3_week_qty = db.Column(db.Integer, nullable=True)
    third_3_week_qty = db.Column(db.Integer, nullable=True)
    userQty = db.Column(db.Integer, nullable=True)
    addon_qty = db.Column(db.Integer, nullable=True)
    updatedBy = db.Column(db.Integer, nullable=True)
    packing_days = db.Column(db.Integer, nullable=True)
    in_transit_days = db.Column(db.Integer, nullable=True)
    Range_Sold_Days_Last_63Days = db.Column(db.Integer, nullable=True)
    Range_Availability_Days_Last_63Days = db.Column(db.Integer, nullable=True)
    sum_non_bin = db.Column(db.Integer, nullable=True)
    sum_bin = db.Column(db.Integer, nullable=True)
    available_to_allocate = db.Column(db.Integer, nullable=True)
    short_fullfillment = db.Column(db.Integer, nullable=True)
    balance_stk = db.Column(db.Integer, nullable=True)
    free_to_allocate = db.Column(db.Integer, nullable=True)
    input_qty = db.Column(db.Integer, nullable=True)
    input_per = db.Column(db.Integer, nullable=True)
    allocate_status = db.Column(db.Integer, nullable=True)
    Updata_Data_Status = db.Column(db.Integer, nullable=True)
    recomm_1 = db.Column(db.Integer, nullable=True)
    recomm_2 = db.Column(db.Integer, nullable=True)
    minStkDaysQty_1 = db.Column(db.Integer, nullable=True)
    minStkDaysQty_2 = db.Column(db.Integer, nullable=True)
    Wh_Stk = db.Column(db.Integer, nullable=True)
    Base_Qty = db.Column(db.Integer, nullable=True)
    Sale_Avg = db.Column(db.Integer, nullable=True)
    Perc_Deduction = db.Column(db.Integer, nullable=True)
    Sub_Cat_Limit = db.Column(db.Integer, nullable=True)
    Sub_Cat_Limit_Flag = db.Column(db.Integer, nullable=True)
    Item_Stk_Limit = db.Column(db.Integer, nullable=True)
    mst_key = db.Column(db.Integer, nullable=True)
    percentage = db.Column(db.Integer, nullable=True)
    ten_user_qty = db.Column(db.Integer, nullable=True)
    userqty2 = db.Column(db.Integer, nullable=True)
    recommended_qty_3_status = db.Column(db.Integer, nullable=True)
    userQty_ba = db.Column(db.Integer, nullable=True)
    available_to_allocate_ba = db.Column(db.Integer, nullable=True)
    short_fullfillment_ba = db.Column(db.Integer, nullable=True)
    balance_stk_ba = db.Column(db.Integer, nullable=True)
    allocate_status_ba = db.Column(db.Integer, nullable=True)
    Stock_Days_Diff = db.Column(db.Integer, nullable=True)
    min_stock_days_tmp = db.Column(db.Integer, nullable=True)
    max_stock_days_tmp = db.Column(db.Integer, nullable=True)

    # Float/DOUBLE fields
    Total_Sale_Val = db.Column(DOUBLE, nullable=True)
    Avg_30_days_sale_qty = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week1 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week2 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week3 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week4 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week5 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week6 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week7 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week8 = db.Column(DOUBLE, nullable=True)
    Sale_Val_Week9 = db.Column(DOUBLE, nullable=True)
    first_3_week_val = db.Column(DOUBLE, nullable=True)
    second_3_week_val = db.Column(DOUBLE, nullable=True)
    third_3_week_val = db.Column(DOUBLE, nullable=True)
    Avg_Sales_Qty_Per_Day = db.Column(DOUBLE, nullable=True)
    rate_of_change = db.Column(DOUBLE, nullable=True)
    linear_forecast_week10 = db.Column(DOUBLE, nullable=True)
    linear_forecast_perday_average = db.Column(DOUBLE, nullable=True)
    blended_avg = db.Column(DOUBLE, nullable=True)

    # newly added textual fields from API
    remarks_1 = db.Column(db.Text, nullable=True)
    remarks_2 = db.Column(db.Text, nullable=True)

    # store the raw original payload (optional but useful)
    raw_data = db.Column(JSON, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class M99SchemeType(db.Model):
    __tablename__ = 'm99schemeType'
    id = db.Column(db.Integer, primary_key=True)
    schemeType = db.Column(db.String(255), nullable=False)

class M99SchmCampGrp(db.Model):
    __tablename__ = 'm99schmCampGrp'
    id = db.Column(db.Integer, primary_key=True)
    schmCampGrp = db.Column(db.String(255), nullable=False)
    schmTypeId = db.Column(db.Integer, nullable=False)

class BranchMaster(db.Model):
    __tablename__ = "branch_master"
    id = db.Column(db.Integer, primary_key=True, autoincrement=False) # from API
    groupId = db.Column(db.Integer)
    userId = db.Column(db.Integer)
    UserType = db.Column(db.String(50))
    state = db.Column(db.String(255))
    gstStateCode = db.Column(db.String(100))
    storeGrade = db.Column(db.String(50))
    grade = db.Column(db.Integer)
    branchCode = db.Column(db.Integer, unique=True, nullable=False)
    branchName = db.Column(db.String(255))
    branch_Phone_Number = db.Column(db.String(50))
    accntName = db.Column(db.String(255))
    accntUserCode = db.Column(db.String(100))
    wh_store_code = db.Column(db.String(100))
    taxRegion = db.Column(db.String(100))
    Gst_Number = db.Column(db.String(100))
    Gst_date = db.Column(db.Date)
    city = db.Column(db.String(255))
    pinCode = db.Column(db.Integer)
    Address = db.Column(db.Text)
    samo = db.Column(db.String(255))
    samo_Phone_Number = db.Column(db.String(50))
    aamo = db.Column(db.String(255))
    clsDate = db.Column(db.Date)
    status = db.Column(db.Integer)
    date_time = db.Column(db.DateTime)
    aamo_Phone_Number = db.Column(db.String(50))
    lpName = db.Column(db.String(255))
    mobileNo = db.Column(db.String(50))
    opnDate = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# class Scheme(db.Model):
#     __tablename__ = "schemes"

#     id = db.Column(db.Integer, primary_key=True)
#     itemCode = db.Column(db.String(255), nullable=False)
#     BranchCode = db.Column(db.String(255), nullable=False)
#     stock = db.Column(db.Integer)

#     oldschemeType = db.Column(db.String(255))
#     old_scheme_group = db.Column(db.String(255))

#     new_scheme_type = db.Column(db.Integer)
#     new_scheme_group = db.Column(db.Integer)

#     scheme_start_day = db.Column(db.Date)
#     scheme_end_day = db.Column(db.Date)
#     display_type = db.Column(db.String(255))

#     def __repr__(self):
#         return f"<Scheme id={self.id} itemCode={self.itemCode} Branch={self.BranchCode}>"

# class Scheme(db.Model):
#     __tablename__ = "schemes"
#     __table_args__ = (
#         db.UniqueConstraint("itemCode", "BranchCode", name="uix_item_branch"),
#     )

#     id = db.Column(db.Integer, primary_key=True)
#     itemCode = db.Column(db.String(255), nullable=False)
#     BranchCode = db.Column(db.String(255), nullable=False)
#     stock = db.Column(db.Integer)

#     oldschemeType = db.Column(db.String(255))
#     old_scheme_group = db.Column(db.String(255))

#     new_scheme_type = db.Column(db.Integer)
#     new_scheme_group = db.Column(db.Integer)

#     scheme_start_day = db.Column(db.Date)
#     scheme_end_day = db.Column(db.Date)
#     display_type = db.Column(db.String(255))

#     # timezone-aware DateTime columns (store UTC)
#     created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
#     modified_at = db.Column(db.DateTime(timezone=True), nullable=True, onupdate=lambda: datetime.now(timezone.utc))
#     dynamic_data = db.Column(JSON, nullable=True)

#     def __repr__(self):
#         return f"<Scheme id={self.id} itemCode={self.itemCode} Branch={self.BranchCode}>"


class Scheme(db.Model):
    __tablename__ = "schemes"
    __table_args__ = (
        db.UniqueConstraint("itemCode", "branchCode", name="uix_item_branch"),
    )

    id = db.Column(db.Integer, primary_key=True)

    # incoming item code (unchanged)
    itemCode = db.Column(db.String(255), nullable=False)
    # human readable item name
    item_name = db.Column("item_name", db.String(512), nullable=True)

    # Branch code stored as 'branchCode' in DB and as attribute branchCode in model
    branchCode = db.Column("branchCode", db.String(255), nullable=False)
    # human readable branch name
    branch_name = db.Column("branch_name", db.String(512), nullable=True)

    # basic metadata
    department = db.Column(db.String(255), nullable=True)
    category = db.Column(db.String(255), nullable=True)
    subcategory = db.Column(db.String(255), nullable=True)

    # Note: stock column removed as requested

    # sale numeric columns
    sale_qty = db.Column("sale_qty", db.Integer, nullable=True)
    sale_value = db.Column("sale_value", db.Float, nullable=True)

    # store store-stock related values (these are kept as separate "str" values)
    str_stk = db.Column("str_stk", db.Integer, nullable=True)
    str_stk_sp_value = db.Column("str_stk_sp_value", db.Float, nullable=True)

    # legacy/other scheme info
    oldschemeType = db.Column(db.String(255))
    old_scheme_group = db.Column(db.String(255))

    new_scheme_type = db.Column(db.Integer)
    new_scheme_group = db.Column(db.Integer)

    scheme_start_day = db.Column(db.Date)
    scheme_end_day = db.Column(db.Date)
    display_type = db.Column(db.String(255))

    # timezone-aware DateTime columns (store UTC)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    modified_at = db.Column(db.DateTime(timezone=True), nullable=True, onupdate=lambda: datetime.now(timezone.utc))
    dynamic_data = db.Column(JSON, nullable=True)

    def __repr__(self):
        return f"<Scheme id={self.id} itemCode={self.itemCode} branchCode={self.branchCode}>"  

class FtpFetchLog(db.Model):
    __tablename__ = "ftp_fetch_logs"
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(512), nullable=True)
    requested_date = db.Column(db.String(20), nullable=True)

    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime, nullable=True)

    fetched_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(32), nullable=False)
    message = db.Column(db.Text, nullable=True)
    rows_saved = db.Column(db.Integer, nullable=True)
    created_by = db.Column(db.String(128), nullable=True)
    extra = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return (
            f"<FtpFetchLog id={self.id}, "
            f"file={self.filename}, "
            f"status={self.status}, "
            f"start={self.start_time}, "
            f"end={self.end_time}>"
        )

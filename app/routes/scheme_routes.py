from flask import Blueprint, request, jsonify
from app import db
from app.models import Scheme
from datetime import datetime

scheme_bp = Blueprint('scheme_bp', __name__)

@scheme_bp.route('/save_scheme', methods=['POST'])
def save_scheme():
    data = request.get_json()
    
    item_code = data.get('itemCode')
    branch_code = data.get('BranchCode')
    stock = data.get('stock')
    old_scheme_type = data.get('oldschemeType')
    old_scheme_group = data.get('oldschemeGroup')
    new_scheme_type = data.get('newschemeType')
    new_scheme_group = data.get('newschemeGroup')
    scheme_start_day = data.get('schemestartday')
    scheme_end_day = data.get('schemeendday')
    display_type = data.get('Displaytype')

    if not all([item_code, branch_code, new_scheme_type, new_scheme_group, scheme_start_day, scheme_end_day, display_type]):
        return jsonify({'error': 'Missing required fields'}), 400

    try:
        scheme_start_day = datetime.strptime(scheme_start_day, '%Y-%m-%d').date()
        scheme_end_day = datetime.strptime(scheme_end_day, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date format. Please use YYYY-MM-DD'}), 400

    new_scheme = Scheme(
        itemCode=item_code,
        BranchCode=branch_code,
        stock=stock,
        oldschemeType=old_scheme_type,
        oldschemeGroup=old_scheme_group,
        newschemeType=new_scheme_type,
        newschemeGroup=new_scheme_group,
        schemestartday=scheme_start_day,
        schemeendday=scheme_end_day,
        Displaytype=display_type
    )

    try:
        db.session.add(new_scheme)
        db.session.commit()
        return jsonify({'message': 'Scheme saved successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

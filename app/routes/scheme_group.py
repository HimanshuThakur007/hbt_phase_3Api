from flask import Blueprint, jsonify
from app.models import M99SchmCampGrp

scheme_group_bp = Blueprint('scheme_group_bp', __name__)

@scheme_group_bp.route('/get-scheme-groups/<int:scheme_type_id>', methods=['GET'])
def get_scheme_groups_by_type(scheme_type_id):
    try:
        scheme_groups = M99SchmCampGrp.query.filter_by(schmTypeId=scheme_type_id).all()
        
        scheme_group_list = [
            {"value": s.id, "label": s.schmCampGrp} 
            for s in scheme_groups
        ]
        
        return jsonify({
            "status": "ok",
            "total": len(scheme_group_list),
            "data": scheme_group_list
        }), 200
        
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e),
            "total": 0,
            "data": []
        }), 500
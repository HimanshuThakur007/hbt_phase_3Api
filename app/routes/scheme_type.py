# app/routes/scheme_type.py
from flask import Blueprint, jsonify, current_app
from .. import db
from ..models import M99SchemeType

scheme_type_bp = Blueprint("scheme_type", __name__)

@scheme_type_bp.route("/get-scheme-types", methods=["GET"])
def get_scheme_types():
    try:
        scheme_types = M99SchemeType.query.all()

        scheme_type_list = [
            {"value": st.id, "label": st.schemeType}
            for st in scheme_types
        ]

        return jsonify({
            "status": "ok",
            "total": len(scheme_type_list),
            "data": scheme_type_list
        }), 200

    except Exception as e:
        current_app.logger.exception("Failed to fetch scheme types")
        return jsonify({"status": "error", "message": str(e)}), 500

@scheme_type_bp.route("/get-scheme-type/<int:id>", methods=["GET"])
def get_scheme_type(id):
    try:
        scheme_type = M99SchemeType.query.get(id)

        if scheme_type:
            return jsonify({
                "status": "ok",
                "data": {"value": scheme_type.id, "label": scheme_type.schemeType}
            }), 200
        else:
            return jsonify({"status": "error", "message": "Scheme type not found"}), 404

    except Exception as e:
        current_app.logger.exception(f"Failed to fetch scheme type with id {id}")
        return jsonify({"status": "error", "message": str(e)}), 500

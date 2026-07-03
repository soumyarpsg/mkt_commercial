"""Vendor master: CRUD, live search (code / name / phone / email),
Excel import & export."""
from flask import Blueprint, jsonify, render_template, request, send_file

from app import db
from app.models import Vendor
from app.utils import audit, excel_response_bytes, read_excel_rows

bp = Blueprint("vendors", __name__)

FIELDS = ["code", "name", "gst", "pan", "phone", "email", "address", "region", "category"]


@bp.route("/")
def page():
    return render_template("vendors.html")


@bp.route("/api/list")
def api_list():
    return jsonify({"data": [v.as_dict() for v in Vendor.query.order_by(Vendor.name).all()]})


@bp.route("/api/search")
def api_search():
    """Select2 feed: shows code, name, phone and email while typing."""
    term = (request.args.get("q") or "").strip()
    q = Vendor.query
    if term:
        like = f"%{term}%"
        q = q.filter(db.or_(Vendor.name.ilike(like), Vendor.code.ilike(like),
                            Vendor.phone.ilike(like), Vendor.email.ilike(like)))
    results = [{"id": v.id, "text": f"{v.code} — {v.name}",
                "code": v.code, "name": v.name, "phone": v.phone or "",
                "email": v.email or ""} for v in q.order_by(Vendor.name).limit(20)]
    return jsonify({"results": results})


@bp.route("/api/save", methods=["POST"])
@bp.route("/api/save/<int:vendor_id>", methods=["POST"])
def api_save(vendor_id=None):
    payload = request.get_json(force=True)
    v = db.get_or_404(Vendor, vendor_id) if vendor_id else Vendor()
    for f in FIELDS:
        setattr(v, f, (payload.get(f) or "").strip())
    if not v.code or not v.name:
        return jsonify({"error": "Vendor Code and Vendor Name are required."}), 400
    clash = Vendor.query.filter(Vendor.code == v.code, Vendor.id != (vendor_id or 0)).first()
    if clash:
        return jsonify({"error": f"Vendor code {v.code} already exists ({clash.name})."}), 400
    if not vendor_id:
        db.session.add(v)
    audit("Vendors", "Vendor added" if not vendor_id else "Vendor updated", f"{v.code} — {v.name}")
    db.session.commit()
    return jsonify({"ok": True, "id": v.id})


@bp.route("/api/<int:vendor_id>", methods=["DELETE"])
def api_delete(vendor_id):
    v = db.get_or_404(Vendor, vendor_id)
    audit("Vendors", "Vendor deleted", f"{v.code} — {v.name}")
    db.session.delete(v)
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/export")
def export_excel():
    headers = ["Vendor Code", "Vendor Name", "GST", "PAN", "Phone Number",
               "Email", "Address", "Region", "Category"]
    rows = [[v.code, v.name, v.gst, v.pan, v.phone, v.email, v.address,
             v.region, v.category] for v in Vendor.query.order_by(Vendor.name).all()]
    buf = excel_response_bytes("Vendors", headers, rows)
    return send_file(buf, as_attachment=True, download_name="Vendor_Master.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.route("/import", methods=["POST"])
def import_excel():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Choose an Excel file to import."}), 400
    created = updated = 0
    alias = {"vendor_code": "code", "vendor_name": "name", "phone_number": "phone"}
    for row in read_excel_rows(file):
        data = {alias.get(k, k): ("" if v is None else str(v).strip()) for k, v in row.items()}
        code = data.get("code")
        if not code:
            continue
        v = Vendor.query.filter_by(code=code).first()
        if v:
            updated += 1
        else:
            v = Vendor(code=code)
            db.session.add(v)
            created += 1
        for f in FIELDS[1:]:
            if data.get(f):
                setattr(v, f, data[f])
        if not v.name:
            v.name = code
    audit("Vendors", "Vendor Excel import", f"{created} added, {updated} updated")
    db.session.commit()
    return jsonify({"ok": True, "created": created, "updated": updated})

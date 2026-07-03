"""Rate card management: CRUD, Excel import/export, and the lowest / second
lowest / third lowest vendor comparison used during commercial approval."""
from flask import Blueprint, jsonify, render_template, request, send_file

from app import db
from app.models import RateCard, Vendor
from app.utils import (audit, excel_response_bytes, fmt_date, parse_date,
                       read_excel_rows)

bp = Blueprint("ratecards", __name__)


def serialize(r: RateCard):
    return {"id": r.id, "material_name": r.material_name, "element": r.element or "",
            "vendor_id": r.vendor_id, "vendor_name": r.vendor.name if r.vendor else "",
            "vendor_code": r.vendor.code if r.vendor else "", "unit": r.unit or "",
            "rate": r.rate or 0, "lowest_rate": r.lowest_rate or 0,
            "effective_date": fmt_date(r.effective_date),
            "expiry_date": fmt_date(r.expiry_date), "region": r.region or ""}


@bp.route("/")
def page():
    return render_template("ratecards.html")


@bp.route("/api/list")
def api_list():
    return jsonify({"data": [serialize(r) for r in
                             RateCard.query.order_by(RateCard.material_name).all()]})


@bp.route("/api/save", methods=["POST"])
@bp.route("/api/save/<int:rc_id>", methods=["POST"])
def api_save(rc_id=None):
    p = request.get_json(force=True)
    r = db.get_or_404(RateCard, rc_id) if rc_id else RateCard()
    r.material_name = (p.get("material_name") or "").strip()
    if not r.material_name:
        return jsonify({"error": "Material Name is required."}), 400
    r.element = (p.get("element") or "").strip()
    r.vendor_id = int(p["vendor_id"]) if p.get("vendor_id") else None
    r.unit = (p.get("unit") or "").strip()
    r.rate = float(p.get("rate") or 0)
    r.lowest_rate = float(p.get("lowest_rate") or 0)
    r.effective_date = parse_date(p.get("effective_date"))
    r.expiry_date = parse_date(p.get("expiry_date"))
    r.region = (p.get("region") or "").strip()
    if not rc_id:
        db.session.add(r)
    audit("Rate Cards", "Rate added" if not rc_id else "Rate updated",
          f"{r.material_name} / {r.element}")
    db.session.commit()
    return jsonify({"ok": True, "id": r.id})


@bp.route("/api/<int:rc_id>", methods=["DELETE"])
def api_delete(rc_id):
    r = db.get_or_404(RateCard, rc_id)
    audit("Rate Cards", "Rate deleted", f"{r.material_name} / {r.element}")
    db.session.delete(r)
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/api/compare")
def api_compare():
    """Given a material (and optional element/region), return the three
    lowest vendors, plus the selected vendor's rank if provided."""
    material = (request.args.get("material") or "").strip()
    element = (request.args.get("element") or "").strip()
    region = (request.args.get("region") or "").strip()
    vendor_id = request.args.get("vendor_id", type=int)
    if not material:
        return jsonify({"rows": []})
    q = RateCard.query.filter(RateCard.material_name.ilike(material))
    if element:
        q = q.filter(db.or_(RateCard.element.ilike(element), RateCard.element == "",
                            RateCard.element.is_(None)))
    if region:
        q = q.filter(db.or_(RateCard.region == region, RateCard.region == "",
                            RateCard.region.is_(None)))
    rows = sorted(q.all(), key=lambda r: r.rate or 0)
    ranked = [{"rank": i + 1, "vendor_id": r.vendor_id,
               "vendor_name": r.vendor.name if r.vendor else "—",
               "vendor_code": r.vendor.code if r.vendor else "",
               "rate": r.rate or 0, "unit": r.unit or ""}
              for i, r in enumerate(rows)]
    selected = next((x for x in ranked if vendor_id and x["vendor_id"] == vendor_id), None)
    return jsonify({"rows": ranked[:3], "selected": selected,
                    "lowest_rate": ranked[0]["rate"] if ranked else 0,
                    "higher_than_lowest": bool(selected and ranked and
                                               selected["rate"] > ranked[0]["rate"])})


@bp.route("/api/material-rate")
def material_rate():
    """Auto-fill helper: default rate for a material + vendor."""
    material = (request.args.get("material") or "").strip()
    vendor_id = request.args.get("vendor_id", type=int)
    q = RateCard.query.filter(RateCard.material_name.ilike(material))
    lowest = min((r.rate or 0 for r in q.all()), default=0)
    rate = 0
    if vendor_id:
        rc = q.filter(RateCard.vendor_id == vendor_id).first()
        rate = rc.rate if rc else 0
    return jsonify({"rate": rate, "lowest_rate": lowest})


@bp.route("/export")
def export_excel():
    headers = ["Material Name", "Element", "Vendor Name", "Vendor Code", "Unit",
               "Rate", "Lowest Rate", "Effective Date", "Expiry Date", "Region"]
    rows = [[r.material_name, r.element, r.vendor.name if r.vendor else "",
             r.vendor.code if r.vendor else "", r.unit, r.rate, r.lowest_rate,
             fmt_date(r.effective_date), fmt_date(r.expiry_date), r.region]
            for r in RateCard.query.order_by(RateCard.material_name).all()]
    buf = excel_response_bytes("Rate Cards", headers, rows)
    return send_file(buf, as_attachment=True, download_name="Rate_Card_Master.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.route("/import", methods=["POST"])
def import_excel():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Choose an Excel file to import."}), 400
    created = skipped = 0
    for row in read_excel_rows(file):
        material = str(row.get("material_name") or "").strip()
        if not material:
            skipped += 1
            continue
        vendor = None
        code = str(row.get("vendor_code") or "").strip()
        name = str(row.get("vendor_name") or "").strip()
        if code:
            vendor = Vendor.query.filter_by(code=code).first()
        if not vendor and name:
            vendor = Vendor.query.filter(Vendor.name.ilike(name)).first()
        db.session.add(RateCard(
            material_name=material,
            element=str(row.get("element") or "").strip(),
            vendor_id=vendor.id if vendor else None,
            unit=str(row.get("unit") or "").strip(),
            rate=float(row.get("rate") or 0),
            lowest_rate=float(row.get("lowest_rate") or 0),
            effective_date=parse_date(row.get("effective_date")),
            expiry_date=parse_date(row.get("expiry_date")),
            region=str(row.get("region") or "").strip()))
        created += 1
    audit("Rate Cards", "Rate card Excel import", f"{created} added, {skipped} skipped")
    db.session.commit()
    return jsonify({"ok": True, "created": created, "skipped": skipped})

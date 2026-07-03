"""Master data: Regions, Stores, Departments, Categories, Units, Material
Categories, Activity Types, Campaigns, Elements and the Material master.
Also serves the searchable-dropdown (Select2) feeds used across the app."""
from flask import Blueprint, jsonify, render_template, request, send_file

from app import db
from app.models import (ActivityType, Campaign, Category, Department, Element,
                        Material, MaterialCategory, Region, Store, Unit)
from app.utils import audit, excel_response_bytes, read_excel_rows

bp = Blueprint("masters", __name__)

SIMPLE = {"regions": (Region, "Region"), "departments": (Department, "Department"),
          "categories": (Category, "Category"), "units": (Unit, "Unit"),
          "material-categories": (MaterialCategory, "Material Category"),
          "activity-types": (ActivityType, "Activity Type"),
          "campaigns": (Campaign, "Campaign"), "elements": (Element, "Element")}

PAPER_SIZES = ["A0", "A1", "A2", "A3", "A4", "A5", "12x18 in", "13x19 in",
               "18x24 in", "24x36 in", "3x2 ft", "4x3 ft", "6x3 ft", "6x4 ft",
               "8x4 ft", "10x5 ft", "12x6 ft", "20x10 ft", "Custom"]
GSM_VALUES = ["80", "100", "130", "150", "170", "200", "250", "300", "350",
              "Flex 280", "Flex 340", "Vinyl 3M", "Vinyl AVERY", "Sunboard 3mm",
              "Sunboard 5mm", "Foam 5mm"]


@bp.route("/")
def page():
    return render_template("masters.html")


@bp.route("/materials")
def materials_page():
    return render_template("materials.html")


# ----------------------------------------------------- simple name masters
@bp.route("/api/<kind>/list")
def simple_list(kind):
    model, _ = SIMPLE.get(kind, (None, None))
    if model is Region:
        return jsonify({"data": [{"id": r.id, "name": r.name,
                                  "stores": len(r.stores)} for r in
                                 Region.query.order_by(Region.name).all()]})
    if not model:
        return jsonify({"error": "Unknown master."}), 404
    return jsonify({"data": [{"id": m.id, "name": m.name} for m in
                             model.query.order_by(model.name).all()]})


@bp.route("/api/<kind>/save", methods=["POST"])
@bp.route("/api/<kind>/save/<int:item_id>", methods=["POST"])
def simple_save(kind, item_id=None):
    model, label = SIMPLE.get(kind, (None, None))
    if not model:
        return jsonify({"error": "Unknown master."}), 404
    name = (request.get_json(force=True).get("name") or "").strip()
    if not name:
        return jsonify({"error": f"{label} name is required."}), 400
    clash = model.query.filter(model.name.ilike(name), model.id != (item_id or 0)).first()
    if clash:
        return jsonify({"error": f"{label} '{name}' already exists."}), 400
    item = db.get_or_404(model, item_id) if item_id else model()
    item.name = name
    if not item_id:
        db.session.add(item)
    audit("Masters", f"{label} {'updated' if item_id else 'added'}", name)
    db.session.commit()
    return jsonify({"ok": True, "id": item.id})


@bp.route("/api/<kind>/<int:item_id>", methods=["DELETE"])
def simple_delete(kind, item_id):
    model, label = SIMPLE.get(kind, (None, None))
    if not model:
        return jsonify({"error": "Unknown master."}), 404
    item = db.get_or_404(model, item_id)
    audit("Masters", f"{label} deleted", item.name)
    db.session.delete(item)
    db.session.commit()
    return jsonify({"ok": True})


# ------------------------------------------------------------------ stores
@bp.route("/api/stores/list")
def stores_list():
    return jsonify({"data": [{"id": s.id, "name": s.name, "code": s.code or "",
                              "city": s.city or "",
                              "region": s.region.name if s.region else "",
                              "region_id": s.region_id}
                             for s in Store.query.order_by(Store.name).all()]})


@bp.route("/api/stores/save", methods=["POST"])
@bp.route("/api/stores/save/<int:store_id>", methods=["POST"])
def stores_save(store_id=None):
    p = request.get_json(force=True)
    s = db.get_or_404(Store, store_id) if store_id else Store()
    s.name = (p.get("name") or "").strip()
    if not s.name:
        return jsonify({"error": "Store name is required."}), 400
    s.code = (p.get("code") or "").strip()
    s.city = (p.get("city") or "").strip()
    s.region_id = int(p["region_id"]) if p.get("region_id") else None
    if not store_id:
        db.session.add(s)
    audit("Masters", f"Store {'updated' if store_id else 'added'}", s.name)
    db.session.commit()
    return jsonify({"ok": True, "id": s.id})


@bp.route("/api/stores/<int:store_id>", methods=["DELETE"])
def stores_delete(store_id):
    s = db.get_or_404(Store, store_id)
    audit("Masters", "Store deleted", s.name)
    db.session.delete(s)
    db.session.commit()
    return jsonify({"ok": True})


# --------------------------------------------------------- material master
@bp.route("/api/materials/list")
def materials_list():
    return jsonify({"data": [{"id": m.id, "name": m.name, "category": m.category or "",
                              "default_unit": m.default_unit or ""}
                             for m in Material.query.order_by(Material.name).all()]})


@bp.route("/api/materials/save", methods=["POST"])
@bp.route("/api/materials/save/<int:mat_id>", methods=["POST"])
def materials_save(mat_id=None):
    p = request.get_json(force=True)
    m = db.get_or_404(Material, mat_id) if mat_id else Material()
    m.name = (p.get("name") or "").strip()
    if not m.name:
        return jsonify({"error": "Material name is required."}), 400
    m.category = (p.get("category") or "").strip()
    m.default_unit = (p.get("default_unit") or "").strip()
    if not mat_id:
        db.session.add(m)
    audit("Materials", f"Material {'updated' if mat_id else 'added'}", m.name)
    db.session.commit()
    return jsonify({"ok": True, "id": m.id})


@bp.route("/api/materials/<int:mat_id>", methods=["DELETE"])
def materials_delete(mat_id):
    m = db.get_or_404(Material, mat_id)
    audit("Materials", "Material deleted", m.name)
    db.session.delete(m)
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/materials/export")
def materials_export():
    rows = [[m.name, m.category, m.default_unit]
            for m in Material.query.order_by(Material.name).all()]
    buf = excel_response_bytes("Materials", ["Material Name", "Category", "Default Unit"], rows)
    return send_file(buf, as_attachment=True, download_name="Material_Master.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.route("/materials/import", methods=["POST"])
def materials_import():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Choose an Excel file to import."}), 400
    created = 0
    for row in read_excel_rows(file):
        name = str(row.get("material_name") or row.get("name") or "").strip()
        if not name or Material.query.filter(Material.name.ilike(name)).first():
            continue
        db.session.add(Material(name=name,
                                category=str(row.get("category") or "").strip(),
                                default_unit=str(row.get("default_unit") or "").strip()))
        created += 1
    audit("Materials", "Material Excel import", f"{created} added")
    db.session.commit()
    return jsonify({"ok": True, "created": created})


# ---------------------------------------------------- select2 option feeds
@bp.route("/api/options")
def options():
    """All dropdown data for forms, in one call (keeps forms fast)."""
    term_maps = {
        "regions": [r.name for r in Region.query.order_by(Region.name)],
        "departments": [d.name for d in Department.query.order_by(Department.name)],
        "categories": [c.name for c in Category.query.order_by(Category.name)],
        "units": [u.name for u in Unit.query.order_by(Unit.name)],
        "material_categories": [c.name for c in MaterialCategory.query.order_by(MaterialCategory.name)],
        "activity_types": [t.name for t in ActivityType.query.order_by(ActivityType.name)],
        "campaigns": [c.name for c in Campaign.query.order_by(Campaign.name)],
        "elements": [e.name for e in Element.query.order_by(Element.name)],
        "materials": [m.name for m in Material.query.order_by(Material.name)],
        "paper_sizes": PAPER_SIZES,
        "gsm_values": GSM_VALUES,
    }
    term_maps["stores"] = [{"name": s.name, "region": s.region.name if s.region else ""}
                           for s in Store.query.order_by(Store.name)]
    return jsonify(term_maps)

"""Activity module: list, create/edit, workflow, materials, BAQ generator,
proof-of-work uploads, comments, duplicate, cancel & reschedule."""
import os
import uuid
from datetime import date, datetime

from flask import (Blueprint, current_app, jsonify, render_template, request,
                   send_file)
from werkzeug.utils import secure_filename

from app import db
from app.models import (Activity, ActivityMaterial, Attachment, Comment,
                        Vendor, WorkflowStage, WORKFLOW_STAGES)
from app.utils import (audit, excel_response_bytes, fmt_date, fmt_datetime,
                       parse_date)

bp = Blueprint("activities", __name__)

UPLOAD_KIND_DIRS = {"artwork": "artwork", "po": "documents", "reference": "documents",
                    "document": "documents", "excel": "documents", "proof": "proofs"}


def next_activity_id():
    year = date.today().year
    prefix = f"MKT-{year}-"
    last = (Activity.query.filter(Activity.activity_id.like(prefix + "%"))
            .order_by(Activity.activity_id.desc()).first())
    seq = int(last.activity_id.split("-")[-1]) + 1 if last else 1
    return f"{prefix}{seq:06d}"


def build_stages(activity):
    for i, name in enumerate(WORKFLOW_STAGES):
        db.session.add(WorkflowStage(activity=activity, stage_name=name, position=i))


def apply_form(activity, form):
    activity.name = form.get("name", "").strip()
    activity.campaign = form.get("campaign", "").strip()
    activity.activity_type = form.get("activity_type", "").strip()
    activity.department = form.get("department", "").strip()
    activity.region = form.get("region", "").strip()
    activity.store = form.get("store", "").strip()
    activity.category = form.get("category", "").strip()
    activity.priority = form.get("priority", "Medium")
    activity.budget = float(form.get("budget") or 0)
    activity.posting_date = parse_date(form.get("posting_date"))
    activity.required_date = parse_date(form.get("required_date"))
    activity.execution_date = parse_date(form.get("execution_date"))
    activity.tat = (form.get("tat") or "").strip()  # manual entry, never calculated
    activity.remarks = form.get("remarks", "").strip()
    activity.quotation_type = form.get("quotation_type", "overall")


def apply_materials(activity, payload):
    activity.materials.clear()
    for row in payload:
        if not (row.get("material_name") or "").strip():
            continue
        activity.materials.append(ActivityMaterial(
            material_name=row.get("material_name", "").strip(),
            element=(row.get("element") or "").strip(),
            length=float(row.get("length") or 0) or None,
            height=float(row.get("height") or 0) or None,
            width=float(row.get("width") or 0) or None,
            unit=(row.get("unit") or "").strip(),
            quantity=float(row.get("quantity") or 1),
            paper_size=(row.get("paper_size") or "").strip(),
            paper_gsm=(row.get("paper_gsm") or "").strip(),
            vendor_id=int(row["vendor_id"]) if row.get("vendor_id") else None,
            rate=float(row.get("rate") or 0),
            lowest_rate=float(row.get("lowest_rate") or 0),
            approved_rate=float(row.get("approved_rate") or 0),
            remarks=(row.get("remarks") or "").strip(),
        ))


def save_uploads(activity, files, kind):
    saved = []
    subdir = UPLOAD_KIND_DIRS.get(kind, "documents")
    for f in files:
        if not f or not f.filename:
            continue
        safe = secure_filename(f.filename)
        stored = f"uploads/{subdir}/{uuid.uuid4().hex[:8]}_{safe}"
        f.save(os.path.join(current_app.static_folder, stored))
        att = Attachment(activity=activity, kind=kind, filename=safe, stored_path=stored)
        db.session.add(att)
        saved.append(safe)
    return saved


def serialize(a: Activity):
    return {
        "id": a.id, "activity_id": a.activity_id, "name": a.name,
        "campaign": a.campaign or "", "activity_type": a.activity_type or "",
        "department": a.department or "", "region": a.region or "",
        "store": a.store or "", "category": a.category or "",
        "priority": a.priority, "budget": a.budget or 0,
        "posting_date": fmt_date(a.posting_date),
        "required_date": fmt_date(a.required_date),
        "execution_date": fmt_date(a.execution_date),
        "tat": a.tat or "", "status": a.status, "is_draft": a.is_draft,
        "stage": a.current_stage or "",
        "vendor_names": ", ".join(a.vendor_names),
        "vendor_codes": ", ".join(a.vendor_codes),
        "l1_vendor": a.l1_vendor or "",
        "approved_vendor": a.approved_vendor.name if a.approved_vendor else "",
        "approved_rate": a.approved_total, "lowest_rate": a.lowest_total,
        "difference": a.rate_difference, "savings": a.savings,
    }


# ------------------------------------------------------------------ pages
@bp.route("/")
def list_page():
    return render_template("activities/list.html")


@bp.route("/new")
def new_page():
    return render_template("activities/form.html", activity=None)


@bp.route("/<int:activity_id>/edit")
def edit_page(activity_id):
    a = db.get_or_404(Activity, activity_id)
    return render_template("activities/form.html", activity=a)


@bp.route("/<int:activity_id>")
def view_page(activity_id):
    a = db.get_or_404(Activity, activity_id)
    return render_template("activities/view.html", a=a)


@bp.route("/calendar")
def calendar_page():
    return render_template("calendar.html")


# -------------------------------------------------------------------- api
@bp.route("/api/list")
def api_list():
    q = Activity.query
    f = request.args
    if f.get("region"):
        q = q.filter(Activity.region == f["region"])
    if f.get("store"):
        q = q.filter(Activity.store == f["store"])
    if f.get("category"):
        q = q.filter(Activity.category == f["category"])
    if f.get("status"):
        q = q.filter(Activity.status == f["status"])
    if f.get("vendor_id"):
        q = q.join(ActivityMaterial).filter(ActivityMaterial.vendor_id == int(f["vendor_id"]))
    if f.get("material"):
        q = q.join(ActivityMaterial).filter(ActivityMaterial.material_name.ilike(f"%{f['material']}%"))
    d1, d2 = parse_date(f.get("date_from")), parse_date(f.get("date_to"))
    if d1:
        q = q.filter(Activity.required_date >= d1)
    if d2:
        q = q.filter(Activity.required_date <= d2)
    rows = [serialize(a) for a in q.order_by(Activity.created_at.desc()).all()]
    return jsonify({"data": rows})


@bp.route("/api/check-duplicate")
def check_duplicate():
    """Duplicate activity detection: same name + store + required date."""
    name = (request.args.get("name") or "").strip()
    store = (request.args.get("store") or "").strip()
    req = parse_date(request.args.get("required_date"))
    exclude = request.args.get("exclude", type=int)
    if not name:
        return jsonify({"duplicate": False})
    q = Activity.query.filter(Activity.name.ilike(name))
    if store:
        q = q.filter(Activity.store == store)
    if req:
        q = q.filter(Activity.required_date == req)
    if exclude:
        q = q.filter(Activity.id != exclude)
    hit = q.first()
    return jsonify({"duplicate": bool(hit),
                    "match": hit.activity_id if hit else None})


@bp.route("/api/save", methods=["POST"])
@bp.route("/api/save/<int:activity_id>", methods=["POST"])
def api_save(activity_id=None):
    form = request.form
    is_draft = form.get("mode") == "draft"
    creating = activity_id is None

    if creating:
        a = Activity(activity_id=next_activity_id())
        db.session.add(a)
        build_stages(a)
    else:
        a = db.get_or_404(Activity, activity_id)

    apply_form(a, form)
    if not a.name:
        return jsonify({"error": "Activity Name is required."}), 400

    a.is_draft = is_draft
    if is_draft:
        a.status = "Draft"
    elif a.status in ("Draft", None, ""):
        a.status = "Pending"

    import json
    apply_materials(a, json.loads(form.get("materials") or "[]"))

    for kind in UPLOAD_KIND_DIRS:
        files = request.files.getlist(f"files_{kind}")
        if files:
            save_uploads(a, files, kind)

    audit(a.activity_id, "Activity created" if creating else "Activity updated",
          f"{a.name} ({'Draft' if is_draft else a.status})")
    db.session.commit()
    return jsonify({"ok": True, "id": a.id, "activity_id": a.activity_id})


@bp.route("/api/<int:activity_id>", methods=["GET"])
def api_get(activity_id):
    a = db.get_or_404(Activity, activity_id)
    data = serialize(a)
    data["remarks"] = a.remarks or ""
    data["quotation_type"] = a.quotation_type
    data["materials"] = [{
        "material_name": m.material_name, "element": m.element, "length": m.length,
        "height": m.height, "width": m.width, "unit": m.unit, "quantity": m.quantity,
        "paper_size": m.paper_size, "paper_gsm": m.paper_gsm,
        "vendor_id": m.vendor_id, "vendor_name": m.vendor.name if m.vendor else "",
        "rate": m.rate, "lowest_rate": m.lowest_rate, "approved_rate": m.approved_rate,
        "remarks": m.remarks} for m in a.materials]
    return jsonify(data)


@bp.route("/api/<int:activity_id>", methods=["DELETE"])
def api_delete(activity_id):
    a = db.get_or_404(Activity, activity_id)
    audit(a.activity_id, "Activity deleted", a.name)
    db.session.delete(a)
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/api/<int:activity_id>/duplicate", methods=["POST"])
def api_duplicate(activity_id):
    src = db.get_or_404(Activity, activity_id)
    a = Activity(activity_id=next_activity_id(), name=src.name + " (Copy)",
                 campaign=src.campaign, activity_type=src.activity_type,
                 department=src.department, region=src.region, store=src.store,
                 category=src.category, priority=src.priority, budget=src.budget,
                 posting_date=date.today(), required_date=src.required_date,
                 tat=src.tat, remarks=src.remarks, status="Pending",
                 quotation_type=src.quotation_type)
    db.session.add(a)
    build_stages(a)
    for m in src.materials:
        a.materials.append(ActivityMaterial(
            material_name=m.material_name, element=m.element, length=m.length,
            height=m.height, width=m.width, unit=m.unit, quantity=m.quantity,
            paper_size=m.paper_size, paper_gsm=m.paper_gsm, vendor_id=m.vendor_id,
            rate=m.rate, lowest_rate=m.lowest_rate, approved_rate=m.approved_rate,
            remarks=m.remarks))
    audit(a.activity_id, "Activity duplicated", f"Copied from {src.activity_id}")
    db.session.commit()
    return jsonify({"ok": True, "id": a.id, "activity_id": a.activity_id})


# --------------------------------------------------------------- workflow
@bp.route("/api/<int:activity_id>/stage/<int:stage_id>/complete", methods=["POST"])
def stage_complete(activity_id, stage_id):
    a = db.get_or_404(Activity, activity_id)
    stage = db.get_or_404(WorkflowStage, stage_id)
    payload = request.get_json(silent=True) or {}
    stage.status = "Completed"
    stage.completed_at = datetime.now()
    stage.remarks = (payload.get("remarks") or "").strip()
    if stage.stage_name == "Closed":
        a.status = "Completed"
        if not a.execution_date:
            a.execution_date = date.today()
    elif a.status in ("Pending", "Rescheduled"):
        a.status = "In Progress"
    audit(a.activity_id, f"Stage completed: {stage.stage_name}", stage.remarks)
    db.session.commit()
    return jsonify({"ok": True, "completed_at": fmt_datetime(stage.completed_at),
                    "status": a.status})


@bp.route("/api/<int:activity_id>/stage/<int:stage_id>/undo", methods=["POST"])
def stage_undo(activity_id, stage_id):
    a = db.get_or_404(Activity, activity_id)
    stage = db.get_or_404(WorkflowStage, stage_id)
    stage.status = "Pending"
    stage.completed_at = None
    if stage.stage_name == "Closed" and a.status == "Completed":
        a.status = "In Progress"
    audit(a.activity_id, f"Stage undone: {stage.stage_name}")
    db.session.commit()
    return jsonify({"ok": True, "status": a.status})


@bp.route("/api/<int:activity_id>/cancel", methods=["POST"])
def cancel(activity_id):
    a = db.get_or_404(Activity, activity_id)
    payload = request.get_json(silent=True) or {}
    a.status = "Cancelled"
    audit(a.activity_id, "Activity cancelled", payload.get("remarks", ""))
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/api/<int:activity_id>/reschedule", methods=["POST"])
def reschedule(activity_id):
    a = db.get_or_404(Activity, activity_id)
    payload = request.get_json(silent=True) or {}
    new_date = parse_date(payload.get("required_date"))
    if not new_date:
        return jsonify({"error": "A valid new required date (DD-MM-YYYY) is needed."}), 400
    old = fmt_date(a.required_date)
    a.required_date = new_date
    a.status = "Rescheduled"
    audit(a.activity_id, "Activity rescheduled",
          f"{old} → {fmt_date(new_date)}. {payload.get('remarks', '')}")
    db.session.commit()
    return jsonify({"ok": True, "required_date": fmt_date(new_date)})


@bp.route("/api/<int:activity_id>/timeline")
def timeline(activity_id):
    a = db.get_or_404(Activity, activity_id)
    return jsonify([{
        "id": s.id, "stage": s.stage_name, "status": s.status,
        "completed_at": fmt_datetime(s.completed_at), "remarks": s.remarks or ""}
        for s in a.stages])


# --------------------------------------------------------------- comments
@bp.route("/api/<int:activity_id>/comments", methods=["GET", "POST"])
def comments(activity_id):
    a = db.get_or_404(Activity, activity_id)
    if request.method == "POST":
        payload = request.get_json(force=True)
        text = (payload.get("text") or "").strip()
        if not text:
            return jsonify({"error": "Comment text is required."}), 400
        c = Comment(activity=a, text=text)
        db.session.add(c)
        audit(a.activity_id, "Comment added", text[:120])
        db.session.commit()
    return jsonify([{"id": c.id, "text": c.text, "created_at": fmt_datetime(c.created_at)}
                    for c in a.comments])


# ----------------------------------------------------------------- proofs
@bp.route("/api/<int:activity_id>/proofs", methods=["POST"])
def upload_proofs(activity_id):
    a = db.get_or_404(Activity, activity_id)
    kind = request.form.get("kind", "proof")
    saved = save_uploads(a, request.files.getlist("files"), kind)
    if not saved:
        return jsonify({"error": "No files received."}), 400
    proof_stage = next((s for s in a.stages if s.stage_name == "Proof Uploaded"), None)
    if kind == "proof" and proof_stage and proof_stage.status != "Completed":
        proof_stage.status = "Completed"
        proof_stage.completed_at = datetime.now()
        proof_stage.remarks = "Auto-completed on proof upload"
    audit(a.activity_id, "Proof of work uploaded", ", ".join(saved))
    db.session.commit()
    return jsonify({"ok": True, "saved": saved})


@bp.route("/api/attachment/<int:att_id>", methods=["DELETE"])
def delete_attachment(att_id):
    att = db.get_or_404(Attachment, att_id)
    try:
        os.remove(os.path.join(current_app.static_folder, att.stored_path))
    except OSError:
        pass
    audit(att.activity.activity_id if att.activity else "-", "Attachment deleted", att.filename)
    db.session.delete(att)
    db.session.commit()
    return jsonify({"ok": True})


# ------------------------------------------------------------------- BAQ
@bp.route("/<int:activity_id>/baq")
def download_baq(activity_id):
    a = db.get_or_404(Activity, activity_id)
    headers = ["Activity Name", "Activity ID", "Required Date", "Region", "Store",
               "Vendor", "Material Name", "Element", "Paper Size", "Paper GSM",
               "Length", "Height", "Unit", "Quantity", "Remarks"]
    rows = [[a.name, a.activity_id, fmt_date(a.required_date), a.region, a.store,
             m.vendor.name if m.vendor else "", m.material_name, m.element,
             m.paper_size, m.paper_gsm, m.length, m.height, m.unit, m.quantity,
             m.remarks] for m in a.materials] or [[a.name, a.activity_id,
             fmt_date(a.required_date), a.region, a.store, "", "", "", "", "",
             "", "", "", "", a.remarks]]
    buf = excel_response_bytes("BAQ", headers, rows)
    safe_name = "".join(c for c in a.name if c.isalnum() or c in " -_").strip().replace(" ", "")
    fname = f"{safe_name}_Quotation_{fmt_date(a.required_date) or 'TBD'}.xlsx"
    audit(a.activity_id, "BAQ downloaded", fname)
    db.session.commit()
    return send_file(buf, as_attachment=True, download_name=fname,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ------------------------------------------------------- printable summary
@bp.route("/<int:activity_id>/print")
def print_summary(activity_id):
    a = db.get_or_404(Activity, activity_id)
    return render_template("activities/print.html", a=a, today=fmt_date(date.today()))

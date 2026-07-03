"""Dashboard: KPI cards, charts, calendar, sticky notes, quick search."""
from collections import OrderedDict
from datetime import date, timedelta

from flask import Blueprint, jsonify, render_template, request
from sqlalchemy import func

from app import db
from app.models import (Activity, ActivityMaterial, Attachment, Material,
                        RateCard, StickyNote, Vendor, WorkflowStage)
from app.utils import audit, fmt_date, fmt_datetime

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def home():
    return render_template("dashboard.html")


@bp.route("/api/kpis")
def kpis():
    q = Activity.query
    def stage_pending(stage):
        return (db.session.query(func.count(func.distinct(WorkflowStage.activity_id_fk)))
                .join(Activity, Activity.id == WorkflowStage.activity_id_fk)
                .filter(WorkflowStage.stage_name == stage,
                        WorkflowStage.status != "Completed",
                        Activity.status.notin_(["Cancelled", "Draft"])).scalar() or 0)

    data = {
        "total": q.count(),
        "pending": q.filter(Activity.status == "Pending").count(),
        "in_progress": q.filter(Activity.status == "In Progress").count(),
        "completed": q.filter(Activity.status == "Completed").count(),
        "cancelled": q.filter(Activity.status == "Cancelled").count(),
        "rescheduled": q.filter(Activity.status == "Rescheduled").count(),
        "pending_commercial": stage_pending("Commercial Approval Pending"),
        "pending_dept_head": stage_pending("Department Head Approval Pending"),
        "pending_creative": stage_pending("Creative Sent to Vendor"),
        "pending_quotations": stage_pending("Quotation Submitted"),
        "vendors": Vendor.query.count(),
        "materials": Material.query.count(),
        "ratecards": RateCard.query.count(),
    }
    return jsonify(data)


@bp.route("/api/charts")
def charts():
    today = date.today()

    # Monthly activities (last 12 months)
    monthly = OrderedDict()
    for i in range(11, -1, -1):
        m = date(today.year, today.month, 1) - timedelta(days=30 * i)
        monthly[m.strftime("%m-%Y")] = 0
    for a in Activity.query.filter(Activity.posting_date.isnot(None)).all():
        key = a.posting_date.strftime("%m-%Y")
        if key in monthly:
            monthly[key] += 1

    def group_count(col):
        rows = (db.session.query(col, func.count(Activity.id))
                .filter(col.isnot(None), col != "").group_by(col)
                .order_by(func.count(Activity.id).desc()).limit(10).all())
        return {"labels": [r[0] for r in rows], "values": [r[1] for r in rows]}

    region = group_count(Activity.region)

    vendor_rows = (db.session.query(Vendor.name, func.count(func.distinct(ActivityMaterial.activity_id_fk)))
                   .join(ActivityMaterial, ActivityMaterial.vendor_id == Vendor.id)
                   .group_by(Vendor.name)
                   .order_by(func.count(func.distinct(ActivityMaterial.activity_id_fk)).desc())
                   .limit(10).all())

    material_rows = (db.session.query(ActivityMaterial.material_name,
                                      func.sum(ActivityMaterial.quantity))
                     .filter(ActivityMaterial.material_name.isnot(None))
                     .group_by(ActivityMaterial.material_name)
                     .order_by(func.sum(ActivityMaterial.quantity).desc()).limit(10).all())

    # Cost comparison: approved vs lowest per month (last 6 months)
    cost = OrderedDict()
    for i in range(5, -1, -1):
        m = date(today.year, today.month, 1) - timedelta(days=30 * i)
        cost[m.strftime("%m-%Y")] = {"approved": 0.0, "lowest": 0.0}
    for a in Activity.query.filter(Activity.posting_date.isnot(None)).all():
        key = a.posting_date.strftime("%m-%Y")
        if key in cost:
            cost[key]["approved"] += a.approved_total
            cost[key]["lowest"] += a.lowest_total

    # Commercial approval status
    ca_done = (db.session.query(func.count(WorkflowStage.id))
               .filter(WorkflowStage.stage_name == "Commercial Approval Completed",
                       WorkflowStage.status == "Completed").scalar() or 0)
    ca_pending = (db.session.query(func.count(WorkflowStage.id))
                  .filter(WorkflowStage.stage_name == "Commercial Approval Pending",
                          WorkflowStage.status != "Completed").scalar() or 0)

    # Completion trend: activities completed per month
    trend = OrderedDict((k, 0) for k in monthly)
    for a in Activity.query.filter(Activity.status == "Completed",
                                   Activity.execution_date.isnot(None)).all():
        key = a.execution_date.strftime("%m-%Y")
        if key in trend:
            trend[key] += 1

    return jsonify({
        "monthly": {"labels": list(monthly), "values": list(monthly.values())},
        "region": region,
        "vendor": {"labels": [r[0] for r in vendor_rows], "values": [r[1] for r in vendor_rows]},
        "material": {"labels": [r[0] for r in material_rows],
                     "values": [float(r[1] or 0) for r in material_rows]},
        "cost": {"labels": list(cost),
                 "approved": [round(v["approved"], 2) for v in cost.values()],
                 "lowest": [round(v["lowest"], 2) for v in cost.values()]},
        "commercial": {"labels": ["Completed", "Pending"], "values": [ca_done, ca_pending]},
        "trend": {"labels": list(trend), "values": list(trend.values())},
    })


@bp.route("/api/widgets")
def widgets():
    today = date.today()

    def pack(a):
        return {"id": a.id, "activity_id": a.activity_id, "name": a.name,
                "region": a.region or "", "store": a.store or "",
                "status": a.status, "required_date": fmt_date(a.required_date),
                "stage": a.current_stage or ""}

    recent = [pack(a) for a in Activity.query.order_by(Activity.created_at.desc()).limit(8)]
    upcoming = [pack(a) for a in Activity.query
                .filter(Activity.required_date >= today,
                        Activity.status.notin_(["Completed", "Cancelled"]))
                .order_by(Activity.required_date.asc()).limit(8)]
    delayed = [pack(a) for a in Activity.query
               .filter(Activity.required_date < today,
                       Activity.status.notin_(["Completed", "Cancelled"]))
               .order_by(Activity.required_date.asc()).limit(8)]
    files = [{"filename": f.filename, "kind": f.kind,
              "uploaded_at": fmt_datetime(f.uploaded_at),
              "url": "/static/" + f.stored_path if f.stored_path else "#",
              "activity": f.activity.activity_id if f.activity else ""}
             for f in Attachment.query.order_by(Attachment.uploaded_at.desc()).limit(8)]
    return jsonify({"recent": recent, "upcoming": upcoming, "delayed": delayed, "files": files})


@bp.route("/api/calendar")
def calendar_events():
    """Events for a given month (?year=&month=). Uses required dates."""
    year = request.args.get("year", type=int) or date.today().year
    month = request.args.get("month", type=int) or date.today().month
    start = date(year, month, 1)
    end = date(year + (month == 12), (month % 12) + 1, 1)
    events = {}
    for a in Activity.query.filter(Activity.required_date >= start,
                                   Activity.required_date < end).all():
        events.setdefault(a.required_date.day, []).append(
            {"id": a.id, "activity_id": a.activity_id, "name": a.name, "status": a.status})
    return jsonify({"year": year, "month": month, "events": events})


@bp.route("/api/search")
def quick_search():
    term = (request.args.get("q") or "").strip()
    if len(term) < 2:
        return jsonify({"activities": [], "vendors": [], "materials": []})
    like = f"%{term}%"
    acts = Activity.query.filter(db.or_(Activity.name.ilike(like),
                                        Activity.activity_id.ilike(like),
                                        Activity.campaign.ilike(like),
                                        Activity.store.ilike(like))).limit(6).all()
    vends = Vendor.query.filter(db.or_(Vendor.name.ilike(like), Vendor.code.ilike(like))).limit(5).all()
    mats = Material.query.filter(Material.name.ilike(like)).limit(5).all()
    return jsonify({
        "activities": [{"id": a.id, "label": f"{a.activity_id} — {a.name}"} for a in acts],
        "vendors": [{"id": v.id, "label": f"{v.code} — {v.name}"} for v in vends],
        "materials": [{"id": m.id, "label": m.name} for m in mats],
    })


# ------------------------------------------------------------ sticky notes
@bp.route("/api/notes", methods=["GET", "POST"])
def notes():
    if request.method == "POST":
        payload = request.get_json(force=True)
        note = StickyNote(text=payload.get("text", "").strip(),
                          color=payload.get("color", "yellow"))
        if not note.text:
            return jsonify({"error": "Note text is required."}), 400
        db.session.add(note)
        audit("Dashboard", "Sticky note added", note.text[:80])
        db.session.commit()
        return jsonify({"id": note.id})
    return jsonify([{"id": n.id, "text": n.text, "color": n.color,
                     "created_at": fmt_datetime(n.created_at)}
                    for n in StickyNote.query.order_by(StickyNote.created_at.desc()).all()])


@bp.route("/api/notes/<int:note_id>", methods=["DELETE"])
def delete_note(note_id):
    note = db.session.get(StickyNote, note_id)
    if note:
        db.session.delete(note)
        audit("Dashboard", "Sticky note deleted", note.text[:80])
        db.session.commit()
    return jsonify({"ok": True})

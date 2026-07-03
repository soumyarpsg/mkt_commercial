"""Reports (daily / weekly / monthly / vendor / region / material) with
Excel, PDF and CSV export, the audit trail viewer, and one-click
backup / restore of the SQLite database."""
import csv
import io
import os
import shutil
from datetime import date, datetime, timedelta

from flask import (Blueprint, current_app, jsonify, render_template, request,
                   send_file)
from sqlalchemy import func

from app import db
from app.models import Activity, ActivityMaterial, AuditLog, Vendor
from app.utils import audit, excel_response_bytes, fmt_date, fmt_datetime, parse_date

bp = Blueprint("reports", __name__)

ACTIVITY_HEADERS = ["Activity ID", "Activity Name", "Campaign", "Posting Date",
                    "Required Date", "Execution Date", "Region", "Store",
                    "Category", "Priority", "TAT", "Budget", "Status",
                    "Vendors", "L1 Vendor", "Approved Rate", "Lowest Rate",
                    "Difference", "Savings"]


def activity_row(a: Activity):
    return [a.activity_id, a.name, a.campaign, fmt_date(a.posting_date),
            fmt_date(a.required_date), fmt_date(a.execution_date), a.region,
            a.store, a.category, a.priority, a.tat, a.budget, a.status,
            ", ".join(a.vendor_names), a.l1_vendor or "", a.approved_total,
            a.lowest_total, a.rate_difference, a.savings]


def report_query(kind, args):
    today = date.today()
    q = Activity.query
    title = "Report"
    if kind == "daily":
        q = q.filter(Activity.posting_date == today)
        title = f"Daily Report {fmt_date(today)}"
    elif kind == "weekly":
        start = today - timedelta(days=today.weekday())
        q = q.filter(Activity.posting_date >= start, Activity.posting_date <= today)
        title = f"Weekly Report {fmt_date(start)} to {fmt_date(today)}"
    elif kind == "monthly":
        start = today.replace(day=1)
        q = q.filter(Activity.posting_date >= start)
        title = f"Monthly Report {start.strftime('%m-%Y')}"
    elif kind == "vendor" and args.get("vendor_id"):
        q = q.join(ActivityMaterial).filter(ActivityMaterial.vendor_id == int(args["vendor_id"]))
        v = db.session.get(Vendor, int(args["vendor_id"]))
        title = f"Vendor Report — {v.name if v else ''}"
    elif kind == "region" and args.get("region"):
        q = q.filter(Activity.region == args["region"])
        title = f"Region Report — {args['region']}"
    elif kind == "material" and args.get("material"):
        q = q.join(ActivityMaterial).filter(
            ActivityMaterial.material_name.ilike(f"%{args['material']}%"))
        title = f"Material Report — {args['material']}"
    d1, d2 = parse_date(args.get("date_from")), parse_date(args.get("date_to"))
    if d1:
        q = q.filter(Activity.posting_date >= d1)
    if d2:
        q = q.filter(Activity.posting_date <= d2)
    return q.order_by(Activity.posting_date.desc()), title


@bp.route("/")
def page():
    return render_template("reports.html")


@bp.route("/audit")
def audit_page():
    return render_template("audit.html")


@bp.route("/api/audit")
def audit_api():
    rows = AuditLog.query.order_by(AuditLog.logged_at.desc()).limit(1000).all()
    return jsonify({"data": [{"date": fmt_date(r.logged_at),
                              "time": r.logged_at.strftime("%H:%M:%S"),
                              "activity": r.activity_ref or "",
                              "action": r.action or "",
                              "remarks": r.remarks or ""} for r in rows]})


@bp.route("/api/preview/<kind>")
def preview(kind):
    q, title = report_query(kind, request.args)
    rows = [activity_row(a) for a in q.limit(500).all()]
    return jsonify({"title": title, "headers": ACTIVITY_HEADERS, "rows": rows})


@bp.route("/download/<kind>.<fmt>")
def download(kind, fmt):
    q, title = report_query(kind, request.args)
    rows = [activity_row(a) for a in q.all()]
    stamp = fmt_date(date.today())
    base = title.replace(" ", "_").replace("—", "-")

    if fmt == "xlsx":
        buf = excel_response_bytes(title[:31], ACTIVITY_HEADERS, rows)
        return send_file(buf, as_attachment=True, download_name=f"{base}.xlsx",
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    if fmt == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(ACTIVITY_HEADERS)
        w.writerows(rows)
        return send_file(io.BytesIO(out.getvalue().encode("utf-8-sig")),
                         as_attachment=True, download_name=f"{base}.csv",
                         mimetype="text/csv")

    if fmt == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.units import mm
        from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer,
                                        Table, TableStyle)
        from reportlab.lib.styles import getSampleStyleSheet

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(A4),
                                leftMargin=8 * mm, rightMargin=8 * mm,
                                topMargin=10 * mm, bottomMargin=10 * mm)
        styles = getSampleStyleSheet()
        cell = styles["BodyText"]
        cell.fontSize = 6.5
        cell.leading = 8
        cols = [0, 1, 4, 6, 7, 9, 10, 12, 14, 15, 16, 18]  # condensed column set
        headers = [ACTIVITY_HEADERS[i] for i in cols]
        table_data = [headers] + [
            [Paragraph(str(r[i] if r[i] is not None else ""), cell) for i in cols]
            for r in rows]
        t = Table(table_data, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E30613")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, 0), 7),
            ("FONTSIZE", (0, 1), (-1, -1), 6.5),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#DDDDDD")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFAFA")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story = [Paragraph(f"<b>Spencer's Retail Limited — {title}</b>", styles["Title"]),
                 Paragraph(f"Generated on {stamp}", styles["Normal"]),
                 Spacer(1, 6), t]
        doc.build(story)
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name=f"{base}.pdf",
                         mimetype="application/pdf")

    return jsonify({"error": "Unknown format."}), 400


# ------------------------------------------------------------------ backup
@bp.route("/backup", methods=["POST"])
def backup():
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite"):
        return jsonify({"error": "One-click backup applies to SQLite only."}), 400
    src = uri.replace("sqlite:///", "")
    stamp = datetime.now().strftime("%d-%m-%Y_%H%M%S")
    dest = os.path.join(current_app.config["BACKUP_DIR"], f"spencers_backup_{stamp}.db")
    shutil.copy2(src, dest)
    audit("System", "Database backup created", os.path.basename(dest))
    db.session.commit()
    return jsonify({"ok": True, "file": os.path.basename(dest)})


@bp.route("/backups")
def list_backups():
    d = current_app.config["BACKUP_DIR"]
    files = sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []
    return jsonify({"data": [{"file": f,
                              "size_kb": round(os.path.getsize(os.path.join(d, f)) / 1024, 1)}
                             for f in files if f.endswith(".db")]})


@bp.route("/backup/download/<name>")
def download_backup(name):
    d = current_app.config["BACKUP_DIR"]
    path = os.path.abspath(os.path.join(d, name))
    if not path.startswith(os.path.abspath(d)) or not os.path.isfile(path):
        return jsonify({"error": "Backup not found."}), 404
    return send_file(path, as_attachment=True, download_name=name)


@bp.route("/restore", methods=["POST"])
def restore():
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if not uri.startswith("sqlite"):
        return jsonify({"error": "Restore applies to SQLite only."}), 400
    target = uri.replace("sqlite:///", "")
    name = (request.get_json(silent=True) or {}).get("file")
    upload = request.files.get("file")
    db.session.remove()
    db.engine.dispose()
    if upload:
        upload.save(target)
        source = upload.filename
    elif name:
        d = current_app.config["BACKUP_DIR"]
        path = os.path.abspath(os.path.join(d, name))
        if not path.startswith(os.path.abspath(d)) or not os.path.isfile(path):
            return jsonify({"error": "Backup file not found."}), 404
        shutil.copy2(path, target)
        source = name
    else:
        return jsonify({"error": "Pick a backup file to restore."}), 400
    audit("System", "Database restored", source)
    db.session.commit()
    return jsonify({"ok": True})

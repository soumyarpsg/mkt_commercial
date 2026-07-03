"""Database models. Portable SQLAlchemy — no SQLite-specific features."""
from datetime import datetime

from app import db

WORKFLOW_STAGES = [
    "Quotation Requested",
    "Quotation Submitted",
    "Commercial Approval Pending",
    "Commercial Approval Completed",
    "Department Head Approval Pending",
    "Department Head Approval Completed",
    "Creative Sent to Vendor",
    "Work Started",
    "Work Completed",
    "Proof Uploaded",
    "Closed",
]

ACTIVITY_STATUSES = ["Draft", "Pending", "In Progress", "Completed", "Cancelled", "Rescheduled"]
PRIORITIES = ["Low", "Medium", "High", "Urgent"]


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)


# ---------------------------------------------------------------- masters
class Region(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    stores = db.relationship("Store", backref="region", lazy=True)


class Store(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    code = db.Column(db.String(30))
    city = db.Column(db.String(100))
    region_id = db.Column(db.Integer, db.ForeignKey("region.id"))


class Department(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


class Category(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


class Unit(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)


class MaterialCategory(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


class ActivityType(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


class Campaign(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)


class Element(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)


class Material(db.Model, TimestampMixin):
    """Material master."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), unique=True, nullable=False)
    category = db.Column(db.String(100))
    default_unit = db.Column(db.String(50))


# ---------------------------------------------------------------- vendors
class Vendor(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(30), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    gst = db.Column(db.String(30))
    pan = db.Column(db.String(20))
    phone = db.Column(db.String(30))
    email = db.Column(db.String(150))
    address = db.Column(db.Text)
    region = db.Column(db.String(100))
    category = db.Column(db.String(100))

    def as_dict(self):
        return {
            "id": self.id, "code": self.code, "name": self.name, "gst": self.gst,
            "pan": self.pan, "phone": self.phone, "email": self.email,
            "address": self.address, "region": self.region, "category": self.category,
        }


# ---------------------------------------------------------------- rate cards
class RateCard(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    material_name = db.Column(db.String(150), nullable=False)
    element = db.Column(db.String(100))
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"))
    vendor = db.relationship("Vendor")
    unit = db.Column(db.String(50))
    rate = db.Column(db.Float, default=0)
    lowest_rate = db.Column(db.Float, default=0)
    effective_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date)
    region = db.Column(db.String(100))


# ---------------------------------------------------------------- activities
class Activity(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.String(30), unique=True, nullable=False)  # MKT-2026-000001
    name = db.Column(db.String(250), nullable=False)
    campaign = db.Column(db.String(150))
    activity_type = db.Column(db.String(100))
    department = db.Column(db.String(100))
    region = db.Column(db.String(100))
    store = db.Column(db.String(150))
    category = db.Column(db.String(100))
    priority = db.Column(db.String(20), default="Medium")
    budget = db.Column(db.Float, default=0)
    posting_date = db.Column(db.Date)
    required_date = db.Column(db.Date)
    execution_date = db.Column(db.Date)
    tat = db.Column(db.String(50))  # entered manually, stored verbatim
    remarks = db.Column(db.Text)
    status = db.Column(db.String(30), default="Pending")
    is_draft = db.Column(db.Boolean, default=False)
    quotation_type = db.Column(db.String(20), default="overall")  # overall | element
    approved_vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"))
    approved_vendor = db.relationship("Vendor", foreign_keys=[approved_vendor_id])

    materials = db.relationship("ActivityMaterial", backref="activity", cascade="all, delete-orphan")
    stages = db.relationship("WorkflowStage", backref="activity", cascade="all, delete-orphan",
                             order_by="WorkflowStage.position")
    attachments = db.relationship("Attachment", backref="activity", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="activity", cascade="all, delete-orphan",
                               order_by="Comment.created_at.desc()")

    # ---- commercial roll-ups -------------------------------------------
    def _line_amount(self, m, rate):
        return (rate or 0) * (m.quantity or 1)

    @property
    def approved_total(self):
        return round(sum(self._line_amount(m, m.approved_rate) for m in self.materials), 2)

    @property
    def lowest_total(self):
        return round(sum(self._line_amount(m, m.lowest_rate) for m in self.materials), 2)

    @property
    def quoted_total(self):
        return round(sum(self._line_amount(m, m.rate) for m in self.materials), 2)

    @property
    def rate_difference(self):
        return round(self.approved_total - self.lowest_total, 2)

    @property
    def savings(self):
        return round(self.quoted_total - self.approved_total, 2)

    @property
    def vendor_names(self):
        return sorted({m.vendor.name for m in self.materials if m.vendor})

    @property
    def vendor_codes(self):
        return sorted({m.vendor.code for m in self.materials if m.vendor})

    @property
    def l1_vendor(self):
        """Vendor with the lowest total quoted amount across lines."""
        totals = {}
        for m in self.materials:
            if m.vendor:
                totals[m.vendor.name] = totals.get(m.vendor.name, 0) + self._line_amount(m, m.rate)
        if not totals:
            return None
        return min(totals, key=totals.get)

    @property
    def current_stage(self):
        for s in self.stages:
            if s.status != "Completed":
                return s.stage_name
        return "Closed" if self.stages else None


class ActivityMaterial(db.Model, TimestampMixin):
    id = db.Column(db.Integer, primary_key=True)
    activity_id_fk = db.Column("activity_id", db.Integer, db.ForeignKey("activity.id"))
    material_name = db.Column(db.String(150))
    element = db.Column(db.String(100))
    length = db.Column(db.Float)
    height = db.Column(db.Float)
    width = db.Column(db.Float)
    unit = db.Column(db.String(50))
    quantity = db.Column(db.Float, default=1)
    paper_size = db.Column(db.String(50))
    paper_gsm = db.Column(db.String(30))
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"))
    vendor = db.relationship("Vendor")
    rate = db.Column(db.Float, default=0)
    lowest_rate = db.Column(db.Float, default=0)
    approved_rate = db.Column(db.Float, default=0)
    remarks = db.Column(db.Text)


class WorkflowStage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    activity_id_fk = db.Column("activity_id", db.Integer, db.ForeignKey("activity.id"))
    stage_name = db.Column(db.String(100), nullable=False)
    position = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="Pending")  # Pending | Completed
    completed_at = db.Column(db.DateTime)
    remarks = db.Column(db.Text)


class Attachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    activity_id_fk = db.Column("activity_id", db.Integer, db.ForeignKey("activity.id"))
    kind = db.Column(db.String(30))  # artwork | po | reference | document | excel | proof
    filename = db.Column(db.String(300))
    stored_path = db.Column(db.String(400))
    uploaded_at = db.Column(db.DateTime, default=datetime.now)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    activity_id_fk = db.Column("activity_id", db.Integer, db.ForeignKey("activity.id"))
    text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.now)


class StickyNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    color = db.Column(db.String(20), default="yellow")
    created_at = db.Column(db.DateTime, default=datetime.now)


class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    logged_at = db.Column(db.DateTime, default=datetime.now)
    activity_ref = db.Column(db.String(100))  # activity id / module name
    action = db.Column(db.String(200))
    remarks = db.Column(db.Text)

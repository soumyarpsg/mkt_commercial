"""Seed the database with realistic Spencer's Retail sample data.

    python seed.py            (safe to re-run: it wipes and recreates data)
"""
import random
from datetime import date, datetime, timedelta

from app import create_app, db
from app.models import (Activity, ActivityMaterial, ActivityType, AuditLog,
                        Campaign, Category, Comment, Department, Element,
                        Material, MaterialCategory, RateCard, Region, StickyNote,
                        Store, Unit, Vendor, WorkflowStage, WORKFLOW_STAGES)

random.seed(42)

app = create_app()

REGIONS = ["East", "West", "North", "South"]

STORES = [
    ("Spencer's Quest Mall", "KOL-QST", "Kolkata", "East"),
    ("Spencer's South City Mall", "KOL-SCM", "Kolkata", "East"),
    ("Spencer's Mani Square", "KOL-MSQ", "Kolkata", "East"),
    ("Spencer's Salt Lake Sector V", "KOL-SL5", "Kolkata", "East"),
    ("Spencer's Howrah AC Market", "HWH-ACM", "Howrah", "East"),
    ("Spencer's Durgapur Junction Mall", "DGP-JNM", "Durgapur", "East"),
    ("Spencer's Siliguri City Centre", "SLG-CTC", "Siliguri", "East"),
    ("Spencer's Patliputra Colony", "PAT-PLC", "Patna", "East"),
    ("Spencer's Vizag Beach Road", "VZG-BRD", "Visakhapatnam", "South"),
    ("Spencer's Hyderabad Punjagutta", "HYD-PJG", "Hyderabad", "South"),
    ("Spencer's Chennai Anna Nagar", "CHE-ANR", "Chennai", "South"),
    ("Spencer's Gurugram Galleria", "GGN-GAL", "Gurugram", "North"),
    ("Spencer's Lucknow Hazratganj", "LKO-HZG", "Lucknow", "North"),
    ("Spencer's Mumbai Ghatkopar", "MUM-GTK", "Mumbai", "West"),
    ("Spencer's Pune Aundh", "PUN-AND", "Pune", "West"),
]

DEPARTMENTS = ["Marketing", "Visual Merchandising", "Store Operations",
               "E-Commerce", "Category Management", "Corporate Communications"]

CATEGORIES = ["In-Store Branding", "Outdoor / OOH", "Print Collateral",
              "Event & Activation", "Festive Décor", "Signage",
              "Digital Screen Content", "New Store Launch"]

UNITS = ["SQFT", "Nos", "Set", "Running Ft", "Lumpsum", "Per Day", "KG"]

MATERIAL_CATEGORIES = ["Flex & Banner", "Vinyl & Sticker", "Sunboard & Foam",
                       "Paper & Poster", "Fabric", "Acrylic & Signage",
                       "Standee & Display", "Event Material"]

ACTIVITY_TYPES = ["New Campaign", "Festive Campaign", "Store Launch",
                  "Renovation Branding", "Seasonal Offer", "Category Promotion",
                  "Compliance / Statutory", "Event Support"]

CAMPAIGNS = ["Grand Diwali Dhamaka 2026", "Monsoon Fresh Fest",
             "Independence Day Sale", "Back to School 2026",
             "Spencer's Anniversary Week", "Durga Puja Utsav 2026",
             "Summer Coolers Carnival", "Big Weekend Bazaar",
             "New Store Launch — Siliguri", "Republic Day Big Sale"]

ELEMENTS = ["Printing", "Mounting", "Installation", "Transportation",
            "Design", "Dismantling", "Other Charges"]

MATERIALS = [
    ("Frontlit Flex Banner", "Flex & Banner", "SQFT"),
    ("Backlit Flex Banner", "Flex & Banner", "SQFT"),
    ("Star Flex Banner", "Flex & Banner", "SQFT"),
    ("Vinyl Sticker (3M)", "Vinyl & Sticker", "SQFT"),
    ("Vinyl Sticker (AVERY)", "Vinyl & Sticker", "SQFT"),
    ("One-Way Vision Film", "Vinyl & Sticker", "SQFT"),
    ("Sunboard 3mm with Vinyl", "Sunboard & Foam", "SQFT"),
    ("Sunboard 5mm with Vinyl", "Sunboard & Foam", "SQFT"),
    ("Foam Board Cutout", "Sunboard & Foam", "SQFT"),
    ("Poster 300 GSM Art Paper", "Paper & Poster", "Nos"),
    ("Danglers (Double Side)", "Paper & Poster", "Nos"),
    ("Shelf Talkers", "Paper & Poster", "Nos"),
    ("Leaflet A5 130 GSM", "Paper & Poster", "Nos"),
    ("Fabric Banner (Satin)", "Fabric", "SQFT"),
    ("Canopy Tent 6x6", "Event Material", "Set"),
    ("Promo Table with Branding", "Event Material", "Nos"),
    ("Roll-Up Standee 6x3", "Standee & Display", "Nos"),
    ("X-Banner Standee", "Standee & Display", "Nos"),
    ("Acrylic LED Sign Board", "Acrylic & Signage", "SQFT"),
    ("ACP Glow Sign Board", "Acrylic & Signage", "SQFT"),
]

VENDORS = [
    ("VEN-001", "Guha Print & Sign Pvt Ltd", "19AABCG1234F1Z5", "AABCG1234F",
     "+91 98300 12345", "orders@guhaprintsign.in",
     "22 Ganesh Chandra Avenue, Kolkata 700013", "East", "Printing"),
    ("VEN-002", "Eastern Adcom Solutions", "19AACCE2345G1Z6", "AACCE2345G",
     "+91 98311 22334", "sales@easternadcom.com",
     "P-146 CIT Road, Scheme VI-M, Kolkata 700054", "East", "Printing"),
    ("VEN-003", "Signage Studio Kolkata", "19AADCS3456H1Z7", "AADCS3456H",
     "+91 90070 45678", "hello@signagestudio.co.in",
     "45 Topsia Road South, Kolkata 700046", "East", "Signage"),
    ("VEN-004", "Prakash Flex House", "19AAECP4567J1Z8", "AAECP4567J",
     "+91 98745 67890", "prakashflex@gmail.com",
     "12 B.T. Road, Khardah, Kolkata 700117", "East", "Flex Printing"),
    ("VEN-005", "Creative Canvas Events", "19AAFCC5678K1Z9", "AAFCC5678K",
     "+91 99030 11223", "book@creativecanvasevents.in",
     "3A Sarat Bose Road, Kolkata 700020", "East", "Events"),
    ("VEN-006", "Delhi Display Depot", "07AAGCD6789L1ZA", "AAGCD6789L",
     "+91 98110 33445", "contact@delhidisplay.com",
     "58 Naraina Industrial Area Ph-2, New Delhi 110028", "North", "Display"),
    ("VEN-007", "Mumbai MediaWorks", "27AAHCM7890M1ZB", "AAHCM7890M",
     "+91 98200 55667", "print@mumbaimediaworks.in",
     "Unit 7, Andheri MIDC, Mumbai 400093", "West", "Printing"),
    ("VEN-008", "Chennai ChromaPrint", "33AAJCC8901N1ZC", "AAJCC8901N",
     "+91 98400 77889", "orders@chromaprint.co.in",
     "14 Mount Road, Chennai 600002", "South", "Printing"),
    ("VEN-009", "Hyderabad HoardKing", "36AAKCH9012P1ZD", "AAKCH9012P",
     "+91 99490 99001", "sales@hoardking.in",
     "8-2-293 Banjara Hills, Hyderabad 500034", "South", "OOH"),
    ("VEN-010", "Bharat Fabrication Works", "19AALCB0123Q1ZE", "AALCB0123Q",
     "+91 98047 12312", "bharatfab@rediffmail.com",
     "Beleghata Main Road, Kolkata 700010", "East", "Fabrication"),
]

ACTIVITY_NAMES = [
    "Diwali Facade Branding — {store}",
    "Durga Puja Gate Arch at {store}",
    "Monsoon Offer Window Display — {store}",
    "New Launch Standee Pack — {store}",
    "Festive Danglers & Shelf Talkers — {store}",
    "Anniversary Week In-Store Branding — {store}",
    "Big Weekend Bazaar Flex Package — {store}",
    "Summer Carnival Entrance Décor — {store}",
    "Category Promotion End-Cap Branding — {store}",
    "Parking Lot Hoarding Refresh — {store}",
    "LED Sign Board Replacement — {store}",
    "Leaflet Distribution Print Run — {store}",
    "Event Canopy Setup — {store}",
    "One-Way Vision Glass Branding — {store}",
    "Compliance Signage Update — {store}",
]

REMARKS_POOL = [
    "Artwork approved by brand team. Colour profile must match master CMYK.",
    "Vendor to share soft proof before final print.",
    "Installation strictly after store closing hours (10 PM onwards).",
    "Coordinate with store manager for gate pass.",
    "Reuse existing frames wherever possible to save cost.",
    "High-visibility placement near main entrance requested by category head.",
    "",
]

STAGE_REMARKS = {
    "Quotation Requested": "BAQ shared with empanelled vendors",
    "Quotation Submitted": "Quotes received and tabulated",
    "Commercial Approval Pending": "Comparative sent to commercial team",
    "Commercial Approval Completed": "Approved as per L1 comparison",
    "Department Head Approval Pending": "Awaiting HOD sign-off",
    "Department Head Approval Completed": "HOD approved via mail",
    "Creative Sent to Vendor": "Final open files shared",
    "Work Started": "Production under way",
    "Work Completed": "Material ready / installed",
    "Proof Uploaded": "Photos received from site",
    "Closed": "Activity closed after verification",
}


def seed():
    db.drop_all()
    db.create_all()

    regions = {n: Region(name=n) for n in REGIONS}
    db.session.add_all(regions.values())

    stores = []
    for name, code, city, reg in STORES:
        s = Store(name=name, code=code, city=city, region=regions[reg])
        stores.append(s)
        db.session.add(s)

    db.session.add_all([Department(name=n) for n in DEPARTMENTS])
    db.session.add_all([Category(name=n) for n in CATEGORIES])
    db.session.add_all([Unit(name=n) for n in UNITS])
    db.session.add_all([MaterialCategory(name=n) for n in MATERIAL_CATEGORIES])
    db.session.add_all([ActivityType(name=n) for n in ACTIVITY_TYPES])
    db.session.add_all([Campaign(name=n) for n in CAMPAIGNS])
    db.session.add_all([Element(name=n) for n in ELEMENTS])

    materials = [Material(name=n, category=c, default_unit=u) for n, c, u in MATERIALS]
    db.session.add_all(materials)

    vendors = [Vendor(code=c, name=n, gst=g, pan=p, phone=ph, email=e,
                      address=a, region=r, category=cat)
               for c, n, g, p, ph, e, a, r, cat in VENDORS]
    db.session.add_all(vendors)
    db.session.flush()

    # ---- rate cards: 3-5 vendors quoting per material -------------------
    base_rates = {"SQFT": (18, 95), "Nos": (6, 450), "Set": (1500, 6000),
                  "Running Ft": (25, 90), "Lumpsum": (2000, 15000),
                  "Per Day": (800, 2500), "KG": (120, 350)}
    for name, cat, unit in MATERIALS:
        lo, hi = base_rates.get(unit, (20, 100))
        quoting = random.sample(vendors, k=random.randint(3, 5))
        rates = sorted(round(random.uniform(lo, hi), 2) for _ in quoting)
        lowest = rates[0]
        for v, rate in zip(quoting, rates):
            db.session.add(RateCard(
                material_name=name, element="Printing", vendor=v, unit=unit,
                rate=rate, lowest_rate=lowest,
                effective_date=date(2026, 1, 1), expiry_date=date(2026, 12, 31),
                region=v.region))

    # element-only service rates
    for el, (lo, hi) in {"Mounting": (4, 12), "Installation": (6, 18),
                         "Transportation": (500, 3500), "Design": (800, 4000),
                         "Dismantling": (3, 9)}.items():
        for v in random.sample(vendors, k=3):
            db.session.add(RateCard(material_name=f"{el} Service", element=el,
                                    vendor=v, unit="SQFT" if hi < 50 else "Lumpsum",
                                    rate=round(random.uniform(lo, hi), 2),
                                    lowest_rate=lo,
                                    effective_date=date(2026, 1, 1),
                                    expiry_date=date(2026, 12, 31),
                                    region=v.region))

    db.session.flush()

    # ---- activities ------------------------------------------------------
    today = date.today()
    seq = 0
    statuses_cycle = (["Completed"] * 9 + ["In Progress"] * 7 + ["Pending"] * 6 +
                      ["Cancelled"] * 2 + ["Rescheduled"] * 2 + ["Draft"] * 2)
    tat_pool = ["2 Hours", "4 Hours", "1 Day", "2 Days", "3 Days", "5 Days"]

    for status in statuses_cycle:
        seq += 1
        store = random.choice(stores)
        posting = today - timedelta(days=random.randint(0, 330))
        required = posting + timedelta(days=random.randint(5, 30))
        name = random.choice(ACTIVITY_NAMES).format(store=store.name.replace("Spencer's ", ""))
        a = Activity(
            activity_id=f"MKT-{posting.year}-{seq:06d}",
            name=name,
            campaign=random.choice(CAMPAIGNS),
            activity_type=random.choice(ACTIVITY_TYPES),
            department=random.choice(DEPARTMENTS[:3]),
            region=store.region.name, store=store.name,
            category=random.choice(CATEGORIES),
            priority=random.choice(["Low", "Medium", "Medium", "High", "Urgent"]),
            budget=round(random.uniform(8000, 250000), 2),
            posting_date=posting, required_date=required,
            tat=random.choice(tat_pool),
            remarks=random.choice(REMARKS_POOL),
            status=status, is_draft=(status == "Draft"),
            quotation_type=random.choice(["overall", "overall", "element"]),
        )
        if status == "Completed":
            a.execution_date = required + timedelta(days=random.randint(-2, 4))
        db.session.add(a)

        # material lines
        for _ in range(random.randint(1, 4)):
            mat = random.choice(MATERIALS)
            vendor = random.choice(vendors)
            lowest = round(random.uniform(15, 60), 2)
            rate = round(lowest * random.uniform(1.0, 1.35), 2)
            approved = round(random.uniform(lowest, rate), 2)
            a.materials.append(ActivityMaterial(
                material_name=mat[0],
                element=random.choice(ELEMENTS) if a.quotation_type == "element" else "Printing",
                length=random.choice([3, 4, 6, 8, 10, 12]),
                height=random.choice([2, 3, 4, 5, 6]),
                width=None, unit=mat[2],
                quantity=random.choice([1, 1, 2, 4, 10, 25, 100]),
                paper_size=random.choice(["6x3 ft", "8x4 ft", "A3", "12x6 ft", ""]),
                paper_gsm=random.choice(["Flex 340", "300", "130", "Vinyl 3M", ""]),
                vendor=vendor, rate=rate, lowest_rate=lowest, approved_rate=approved,
                remarks=""))
        first = a.materials[0]
        a.approved_vendor_id = first.vendor_id

        # workflow stages with believable progress
        done_upto = {"Draft": 0, "Pending": random.randint(0, 2),
                     "In Progress": random.randint(3, 9),
                     "Rescheduled": random.randint(2, 5),
                     "Cancelled": random.randint(1, 4),
                     "Completed": 11}[status]
        for i, sname in enumerate(WORKFLOW_STAGES):
            st = WorkflowStage(activity=a, stage_name=sname, position=i)
            if i < done_upto:
                st.status = "Completed"
                st.completed_at = datetime.combine(
                    posting + timedelta(days=i), datetime.min.time()
                ) + timedelta(hours=random.randint(9, 18))
                st.remarks = STAGE_REMARKS.get(sname, "")
            db.session.add(st)

        if random.random() < 0.5:
            db.session.add(Comment(activity=a, text=random.choice([
                "Store manager confirmed access after 10 PM.",
                "Vendor requested 1 extra day for lamination.",
                "Commercial asked for one more comparative quote.",
                "Artwork revision v2 shared with vendor.",
                "Site measurement re-verified — 8x4 ft confirmed."])))

        db.session.add(AuditLog(
            logged_at=datetime.combine(posting, datetime.min.time()) + timedelta(hours=10),
            activity_ref=a.activity_id, action="Activity created",
            remarks=f"{a.name} ({status})"))

    db.session.add_all([
        StickyNote(text="Follow up with VEN-004 for Durga Puja arch quote", color="orange"),
        StickyNote(text="Send Q3 branding budget summary to HOD by Friday", color="yellow"),
        StickyNote(text="Rate card revision for vinyl due this month", color="pink"),
        StickyNote(text="Collect installation photos from Siliguri launch", color="green"),
    ])

    db.session.add(AuditLog(activity_ref="System", action="Sample data seeded",
                            remarks="Demo dataset generated"))
    db.session.commit()

    print(f"Seeded: {len(REGIONS)} regions, {len(STORES)} stores, "
          f"{len(VENDORS)} vendors, {len(MATERIALS)} materials, "
          f"{RateCard.query.count()} rate cards, {Activity.query.count()} activities.")


if __name__ == "__main__":
    with app.app_context():
        seed()

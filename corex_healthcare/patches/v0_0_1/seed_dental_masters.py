"""Seed Dental + Radiology masters: departments, items, procedure & observation templates."""
import frappe


DEPARTMENTS = ["Dental", "Radiology"]

# (item_code, name_en, name_ar, rate)
DENTAL_ITEMS = [
	("DENT-EXAM", "Dental Examination", "فحص أسنان", 50),
	("DENT-CLEAN", "Scaling & Cleaning", "تنظيف وتقليح", 100),
	("DENT-FILL-COMP", "Composite Filling", "حشوة كومبوزيت", 150),
	("DENT-FILL-AMG", "Amalgam Filling", "حشوة أمالغام", 120),
	("DENT-RCT", "Root Canal Treatment", "معالجة عصب", 800),
	("DENT-EXT", "Tooth Extraction", "خلع سن", 250),
	("DENT-EXT-SURG", "Surgical Extraction", "خلع جراحي", 600),
	("DENT-CROWN", "Porcelain Crown", "تركيبة خزفية", 1500),
	("DENT-VENEER", "Dental Veneer", "فينير", 1800),
	("DENT-WHITE", "Teeth Whitening", "تبييض أسنان", 700),
	("DENT-FLUOR", "Fluoride Treatment", "تطبيق فلورايد", 80),
]

IMAGING_ITEMS = [
	# (item_code, name_en, name_ar, rate, abbr)
	("RAD-PA", "Periapical X-Ray", "أشعة ذروية", 80, "PA"),
	("RAD-BW", "Bitewing X-Ray", "أشعة بايت وينج", 80, "BW"),
	("RAD-PANO", "Panoramic X-Ray", "أشعة بانورامية", 200, "PANO"),
	("RAD-CEPH", "Cephalometric X-Ray", "أشعة سيفالومترية", 250, "CEPH"),
	("RAD-CBCT", "CBCT Scan", "أشعة مقطعية مخروطية", 800, "CBCT"),
]


def execute():
	_ensure_departments()
	_ensure_item_group("Healthcare Services")
	_ensure_items()
	_ensure_procedure_templates()
	_ensure_observation_templates()
	frappe.db.commit()


def _ensure_departments():
	for d in DEPARTMENTS:
		if frappe.db.exists("Medical Department", d):
			continue
		md = frappe.new_doc("Medical Department")
		md.department = d
		md.insert(ignore_permissions=True)


def _ensure_item_group(name):
	if frappe.db.exists("Item Group", name):
		return
	g = frappe.new_doc("Item Group")
	g.item_group_name = name
	g.parent_item_group = "All Item Groups"
	g.is_group = 0
	g.insert(ignore_permissions=True)


def _ensure_items():
	rows = [(c, n, a, r) for c, n, a, r in DENTAL_ITEMS] + [(c, n, a, r) for c, n, a, r, _ in IMAGING_ITEMS]
	for code, name_en, name_ar, rate in rows:
		if frappe.db.exists("Item", code):
			continue
		it = frappe.new_doc("Item")
		it.item_code = code
		it.item_name = name_en
		it.item_group = "Healthcare Services"
		it.stock_uom = "Nos"
		it.is_stock_item = 0
		it.is_service_item = 1
		it.is_sales_item = 1
		it.is_purchase_item = 0
		it.standard_rate = rate
		it.description = name_ar
		it.insert(ignore_permissions=True)


def _ensure_procedure_templates():
	for code, name_en, name_ar, rate in DENTAL_ITEMS:
		if frappe.db.exists("Clinical Procedure Template", name_en):
			continue
		t = frappe.new_doc("Clinical Procedure Template")
		t.template = name_en
		t.medical_department = "Dental"
		t.is_billable = 1
		t.rate = rate
		t.link_existing_item = 1
		t.item = code
		t.item_code = code
		t.item_name = name_en
		t.item_group = "Healthcare Services"
		t.description = name_ar
		t.insert(ignore_permissions=True)


def _ensure_observation_template_category():
	if not frappe.db.exists("DocType", "Observation Category"):
		return
	if not frappe.db.exists("Observation Category", "Imaging"):
		c = frappe.new_doc("Observation Category")
		c.category_name = "Imaging"
		c.insert(ignore_permissions=True)


def _ensure_observation_templates():
	_ensure_observation_template_category()
	for code, name_en, name_ar, rate, abbr in IMAGING_ITEMS:
		if frappe.db.exists("Observation Template", name_en):
			continue
		t = frappe.new_doc("Observation Template")
		t.observation = name_en
		t.abbr = abbr
		t.observation_category = "Imaging"
		t.medical_department = "Radiology"
		t.permitted_data_type = "Attach"
		t.is_billable = 1
		t.rate = rate
		t.link_existing_item = 1
		t.item = code
		t.item_code = code
		t.item_group = "Healthcare Services"
		t.description = name_ar
		t.insert(ignore_permissions=True)

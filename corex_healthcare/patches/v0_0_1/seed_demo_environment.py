"""Seed demo environment: Healthcare Settings, Service Units, Practitioners."""
import frappe


def execute():
	company = frappe.defaults.get_global_default("company")
	if not company:
		print("[seed_demo_environment] No default company set; skipping.")
		return

	_setup_healthcare_settings(company)
	_ensure_service_units(company)
	_ensure_practitioners(company)
	frappe.db.commit()


def _setup_healthcare_settings(company):
	default_income = frappe.get_cached_value("Company", company, "default_income_account")
	default_receivable = frappe.get_cached_value("Company", company, "default_receivable_account")
	hs_meta = frappe.get_meta("Healthcare Settings")

	def has(field):
		return any(f.fieldname == field for f in hs_meta.fields)

	def setv(field, value):
		if has(field):
			frappe.db.set_single_value("Healthcare Settings", field, value)

	current_income = frappe.db.get_single_value("Healthcare Settings", "income_account")
	if default_income and not current_income:
		setv("income_account", default_income)

	current_recv = frappe.db.get_single_value("Healthcare Settings", "receivable_account")
	if default_receivable and not current_recv:
		setv("receivable_account", default_receivable)

	setv("link_customer_to_patient", 1)
	setv("collect_registration_fee", 0)
	frappe.clear_cache(doctype="Healthcare Settings")


SERVICE_UNITS = [
	("Dental Clinic", None, 1),
	("Dental Chair 1", "Dental Clinic", 0),
	("Dental Chair 2", "Dental Clinic", 0),
	("Radiology Department", None, 1),
	("X-Ray Room 1", "Radiology Department", 0),
]


def _ensure_service_unit_type():
	if frappe.db.exists("Healthcare Service Unit Type", "Consultation Room"):
		return "Consultation Room"
	t = frappe.new_doc("Healthcare Service Unit Type")
	t.service_unit_type = "Consultation Room"
	t.allow_appointments = 1
	t.insert(ignore_permissions=True)
	return "Consultation Room"


def _ensure_service_units(company):
	default_unit_type = _ensure_service_unit_type()
	root = frappe.db.get_value(
		"Healthcare Service Unit",
		{"is_group": 1, "parent_healthcare_service_unit": ["in", ("", None)]},
		"name",
	)
	if not root:
		root = frappe.get_all(
			"Healthcare Service Unit",
			filters={"is_group": 1},
			pluck="name",
			limit_page_length=1,
		)
		root = root[0] if root else None

	for label, parent_label, is_group in SERVICE_UNITS:
		if frappe.db.exists("Healthcare Service Unit", {"healthcare_service_unit_name": label}):
			continue
		su = frappe.new_doc("Healthcare Service Unit")
		su.healthcare_service_unit_name = label
		su.is_group = is_group
		su.company = company
		if not is_group:
			su.service_unit_type = default_unit_type
		if parent_label:
			parent = frappe.db.get_value(
				"Healthcare Service Unit", {"healthcare_service_unit_name": parent_label}, "name"
			)
			if parent:
				su.parent_healthcare_service_unit = parent
		else:
			if root:
				su.parent_healthcare_service_unit = root
		su.insert(ignore_permissions=True)


PRACTITIONERS = [
	("Dr. Ahmad Khalil", "Dental", "DENT-EXAM"),
	("Dr. Sami Hassan", "Radiology", None),
]


def _ensure_practitioners(company):
	for name, dept, op_consult_item in PRACTITIONERS:
		if frappe.db.exists("Healthcare Practitioner", name):
			continue
		hp = frappe.new_doc("Healthcare Practitioner")
		hp.first_name = name
		hp.practitioner_name = name
		hp.department = dept
		hp.status = "Active"
		hp.gender = "Male"
		# Op consulting charge — set OP appointment fee + item
		if hp.meta.has_field("op_consulting_charge"):
			hp.op_consulting_charge = 50
		if hp.meta.has_field("op_consulting_charge_item") and op_consult_item:
			if frappe.db.exists("Item", op_consult_item):
				hp.op_consulting_charge_item = op_consult_item
		hp.insert(ignore_permissions=True)

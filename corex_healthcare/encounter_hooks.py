import frappe
from frappe import _
from frappe.utils import today, get_link_to_form


def on_submit_encounter(doc, method=None):
	"""Dental encounter submit:
	1. Create one Clinical Procedure per row in custom_dental_procedures.
	2. Create a Draft Sales Invoice with procedures + imaging service requests.
	"""
	if doc.medical_department != "Dental":
		return

	create_clinical_procedures(doc)
	si = create_draft_sales_invoice(doc)

	if si:
		frappe.msgprint(
			_("Draft Sales Invoice {0} created.").format(get_link_to_form("Sales Invoice", si.name)),
			alert=True,
			indicator="green",
		)


def create_clinical_procedures(doc):
	for row in doc.get("custom_dental_procedures") or []:
		if row.clinical_procedure:
			continue
		if not row.procedure_template:
			continue
		cp = frappe.new_doc("Clinical Procedure")
		cp.patient = doc.patient
		cp.appointment = doc.appointment
		cp.medical_department = doc.medical_department
		cp.practitioner = doc.practitioner
		cp.procedure_template = row.procedure_template
		cp.start_date = doc.encounter_date
		cp.notes = row.notes
		cp.company = doc.company
		cp.status = "Completed"
		cp.insert(ignore_permissions=True)
		try:
			cp.submit()
		except Exception:
			# Submission can fail if the template has consumables but no warehouse.
			# For the demo we keep the doc in Draft and continue.
			frappe.log_error(frappe.get_traceback(), f"Failed to submit Clinical Procedure for {row.tooth}")
		row.db_set("clinical_procedure", cp.name)


def create_draft_sales_invoice(encounter):
	customer = frappe.db.get_value("Patient", encounter.patient, "customer")
	if not customer:
		frappe.msgprint(
			_("Patient {0} has no Customer link — Sales Invoice not created.").format(encounter.patient),
			alert=True,
			indicator="orange",
		)
		return None

	items = _build_invoice_items(encounter)
	if not items:
		frappe.msgprint(_("Nothing billable on this encounter."), alert=True, indicator="orange")
		return None

	si = frappe.new_doc("Sales Invoice")
	si.customer = customer
	si.company = encounter.company
	si.due_date = today()
	si.patient = encounter.patient
	si.ref_practitioner = encounter.practitioner
	si.posting_date = encounter.encounter_date or today()

	for it in items:
		si.append("items", it)

	si.set_missing_values()
	si.flags.ignore_mandatory = True
	si.flags.ignore_permissions = True
	si.insert(ignore_permissions=True)
	return si


def _build_invoice_items(encounter):
	items = []
	# 1. Clinical Procedures from this encounter's child table.
	for row in encounter.get("custom_dental_procedures") or []:
		if not row.clinical_procedure or not row.procedure_template:
			continue
		template = frappe.get_cached_doc("Clinical Procedure Template", row.procedure_template)
		if not template.get("is_billable") or not template.get("item"):
			continue
		# Skip if already invoiced (idempotent re-runs)
		if frappe.db.get_value("Clinical Procedure", row.clinical_procedure, "invoiced"):
			continue
		items.append(
			{
				"item_code": template.item,
				"qty": 1,
				"rate": row.rate or template.rate or 0,
				"reference_dt": "Clinical Procedure",
				"reference_dn": row.clinical_procedure,
			}
		)

	# 2. Imaging Service Requests linked to this encounter.
	srs = frappe.get_all(
		"Service Request",
		filters={
			"order_group": encounter.name,
			"source_doc": "Patient Encounter",
			"template_dt": "Observation Template",
			"docstatus": 1,
			"billing_status": ["!=", "Invoiced"],
		},
		fields=["name", "template_dn", "quantity"],
	)
	for sr in srs:
		template = frappe.get_cached_doc("Observation Template", sr.template_dn)
		if not template.get("is_billable") or not template.get("item"):
			continue
		items.append(
			{
				"item_code": template.item,
				"qty": sr.quantity or 1,
				"rate": template.rate or 0,
				"reference_dt": "Service Request",
				"reference_dn": sr.name,
			}
		)
	return items

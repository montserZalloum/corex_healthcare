import frappe
from frappe import _


def _resolve_code(code, code_system):
	"""Find a Code Value by code + code system. Returns the doc name or None."""
	name = frappe.db.get_value(
		"Code Value", {"code_value": code, "code_system": code_system}, "name"
	)
	if name:
		return name
	# Fallback: try `<code>-<system>` naming pattern
	composite = f"{code}-{code_system}"
	if frappe.db.exists("Code Value", composite):
		return composite
	return None


@frappe.whitelist()
def get_teeth():
	"""Active teeth ordered for chart rendering."""
	return frappe.get_all(
		"Tooth",
		filters={"is_active": 1},
		fields=[
			"name",
			"tooth_number",
			"tooth_name",
			"tooth_name_ar",
			"quadrant",
			"tooth_type",
			"position_in_quadrant",
		],
		order_by="quadrant, position_in_quadrant",
	)


@frappe.whitelist()
def get_dental_procedures():
	"""Dental Clinical Procedure Templates available for selection."""
	return frappe.get_all(
		"Clinical Procedure Template",
		filters={"medical_department": "Dental", "disabled": 0},
		fields=["name", "template", "rate", "description", "item"],
		order_by="template",
	)


@frappe.whitelist()
def get_dental_imaging_templates():
	"""Imaging-category Observation Templates usable in dental flow."""
	return frappe.get_all(
		"Observation Template",
		filters={
			"observation_category": "Imaging",
			"medical_department": ["in", ["Dental", "Radiology"]],
		},
		fields=["name", "observation", "rate", "item"],
		order_by="observation",
	)


@frappe.whitelist()
def get_tooth_history(patient, tooth):
	"""Past Clinical Procedures and Observations on this tooth for this patient."""
	procedures = frappe.db.sql(
		"""
		SELECT cp.name, cp.procedure_template, cp.start_date AS occurred_on, 'Clinical Procedure' AS doctype
		FROM `tabClinical Procedure` cp
		INNER JOIN `tabPatient Encounter` pe ON cp.appointment = pe.appointment
		INNER JOIN `tabDental Procedure Entry` dpe ON dpe.parent = pe.name
		WHERE cp.patient = %(patient)s AND dpe.tooth = %(tooth)s
		  AND dpe.clinical_procedure = cp.name
		ORDER BY cp.creation DESC
		LIMIT 20
		""",
		{"patient": patient, "tooth": tooth},
		as_dict=True,
	)
	observations = frappe.get_all(
		"Observation",
		filters={"patient": patient, "dental_tooth": tooth, "observation_category": "Imaging"},
		fields=["name", "observation_template AS procedure_template", "creation AS occurred_on"],
		order_by="creation desc",
		limit_page_length=20,
	)
	for o in observations:
		o["doctype"] = "Observation"
	return {"procedures": procedures, "observations": observations}


@frappe.whitelist()
def create_dental_imaging_request(encounter, tooth, template):
	"""Create an imaging Service Request from the dentist's encounter."""
	enc = frappe.get_doc("Patient Encounter", encounter)
	sr = frappe.new_doc("Service Request")
	sr.patient = enc.patient
	sr.patient_name = enc.patient_name
	sr.practitioner = enc.practitioner
	sr.practitioner_name = enc.practitioner_name
	sr.medical_department = enc.medical_department
	sr.company = enc.company
	sr.template_dt = "Observation Template"
	sr.template_dn = template
	sr.dental_tooth = tooth
	sr.source_doc = "Patient Encounter"
	sr.order_group = enc.name
	sr.order_date = enc.encounter_date
	sr.order_time = enc.encounter_time or "00:00:00"
	sr.status = _resolve_code("active", "Request Status")
	sr.quantity = 1
	sr.source = "Direct"
	sr.insert()
	sr.submit()
	return {"name": sr.name, "tooth": tooth}


@frappe.whitelist()
def get_recent_imaging_for_patient(patient, limit=10):
	"""Latest imaging Observations for a patient (for the Recent Imaging strip)."""
	limit = int(limit)
	return frappe.get_all(
		"Observation",
		filters={"patient": patient, "observation_category": "Imaging"},
		fields=[
			"name",
			"observation_template",
			"dental_tooth",
			"result_attach",
			"creation",
			"description",
		],
		order_by="creation desc",
		limit_page_length=limit,
	)


@frappe.whitelist()
def get_pending_imaging_requests(encounter):
	"""Active imaging Service Requests linked to this encounter (chart annotations)."""
	if not encounter:
		return []
	# Match SR statuses that aren't completed/revoked
	excluded = []
	for code in ("completed", "revoked", "entered-in-error"):
		resolved = _resolve_code(code, "Request Status")
		if resolved:
			excluded.append(resolved)
	filters = {
		"order_group": encounter,
		"source_doc": "Patient Encounter",
		"template_dt": "Observation Template",
	}
	if excluded:
		filters["status"] = ["not in", excluded]
	return frappe.get_all(
		"Service Request",
		filters=filters,
		fields=["name", "dental_tooth", "template_dn", "status"],
		order_by="creation desc",
	)


@frappe.whitelist()
def process_imaging_request(service_request, file_url, findings=None):
	"""Radiology Tech completes an imaging request: create+submit Observation, complete SR."""
	sr = frappe.get_doc("Service Request", service_request)
	if sr.template_dt != "Observation Template":
		frappe.throw(_("Only Observation-template Service Requests can be processed via Radiology."))

	obs = frappe.new_doc("Observation")
	obs.patient = sr.patient
	obs.observation_template = sr.template_dn
	obs.observation_category = "Imaging"
	obs.dental_tooth = sr.dental_tooth
	obs.permitted_data_type = "Attach"
	obs.result_attach = file_url
	obs.description = findings or ""
	obs.service_request = sr.name
	obs.healthcare_practitioner = sr.practitioner
	obs.insert()
	obs.submit()

	completed_status = _resolve_code("completed", "Request Status") or "completed-Request Status"
	sr.db_set("status", completed_status)
	return {"observation": obs.name, "service_request": sr.name}

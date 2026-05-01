import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


DENTAL_DEPENDS_ON = "eval: doc.medical_department === 'Dental'"


def get_custom_fields():
	return {
		"Patient Encounter": [
			{
				"fieldname": "dental_section",
				"label": "Dental Chart",
				"fieldtype": "Section Break",
				"insert_after": "procedure_prescription",
				"depends_on": DENTAL_DEPENDS_ON,
				"collapsible": 1,
			},
			{
				"fieldname": "dental_chart_html",
				"label": "Dental Chart",
				"fieldtype": "HTML",
				"insert_after": "dental_section",
				"depends_on": DENTAL_DEPENDS_ON,
			},
			{
				"fieldname": "custom_dental_procedures",
				"label": "Procedures Performed",
				"fieldtype": "Table",
				"options": "Dental Procedure Entry",
				"insert_after": "dental_chart_html",
				"depends_on": DENTAL_DEPENDS_ON,
			},
			{
				"fieldname": "dental_imaging_section",
				"label": "Recent Imaging",
				"fieldtype": "Section Break",
				"insert_after": "custom_dental_procedures",
				"depends_on": DENTAL_DEPENDS_ON,
				"collapsible": 1,
			},
			{
				"fieldname": "dental_imaging_html",
				"label": "Recent Imaging",
				"fieldtype": "HTML",
				"insert_after": "dental_imaging_section",
				"depends_on": DENTAL_DEPENDS_ON,
			},
		],
		"Service Request": [
			{
				"fieldname": "dental_tooth",
				"label": "Tooth",
				"fieldtype": "Link",
				"options": "Tooth",
				"insert_after": "template_dn",
			},
		],
		"Observation": [
			{
				"fieldname": "dental_tooth",
				"label": "Tooth",
				"fieldtype": "Link",
				"options": "Tooth",
				"insert_after": "description",
			},
		],
	}


def setup_custom_fields():
	create_custom_fields(get_custom_fields(), update=True)


RADIOLOGY_ROLE = "Radiology Technician"

RADIOLOGY_PERMISSIONS = [
	("Service Request", {"read": 1, "write": 1, "create": 1, "submit": 1, "report": 1}),
	("Observation", {"read": 1, "write": 1, "create": 1, "submit": 1, "report": 1}),
	("File", {"read": 1, "write": 1, "create": 1}),
	("Patient", {"read": 1, "report": 1}),
	("Patient Encounter", {"read": 1, "report": 1}),
	("Healthcare Practitioner", {"read": 1}),
	("Tooth", {"read": 1}),
]


def setup_radiology_role():
	from frappe.permissions import add_permission, update_permission_property

	if not frappe.db.exists("Role", RADIOLOGY_ROLE):
		role = frappe.new_doc("Role")
		role.role_name = RADIOLOGY_ROLE
		role.desk_access = 1
		role.insert(ignore_permissions=True)

	for doctype, perms in RADIOLOGY_PERMISSIONS:
		if not frappe.db.exists("DocType", doctype):
			continue
		# add_permission is idempotent; it returns the row name or None if it already exists
		add_permission(doctype, RADIOLOGY_ROLE, 0)
		for prop, value in perms.items():
			update_permission_property(doctype, RADIOLOGY_ROLE, 0, prop, value)


RADIOLOGY_WORKSPACE = "Radiology"


def setup_radiology_workspace():
	if frappe.db.exists("Workspace", RADIOLOGY_WORKSPACE):
		return

	ws = frappe.new_doc("Workspace")
	ws.name = RADIOLOGY_WORKSPACE
	ws.label = RADIOLOGY_WORKSPACE
	ws.title = RADIOLOGY_WORKSPACE
	ws.icon = "scan"
	ws.module = "Corex Healthcare"
	ws.public = 1
	ws.is_hidden = 0

	ws.append("roles", {"role": RADIOLOGY_ROLE})
	ws.append("roles", {"role": "System Manager"})
	ws.append("roles", {"role": "Healthcare Administrator"})

	# Number Cards
	for card in _get_radiology_number_cards():
		_ensure_number_card(card)

	_add_radiology_shortcuts(ws)
	ws.content = _get_radiology_workspace_content()
	ws.insert(ignore_permissions=True)


def _ensure_number_card(card_def):
	if frappe.db.exists("Number Card", card_def["label"]):
		return
	nc = frappe.new_doc("Number Card")
	for k, v in card_def.items():
		setattr(nc, k, v)
	nc.insert(ignore_permissions=True)


def _get_radiology_number_cards():
	import json

	return [
		{
			"label": "Pending Imaging",
			"document_type": "Service Request",
			"function": "Count",
			"is_public": 1,
			"show_percentage_stats": 0,
			"color": "#ff9f43",
			"filters_json": json.dumps(
				[
					["Service Request", "template_dt", "=", "Observation Template", False],
					["Service Request", "status", "=", "Active", False],
					["Service Request", "docstatus", "=", 1, False],
				]
			),
		},
		{
			"label": "In Progress",
			"document_type": "Service Request",
			"function": "Count",
			"is_public": 1,
			"show_percentage_stats": 0,
			"color": "#5e64ff",
			"filters_json": json.dumps(
				[
					["Service Request", "template_dt", "=", "Observation Template", False],
					["Service Request", "status", "=", "On Hold", False],
				]
			),
		},
		{
			"label": "Completed Today",
			"document_type": "Service Request",
			"function": "Count",
			"is_public": 1,
			"show_percentage_stats": 0,
			"color": "#28a745",
			"filters_json": json.dumps(
				[
					["Service Request", "template_dt", "=", "Observation Template", False],
					["Service Request", "status", "=", "Completed", False],
					["Service Request", "modified", "Today", "Today", False],
				]
			),
		},
	]


def _get_radiology_workspace_content():
	import json
	import secrets

	def bid():
		return secrets.token_hex(5)

	blocks = [
		{
			"id": bid(),
			"type": "header",
			"data": {"text": "<span class='h4'><b>Radiology</b></span>", "col": 12},
		},
		{
			"id": bid(),
			"type": "number_card",
			"data": {"number_card_name": "Pending Imaging", "col": 4},
		},
		{
			"id": bid(),
			"type": "number_card",
			"data": {"number_card_name": "In Progress", "col": 4},
		},
		{
			"id": bid(),
			"type": "number_card",
			"data": {"number_card_name": "Completed Today", "col": 4},
		},
		{"id": bid(), "type": "spacer", "data": {"col": 12}},
		{
			"id": bid(),
			"type": "header",
			"data": {"text": "<span class='h5'>Shortcuts</span>", "col": 12},
		},
		{
			"id": bid(),
			"type": "shortcut",
			"data": {"shortcut_name": "Pending Imaging", "col": 4},
		},
		{
			"id": bid(),
			"type": "shortcut",
			"data": {"shortcut_name": "Observations", "col": 4},
		},
		{
			"id": bid(),
			"type": "shortcut",
			"data": {"shortcut_name": "Patients", "col": 4},
		},
	]
	return json.dumps(blocks)


def _add_radiology_shortcuts(ws):
	ws.append(
		"shortcuts",
		{
			"type": "DocType",
			"link_to": "Service Request",
			"label": "Pending Imaging",
			"doc_view": "List",
			"format": '{"template_dt":"Observation Template","status":"Active"}',
			"stats_filter": '{"template_dt":"Observation Template","status":"Active"}',
		},
	)
	ws.append(
		"shortcuts",
		{
			"type": "DocType",
			"link_to": "Observation",
			"label": "Observations",
			"doc_view": "List",
		},
	)
	ws.append(
		"shortcuts",
		{
			"type": "DocType",
			"link_to": "Patient",
			"label": "Patients",
			"doc_view": "List",
		},
	)


def run_demo_seed():
	"""Convenience runner that re-seeds everything idempotently:
	   bench --site dev.localhost execute corex_healthcare.setup.run_demo_seed
	"""
	from corex_healthcare.patches.v0_0_1 import (
		seed_teeth,
		seed_dental_masters,
		seed_demo_environment,
		seed_demo_patients,
	)

	setup_custom_fields()
	setup_radiology_role()
	setup_radiology_workspace()
	seed_teeth.execute()
	seed_dental_masters.execute()
	seed_demo_environment.execute()
	seed_demo_patients.execute()
	frappe.db.commit()
	print("Demo setup complete.")


def after_install():
	setup_custom_fields()
	setup_radiology_role()
	setup_radiology_workspace()

import frappe
from frappe import _


def validate(doc, method=None):
	"""Imaging Service Requests in the Dental department must reference a tooth."""
	if doc.template_dt != "Observation Template":
		return
	if doc.medical_department != "Dental":
		return
	if not doc.get("dental_tooth"):
		frappe.throw(_("Tooth is required for dental imaging requests."))

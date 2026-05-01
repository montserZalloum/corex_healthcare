import frappe


def publish_imaging_update(doc, method=None):
	"""On Observation update/submit, broadcast to clients viewing this patient's encounter."""
	if doc.observation_category != "Imaging":
		return

	frappe.publish_realtime(
		event="dental_imaging_updated",
		message={
			"patient": doc.patient,
			"observation": doc.name,
			"tooth": doc.get("dental_tooth"),
			"modified": str(doc.modified),
			"result_attach": doc.get("result_attach"),
		},
		after_commit=True,
		user="all",
	)

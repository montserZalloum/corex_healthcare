// Tooth-click dialog: Procedures / Imaging / History tabs.
// Used by patient_encounter.js — `corex.dental_dialog.open(frm, tooth)`.

frappe.provide("corex.dental_dialog");

corex.dental_dialog.open = async function (frm, tooth) {
	const titleParts = [tooth.tooth_number, tooth.tooth_name];
	if (tooth.tooth_name_ar) titleParts.push(`(${tooth.tooth_name_ar})`);

	const d = new frappe.ui.Dialog({
		title: `${__("Tooth")} ${titleParts.join(" — ")}`,
		size: "large",
	});

	const $body = d.$body;
	$body.html(`
		<ul class="nav nav-tabs" role="tablist" id="dental-dialog-tabs">
			<li class="nav-item"><a class="nav-link active" data-tab="procedures" href="#">${__("Procedures")}</a></li>
			<li class="nav-item"><a class="nav-link" data-tab="imaging" href="#">${__("Imaging")}</a></li>
			<li class="nav-item"><a class="nav-link" data-tab="history" href="#">${__("History")}</a></li>
		</ul>
		<div class="tab-content" style="padding-top: 12px;">
			<input type="text" class="form-control dental-dialog-search" placeholder="${__("Search…")}" />
			<div class="dental-tab-pane" data-pane="procedures">
				<div class="dental-procedure-list"><div class="dental-empty-state">${__("Loading…")}</div></div>
				<div style="margin-top: 12px;">
					<label>${__("Notes")}</label>
					<textarea class="form-control dental-procedure-notes" rows="2"></textarea>
				</div>
			</div>
			<div class="dental-tab-pane" data-pane="imaging" style="display: none;">
				<div class="dental-imaging-list"><div class="dental-empty-state">${__("Loading…")}</div></div>
			</div>
			<div class="dental-tab-pane" data-pane="history" style="display: none;">
				<div class="dental-history-list"><div class="dental-empty-state">${__("Loading…")}</div></div>
			</div>
		</div>
	`);

	const state = {
		activeTab: "procedures",
		selectedProcedure: null,
		selectedProcedureRate: null,
		selectedImaging: null,
		procedures: [],
		imaging: [],
	};

	const setPrimaryAction = () => {
		const primaryBtn = d.get_primary_btn();
		if (state.activeTab === "procedures") {
			primaryBtn.removeClass("hide");
			d.set_primary_action(__("Add to Session"), () => {
				if (!state.selectedProcedure) {
					frappe.show_alert({ message: __("Please select a procedure."), indicator: "orange" });
					return;
				}
				addProcedureRow();
				d.hide();
			});
		} else if (state.activeTab === "imaging") {
			primaryBtn.removeClass("hide");
			d.set_primary_action(__("Send Request"), async () => {
				if (!state.selectedImaging) {
					frappe.show_alert({ message: __("Please select an imaging template."), indicator: "orange" });
					return;
				}
				if (!frm.doc.name || frm.is_dirty()) {
					frappe.show_alert({
						message: __("Please save the encounter before requesting imaging."),
						indicator: "orange",
					});
					return;
				}
				try {
					const r = await frappe.call({
						method: "corex_healthcare.api.create_dental_imaging_request",
						args: {
							encounter: frm.doc.name,
							tooth: tooth.name,
							template: state.selectedImaging,
						},
					});
					frappe.show_alert({
						message: __("Imaging request sent for tooth {0}", [tooth.tooth_number]),
						indicator: "green",
					});
					d.hide();
					corex.dental.render_recent_imaging(frm);
				} catch (e) {
					// frappe shows the error
				}
			});
		} else {
			// history tab — hide the primary button
			primaryBtn.addClass("hide");
		}
	};

	const switchTab = (tab) => {
		state.activeTab = tab;
		$body.find(".nav-link").removeClass("active");
		$body.find(`.nav-link[data-tab="${tab}"]`).addClass("active");
		$body.find(".dental-tab-pane").hide();
		$body.find(`.dental-tab-pane[data-pane="${tab}"]`).show();
		$body.find(".dental-dialog-search").val("");
		setPrimaryAction();
		if (tab === "history") {
			loadHistory();
		}
	};

	const renderProcedures = (filter = "") => {
		const $list = $body.find(".dental-procedure-list");
		const items = state.procedures.filter((p) =>
			!filter || (p.template || "").toLowerCase().includes(filter.toLowerCase())
		);
		if (!items.length) {
			$list.html(`<div class="dental-empty-state">${__("No matching procedures.")}</div>`);
			return;
		}
		$list.html(
			items
				.map(
					(p) => `
			<div class="dental-procedure-item" data-name="${p.name}" data-rate="${p.rate || 0}">
				<div class="name">${frappe.utils.escape_html(p.template)}</div>
				<div class="rate">${format_currency(p.rate || 0)}</div>
			</div>
		`
				)
				.join("")
		);
		$list.find(".dental-procedure-item").on("click", function () {
			$list.find(".dental-procedure-item").removeClass("selected");
			$(this).addClass("selected");
			state.selectedProcedure = $(this).data("name");
			state.selectedProcedureRate = $(this).data("rate");
		});
	};

	const renderImaging = (filter = "") => {
		const $list = $body.find(".dental-imaging-list");
		const items = state.imaging.filter((i) =>
			!filter || (i.observation || "").toLowerCase().includes(filter.toLowerCase())
		);
		if (!items.length) {
			$list.html(`<div class="dental-empty-state">${__("No matching imaging templates.")}</div>`);
			return;
		}
		$list.html(
			items
				.map(
					(i) => `
			<div class="dental-imaging-item" data-name="${i.name}">
				<div class="name">${frappe.utils.escape_html(i.observation)}</div>
				<div class="rate">${format_currency(i.rate || 0)}</div>
			</div>
		`
				)
				.join("")
		);
		$list.find(".dental-imaging-item").on("click", function () {
			$list.find(".dental-imaging-item").removeClass("selected");
			$(this).addClass("selected");
			state.selectedImaging = $(this).data("name");
		});
	};

	const loadHistory = async () => {
		const $list = $body.find(".dental-history-list");
		$list.html(`<div class="dental-empty-state">${__("Loading…")}</div>`);
		if (!frm.doc.patient) {
			$list.html(`<div class="dental-empty-state">${__("Save the encounter to view history.")}</div>`);
			return;
		}
		const r = await frappe.call({
			method: "corex_healthcare.api.get_tooth_history",
			args: { patient: frm.doc.patient, tooth: tooth.name },
		});
		const data = r.message || { procedures: [], observations: [] };
		const rows = [];
		(data.procedures || []).forEach((p) =>
			rows.push({
				label: __("Procedure"),
				name: p.procedure_template || p.name,
				when: p.occurred_on,
				link: `/app/clinical-procedure/${p.name}`,
			})
		);
		(data.observations || []).forEach((o) =>
			rows.push({
				label: __("Imaging"),
				name: o.procedure_template || o.name,
				when: o.occurred_on,
				link: `/app/observation/${o.name}`,
			})
		);
		if (!rows.length) {
			$list.html(`<div class="dental-empty-state">${__("No prior history on this tooth.")}</div>`);
			return;
		}
		$list.html(
			rows
				.map(
					(r) => `
			<div class="dental-history-item">
				<div><strong>${r.label}:</strong> ${frappe.utils.escape_html(r.name)}</div>
				<div class="when" style="font-size: 11px; color: var(--text-muted);">
					${r.when ? frappe.datetime.comment_when(r.when) : ""} ·
					<a href="${r.link}" target="_blank">${__("Open")}</a>
				</div>
			</div>
		`
				)
				.join("")
		);
	};

	const addProcedureRow = () => {
		const proc = state.procedures.find((p) => p.name === state.selectedProcedure);
		const notes = $body.find(".dental-procedure-notes").val();
		const row = frm.add_child("custom_dental_procedures", {
			tooth: tooth.name,
			tooth_label: tooth.tooth_name,
			procedure_template: state.selectedProcedure,
			procedure_name: proc ? proc.template : "",
			rate: state.selectedProcedureRate || 0,
			notes: notes || "",
		});
		frm.refresh_field("custom_dental_procedures");
		corex.dental.refresh_chart_annotations(frm);
		frappe.show_alert({
			message: __("Added {0} for tooth {1}", [proc ? proc.template : "procedure", tooth.tooth_number]),
			indicator: "green",
		});
	};

	$body.find(".nav-link").on("click", function (e) {
		e.preventDefault();
		switchTab($(this).data("tab"));
	});

	$body.find(".dental-dialog-search").on("input", function () {
		const v = $(this).val();
		if (state.activeTab === "procedures") renderProcedures(v);
		else if (state.activeTab === "imaging") renderImaging(v);
	});

	d.show();
	setPrimaryAction();

	// Load procedures and imaging in parallel
	const [procRes, imgRes] = await Promise.all([
		frappe.call({ method: "corex_healthcare.api.get_dental_procedures" }),
		frappe.call({ method: "corex_healthcare.api.get_dental_imaging_templates" }),
	]);
	state.procedures = procRes.message || [];
	state.imaging = imgRes.message || [];
	renderProcedures();
	renderImaging();
};

import frappe


TEETH = [
	# (number, quadrant, position, type, en, ar)
	("18", "Upper Right", 8, "Molar", "Upper Right Third Molar", "الرحى الثالثة العلوية اليمنى"),
	("17", "Upper Right", 7, "Molar", "Upper Right Second Molar", "الرحى الثانية العلوية اليمنى"),
	("16", "Upper Right", 6, "Molar", "Upper Right First Molar", "الرحى الأولى العلوية اليمنى"),
	("15", "Upper Right", 5, "Premolar", "Upper Right Second Premolar", "الضاحك الثاني العلوي الأيمن"),
	("14", "Upper Right", 4, "Premolar", "Upper Right First Premolar", "الضاحك الأول العلوي الأيمن"),
	("13", "Upper Right", 3, "Canine", "Upper Right Canine", "الناب العلوي الأيمن"),
	("12", "Upper Right", 2, "Incisor", "Upper Right Lateral Incisor", "الرباعية العلوية اليمنى"),
	("11", "Upper Right", 1, "Incisor", "Upper Right Central Incisor", "الثنية العلوية اليمنى"),
	("21", "Upper Left", 1, "Incisor", "Upper Left Central Incisor", "الثنية العلوية اليسرى"),
	("22", "Upper Left", 2, "Incisor", "Upper Left Lateral Incisor", "الرباعية العلوية اليسرى"),
	("23", "Upper Left", 3, "Canine", "Upper Left Canine", "الناب العلوي الأيسر"),
	("24", "Upper Left", 4, "Premolar", "Upper Left First Premolar", "الضاحك الأول العلوي الأيسر"),
	("25", "Upper Left", 5, "Premolar", "Upper Left Second Premolar", "الضاحك الثاني العلوي الأيسر"),
	("26", "Upper Left", 6, "Molar", "Upper Left First Molar", "الرحى الأولى العلوية اليسرى"),
	("27", "Upper Left", 7, "Molar", "Upper Left Second Molar", "الرحى الثانية العلوية اليسرى"),
	("28", "Upper Left", 8, "Molar", "Upper Left Third Molar", "الرحى الثالثة العلوية اليسرى"),
	("38", "Lower Left", 8, "Molar", "Lower Left Third Molar", "الرحى الثالثة السفلية اليسرى"),
	("37", "Lower Left", 7, "Molar", "Lower Left Second Molar", "الرحى الثانية السفلية اليسرى"),
	("36", "Lower Left", 6, "Molar", "Lower Left First Molar", "الرحى الأولى السفلية اليسرى"),
	("35", "Lower Left", 5, "Premolar", "Lower Left Second Premolar", "الضاحك الثاني السفلي الأيسر"),
	("34", "Lower Left", 4, "Premolar", "Lower Left First Premolar", "الضاحك الأول السفلي الأيسر"),
	("33", "Lower Left", 3, "Canine", "Lower Left Canine", "الناب السفلي الأيسر"),
	("32", "Lower Left", 2, "Incisor", "Lower Left Lateral Incisor", "الرباعية السفلية اليسرى"),
	("31", "Lower Left", 1, "Incisor", "Lower Left Central Incisor", "الثنية السفلية اليسرى"),
	("41", "Lower Right", 1, "Incisor", "Lower Right Central Incisor", "الثنية السفلية اليمنى"),
	("42", "Lower Right", 2, "Incisor", "Lower Right Lateral Incisor", "الرباعية السفلية اليمنى"),
	("43", "Lower Right", 3, "Canine", "Lower Right Canine", "الناب السفلي الأيمن"),
	("44", "Lower Right", 4, "Premolar", "Lower Right First Premolar", "الضاحك الأول السفلي الأيمن"),
	("45", "Lower Right", 5, "Premolar", "Lower Right Second Premolar", "الضاحك الثاني السفلي الأيمن"),
	("46", "Lower Right", 6, "Molar", "Lower Right First Molar", "الرحى الأولى السفلية اليمنى"),
	("47", "Lower Right", 7, "Molar", "Lower Right Second Molar", "الرحى الثانية السفلية اليمنى"),
	("48", "Lower Right", 8, "Molar", "Lower Right Third Molar", "الرحى الثالثة السفلية اليمنى"),
]


def execute():
	for number, quadrant, position, ttype, en, ar in TEETH:
		if frappe.db.exists("Tooth", number):
			continue
		t = frappe.new_doc("Tooth")
		t.tooth_number = number
		t.quadrant = quadrant
		t.position_in_quadrant = position
		t.tooth_type = ttype
		t.tooth_name = en
		t.tooth_name_ar = ar
		t.is_active = 1
		t.insert(ignore_permissions=True)
	frappe.db.commit()

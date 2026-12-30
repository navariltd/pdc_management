# Copyright (c) 2026, Vinay Mishra and contributors
# License: MIT. See LICENSE

import frappe

# Doctypes the app adds a read-only `cheque` link to. The fields are shipped as exported
# customizations under pdc_management/custom/ and synced automatically on install and migrate;
# they are named here only so they can be removed again on uninstall.
CHEQUE_LINK_DOCTYPES = ("Journal Entry", "Payment Entry")


def after_install():
	add_accounting_dimensions()
	setup_companies()
	migrate_receipt_posting_method()


def after_migrate():
	add_accounting_dimensions()
	migrate_receipt_posting_method()


def migrate_receipt_posting_method():
	"""Give every company a received-cheque posting method, once, on upgrade.

	The old global 'Post Journal Entry When a Received Cheque Is Submitted' check becomes
	'Journal Entry on Submission' per company; unchecking it (settle on clearance) becomes
	'Payment Entry on Clearance'. Rows that already carry a method are left untouched."""
	from pdc_management.utils import POST_ON_CLEARANCE, POST_ON_SUBMIT

	settings = frappe.get_single("Cheque Settings")
	pending = [row for row in settings.company_accounts if not row.receipt_posting_method]
	if not pending:
		return
	# The old flag may still sit in tabSingles after its field is gone; default to posting on submit.
	old_flag = frappe.db.get_singles_dict("Cheque Settings").get("post_received_cheques_on_submit")
	method = POST_ON_CLEARANCE if old_flag == "0" else POST_ON_SUBMIT
	for row in pending:
		row.receipt_posting_method = method
	settings.flags.ignore_permissions = True
	settings.save()


def add_accounting_dimensions():
	"""Dimensions created before the app was installed; ERPNext adds later ones itself."""
	from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
		create_accounting_dimensions_for_doctype,
	)

	create_accounting_dimensions_for_doctype("Cheque")


def before_uninstall():
	# The `cheque` link shipped on other apps' doctypes as a customization, plus the accounting
	# dimension fields ERPNext added to the app's own Cheque doctype.
	for doctype in CHEQUE_LINK_DOCTYPES:
		name = frappe.db.get_value("Custom Field", {"dt": doctype, "fieldname": "cheque"})
		if name:
			frappe.delete_doc("Custom Field", name, ignore_permissions=True)
	for name in frappe.get_all("Custom Field", filters={"dt": "Cheque"}, pluck="name"):
		frappe.delete_doc("Custom Field", name, ignore_permissions=True)


def setup_companies():
	"""Add a settings row per existing company, reusing accounts that already exist by name."""
	from pdc_management.utils import POST_ON_SUBMIT

	settings = frappe.get_single("Cheque Settings")
	listed = {row.company for row in settings.company_accounts}
	for company in frappe.get_all("Company", pluck="name"):
		if company in listed:
			continue
		row = {"company": company, "receipt_posting_method": POST_ON_SUBMIT}
		for fieldname, account_name in (
			("cheques_in_hand_account", "Cheques in Hand"),
			("cheques_issued_account", "Cheques Issued"),
			("bank_charges_account", "Cheque Bounce Charges"),
		):
			row[fieldname] = frappe.db.get_value(
				"Account", {"company": company, "account_name": account_name, "is_group": 0}, "name"
			)
		settings.append("company_accounts", row)
	settings.flags.ignore_permissions = True
	settings.save()

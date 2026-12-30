# Copyright (c) 2026, Vinay Mishra and contributors
# License: MIT. See LICENSE

import frappe
from frappe import _

from pdc_management.accounting import IN_CHEQUE_ACTION


def prevent_direct_cancel(doc, method=None):
	"""Payment Entries of a cheque change only through the cheque, so its status and the books agree."""
	if doc.get("cheque") and not frappe.flags.get(IN_CHEQUE_ACTION):
		frappe.throw(
			_("This entry belongs to cheque {0}. Use Undo Last Step or Cancel on the cheque.").format(
				frappe.utils.get_link_to_form("Cheque", doc.cheque)
			),
			title=_("Posted by a Cheque"),
		)


def keep_cheque_link_on_cancel(doc, method=None):
	"""ERPNext's Payment Entry on_cancel overwrites ignore_linked_doctypes, dropping the Cheque that
	owns the entry. Re-add it here (this hook runs after that reset, before the link check) so the
	cheque's own Undo Last Step and Cancel can cancel the entry."""
	if doc.get("cheque") and frappe.flags.get(IN_CHEQUE_ACTION):
		existing = tuple(doc.get("ignore_linked_doctypes") or ())
		doc.ignore_linked_doctypes = (*existing, "Cheque", "Cheque Event")

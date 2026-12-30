# Copyright (c) 2026, Vinay Mishra and contributors
# License: MIT. See LICENSE

"""Payment Entries posted by a received cheque (money inwards).

A received cheque settles the party through a Payment Entry: its receipt into Cheques in Hand
when posted on submission, or straight into the bank when posted on clearance. Issued cheques and
every reversal stay on Journal Entries (see accounting.py)."""

from __future__ import annotations

import frappe
from frappe.utils import flt

from pdc_management import accounting


def post_receipt(cheque, posting_date, paid_to_account: str, clearance_date=None, exchange_rate=None) -> str:
	"""A received cheque's money-in as a Payment Entry: paid from the party's account into the
	given holding or bank account, allocated across the cheque's invoices with any remainder on
	account. `exchange_rate` sets the rate into a party-currency bank at clearance. Returns the
	Payment Entry name."""
	company_currency = cheque.company_currency
	paid_to_currency = frappe.get_cached_value("Account", paid_to_account, "account_currency")

	pe = frappe.new_doc("Payment Entry")
	pe.payment_type = "Receive"
	pe.company = cheque.company
	pe.posting_date = posting_date
	pe.mode_of_payment = cheque.mode_of_payment
	pe.party_type = cheque.party_type
	pe.party = cheque.party
	pe.paid_from = cheque.party_account
	pe.paid_from_account_currency = cheque.party_account_currency
	pe.paid_to = paid_to_account
	pe.paid_to_account_currency = paid_to_currency

	# The money comes in at this rate (the clearance rate when settling straight to the bank, else
	# the cheque's rate). The Payment Entry books the gain or loss against the invoice's own rate.
	settlement_rate = flt(exchange_rate or cheque.exchange_rate)
	pe.paid_amount = flt(cheque.amount)
	pe.source_exchange_rate = settlement_rate
	if paid_to_currency == company_currency:
		pe.received_amount = flt(flt(cheque.amount) * settlement_rate, cheque.precision("base_amount"))
		pe.target_exchange_rate = 1
	else:
		# validate_bank_account limits the bank to company or party currency; a party-currency
		# account takes the amount as it is, at the settlement rate.
		pe.received_amount = flt(cheque.amount)
		pe.target_exchange_rate = settlement_rate

	pe.reference_no = cheque.cheque_no
	pe.reference_date = cheque.cheque_date
	pe.cheque = cheque.name

	for row in cheque.references:
		pe.append(
			"references",
			{
				"reference_doctype": row.reference_doctype,
				"reference_name": row.reference_name,
				"allocated_amount": flt(row.allocated_amount),
			},
		)

	for fieldname, value in accounting.dimension_values(cheque).items():
		if value and pe.meta.has_field(fieldname):
			pe.set(fieldname, value)

	pe.flags.ignore_permissions = True
	with accounting.in_cheque_action():
		pe.insert()
		pe.submit()
	if clearance_date:
		pe.db_set("clearance_date", clearance_date, update_modified=False)
	return pe.name

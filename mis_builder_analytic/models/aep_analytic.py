# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
"""Analytic accounts as the account model of a MIS report.

mis_builder 18.0 assumes the report's account model is account.account and
filters it by ``company_ids``. When the actuals source is
account.analytic.line, the accounts are analytic accounts, which only have
an optional ``company_id`` (an analytic account without company is shared),
so every report on analytic lines failed with "Invalid field
account.analytic.account.company_ids". The account lookup is used by the
report computation and by the drilldown, which both build their own
AccountingExpressionProcessor, so it is adapted on the classes themselves.
account.account keeps the original mis_builder behaviour.
"""

from odoo.osv import expression

from odoo.addons.mis_builder.models.aep import AccountingExpressionProcessor
from odoo.addons.mis_builder.models.kpimatrix import KpiMatrix


def _has_company_ids(model):
    return "company_ids" in model._fields


_done_parsing = AccountingExpressionProcessor.done_parsing
_get_account_name = KpiMatrix._get_account_name


def done_parsing(self):
    """Replace account domains by account ids in map (company_id variant)"""
    if _has_company_ids(self._account_model):
        return _done_parsing(self)
    for key, acc_domains in self._map_account_ids.items():
        all_account_ids = set()
        for acc_domain in acc_domains:
            account_ids = []
            for company in self.companies:
                acc_domain_with_company = expression.AND(
                    [acc_domain, [("company_id", "in", [company.id, False])]]
                )
                account_ids += (
                    self._account_model.with_company(company)
                    .search(acc_domain_with_company)
                    .ids
                )
            self._account_ids_by_acc_domain[acc_domain].update(account_ids)
            all_account_ids.update(account_ids)
        self._map_account_ids[key] = list(all_account_ids)


def get_account_name(self, account):
    if _has_company_ids(account):
        return _get_account_name(self, account)
    name = account.display_name
    if self._companies and len(self._companies) > 1 and account.company_id:
        name = f"{name} [{account.company_id.name}]"
    return name


AccountingExpressionProcessor.done_parsing = done_parsing
KpiMatrix._get_account_name = get_account_name

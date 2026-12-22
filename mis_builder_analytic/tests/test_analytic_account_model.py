# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAnalyticAccountModel(TransactionCase):
    """A report on account.analytic.line has analytic accounts as accounts"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        plan = cls.env["account.analytic.plan"].create({"name": "Sucursales"})
        cls.branch = cls.env["account.analytic.account"].create(
            {"name": "Montero", "code": "MON", "plan_id": plan.id,
             "company_id": cls.company.id}
        )
        cls.shared = cls.env["account.analytic.account"].create(
            {"name": "Compartida", "code": "SHR", "plan_id": plan.id,
             "company_id": False}
        )
        for account, amount in ((cls.branch, 100.0), (cls.branch, -30.0),
                                (cls.shared, 50.0)):
            cls.env["account.analytic.line"].create({
                "name": "test", "account_id": account.id, "amount": amount,
                "date": "2026-06-15", "company_id": cls.company.id,
            })
        source = cls.env["ir.model"]._get("account.analytic.line")
        cls.report = cls.env["mis.report"].create({
            "name": "Por sucursal", "move_lines_source": source.id,
        })
        cls.kpi_all = cls.env["mis.report.kpi"].create({
            "report_id": cls.report.id, "name": "todo", "description": "Todo",
            "expression": "balp[]", "auto_expand_accounts": True,
        })
        cls.env["mis.report.kpi"].create({
            "report_id": cls.report.id, "name": "montero",
            "description": "Montero", "expression": "balp[('code', '=', 'MON')]",
        })
        cls.instance = cls.env["mis.report.instance"].create({
            "name": "Por sucursal 2026", "report_id": cls.report.id,
            "company_id": cls.company.id,
            "period_ids": [(0, 0, {
                "name": "2026", "mode": "fix", "source": "actuals",
                "manual_date_from": "2026-01-01", "manual_date_to": "2026-12-31",
            })],
        })

    def test_account_model(self):
        self.assertEqual(self.report.account_model, "account.analytic.account")

    def test_account_lookup(self):
        # core account.analytic.line has no debit/credit, so the full
        # computation needs a module adding them; the account lookup that
        # used to fail on company_ids is checked here
        aep = self.report._prepare_aep(self.company)
        account_ids = set()
        for ids in aep._map_account_ids.values():
            account_ids.update(ids)
        # analytic accounts without company are shared by every company
        self.assertTrue({self.branch.id, self.shared.id} <= account_ids)
        by_domain = aep._account_ids_by_acc_domain
        self.assertEqual(by_domain[(("code", "=", "MON"),)], {self.branch.id})

    def test_account_names(self):
        matrix = self.report.prepare_kpi_matrix(self.company)
        self.assertEqual(matrix._get_account_name(self.branch), self.branch.display_name)
        other = self.env["res.company"].create({"name": "Otra"})
        matrix = self.report.prepare_kpi_matrix(self.company | other)
        self.assertEqual(
            matrix._get_account_name(self.branch),
            f"{self.branch.display_name} [{self.company.name}]",
        )

    def test_drilldown(self):
        period = self.instance.period_ids
        action = self.instance.drilldown({
            "period_id": period.id, "expr": "balp[]", "kpi_id": self.kpi_all.id,
            "account_id": self.branch.id,
        })
        self.assertEqual(action["res_model"], "account.analytic.line")
        lines = self.env["account.analytic.line"].search(action["domain"])
        self.assertEqual(sum(lines.mapped("amount")), 70.0)

"""Black-box unit tests for the public CVE reporting interfaces."""

from contextlib import ExitStack
from unittest import TestCase
from unittest.mock import Mock, patch

from workflows.report_cve import (
    Connection,
    EmailParams,
    ResourceNotFound,
    SeverityLevel,
    build_email_params,
    report_cve,
)

SENDER = "security@example.org"
ALICE = "alice@example.org"
BOB = "bob@example.org"


def make_hit(cve_id, package="openssl", version="1.0"):
    """Return a vulnerability record matching the Wazuh response format."""
    return {
        "_source": {
            "vulnerability": {"id": cve_id},
            "package": {"name": package, "version": version},
        }
    }


class TestBuildEmailParams(TestCase):
    """Verify the email configuration returned by the public builder."""

    def test_email_configuration(self):
        """Preserve delivery settings and configure the report and footer."""
        data = {"server-1": ("vm-1", "project-1", {"openssl-1.0": ["CVE-1"]})}
        settings = {
            "email_from": SENDER,
            "email_to": [ALICE],
            "email_cc": [BOB],
            "subject": "Security report",
            "as_html": True,
        }
        result = build_email_params("CRITICAL", data, **settings)

        self.assertIsInstance(result, EmailParams)
        for name, value in settings.items():
            self.assertEqual(getattr(result, name), value)
        self.assertEqual(
            [template.template_name for template in result.email_templates],
            ["report_cve", "footer"],
        )
        self.assertEqual(
            result.email_templates[0].template_params,
            {"severity_level": "CRITICAL", "cve_data": data},
        )
        self.assertEqual(result.email_templates[1].template_params, {})

    def test_empty_report_data(self):
        """Allow an empty vulnerability report to be configured."""
        result = build_email_params(
            "HIGH",
            {},
            email_from=SENDER,
            email_to=[ALICE],
            email_cc=None,
            subject="Security report",
            as_html=True,
        )
        self.assertEqual(
            result.email_templates[0].template_params,
            {"severity_level": "HIGH", "cve_data": {}},
        )


class TestReportCve(TestCase):
    """Verify notifications produced by the public reporting action."""

    def setUp(self):
        """Replace external service boundaries without patching report helpers."""
        stack = ExitStack()
        self.addCleanup(stack.close)
        # Patch dependencies where the reporting module looks them up.
        self.services = {
            name: stack.enter_context(patch(f"workflows.report_cve.{name}"))
            for name in (
                "_query_agents",
                "_get_openstack_agents",
                "get_cve_list_for_agent",
                "get_server_owner_email",
                "get_server_name",
                "get_project_name",
                "Emailer",
            )
        }
        self.connection = Mock(spec=Connection)
        self.wazuh = Mock()
        self.wazuh.api_endpoint = "https://wazuh.example.org"
        self.wazuh.get_api_token.return_value = "test-token"
        self.smtp = Mock()
        self.services["_query_agents"].return_value = []
        self.services["_get_openstack_agents"].return_value = []
        self.services["get_cve_list_for_agent"].return_value = []
        self.services["get_server_owner_email"].return_value = ALICE
        self.services["get_server_name"].side_effect = (
            lambda _conn, server_id: f"vm-{server_id}"
        )
        self.services["get_project_name"].return_value = "project-1"

    def configure_servers(self, *server_ids):
        """Supply OpenStack agents through the external discovery interface."""
        agents = [{"id": server_id} for server_id in server_ids]
        self.services["_query_agents"].return_value = agents
        self.services["_get_openstack_agents"].return_value = list(
            zip(agents, server_ids)
        )

    def configure_hits(self, hits):
        """Supply vulnerabilities indexed by agent ID and severity."""
        self.services["get_cve_list_for_agent"].side_effect = (
            lambda _account, agent_id, severity: hits.get((agent_id, severity), [])
        )

    def run_report(self):
        """Invoke the public reporting action and collect outgoing emails."""
        report_cve(self.connection, self.wazuh, self.smtp, SENDER)
        delivery = self.services["Emailer"].return_value.send_emails
        return [email for call in delivery.call_args_list for email in call.args[0]]

    def assert_report(self, email, recipient, severity, data):
        """Check the recipient, delivery settings and report template payload."""
        self.assertEqual(email.email_to, [recipient])
        self.assertEqual(email.email_from, SENDER)
        self.assertIsNone(email.email_cc)
        self.assertTrue(email.as_html)
        self.assertEqual(
            email.subject,
            f"ACTION REQUIRED: ({severity}) CVEs affecting OpenStack Virtual Machines",
        )
        self.assertEqual(email.email_templates[0].template_name, "report_cve")
        self.assertEqual(
            email.email_templates[0].template_params,
            {"severity_level": severity, "cve_data": data},
        )

    def test_no_agents(self):
        """Send no notifications when no eligible servers exist."""
        self.assertEqual(self.run_report(), [])

    def test_no_vulnerabilities(self):
        """Send no notifications when eligible servers have no relevant CVEs."""
        self.configure_servers("1", "2")
        self.assertEqual(self.run_report(), [])

    def test_each_severity_reported_separately(self):
        """Send separate reports for critical and high severity vulnerabilities."""
        self.configure_servers("1")
        self.configure_hits(
            {
                ("1", SeverityLevel.CRITICAL): [make_hit("CVE-1")],
                ("1", SeverityLevel.HIGH): [make_hit("CVE-2")],
            }
        )
        emails = self.run_report()
        self.assertEqual(len(emails), 2)
        by_severity = {
            email.email_templates[0].template_params["severity_level"]: email
            for email in emails
        }
        for severity, cve_id in (("CRITICAL", "CVE-1"), ("HIGH", "CVE-2")):
            with self.subTest(severity=severity):
                self.assert_report(
                    by_severity[severity],
                    ALICE,
                    severity,
                    {"1": ("vm-1", "project-1", {"openssl-1.0": [cve_id]})},
                )

    def test_group_servers_and_packages_by_owner(self):
        """Combine one owner's servers and group CVEs by package and version."""
        self.configure_servers("1", "2")
        self.configure_hits(
            {
                ("1", SeverityLevel.CRITICAL): [
                    make_hit("CVE-1"),
                    make_hit("CVE-2"),
                    make_hit("CVE-3", version="2.0"),
                    make_hit("CVE-4", package="curl"),
                ],
                ("2", SeverityLevel.CRITICAL): [make_hit("CVE-5")],
            }
        )
        emails = self.run_report()
        self.assertEqual(len(emails), 1)
        self.assert_report(
            emails[0],
            ALICE,
            "CRITICAL",
            {
                "1": (
                    "vm-1",
                    "project-1",
                    {
                        "openssl-1.0": ["CVE-1", "CVE-2"],
                        "openssl-2.0": ["CVE-3"],
                        "curl-1.0": ["CVE-4"],
                    },
                ),
                "2": ("vm-2", "project-1", {"openssl-1.0": ["CVE-5"]}),
            },
        )

    def test_owners_receive_only_their_own_servers(self):
        """Prevent vulnerability details from being disclosed to other owners."""
        self.configure_servers("1", "2")
        self.services["get_server_owner_email"].side_effect = lambda _conn, server_id: {
            "1": ALICE,
            "2": BOB,
        }[server_id]
        self.configure_hits(
            {
                ("1", SeverityLevel.HIGH): [make_hit("CVE-1")],
                ("2", SeverityLevel.HIGH): [make_hit("CVE-2")],
            }
        )
        emails = self.run_report()
        self.assertEqual(len(emails), 2)
        by_owner = {email.email_to[0]: email for email in emails}
        for owner, server_id in ((ALICE, "1"), (BOB, "2")):
            with self.subTest(owner=owner):
                self.assert_report(
                    by_owner[owner],
                    owner,
                    "HIGH",
                    {
                        server_id: (
                            f"vm-{server_id}",
                            "project-1",
                            {"openssl-1.0": [f"CVE-{server_id}"]},
                        )
                    },
                )

    def test_missing_owner_email(self):
        """Skip a server without an owner email and notify other owners."""
        self.configure_servers("1", "2", "3")
        self.configure_hits(
            {
                ("1", SeverityLevel.HIGH): [make_hit("CVE-1")],
                ("2", SeverityLevel.HIGH): [make_hit("CVE-2")],
            }
        )
        self.services["get_server_owner_email"].side_effect = [
            ResourceNotFound("No owner email"),
            ALICE,
        ]
        emails = self.run_report()
        self.assertEqual(len(emails), 1)
        self.assert_report(
            emails[0],
            ALICE,
            "HIGH",
            {"2": ("vm-2", "project-1", {"openssl-1.0": ["CVE-2"]})},
        )

    def test_delivery_failure_propagates(self):
        """Expose delivery failures to the caller instead of hiding them."""
        self.configure_servers("1")
        self.configure_hits({("1", SeverityLevel.CRITICAL): [make_hit("CVE-1")]})
        self.services["Emailer"].return_value.send_emails.side_effect = OSError(
            "SMTP unavailable"
        )
        with self.assertRaisesRegex(OSError, "SMTP unavailable"):
            self.run_report()

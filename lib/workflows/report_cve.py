"""
Action to identify all OpenStack Servers affected
by cybersecurity vulnerabilities (CVEs) with severity levels:
    * CRITICAL
    * HIGH

After identifying the Servers affected by CVEs,
email notifications are sent to the Users owning those Servers.

The current strategy is as follows:

    * we treat the set of CRITICAL CVEs and HIGH CVEs separately

    * for each severity level:

        * we first identify the list of Wazuh Agents that correspond to
          OpenStack Servers
          We only indentify the Wazuh Agents that are currently ACTIVE.
          This is to prevent getting information about OpenStack Servers
          that do not exist anymore.

        * for each one of these Wazuh agents, we query the Wazuh Indexer
          to get the entire list of CVEs of that severity affecting it

        * we update a global nested dictionary with the relevant information
          for each CVE returned by the queries to the Indexer
          The first level dictionary is for each User, identified by
          their email address
          the second level dictionary is for each OpenStack Server belonging
          to that User
          the third level dictionary includes the list of affected packages
          on that Server and the list of CVEs affecting each one of those
          packages

        * this nested dictionary structure is then passed to the email template
          and a proper email is built and sent to the Users
"""

# ==============================================================================
#   TO DO
#
#   * the developers of automation shouldn't need to know the internal details
#     of the "hits". Also, code for actions shouldn't need to change if the
#     layout of the "hits" changes.
#     The Wazuh API should hide those details.
#     Maybe with a class Hit with attributes like "package_name" and "cve_id"
#
#   * the developers of automation shouldn't need to know the internal details
#     of the query string for the call to the Indexer
#     The Wazuh API should hide those details.
#     Maybe with a class QueryString with options like self.status = ACTIVE
#     or self.host_type = OPENSTACK_SERVER / OPENSTACK_HYPERVISOR
# ==============================================================================

from typing import Dict
import logging
from openstack.connection import Connection
from openstack.exceptions import ResourceNotFound
from apis.wazuh_api.structs.wazuh_account import WazuhAccount
from apis.openstack_api.openstack_server import (
    get_server_owner_email,
    get_project_name,
    get_server_name,
)
from apis.wazuh_api.wazuh_query_agents import _query_agents, _get_openstack_agents
from apis.wazuh_api.indexer_query_agents import get_cve_list_for_agent
from apis.wazuh_api.enums.severity_level import SeverityLevel

from apis.email_api.emailer import Emailer
from apis.email_api.structs.email_params import EmailParams
from apis.email_api.structs.email_template_details import EmailTemplateDetails
from apis.email_api.structs.smtp_account import SMTPAccount

logger = logging.getLogger(__name__)


def build_email_params(
    severity_level: str, cve_data: Dict, **email_params_kwargs
) -> EmailParams:
    """
    Builds email params dataclass which will be used to configure how to send the email
    :param email_kwargs: A set of email kwargs to pass to EmailParams
    """
    body = EmailTemplateDetails(
        template_name="report_cve",
        template_params={
            "severity_level": severity_level,
            "cve_data": cve_data,
        },
    )
    footer = EmailTemplateDetails(template_name="footer", template_params={})
    return EmailParams(email_templates=[body, footer], **email_params_kwargs)


def _send_email(
    severity_level: str, cve_data: Dict, smtp_account: SMTPAccount, email_params_d: Dict
) -> None:
    """
    send an email to the OpenStack owner of Servers affected by CVEs
    """

    email_params = build_email_params(
        severity_level,
        cve_data,
        **email_params_d,
    )
    Emailer(smtp_account).send_emails([email_params])


# pylint:disable=too-many-locals
def _report_cve_for_specifick_severity_level(
    conn: Connection,
    wazuh_account: WazuhAccount,
    smtp_account: SMTPAccount,
    email_from: str,
    agents_data: Dict,
    severity_level: SeverityLevel,
) -> None:
    """
    find all OpenStack Servers affected by CVEs with a specific severity level
    and sends an email to the owners of those Servers with all the relevant information
    """

    info = {}

    for agent, server_id in agents_data:

        hits = get_cve_list_for_agent(wazuh_account, agent["id"], severity_level)

        if not hits:
            logger.info("no CVEs for Server ID %s, continue", server_id)
            continue

        try:
            email_address = get_server_owner_email(conn, server_id)
            if email_address not in info:
                info[email_address] = {}
        except ResourceNotFound:
            logger.error(
                "server ID %s owner has no email_address registered. Skipping it",
                server_id,
            )
            continue

        package_d = {}
        for hit in hits:
            cve_id = hit["_source"]["vulnerability"]["id"]
            package_name = hit["_source"]["package"]["name"]
            package_version = hit["_source"]["package"]["version"]
            package = f"{package_name}-{package_version}"
            if package not in package_d:
                package_d[package] = []
            package_d[package].append(cve_id)
        server_name = get_server_name(conn, server_id)
        project_name = get_project_name(conn, server_id)
        info[email_address][server_id] = (server_name, project_name, package_d)

    logger.info("entire list of CVEs found: %s", info)

    email_params_d = {}
    email_params_d["as_html"] = True
    email_params_d["email_cc"] = None
    email_params_d["email_from"] = email_from
    email_params_d["subject"] = (
        f"ACTION REQUIRED: ({severity_level.value.upper()}) CVEs affecting OpenStack Virtual Machines"
    )

    for email_address, cve_data in info.items():
        email_params_d["email_to"] = [email_address]
        _send_email(
            severity_level.value.upper(), cve_data, smtp_account, email_params_d
        )


def report_cve(
    conn: Connection,
    wazuh_account: WazuhAccount,
    smtp_account: SMTPAccount,
    email_from: str,
) -> None:
    """
    find all OpenStack Servers affected by CVEs with severity level either CRITICAL or HIGH
    and sends an email to the owners of those Servers with all the relevant information
    """
    api_token = wazuh_account.get_api_token()
    endpoint = wazuh_account.api_endpoint
    values = ["name"]
    query = "status=active;group!=kolla"
    agents = _query_agents(api_token, endpoint, values, query)
    agents_data = _get_openstack_agents(agents)

    _report_cve_for_specifick_severity_level(
        conn,
        wazuh_account,
        smtp_account,
        email_from,
        agents_data,
        SeverityLevel.CRITICAL,
    )
    _report_cve_for_specifick_severity_level(
        conn,
        wazuh_account,
        smtp_account,
        email_from,
        agents_data,
        SeverityLevel.HIGH,
    )

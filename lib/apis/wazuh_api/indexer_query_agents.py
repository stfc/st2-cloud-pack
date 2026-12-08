from typing import List
import logging
import requests
from apis.wazuh_api.structs.wazuh_account import WazuhAccount
from apis.wazuh_api.enums.severity_level import SeverityLevel

logger = logging.getLogger(__name__)


def _build_indexer_query_payload(agent_id: str, severity_level: SeverityLevel) -> str:
    """
    Build the Elasticsearch query payload for a given
    Wazuh Agent and a given CVE Severity Level

    The payload includes a sorting field. This field
    is needed to deal with the pagination limit when
    querying the Indexer. The output of each call must
    be sorted so the next call can continue where the previous
    one stop
    """
    payload = {
        "size": 1000,
        "_source": [
            "agent.id",
            "agent.name",
            "package.name",
            "package.version",
            "package.architecture",
            "vulnerability.id",
            "vulnerability.severity",
            "vulnerability.description",
            "vulnerability.detected_at",
            "vulnerability.published_at",
            "vulnerability.reference",
            "vulnerability.score.base",
            "vulnerability.scanner.condition",
            "vulnerability.scanner.reference",
            "vulnerability.scanner.source",
            "vulnerability.scanner.vendor",
            "host.os.name",
            "host.os.platform",
            "host.os.version",
        ],
        "query": {
            "bool": {
                "must": [
                    {"match_phrase": {"agent.id": agent_id}},
                    {"match_phrase": {"vulnerability.severity": severity_level.value}},
                ],
            }
        },
        "sort": [{"vulnerability.score.base": "desc"}, {"_id": "asc"}],
    }
    logger.info("payload built:\n%s", payload)
    return payload


def get_cve_list_for_agent(
    wazuh_account: WazuhAccount, agent_id: str, severity_level: SeverityLevel
):
    """
    get information for the entire list of CVEs affecting a given
    Wazuh agent ID with a given serverity level:
        - critical
        - high
    """
    logger.info(
        "querying the Wazuh Indexer for agent %s and severity level %s",
        agent_id,
        severity_level.value,
    )
    indexer_endpoint = wazuh_account.indexer_endpoint
    indexer_username = wazuh_account.indexer_username
    indexer_password = wazuh_account.indexer_password
    url = f"{indexer_endpoint}/wazuh-states-vulnerabilities-*/_search"

    indexer_query_payload = _build_indexer_query_payload(agent_id, severity_level)

    all_hits = []

    # we need to loop to deal with the pagination limits
    while True:
        # Send the request to the Wazuh Indexer
        response = requests.post(
            url,
            auth=(indexer_username, indexer_password),
            headers={"Content-Type": "application/json"},
            json=indexer_query_payload,
            verify=False,
            timeout=30,
        )

        # Raise an exception if the HTTP request failed
        response.raise_for_status()
        data = response.json()

        hits = data["hits"]["hits"]
        if not hits:
            break
        all_hits.extend(hits)

        # A partial page indicates the last page.
        if len(hits) < indexer_query_payload["size"]:
            break

        # Continue after the final document of this page.
        indexer_query_payload["search_after"] = hits[-1]["sort"]

    logger.info(
        "returning a list of %s CVE hits for agent %s and severity level %s",
        len(all_hits),
        agent_id,
        severity_level.value,
    )
    return all_hits


def get_cve_list_for_agent_list(
    wazuh_account: WazuhAccount, agent_id_list: List[str], severity_level: SeverityLevel
):
    """
    get information for the entire list of CVEs affecting a list of
    Wazuh agent IDs, with a given serverity level:
        - critical
        - high
    """
    logger.info(
        "querying the Wazuh Indexer for %s agents and severity level %s",
        len(agent_id_list),
        severity_level.value,
    )
    all_hits = []
    for agent_id in agent_id_list:
        hits = get_cve_list_for_agent(wazuh_account, agent_id, severity_level)
        all_hits.extend(hits)
    logger.info(
        "returning a list of %s CVE hits for %s agents and severity level %s",
        len(all_hits),
        len(agent_id_list),
        severity_level.value,
    )
    return all_hits

from unittest.mock import patch

from apis.wazuh_api.enums.severity_level import SeverityLevel
from apis.wazuh_api.indexer_query_agents import get_cve_list_for_agent
from apis.wazuh_api.structs.wazuh_account import WazuhAccount


@patch("apis.wazuh_api.indexer_query_agents.requests.post")
def test_get_cve_list_for_agent(mock_post):
    """Verify that CVE hits are retrieved for the requested agent and severity."""
    account = WazuhAccount(
        api_username="test_user",
        api_password="test_password",
        api_endpoint="https://wazuh.example.com",
        indexer_username="indexer_user",
        indexer_password="indexer_password",
        indexer_endpoint="https://indexer.example.com",
    )

    # Configure the mocked Indexer response.
    expected_hits = [
        {
            "_source": {
                "agent": {"id": "001"},
                "vulnerability": {
                    "id": "CVE-2025-1234",
                    "severity": "Critical",
                },
            }
        }
    ]
    mock_post.return_value.json.return_value = {"hits": {"hits": expected_hits}}

    # Retrieve the CVE list without making an actual HTTP request.
    result = get_cve_list_for_agent(account, "001", SeverityLevel.CRITICAL)

    # Verify the returned data and HTTP request.
    assert result == expected_hits
    mock_post.assert_called_once()
    mock_post.return_value.raise_for_status.assert_called_once_with()

    # Verify that the query contains the requested agent and severity.
    payload = mock_post.call_args.kwargs["json"]
    assert payload["query"]["bool"]["must"] == [
        {"match_phrase": {"agent.id": "001"}},
        {"match_phrase": {"vulnerability.severity": "Critical"}},
    ]

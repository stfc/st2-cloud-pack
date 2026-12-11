import logging
import pynetbox

from apis.netbox_api.structs.netbox_account import NetboxAccount

logger = logging.getLogger(__name__)


PROD_HV_SLUGS = ["openstack-prod-kolla_compute", "openstack-prod-quattor_compute"]
STAGING_HV_SLUGS = [
    "openstack-staging-kolla_compute",
    "openstack-staging-quattor_compute",
]
ALL_HV_SLUGS = PROD_HV_SLUGS + STAGING_HV_SLUGS

HV_SLUGS_BY_ENVIRONMENT = {
    "prod": PROD_HV_SLUGS,
    "staging": STAGING_HV_SLUGS,
    "all": ALL_HV_SLUGS,
}


def build_hypervisor_filters(
    environment: str,
    status: str,
) -> dict[str, str | list[str]]:
    """Build NetBox filters from user-supplied parameters."""
    environment_key = environment.strip().casefold()
    status_key = status.strip().casefold()

    try:
        slugs = HV_SLUGS_BY_ENVIRONMENT[environment_key]
    except KeyError:
        raise ValueError(f"Unsupported environment: {environment!r}") from None

    filters: dict[str, str | list[str]] = {"role": slugs}
    if status_key != "any":
        filters["status"] = status_key

    return filters


def get_hypervisors(
    netbox_account: NetboxAccount,
    environment: str,
    status: str,
) -> list:
    filters = build_hypervisor_filters(environment, status)

    nb = pynetbox.api(netbox_account.netbox_endpoint, token=netbox_account.api_token)
    hypervisors = list(nb.dcim.devices.filter(**filters))

    logger.info("Found %d hypervisors", len(hypervisors))
    return hypervisors

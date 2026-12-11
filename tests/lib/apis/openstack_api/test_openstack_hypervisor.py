from unittest.mock import MagicMock, NonCallableMock, patch

import pytest

from apis.openstack_api.enums.hypervisor_enums import HypervisorAction
from apis.openstack_api.openstack_hypervisor import (
    Hypervisor,
    get_available_flavors,
    prioritise_draining,
)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity")
@pytest.mark.parametrize(
    ("hypervisor_data", "aggregate_capacity"),
    [
        (
            {
                "hypervisor_name": "host0",
                "hypervisor_uptime_days": 10.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": None,
                "platform": MagicMock(id=14),
                "fw_date": "2026-09-22",
            },
            0.1,
        ),
        (
            {
                "hypervisor_name": "host1",
                "hypervisor_uptime_days": 20.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 12,
                "hypervisor_disabled_reason": None,
                "platform": MagicMock(id=15),
                "fw_date": "2026-10-11",
            },
            0.5,
        ),
    ],
)
def test_no_maintenance_needed(
    mock_get_capacity,
    mock_connect,
    hypervisor_data,
    aggregate_capacity,
):
    """
    Test hypervisor takes a NOOP action when no maintenance is needed
    """
    mock_connect.return_value = MagicMock()
    mock_get_capacity.return_value = aggregate_capacity
    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    action = hypervisor.take_action(uptime_limit=60)
    assert action == HypervisorAction.NOOP


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity")
@pytest.mark.parametrize(
    ("hypervisor_data", "aggregate_capacity"),
    [
        (
            {
                "hypervisor_name": "host0",
                "hypervisor_uptime_days": 10.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": "2026/09/22 - HW Fault - AB",
                "platform": NonCallableMock(id=14),
                "fw_date": "2026-09-22",
            },
            0.1,
        ),
        (
            {
                "hypervisor_name": "host1",
                "hypervisor_uptime_days": 20.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 12,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.5,
        ),
    ],
)
def test_ignore_manually_disabled(
    mock_get_capacity,
    mock_connect,
    hypervisor_data,
    aggregate_capacity,
):
    """
    Test hypervisor action is NOOP when manually disabled
    """
    mock_connect.return_value = MagicMock()
    mock_get_capacity.return_value = aggregate_capacity
    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    action = hypervisor.take_action(uptime_limit=60)
    assert action == HypervisorAction.NOOP


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity")
@pytest.mark.parametrize(
    ("hypervisor_data", "aggregate_capacity"),
    [
        (
            {
                "hypervisor_name": "host0",
                "hypervisor_uptime_days": 10.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "down",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": "2026/09/22 - HW Fault - AB",
                "platform": NonCallableMock(id=14),
                "fw_date": "2026-09-22",
            },
            0.1,
        ),
        (
            {
                "hypervisor_name": "host1",
                "hypervisor_uptime_days": 20.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 12,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.5,
        ),
        (
            {
                "hypervisor_name": "host2",
                "hypervisor_uptime_days": 100.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "down",
                "hypervisor_server_count": 10,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.1,
        ),
        (
            {
                "hypervisor_name": "host3",
                "hypervisor_uptime_days": 20.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "down",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=14),
                "fw_date": "2026-09-22",
            },
            0.5,
        ),
    ],
)
def test_ignore_down_hosts(
    mock_get_capacity,
    mock_connect,
    hypervisor_data,
    aggregate_capacity,
):
    """
    Test hypervisor action is NOOP when host is down
    """
    mock_connect.return_value = MagicMock()
    mock_get_capacity.return_value = aggregate_capacity
    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    action = hypervisor.take_action(uptime_limit=60)
    assert action == HypervisorAction.NOOP


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity")
@pytest.mark.parametrize(
    ("hypervisor_data", "aggregate_capacity", "expected_action"),
    [
        (
            {
                "hypervisor_name": "host0",
                "hypervisor_uptime_days": 70.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.1,
            HypervisorAction.DRAIN,
        ),
        (
            {
                "hypervisor_name": "host1",
                "hypervisor_uptime_days": 100.0,
                "hypervisor_status": "enabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 12,
                "hypervisor_disabled_reason": None,
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.5,
            HypervisorAction.NOOP,
        ),
        (
            {
                "hypervisor_name": "host2",
                "hypervisor_uptime_days": 100.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": "Stackstorm: Drained",
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.1,
            HypervisorAction.PATCH,
        ),
        (
            {
                "hypervisor_name": "host3",
                "hypervisor_uptime_days": 100.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 0,
                "hypervisor_disabled_reason": "Stackstorm: Drained",
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.6,
            HypervisorAction.PATCH,
        ),
        (
            {
                "hypervisor_name": "host4",
                "hypervisor_uptime_days": 70.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 5,
                "hypervisor_disabled_reason": "Stackstorm: Draining",
                "platform": NonCallableMock(id=14),
                "fw_date": "2026-09-22",
            },
            0.7,
            HypervisorAction.DRAIN,
        ),
        (
            {
                "hypervisor_name": "host5",
                "hypervisor_uptime_days": 70.0,
                "hypervisor_status": "disabled",
                "hypervisor_state": "up",
                "hypervisor_server_count": 5,
                "hypervisor_disabled_reason": "Stackstorm: Draining",
                "platform": NonCallableMock(id=15),
                "fw_date": "2026-09-22",
            },
            0.1,
            HypervisorAction.DRAIN,
        ),
    ],
)
def test_maintenance_action(
    mock_get_capacity,
    mock_connect,
    hypervisor_data,
    aggregate_capacity,
    expected_action,
):
    """
    Test hypervisor action is DRAIN or PATCH when conditions allow
    """
    mock_connect.return_value = MagicMock()
    mock_get_capacity.return_value = aggregate_capacity
    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    action = hypervisor.take_action(uptime_limit=60)
    assert action == expected_action


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("hostname", [None, 123, {"host": "host0"}])
def test_garbage_hostname(_mock_get_capacity, mock_connect, hostname):
    """
    Test hypervisor from_dict fails with invalid hostname
    """
    hypervisor_data = {
        "hypervisor_name": hostname,
        "hypervisor_uptime_days": 100.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": 0,
        "hypervisor_disabled_reason": None,
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(ValueError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("uptime", [None, {"uptime": 123}])
def test_garbage_uptime(_mock_get_capacity, mock_connect, uptime):
    """
    Test hypervisor from_dict fails with invalid uptime
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": uptime,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": 0,
        "hypervisor_disabled_reason": None,
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(TypeError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("status", [None, "re-enabled", 1, {"enabled": True}])
def test_garbage_status(_mock_get_capacity, mock_connect, status):
    """
    Test hypervisor from_dict fails with invalid status
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": status,
        "hypervisor_state": "up",
        "hypervisor_server_count": 0,
        "hypervisor_disabled_reason": None,
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(KeyError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("state", [None, "started", 1, {"up": True}])
def test_garbage_state(_mock_get_capacity, mock_connect, state):
    """
    Test hypervisor from_dict fails with invalid state
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": state,
        "hypervisor_server_count": 0,
        "hypervisor_disabled_reason": None,
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(KeyError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("server_count", [None, "10", {"count": 10}])
def test_garbage_server_count(_mock_get_capacity, mock_connect, server_count):
    """
    Test hypervisor from_dict fails with invalid server count
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": server_count,
        "hypervisor_disabled_reason": None,
        "platform": NonCallableMock(id=15),
        "fw_date": "2026-09-22",
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(TypeError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
def test_negative_server_count(_mock_get_capacity, mock_connect):
    """
    Test hypervisor from_dict fails with invalid server count
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": -1,
        "hypervisor_disabled_reason": None,
        "platform": NonCallableMock(id=15),
        "fw_date": "2026-09-22",
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(ValueError):
        Hypervisor.from_dict("dev", hypervisor_data)


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "get_aggregate_capacity", return_value=0.1)
@pytest.mark.parametrize("disabled_reason", [-1, 10.0, {"reason": "HW fault"}])
def test_garbage_disabled_reason(_mock_get_capacity, mock_connect, disabled_reason):
    """
    Test hypervisor from_dict fails with invalid disabled reason
    """
    hypervisor_data = {
        "hypervisor_name": "host0",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "disabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": 10,
        "hypervisor_disabled_reason": disabled_reason,
        "platform": NonCallableMock(id=15),
        "fw_date": "2026-09-22",
    }
    mock_connect.return_value = MagicMock()

    with pytest.raises(ValueError):
        Hypervisor.from_dict("dev", hypervisor_data)


# pylint:disable=too-many-locals
@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
def test_get_aggregate_capacity(mock_connect):
    """
    Test hypervisor aggregate capacity correctly calculates
    """
    hypervisor_data = {
        "hypervisor_name": "host_1",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": 10,
        "hypervisor_disabled_reason": None,
        "platform": NonCallableMock(id=15),
        "fw_date": "2026-09-22",
    }
    mock_conn = MagicMock()
    mock_connect.return_value = mock_conn

    mock_agg1 = NonCallableMock()
    mock_agg1.name = "agg1"
    mock_agg1.hosts = ["host_0", "host_1", "host_2", "host_3"]
    mock_agg2 = NonCallableMock()
    mock_agg2.name = "agg2"
    mock_agg2.hosts = ["host_a", "host_b"]
    mock_agg3 = NonCallableMock()
    mock_agg3.name = "agg3"
    mock_agg3.hosts = ["host_1", "host_alpha", "host_bar"]

    mock_host_0 = NonCallableMock()
    mock_host_0.name = "host_0"
    mock_host_0.status = "enabled"
    mock_host_1 = NonCallableMock()
    mock_host_1.name = "host_1"
    mock_host_1.status = "disabled"
    mock_host_2 = NonCallableMock()
    mock_host_2.name = "host_2"
    mock_host_2.status = "enabled"

    mock_host_3 = NonCallableMock()
    mock_host_3.name = "host_3"
    mock_host_3.status = "disabled"
    mock_host_a = NonCallableMock()
    mock_host_a.name = "host_a"
    mock_host_a.status = "disabled"
    mock_host_b = NonCallableMock()
    mock_host_b.name = "host_b"
    mock_host_b.status = "disabled"
    mock_host_alpha = NonCallableMock()
    mock_host_alpha.name = "host_alpha"
    mock_host_alpha.status = "enabled"
    mock_host_bar = NonCallableMock()
    mock_host_bar.name = "host_bar"
    mock_host_bar.status = "enabled"

    mock_conn.compute.aggregates.return_value = [mock_agg1, mock_agg2, mock_agg3]
    mock_conn.compute.hypervisors.return_value = [
        mock_host_0,
        mock_host_1,
        mock_host_2,
        mock_host_3,
        mock_host_a,
        mock_host_b,
        mock_host_alpha,
        mock_host_bar,
    ]

    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    res = hypervisor.get_aggregate_capacity()
    assert res == 0.5


@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
def test_get_aggregate_capacity_no_agg(mock_connect):
    """
    Test raises exception when host is not in an aggregate
    """
    hypervisor_data = {
        "hypervisor_name": "host_a",
        "hypervisor_uptime_days": 123.0,
        "hypervisor_status": "enabled",
        "hypervisor_state": "up",
        "hypervisor_server_count": 10,
        "hypervisor_disabled_reason": None,
        "platform": NonCallableMock(id=15),
        "fw_date": "2026-09-22",
    }
    mock_conn = MagicMock()
    mock_connect.return_value = mock_conn

    mock_agg1 = NonCallableMock()
    mock_agg1.name = "agg1"
    mock_agg1.hosts = ["host_0", "host_1", "host_2", "host_3"]

    hypervisor = Hypervisor.from_dict("dev", hypervisor_data)

    with pytest.raises(ValueError):
        hypervisor.get_aggregate_capacity()


def test_avaliable_flavors():
    """
    Test avaliable flavors
    """
    mock_conn = MagicMock()
    mock_flavor_1 = MagicMock()
    mock_flavor_2 = MagicMock()
    mock_aggregate_1 = MagicMock()
    mock_aggregate_2 = MagicMock()

    mock_aggregate_1.metadata = {
        "hosttype": "amdlocal",
        "local-storage-type": "nvme",
    }
    mock_aggregate_1.hosts = ["hvabc.nubes.rl.ac.uk"]
    mock_aggregate_2.metadata = {
        "hosttype": "amdlocal",
        "local-storage-type": "sas-ssd",
    }
    mock_aggregate_2.hosts = ["hvxyz.nubes.rl.ac.uk"]

    mock_conn.compute.aggregates.return_value = [mock_aggregate_1, mock_aggregate_2]
    mock_conn.compute.flavors.return_value = [mock_flavor_1, mock_flavor_2]

    res = get_available_flavors(mock_conn, "hvxyz.nubes.rl.ac.uk")

    mock_conn.compute.aggregates.assert_called_once()

    expected_extra_specs = {
        "aggregate_instance_extra_specs:hosttype": "amdlocal",
        "aggregate_instance_extra_specs:local-storage-type": "sas-ssd",
    }
    mock_conn.compute.flavors.assert_called_once_with(extra_specs=expected_extra_specs)

    assert res == [mock_flavor_1.name, mock_flavor_2.name]


@pytest.mark.freeze_time("2026-10-04 15:00:01")
@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(
    Hypervisor,
    "WEIGHTS",
    {
        "last_fw_patch_date": 2,
    },
)
def test_prioritise_fw_patch_date(_mock_connect):
    mock_host1 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host1",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-09-30",
        },
    )
    mock_host2 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host2",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_host3 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host3",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2025-10-04",
        },
    )

    mock_hypervisors = [mock_host1, mock_host2, mock_host3]

    res = prioritise_draining(mock_hypervisors)

    assert res == [
        mock_host3,
        mock_host1,
        mock_host2,
    ]


@pytest.mark.freeze_time("2026-10-04 15:00:01")
@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "WEIGHTS", {"os_version": 1})
def test_prioritise_os_version(_mock_connect):
    mock_host1 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host1",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_host2 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host2",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=14),
            "fw_date": "2026-10-04",
        },
    )
    mock_host3 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host3",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=14),
            "fw_date": "2025-10-04",
        },
    )
    mock_host4 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host4",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": None,
            "fw_date": "2025-10-04",
        },
    )
    mock_host5 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host5",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=21),
            "fw_date": "2025-10-04",
        },
    )

    mock_hypervisors = [mock_host1, mock_host2, mock_host3, mock_host4, mock_host5]

    res = prioritise_draining(mock_hypervisors)

    assert res[0] == mock_host2


@pytest.mark.freeze_time("2026-10-04 15:00:01")
@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "WEIGHTS", {"hypervisor_server_count": 1})
def test_prioritise_num_vms(_mock_connect):
    mock_host1 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host1",
            "hypervisor_server_count": 1,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_host2 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host2",
            "hypervisor_server_count": 10,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_host3 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host3",
            "hypervisor_server_count": 100,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_hypervisors = [mock_host1, mock_host2, mock_host3]

    res = prioritise_draining(mock_hypervisors)

    assert res == [mock_host1, mock_host2, mock_host3]


@pytest.mark.freeze_time("2026-10-04 15:00:01")
@patch("apis.openstack_api.openstack_hypervisor.openstack.connect")
@patch.object(Hypervisor, "WEIGHTS", {"disabled_reason": 1})
def test_calc_weight_missing_weigh_fn(_mock_connect):
    mock_host1 = Hypervisor.from_dict(
        "dev",
        {
            "hypervisor_name": "host1",
            "hypervisor_server_count": 1,
            "hypervisor_uptime_days": 10.0,
            "hypervisor_status": "enabled",
            "hypervisor_state": "up",
            "hypervisor_disabled_reason": None,
            "platform": NonCallableMock(id=15),
            "fw_date": "2026-10-04",
        },
    )
    mock_hypervisors = [mock_host1]

    with pytest.raises(AttributeError):
        prioritise_draining(mock_hypervisors)

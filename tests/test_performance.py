"""Response-time checks against the environment's SLA (``sla_ms`` in config)."""

import statistics
from concurrent.futures import ThreadPoolExecutor

import pytest

from framework.assertions import expect

pytestmark = pytest.mark.performance


@pytest.mark.parametrize("path", ["/health", "/products", "/products/1"])
def test_public_endpoint_within_sla(api_client, sla_ms, path):
    expect(api_client.get(path)).status(200).faster_than(sla_ms)


def test_authenticated_list_within_sla(users_api, sla_ms):
    expect(users_api.list()).status(200).faster_than(sla_ms)


def test_p95_latency_under_concurrent_load(api_client, sla_ms):
    """20 parallel requests: every one succeeds and p95 stays within the SLA."""
    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(lambda _: api_client.get("/products"), range(20)))
    assert all(r.status_code == 200 for r in responses)
    timings = sorted(r.elapsed_ms for r in responses)
    p95 = statistics.quantiles(timings, n=20)[-1]
    assert p95 <= sla_ms, f"p95 {p95:.0f} ms exceeds SLA {sla_ms} ms (timings: {[round(t) for t in timings]})"

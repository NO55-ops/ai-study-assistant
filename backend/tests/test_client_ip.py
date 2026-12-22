"""Client identity for rate limiting must not be choosable by the client.

The transport peer is the only verifiable address. A forwarding header is
believed only when the peer is a configured proxy, single-value platform
headers are preferred, and an X-Forwarded-For chain is accepted only when
exactly one of its addresses is not one of our proxies.

The suite configures the proxy ranges explicitly, because the shipped default
is to trust no header at all.
"""
import ipaddress
from types import SimpleNamespace

import pytest
from starlette.requests import Request

import server as backend_server

PROXY = ipaddress.ip_network("10.20.0.0/16")
SECOND_PROXY = ipaddress.ip_network("10.30.0.0/16")
PROXY_PEER = "10.20.0.5"
CLIENT = "203.0.113.7"
DEFAULT_HEADERS = ("cf-connecting-ip", "true-client-ip", "x-forwarded-for")


def make_request(peer=PROXY_PEER, headers=None, extra_headers=None):
    raw = []
    for name, value in (headers or {}).items():
        raw.append((name.lower().encode("latin-1"), value.encode("latin-1")))
    for name, value in extra_headers or []:
        raw.append((name.lower().encode("latin-1"), value.encode("latin-1")))
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "https",
        "path": "/api/auth/login",
        "raw_path": b"/api/auth/login",
        "query_string": b"",
        "headers": raw,
        "client": (peer, 40000) if peer else None,
        "server": ("backend.test", 443),
    }
    return Request(scope)


@pytest.fixture
def trusted_proxy(monkeypatch):
    """One configured proxy range, with the shipped header order."""
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", (PROXY,))
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", DEFAULT_HEADERS)


# ---------------------------------------------------------------------------
# The peer gate: no forged header can move a direct client
# ---------------------------------------------------------------------------
def test_without_configured_proxies_no_header_is_believed(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())

    request = make_request(peer=CLIENT, headers={"x-forwarded-for": "198.51.100.9"})

    assert backend_server._client_ip(request) == CLIENT


def test_a_forged_header_cannot_rotate_a_direct_client(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())

    identities = {
        backend_server._client_ip(
            make_request(peer=CLIENT, headers={"x-forwarded-for": f"198.51.100.{n}"})
        )
        for n in range(1, 11)
    }

    assert identities == {CLIENT}


def test_an_untrusted_peer_cannot_use_a_header_even_with_proxies_configured(trusted_proxy):
    request = make_request(peer="198.51.100.99", headers={"x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == "198.51.100.99"


# ---------------------------------------------------------------------------
# Single-value platform headers are preferred
# ---------------------------------------------------------------------------
def test_a_single_value_platform_header_is_preferred(trusted_proxy):
    request = make_request(
        headers={"cf-connecting-ip": CLIENT, "x-forwarded-for": "198.51.100.9"}
    )

    assert backend_server._client_ip(request) == CLIENT


def test_true_client_ip_is_used_when_the_cdn_header_is_absent(trusted_proxy):
    request = make_request(headers={"true-client-ip": CLIENT})

    assert backend_server._client_ip(request) == CLIENT


def test_a_chained_value_in_a_single_value_header_is_refused(trusted_proxy):
    """A chain cannot be smuggled into a header that holds one address."""
    request = make_request(headers={"cf-connecting-ip": f"{CLIENT}, 198.51.100.9"})

    assert backend_server._client_ip(request) == PROXY_PEER


def test_header_order_is_respected(monkeypatch, trusted_proxy):
    monkeypatch.setattr(
        backend_server, "TRUSTED_PROXY_HEADERS", ("true-client-ip", "cf-connecting-ip")
    )
    request = make_request(
        headers={"cf-connecting-ip": CLIENT, "true-client-ip": "203.0.113.8"}
    )

    assert backend_server._client_ip(request) == "203.0.113.8"


def test_unknown_names_in_the_header_list_are_skipped(monkeypatch, trusted_proxy):
    monkeypatch.setattr(
        backend_server, "TRUSTED_PROXY_HEADERS", ("x-client-ip", "cf-connecting-ip")
    )

    request = make_request(headers={"cf-connecting-ip": CLIENT})

    assert backend_server._client_ip(request) == CLIENT


# ---------------------------------------------------------------------------
# X-Forwarded-For chains
# ---------------------------------------------------------------------------
def test_a_single_hop_chain_resolves_to_the_client(trusted_proxy):
    request = make_request(headers={"x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == CLIENT


def test_multiple_proxy_hops_resolve_to_the_client(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", (PROXY, SECOND_PROXY))
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", ("x-forwarded-for",))

    request = make_request(headers={"x-forwarded-for": f"{CLIENT}, 10.30.0.4"})

    assert backend_server._client_ip(request) == CLIENT


def test_a_chain_of_only_our_proxies_returns_the_leftmost_hop(trusted_proxy):
    request = make_request(headers={"x-forwarded-for": "10.20.0.9, 10.20.0.8"})

    assert backend_server._client_ip(request) == "10.20.0.9"


def test_a_chain_with_two_unverified_hops_falls_back_to_the_peer(trusted_proxy):
    """One of the two is caller-supplied and there is no way to say which.

    This is the shape an edge produces when it prepends the real client and
    keeps whatever the caller sent, so the chain must not be believed.
    """
    request = make_request(headers={"x-forwarded-for": f"{CLIENT}, 198.51.100.9"})

    assert backend_server._client_ip(request) == PROXY_PEER


def test_a_chain_whose_only_unverified_hop_is_on_the_left_is_used(trusted_proxy):
    request = make_request(headers={"x-forwarded-for": f"{CLIENT}, 10.20.0.8"})

    assert backend_server._client_ip(request) == CLIENT


def test_a_chain_longer_than_the_hop_cap_is_refused(trusted_proxy):
    """Trimming to the last N hops can drop the trustworthy end of the chain.

    With an edge that prepends the real client, the leftmost hop is the truth;
    keeping only the tail would leave the caller's token as the sole unverified
    address. An uninspectable chain is refused instead of guessed at.
    """
    chain = ",".join(["10.20.0.9"] * 400 + [CLIENT])

    request = make_request(headers={"x-forwarded-for": chain})

    assert backend_server._client_ip(request) == PROXY_PEER


# ---------------------------------------------------------------------------
# Missing, empty and malformed input
# ---------------------------------------------------------------------------
def test_a_missing_header_falls_back_to_the_peer(trusted_proxy):
    assert backend_server._client_ip(make_request()) == PROXY_PEER


@pytest.mark.parametrize("body", ["", "   ", ",", " , , ", ",,,,"])
def test_empty_chains_fall_back_to_the_peer(trusted_proxy, body):
    request = make_request(headers={"x-forwarded-for": body})

    assert backend_server._client_ip(request) == PROXY_PEER


@pytest.mark.parametrize(
    "token",
    [
        "not-an-ip",
        "999.1.1.1",
        "1.2.3.4.5",
        "203.0.113",
        "unknown",
        "obfuscated",
        "_hidden",
        "localhost",
        "x" * 200,
    ],
)
def test_malformed_entries_are_dropped_not_guessed(trusted_proxy, token):
    request = make_request(headers={"x-forwarded-for": token})

    assert backend_server._client_ip(request) == PROXY_PEER


def test_an_over_long_header_cannot_smuggle_a_forgery(trusted_proxy):
    """The caller owns the left end; padding used to delete the appended truth."""
    forged = "198.51.100.7"
    padding = "x" * (backend_server.MAX_FORWARDED_HEADER_LENGTH + 1)
    request = make_request(headers={"x-forwarded-for": f"{forged}, {padding}"})

    selected = backend_server._client_ip(request)

    assert selected == PROXY_PEER
    assert selected != forged


def test_a_header_at_the_length_bound_is_still_parsed(trusted_proxy):
    budget = backend_server.MAX_FORWARDED_HEADER_LENGTH - len(CLIENT) - 2
    raw = f"{CLIENT}, {'y' * budget}"
    assert len(raw) == backend_server.MAX_FORWARDED_HEADER_LENGTH

    request = make_request(headers={"x-forwarded-for": raw})

    assert backend_server._client_ip(request) == CLIENT


def test_two_forwarded_for_lines_are_refused(trusted_proxy):
    """Two independent header lines arrive in no trustworthy order."""
    request = make_request(
        extra_headers=[("x-forwarded-for", "198.51.100.7"), ("x-forwarded-for", CLIENT)]
    )

    assert backend_server._client_ip(request) == PROXY_PEER


def test_two_single_value_header_lines_are_refused(trusted_proxy):
    request = make_request(
        extra_headers=[("cf-connecting-ip", CLIENT), ("cf-connecting-ip", "203.0.113.8")]
    )

    assert backend_server._client_ip(request) == PROXY_PEER


def test_a_present_but_invalid_preferred_header_does_not_fall_through(trusted_proxy):
    request = make_request(
        headers={"cf-connecting-ip": "obfuscated", "x-forwarded-for": CLIENT}
    )

    assert backend_server._client_ip(request) == PROXY_PEER


def test_a_present_but_chained_preferred_header_does_not_fall_through(trusted_proxy):
    request = make_request(
        headers={"cf-connecting-ip": f"{CLIENT}, 198.51.100.9", "x-forwarded-for": CLIENT}
    )

    assert backend_server._client_ip(request) == PROXY_PEER


def test_an_empty_preferred_header_does_not_fall_through(trusted_proxy):
    request = make_request(headers={"cf-connecting-ip": "", "x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == PROXY_PEER


def test_a_mixed_chain_still_yields_its_valid_client(trusted_proxy):
    request = make_request(
        headers={"x-forwarded-for": f"unknown, {CLIENT}, not-an-ip, 10.20.0.8"}
    )

    assert backend_server._client_ip(request) == CLIENT


def test_a_non_ip_peer_label_is_kept_for_development(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())

    assert backend_server._client_ip(make_request(peer="testclient")) == "testclient"


def test_a_missing_peer_without_trusted_proxies_is_unknown(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())

    assert backend_server._client_ip(make_request(peer=None)) == "unknown"


def test_a_missing_peer_is_never_a_trusted_proxy(monkeypatch):
    """With no peer address there is no trusted source, so the header is useless."""
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", (PROXY,))
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", ("x-forwarded-for",))

    request = make_request(peer=None, headers={"x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == "unknown"


# ---------------------------------------------------------------------------
# IPv4 / IPv6 canonicalisation
# ---------------------------------------------------------------------------
def test_ipv6_is_canonicalised(trusted_proxy):
    request = make_request(
        headers={"x-forwarded-for": "2001:0db8:0000:0000:0000:0000:0000:0007"}
    )

    assert backend_server._client_ip(request) == "2001:db8::7"


def test_ipv4_mapped_ipv6_collapses_to_ipv4(trusted_proxy):
    request = make_request(headers={"cf-connecting-ip": "::ffff:203.0.113.7"})

    assert backend_server._client_ip(request) == CLIENT


def test_an_ipv6_peer_can_be_a_trusted_proxy(monkeypatch):
    monkeypatch.setattr(
        backend_server, "TRUSTED_PROXY_NETWORKS", (ipaddress.ip_network("2001:db8::/32"),)
    )
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", ("x-forwarded-for",))

    request = make_request(peer="2001:db8::5", headers={"x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == CLIENT


def test_an_ipv6_peer_outside_the_trusted_range_is_refused(monkeypatch):
    monkeypatch.setattr(
        backend_server, "TRUSTED_PROXY_NETWORKS", (ipaddress.ip_network("2001:db8::/32"),)
    )

    request = make_request(peer="2001:dba::5", headers={"x-forwarded-for": CLIENT})

    assert backend_server._client_ip(request) == "2001:dba::5"


def test_a_port_suffix_is_dropped(trusted_proxy):
    request = make_request(headers={"cf-connecting-ip": "203.0.113.7:51234"})

    assert backend_server._client_ip(request) == CLIENT


def test_a_bracketed_ipv6_port_is_dropped(trusted_proxy):
    request = make_request(headers={"cf-connecting-ip": "[2001:db8::7]:443"})

    assert backend_server._client_ip(request) == "2001:db8::7"


def test_equivalent_spellings_share_one_bucket(trusted_proxy):
    plain = backend_server._client_ip(
        make_request(headers={"x-forwarded-for": "2001:db8::7"})
    )
    padded = backend_server._client_ip(
        make_request(headers={"x-forwarded-for": "2001:0db8:0:0:0:0:0:7"})
    )

    assert plain == padded
    assert backend_server._rate_limit_bucket(
        "login", "ip", plain
    ) == backend_server._rate_limit_bucket("login", "ip", padded)


# ---------------------------------------------------------------------------
# Configuration parsing
# ---------------------------------------------------------------------------
def test_invalid_trusted_cidrs_are_dropped():
    assert backend_server._parse_trusted_proxy_networks(
        "10.0.0.0/8, nonsense, 192.168.1.0/24"
    ) == (
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("192.168.1.0/24"),
    )


def test_a_bare_address_is_accepted_as_one_host():
    assert backend_server._parse_trusted_proxy_networks("203.0.113.10") == (
        ipaddress.ip_network("203.0.113.10/32"),
    )


def test_an_empty_cidr_list_trusts_nothing():
    assert backend_server._parse_trusted_proxy_networks("") == ()
    assert backend_server._parse_trusted_proxy_networks(" , , ") == ()


def test_trusted_headers_are_normalised_and_de_duplicated():
    assert backend_server._parse_trusted_proxy_headers(
        " CF-Connecting-IP ,, cf-connecting-ip , x-forwarded-for "
    ) == ("cf-connecting-ip", "x-forwarded-for")


# ---------------------------------------------------------------------------
# The limit itself still holds when a header is rotated
# ---------------------------------------------------------------------------
def test_a_direct_client_cannot_rotate_its_bucket_end_to_end(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", ())
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace())
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_LIMIT", "2")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS", "900")
    monkeypatch.delenv("RATE_LIMIT_FAIL_OPEN", raising=False)
    backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()
    try:
        verdicts = []
        for attempt in range(5):
            request = make_request(
                peer=CLIENT, headers={"x-forwarded-for": f"198.51.100.{attempt}"}
            )
            try:
                backend_server._enforce_rate_limit(request, "login", dimension="ip")
                verdicts.append("allowed")
            except backend_server.HTTPException as exc:
                verdicts.append(exc.status_code)
    finally:
        backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()

    assert verdicts == ["allowed", "allowed", 429, 429, 429]


def test_two_real_clients_behind_one_proxy_get_separate_budgets(monkeypatch):
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_NETWORKS", (PROXY,))
    monkeypatch.setattr(backend_server, "TRUSTED_PROXY_HEADERS", ("x-forwarded-for",))
    monkeypatch.setattr(backend_server, "supabase", SimpleNamespace())
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "1")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_LIMIT", "1")
    monkeypatch.setenv("RATE_LIMIT_LOGIN_IP_WINDOW_SECONDS", "900")
    monkeypatch.delenv("RATE_LIMIT_FAIL_OPEN", raising=False)
    backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()
    try:
        first = make_request(headers={"x-forwarded-for": "203.0.113.7"})
        second = make_request(headers={"x-forwarded-for": "203.0.113.8"})

        backend_server._enforce_rate_limit(first, "login", dimension="ip")
        backend_server._enforce_rate_limit(second, "login", dimension="ip")

        with pytest.raises(backend_server.HTTPException) as excinfo:
            backend_server._enforce_rate_limit(first, "login", dimension="ip")
    finally:
        backend_server.RATE_LIMIT_MEMORY_BUCKETS.clear()

    assert excinfo.value.status_code == 429

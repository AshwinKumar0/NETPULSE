"""Compare explicit DNS answers from the machine's configured resolvers only."""

import asyncio
import time

import dns.asyncquery
import dns.asyncresolver
import dns.exception
import dns.flags
import dns.message
import dns.rcode
import dns.rdatatype

# Only try encrypted DNS when the configured address is a known endpoint.
ENCRYPTED = {
    "1.1.1.1": "cloudflare-dns.com",
    "1.0.0.1": "cloudflare-dns.com",
    "2606:4700:4700::1111": "cloudflare-dns.com",
    "2606:4700:4700::1001": "cloudflare-dns.com",
    "8.8.8.8": "dns.google",
    "8.8.4.4": "dns.google",
    "2001:4860:4860::8888": "dns.google",
    "2001:4860:4860::8844": "dns.google",
    "9.9.9.9": "dns.quad9.net",
    "149.112.112.112": "dns.quad9.net",
    "2620:fe::fe": "dns.quad9.net",
    "2620:fe::9": "dns.quad9.net",
}


def details(response, kind):
    code = dns.rcode.to_text(response.rcode())
    chain = response.resolve_chaining()
    answer = chain.answer
    data = {
        "rcode": code,
        "aliases": [str(rr[0].target) for rr in chain.cnames],
        "canonical": str(chain.canonical_name),
        "authenticated": bool(response.flags & dns.flags.AD),
        "authoritative": bool(response.flags & dns.flags.AA),
        "signed": any(r.rdtype == dns.rdatatype.RRSIG for r in response.answer),
        "answers": [],
    }
    if code == "NOERROR" and not answer:
        data["rcode"] = "NODATA"
    if answer:
        data["ttl"] = answer.ttl
        if kind in ("A", "AAAA"):
            data["answers"] = [r.address for r in answer]
        else:
            data["values"] = [r.to_text()[:320] for r in answer][:12]
    for rr in response.authority:
        if rr.rdtype == dns.rdatatype.SOA:
            data["zone"] = str(rr.name)
            data["primary"] = str(rr[0].mname)
            if data["rcode"] in ("NODATA", "NXDOMAIN"):
                data["negative_ttl"] = min(rr.ttl, rr[0].minimum)
            break
    return data


async def exchange(host, server, kind, protocol, limit):
    q = dns.message.make_query(host + ".", kind, want_dnssec=True, payload=1232)
    q.flags |= dns.flags.AD
    if protocol == "DoT":
        return await dns.asyncquery.tls(
            q, server, server_hostname=ENCRYPTED[server], timeout=limit
        ), protocol
    if protocol == "DoH":
        url = "https://" + ENCRYPTED[server] + "/dns-query"
        return await dns.asyncquery.https(
            q, url, bootstrap_address=server, timeout=limit
        ), protocol
    response, tcp = await dns.asyncquery.udp_with_fallback(q, server, timeout=limit)
    if response.rcode() in (dns.rcode.FORMERR, dns.rcode.NOTIMP, dns.rcode.BADVERS):
        response, tcp = await dns.asyncquery.udp_with_fallback(
            dns.message.make_query(host + ".", kind), server, timeout=limit
        )
    return response, "TCP" if tcp else "UDP"


async def dns_records(host, store, settings):
    try:
        resolver = dns.asyncresolver.Resolver()
        servers = list(
            dict.fromkeys(s for s in resolver.nameservers if isinstance(s, str))
        )[: settings["resolvers"]]
    except (dns.exception.DNSException, OSError, ValueError):
        servers = []
    if not servers:
        store("dns_record", "unavailable", reason="no_configured_resolver")
        return
    limit = settings["dns_timeout_s"]
    deep = "hop_limit" in settings

    async def query(server, kind, protocol="DNS"):
        start = time.perf_counter_ns()
        data = {
            "resolver": server,
            "record_type": kind,
            "answers": [],
            "transport": protocol,
        }
        outcome = "observed"
        try:
            async with asyncio.timeout(limit):
                answer, transport = await exchange(host, server, kind, protocol, limit)
                data.update(details(answer, kind), transport=transport)
        except (TimeoutError, dns.exception.Timeout):
            outcome = "timeout"
            data["reason"] = "dns_timeout"
        except (
            dns.exception.DNSException,
            OSError,
            ValueError,
            ImportError,
            EOFError,
        ) as exc:
            outcome = "error"
            data["reason"] = type(exc).__name__
        except Exception as exc:  # noqa: BLE001 - optional HTTP backends have distinct transport exceptions
            outcome = "unavailable"
            data["reason"] = type(exc).__name__
        store(
            "dns_record",
            outcome,
            duration=(time.perf_counter_ns() - start) // 1000,
            **data,
        )

    async with asyncio.TaskGroup() as group:
        for server in servers:
            for kind in ("A", "AAAA"):
                group.create_task(query(server, kind))
            if deep:
                for kind in ("SOA", "NS", "CAA", "HTTPS"):
                    group.create_task(query(server, kind))
                if server in ENCRYPTED:
                    for protocol in ("DoT", "DoH"):
                        group.create_task(query(server, "A", protocol))

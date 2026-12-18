"""Read Windows IP Helper snapshots without starting a shell or changing routes."""

import ctypes as c
import ipaddress
import socket

U32 = c.c_uint32
U64 = c.c_uint64
Byte = c.c_uint8
Ptr = c.c_void_p


class SocketAddress(c.Structure):
    # SOCKADDR_INET has the alignment of an IPv4 address (DWORD).
    _fields_ = [("family", c.c_uint16), ("port", c.c_uint16), ("data", U32 * 6)]

    @classmethod
    def from_ip(cls, ip):
        addr = ipaddress.ip_address(ip)
        result = cls()
        result.family = socket.AF_INET if addr.version == 4 else socket.AF_INET6
        c.memmove(
            c.addressof(result) + (4 if addr.version == 4 else 8),
            addr.packed,
            len(addr.packed),
        )
        return result

    def text(self, index=0):
        if self.family == socket.AF_INET:
            return socket.inet_ntop(socket.AF_INET, bytes(self)[4:8])
        if self.family == socket.AF_INET6:
            value = socket.inet_ntop(socket.AF_INET6, bytes(self)[8:24])
            scope = self.data[5] or index
            if scope and ipaddress.ip_address(value).is_link_local:
                value += f"%{scope}"
            return value
        return None


class Server(c.Structure):
    pass


Server._fields_ = [
    ("alignment", U64),
    ("next", c.POINTER(Server)),
    ("address", Ptr),
    ("size", c.c_int),
]


class Adapter(c.Structure):
    pass


# Only the IP_ADAPTER_ADDRESSES_LH prefix through Ipv6Metric is needed.
Adapter._fields_ = [
    ("length", U32),
    ("index", U32),
    ("next", c.POINTER(Adapter)),
    ("id", Ptr),
    ("unicast", Ptr),
    ("anycast", Ptr),
    ("multicast", Ptr),
    ("dns", c.POINTER(Server)),
    ("suffix", Ptr),
    ("description", c.c_wchar_p),
    ("name", c.c_wchar_p),
    ("physical", Byte * 8),
    ("physical_length", U32),
    ("flags", U32),
    ("mtu", U32),
    ("kind", U32),
    ("status", U32),
    ("v6_index", U32),
    ("zones", U32 * 16),
    ("prefix", Ptr),
    ("tx", U64),
    ("rx", U64),
    ("wins", Ptr),
    ("gateway", Ptr),
    ("metric4", U32),
    ("metric6", U32),
]


class Prefix(c.Structure):
    _fields_ = [("address", SocketAddress), ("length", Byte)]


class Route(c.Structure):
    _fields_ = [
        ("luid", U64),
        ("index", U32),
        ("prefix", Prefix),
        ("gateway", SocketAddress),
        ("site_length", Byte),
        ("valid", U32),
        ("preferred", U32),
        ("metric", U32),
        ("protocol", U32),
        ("flags", Byte * 4),
        ("age", U32),
        ("origin", U32),
    ]


class Table(c.Structure):
    _fields_ = [("count", U32), ("first", Route)]


def adapters():
    api = c.windll.iphlpapi
    size = U32(16384)
    for _ in range(3):
        buf = c.create_string_buffer(size.value)
        # Skip unicast, anycast and multicast lists. Keep DNS and adapter names.
        code = api.GetAdaptersAddresses(0, 7, None, buf, c.byref(size))
        if code != 111:
            break
    if code:
        raise OSError(code, "Cannot read Windows adapters")
    result = {}
    node = c.cast(buf, c.POINTER(Adapter))
    while node:
        adapter = node.contents
        node = adapter.next
        if (
            adapter.length < c.sizeof(Adapter)
            or adapter.status != 1
            or adapter.kind == 24
        ):
            continue
        servers = []
        item = adapter.dns
        while item:
            entry = item.contents
            item = entry.next
            if entry.address and entry.size >= 16:
                addr = SocketAddress()
                c.memmove(c.byref(addr), entry.address, min(entry.size, c.sizeof(addr)))
                value = addr.text(adapter.v6_index)
                if value and value not in servers:
                    servers.append(value)
        result[adapter.name] = {
            "index": adapter.index,
            "v6_index": adapter.v6_index,
            "dns": servers,
            "metric4": adapter.metric4,
            "metric6": adapter.metric6,
            "type_id": adapter.kind,
            "description": adapter.description or "",
        }
    return result


def describe(row, devices):
    family = 4 if row.prefix.address.family == socket.AF_INET else 6
    key = "index" if family == 4 else "v6_index"
    name = next((n for n, d in devices.items() if d[key] == row.index), None)
    metric = devices[name][f"metric{family}"] + row.metric if name else None
    address = row.gateway.text(row.index)
    gateway = None if address in ("0.0.0.0", "::") else address
    return {
        "adapter": name,
        "family": family,
        "gateway": gateway,
        "index": row.index,
        "metric": metric,
        "prefix_length": row.prefix.length,
    }


def defaults(devices):
    api = c.windll.iphlpapi
    table = c.POINTER(Table)()
    code = api.GetIpForwardTable2(0, c.byref(table))
    if code:
        raise OSError(code, "Cannot read Windows routes")
    try:
        rows = (Route * table.contents.count).from_address(
            c.addressof(table.contents.first)
        )
        routes = [
            describe(row, devices)
            for row in rows
            if not row.prefix.length and row.valid
        ]
        return sorted(
            [r for r in routes if r["adapter"]],
            key=lambda r: (r["family"], r["metric"], r["index"]),
        )
    finally:
        api.FreeMibTable(table)


def best_route(ip, devices):
    destination = SocketAddress.from_ip(ip)
    row = Route()
    source = SocketAddress()
    code = c.windll.iphlpapi.GetBestRoute2(
        None, 0, None, c.byref(destination), 0, c.byref(row), c.byref(source)
    )
    if code:
        return None
    return dict(describe(row, devices), source=source.text(row.index))

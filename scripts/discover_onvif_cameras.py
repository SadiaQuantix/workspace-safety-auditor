"""Discover ONVIF devices on the local LAN using WS-Discovery (no credentials required).

This utility only discovers devices that advertise ONVIF on the same multicast LAN.
It does not log in, change settings, or retrieve video streams.
"""
from __future__ import annotations

import argparse
import socket
import uuid
import xml.etree.ElementTree as ET

GROUP = ("239.255.255.250", 3702)
PROBE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
 xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
 <e:Header><w:MessageID>urn:uuid:{message_id}</w:MessageID>
 <w:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
 <w:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>
 <e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body>
</e:Envelope>"""


def parse_probe_match(payload: bytes | str) -> dict | None:
    """Parse one WS-Discovery ProbeMatch response without trusting XML content."""
    try:
        root = ET.fromstring(payload)
    except (ET.ParseError, TypeError, ValueError):
        return None
    values = {}
    for node in root.iter():
        name = node.tag.rsplit("}", 1)[-1]
        if name in {"XAddrs", "EndpointReference", "Address", "Scopes"}:
            values[name] = (node.text or "").strip()
    xaddrs = values.get("XAddrs", "").split()
    if not xaddrs:
        return None
    return {
        "endpoint": values.get("Address", ""),
        "service_urls": xaddrs,
        "scopes": values.get("Scopes", ""),
    }


def discover(timeout: float = 3.0, interface_ip: str = "0.0.0.0") -> list[dict]:
    """Send a WS-Discovery multicast probe and collect ONVIF service endpoints."""
    if not 0.2 <= float(timeout) <= 15:
        raise ValueError("timeout must be between 0.2 and 15 seconds")
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    results: dict[str, dict] = {}
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", 0))
        if interface_ip != "0.0.0.0":
            import ipaddress
            address = ipaddress.ip_address(interface_ip)
            if address.version != 4:
                raise ValueError("Only IPv4 LAN discovery is supported")
            membership = socket.inet_aton(GROUP[0]) + socket.inet_aton(interface_ip)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(interface_ip))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        sock.settimeout(float(timeout))
        message = PROBE.format(message_id=uuid.uuid4())
        sock.sendto(message.encode("utf-8"), GROUP)
        while True:
            try:
                payload, peer = sock.recvfrom(65535)
            except socket.timeout:
                break
            parsed = parse_probe_match(payload)
            if not parsed:
                continue
            for url in parsed["service_urls"]:
                results[url] = {
                    "ip": peer[0],
                    "service_url": url,
                    "endpoint": parsed["endpoint"],
                    "scopes": parsed["scopes"],
                }
    finally:
        sock.close()
    return sorted(results.values(), key=lambda item: (item["ip"], item["service_url"]))


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover ONVIF cameras on the local LAN.")
    parser.add_argument("--timeout", type=float, default=3.0, help="Discovery wait in seconds (0.2–15)")
    parser.add_argument("--interface", default="0.0.0.0", help="Local IPv4 interface address")
    args = parser.parse_args()
    try:
        devices = discover(args.timeout, args.interface)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if not devices:
        print("No ONVIF devices answered. Check same LAN, multicast support, and ONVIF enablement.")
        return 1
    for index, item in enumerate(devices, 1):
        print(f"{index}. IP: {item['ip']} | ONVIF service: {item['service_url']}")
    print("Discovery only: enter the camera's RTSP stream locally; credentials are not requested or stored.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

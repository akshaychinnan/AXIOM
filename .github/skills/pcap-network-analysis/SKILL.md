---
name: pcap-network-analysis
description: "AXIOM skill: analyze PCAP/PCAPNG captures for packet, flow, transport and automotive-protocol behavior with packet-level provenance and bounded decoding."
---

# AXIOM | PCAP / PCAPNG Network Analysis

This is an AXIOM subskill. Its outputs feed the shared AXIOM knowledge-engineering workflow; the public tool identity is AXIOM and the target knowledge format remains Open Knowledge Format (OKF) v0.2.

## Scope and parser preflight

Analyze only PCAP/PCAPNG files listed in `log-source-manifest.json`. Inspect installed capabilities first. Prefer an already installed Wireshark/TShark dissector or compatible capture parser and record exact version, enabled dissectors and capture link-layer type. Do not assume optional automotive dissectors, Lua plugins, decryption keys, or protocol profiles are installed. Do not install tools or fetch plugins automatically.

Use packet streaming or bounded packet/frame ranges. Do not export a full capture to one enormous JSON document or load all packet payloads into memory. If parser support is missing, report the file as unsupported/partially analyzed.

## Packet and flow evidence

Where observable, extract:

- Capture interface/link type, snap length, packet count, capture timestamp precision and time zone/epoch context.
- Frame/packet number, captured timestamp, captured/original length, direction, link-layer source/destination and protocol stack.
- IP addresses, transport protocol, ports, TCP flags/sequence/acknowledgement/window, retransmission/reset indicators, UDP lengths and flow identity.
- Request/response or discovery exchanges only when protocol decoding and correlation identifiers support the relation.
- Automotive protocol fields only when a compatible dissector and applicable engineering definition decode them.

Preserve packet/frame number and original timestamp as the minimum locator; include byte offset when available. Preserve raw payload by reference, not inline. Redact IPs, MACs, VINs, credentials and application payloads where required by user data policy.

## Interpretation constraints

- A captured packet's presence/absence is not proof that the network transmitted/dropped a packet outside the capture point.
- Distinguish TCP retransmission as observed by the dissector from proven physical network packet loss. Distinguish capture drops (if capture statistics expose them) from transport loss.
- Do not infer request/response semantics from ports or packet adjacency alone.
- SOME/IP, SOME/IP-SD, DoIP and proprietary automotive protocol semantics require supported dissectors and compatible ARXML/FIBEX/service/diagnostic definitions.
- Encrypted traffic remains opaque unless keys and authorized decoding support are explicitly available. Never attempt credential discovery or brute-force decryption.
- Report unknown EtherTypes, truncated packets, malformed frames, unsupported encapsulations and dissector errors.

## Reusable behavior

Summarize stable endpoints/flows, observed protocol distribution, connection lifecycle patterns, service discovery patterns, message-size/timing distributions, periodicity and recurring communication sequences across the supplied capture set. Label all findings as observed in the supplied captures. Do not generate incident-specific root-cause hypotheses.

## Output

Write `/.okf-work/pcap-analysis.json`, then copy it to `/provenance/pcap-analysis.json`. Include parser/version, per-file status, capture metadata, link-layer/network/transport summaries, flow catalogue, protocol decode coverage, exact packet references, timing distributions, security/redaction notes and interpretation limits.

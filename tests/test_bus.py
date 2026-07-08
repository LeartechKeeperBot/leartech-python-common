"""Round-trip + the cross-language byte-compat guard for the bus."""
from __future__ import annotations

import json

from leartech_common.bus import Bus, Context, Envelope, InMemoryTransport, SYSTEM_TENANT


def test_envelope_roundtrip_and_autofill() -> None:
    e = Envelope(type="initiative.fired", source="orchestrator", payload={"run_id": "x"}).normalized()
    assert e.id and e.ts and e.correlation_id
    back = Envelope.from_json(e.to_json())
    assert back == e


def test_wire_shape_is_the_contract() -> None:
    """The exact JSON keys — must match leartech-bus-common (Go) byte-for-byte."""
    e = Envelope(type="run.completed", source="agent", payload={"pr": 137}).normalized()
    d = json.loads(e.to_json())
    assert set(d) == {"id", "type", "source", "ts", "tenant_id", "correlation_id", "payload"}
    assert d["tenant_id"] == SYSTEM_TENANT


def test_go_shaped_json_decodes() -> None:
    """A hand-written envelope in the Go/wire shape decodes with all fields — anti-drift guard."""
    raw = ('{"id":"abc","type":"initiative.fired","source":"orchestrator","ts":"2026-07-08T00:00:00+00:00",'
           '"tenant_id":"system","correlation_id":"c1","payload":{"run_id":"9c612de2a8b1"}}')
    e = Envelope.from_json(raw)
    assert e.type == "initiative.fired" and e.tenant_id == "system" and e.payload["run_id"] == "9c612de2a8b1"


def test_publish_subscribe_and_correlation_chain() -> None:
    t = InMemoryTransport()
    got: list[Envelope] = []
    Bus(t, source="controller").subscribe("leartech.events", lambda ctx, env: got.append(env))
    orch = Bus(t, source="orchestrator")
    e1 = orch.publish(Context(), "initiative.fired", {"run_id": "r"}, topic="leartech.events")
    Bus(t, source="agent").publish(
        Context(tenant_id=e1.tenant_id, correlation_id=e1.correlation_id),
        "run.completed", {"pr": 137}, topic="leartech.events",
    )
    assert len(got) == 2
    assert got[0].correlation_id == got[1].correlation_id


def test_tenant_filter_scopes() -> None:
    t = InMemoryTransport()
    got: list[Envelope] = []
    Bus(t, source="c").subscribe("leartech.events", lambda ctx, env: got.append(env), tenant_filter="acme")
    pub = Bus(t, source="orchestrator")
    pub.publish(Context(tenant_id="acme"), "x.y", {}, topic="leartech.events")
    pub.publish(Context(tenant_id="other"), "x.y", {}, topic="leartech.events")
    assert len(got) == 1 and got[0].tenant_id == "acme"

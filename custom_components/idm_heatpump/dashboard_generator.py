"""Plant dashboard generation from the live entity registry.

Home Assistant offers no API through which an integration could create or
edit a dashboard, so the integration cannot ship a "generate dashboard"
button that changes the UI.  What it *can* do — and what this module does —
is compose a ready-to-use Lovelace dashboard for the user's actual plant:
real entity IDs from the entity registry (user renames included), only the
heating circuits the entry actually serves, and cards only for entities that
exist.  The ``generate_dashboard`` service returns the dashboard as a
structured response plus a YAML dump to paste or to register as a YAML-mode
dashboard file.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from .entity import build_entity_unique_id

#: Registry lookup: ``(entity_key, domain) -> entity_id or None``.
type EntityLookup = Callable[[str, str], str | None]

_OVERVIEW_SENSOR_KEYS: tuple[tuple[str, str], ...] = (
    ("outdoor_temp", "sensor"),
    ("hp_flow_temp", "sensor"),
    ("hp_return_temp", "sensor"),
    ("hp_operating_mode", "sensor"),
    ("power_consumption_hp", "sensor"),
    ("calculated_cop", "sensor"),
    ("dhw_temp_top", "sensor"),
)

_ENERGY_SENSOR_KEYS: tuple[str, ...] = (
    "energy_electrical_total",
    "energy_thermal_total",
    "energy_cop_total",
    "energy_co2_total",
)

_DIAGNOSTIC_KEYS: tuple[tuple[str, str], ...] = (
    ("connection_mode", "sensor"),
    ("web_last_success", "sensor"),
    ("connection_reload", "button"),
    ("acknowledge_errors", "button"),
    ("knx_resend_values", "button"),
)

_HEALTH_KEYS: tuple[tuple[str, str], ...] = (
    ("health_score", "sensor"),
    ("health_report", "sensor"),
    ("health_communication", "binary_sensor"),
    ("health_many_compressor_starts", "binary_sensor"),
    ("health_low_cop", "binary_sensor"),
    ("health_dhw_not_reaching_target", "binary_sensor"),
    ("health_implausible_sensor", "binary_sensor"),
    ("health_long_defrost", "binary_sensor"),
    ("health_shortening_cycles", "binary_sensor"),
    ("health_recurrent_alarms", "binary_sensor"),
)

_FLOW_CARD_HEATPUMP_MAP: tuple[tuple[str, str], ...] = (
    ("outside_temp", "outdoor_temp"),
    ("flow_temp", "hp_flow_temp"),
    ("return_temp", "hp_return_temp"),
    ("power", "power_consumption_hp"),
    ("cop", "calculated_cop"),
    # Feedback, not a requested mode or a writable selector.
    ("status", "hp_operating_mode"),
)

_HOT_WATER_BUTTON_KEYS: tuple[str, ...] = ("dhw_boost_start", "dhw_boost_cancel")

_HISTORY_KEYS: tuple[str, str] = ("hp_flow_temp", "calculated_cop")


class PlantDashboardBuilder:
    """Compose the plant dashboard for one config entry from registry IDs."""

    def __init__(self, entry_id: str, lookup: EntityLookup, circuits: Sequence[str]) -> None:
        """Store the entry identity, the registry lookup and the circuits."""
        self._entry_id = entry_id
        self._lookup = lookup
        self._circuits = [str(circuit).lower() for circuit in circuits if str(circuit)]

    def entity(self, key: str, domain: str = "sensor") -> str | None:
        """Return the registry entity ID for an integration entity key."""
        return self._lookup(build_entity_unique_id(self._entry_id, key), domain)

    def _entities_card(self, entities: Sequence[str | None], title: str | None = None) -> dict[str, Any] | None:
        """Build an entities card, or None when every entity is missing."""
        existing = [entity for entity in entities if entity]
        if not existing:
            return None
        card: dict[str, Any] = {"type": "entities", "entities": existing}
        if title:
            card["title"] = title
        return card

    def flow_card(self) -> dict[str, Any] | None:
        """Build a read-only companion card with explicit entity bindings.

        A registry ID establishes which sensor exists, not the physical pipe
        routing or radiator/underfloor type. Start with a minimal schematic;
        the user can add the actual topology in the companion card editor.
        PV surplus is not PV generation and must not be used as such.
        """
        heatpump = {
            card_key: entity_id
            for card_key, register_key in _FLOW_CARD_HEATPUMP_MAP
            if (entity_id := self.entity(register_key))
        }
        dhw_top = self.entity("dhw_temp_top")
        if not heatpump and not dhw_top:
            return None
        card: dict[str, Any] = {
            "type": "custom:heatpump-flow-card",
            "title": "IDM Heatpump",
            "layout": "direct",
            "controls": False,
            "circuits": False,
            "heatpump": heatpump,
        }
        if dhw_top:
            card["dhw"] = {"top": dhw_top}
        return card

    def energy_flow_card(self) -> dict[str, Any] | None:
        """Build a Mermaid energy-flow card with live temperatures (Home Assistant 2027.1+).

        The markdown card renders Mermaid since 2027.1 and evaluates templates
        inside the diagram, so every node shows the current value of its
        entity. Nodes appear only for entities that exist.
        """
        flow = self.entity("hp_flow_temp")
        if not flow:
            return None
        lines = ["```mermaid", "flowchart LR"]

        def node(node_id: str, label: str, *entity_ids: str | None) -> str:
            values = " · ".join(f"{{{{ states('{entity}') }}}} °C" for entity in entity_ids if entity)
            text = f"{label}<br>{values}" if values else label
            return f'    {node_id}["{text}"]'

        outdoor = self.entity("outdoor_temp")
        outdoor = self.entity("outdoor_temp")
        if outdoor:
            lines.append(node("OUT", "Outdoor", outdoor))
        details = []
        if power := self.entity("power_consumption_hp"):
            details.append(f"{{{{ states('{power}') }}}} kW")
        if cop := self.entity("calculated_cop"):
            details.append(f"COP {{{{ states('{cop}') }}}}")
        label = "Heat pump"
        if details:
            label += "<br>" + " · ".join(details)
        lines.append(node("HP", label, flow, self.entity("hp_return_temp")))
        if outdoor:
            lines.append("    OUT --> HP")
        if dhw := self.entity("dhw_temp_top"):
            lines.append(node("DHW", "Hot water", dhw))
            lines.append("    HP --> DHW")
        for index, circuit in enumerate(self._circuits):
            circuit_flow = self.entity(f"hc_{circuit}_flow_temp")
            if not circuit_flow:
                continue
            circuit_id = f"HC{index}"
            lines.append(node(circuit_id, f"Heating {circuit.upper()}", circuit_flow))
            lines.append(f"    HP --> {circuit_id}")
        lines.append("```")
        return {"type": "markdown", "title": "Energy flow", "content": "\n".join(lines)}

    def overview_view(self, *, include_flow_card: bool = False) -> dict[str, Any] | None:
        """Compose the overview view."""
        cards: list[dict[str, Any]] = [
            {
                "type": "markdown",
                "content": (
                    "# IDM heat pump\nGenerated by the `idm_heatpump.generate_dashboard` "
                    "service from your current entities. Register the YAML as a "
                    "dashboard (``lovelace`` in configuration.yaml) or copy single "
                    "views into an existing dashboard."
                ),
            }
        ]
        if include_flow_card and (flow := self.flow_card()) is not None:
            cards.append(flow)
        if card := self.energy_flow_card():
            cards.append(card)
        if card := self._entities_card(
            [self.entity(key, domain) for key, domain in _OVERVIEW_SENSOR_KEYS],
            "Plant",
        ):
            cards.append(card)
        history = [entity for entity in (self.entity(key) for key in _HISTORY_KEYS) if entity]
        if history:
            cards.append({"type": "history-graph", "entities": history, "hours_to_show": 48, "title": "Trend"})
        if len(cards) > 1:
            return {"title": "Overview", "path": "idm-overview", "cards": cards}
        return None

    def heating_view(self) -> dict[str, Any] | None:
        """Compose one thermostat card plus sensor rows per active circuit."""
        cards: list[dict[str, Any]] = []
        for circuit in self._circuits:
            climate = self.entity(f"climate_hc_{circuit}", "climate") or self.entity(
                f"web_climate_hc_{circuit}", "climate"
            )
            sensors = [
                self.entity(f"hc_{circuit}_flow_temp"),
                self.entity(f"hc_{circuit}_room_temp"),
            ]
            if climate:
                cards.append({"type": "thermostat", "entity": climate})
            if card := self._entities_card(sensors, f"Heating circuit {circuit.upper()}"):
                cards.append(card)
        if cards:
            return {"title": "Heating", "path": "idm-heating", "cards": cards}
        return None

    def hot_water_view(self) -> dict[str, Any] | None:
        """Compose the hot-water view (register or web entity, boost buttons)."""
        water_heater = self.entity("water_heater", "water_heater") or self.entity("web_water_heater", "water_heater")
        cards: list[dict[str, Any]] = []
        if water_heater:
            cards.append({"type": "entities", "entities": [water_heater]})
        entities = [self.entity("dhw_temp_top")] + [self.entity(key, "button") for key in _HOT_WATER_BUTTON_KEYS]
        if card := self._entities_card(entities, "Hot water"):
            cards.append(card)
        if cards:
            return {"title": "Hot water", "path": "idm-hot-water", "cards": cards}
        return None

    def energy_view(self) -> dict[str, Any] | None:
        """Compose the persistent energy totals and the COP trend."""
        cards: list[dict[str, Any]] = []
        if card := self._entities_card([self.entity(key) for key in _ENERGY_SENSOR_KEYS], "Energy totals"):
            cards.append(card)
        if cop := self.entity("energy_cop_total"):
            cards.append({"type": "history-graph", "entities": [cop], "hours_to_show": 336, "title": "COP (14 d)"})
        if cards:
            return {"title": "Energy", "path": "idm-energy", "cards": cards}
        return None

    def advisor_view(self) -> dict[str, Any] | None:
        """Show evidence and review only when advisor entities exist."""
        keys = (
            "advisor_status",
            "advisor_confidence",
            "advisor_changes",
            "advisor_optimization_review",
            "advisor_recommendations",
        )
        report_entity = self.entity("ai_report")
        card = self._entities_card([self.entity(key) for key in keys], "Advisor")
        if card is None and not report_entity:
            return None
        cards = [card] if card else []
        for key in ("advisor_changes", "advisor_optimization_review"):
            if entity := self.entity(key):
                cards.append({"type": "markdown", "content": "{{ state_attr('" + entity + "', 'explanation') or '' }}"})
        # The AI report's one-line summary and its changes, when the adviser is set up.
        if report_entity:
            cards.append(advisor_top_focus_card(report_entity))
        return {"title": "Advisor", "path": "idm-advisor", "cards": cards}

    def diagnostics_view(self) -> dict[str, Any] | None:
        """Compose the connection diagnostics view."""
        card = self._entities_card([self.entity(key, domain) for key, domain in _DIAGNOSTIC_KEYS], "Diagnostics")
        if card is None:
            return None
        return {"title": "Diagnostics", "path": "idm-diagnostics", "cards": [card]}

    def health_view(self) -> dict[str, Any] | None:
        """Compose the health view from the score, report and problem sensors."""
        score = self.entity("health_score")
        report = self.entity("health_report")
        problems = [self.entity(key, "binary_sensor") for key, _ in _HEALTH_KEYS[2:]]
        cards: list[dict[str, Any]] = []
        if score:
            cards.append(
                {
                    "type": "gauge",
                    "entity": score,
                    "min": 0,
                    "max": 100,
                    "name": "Plant health",
                }
            )
        if card := self._entities_card(problems, "Health checks"):
            cards.append(card)
        if report:
            cards.append(
                {
                    "type": "markdown",
                    "content": "Health report: {{ states('"
                    + report
                    + "') }} — {{ state_attr('"
                    + report
                    + "', 'summary') or '' }}",
                }
            )
        if cards:
            return {"title": "Health", "path": "idm-health", "cards": cards}
        return None

    def build(self, *, include_flow_card: bool = False) -> dict[str, Any]:
        """Return the complete dashboard, skipping views without entities."""
        views = [
            view
            for view in (
                self.overview_view(include_flow_card=include_flow_card),
                self.heating_view(),
                self.hot_water_view(),
                self.energy_view(),
                self.health_view(),
                self.advisor_view(),
                self.diagnostics_view(),
            )
            if view is not None
        ]
        return {"title": "IDM Heatpump", "views": views}


def build_plant_dashboard(
    entry_id: str,
    lookup: EntityLookup,
    circuits: Sequence[str],
    *,
    include_flow_card: bool = False,
) -> dict[str, Any]:
    """Compose the plant dashboard; raises ValueError when nothing exists."""
    dashboard = PlantDashboardBuilder(entry_id, lookup, circuits).build(include_flow_card=include_flow_card)
    if not dashboard["views"]:
        raise ValueError("No dashboard entities found for this entry")
    return dashboard


def advisor_top_focus_card(report_entity: str, *, title: str = "Advisor Focus") -> dict[str, Any]:
    """Build a compact Lovelace Markdown card for the Top-1 focus recommendation."""
    template = (
        f"{{{{ state_attr('{report_entity}', 'short_summary') or states('{report_entity}') }}}}\n\n"
        f"{{% set delta = state_attr('{report_entity}', 'report_delta') %}}"
        "{% if delta and delta.new_issues %}**New:** {{ delta.new_issues | join(', ') }}{% endif %}"
    )
    return {
        "type": "markdown",
        "title": title,
        "content": template,
    }


__all__ = ["EntityLookup", "PlantDashboardBuilder", "advisor_top_focus_card", "build_plant_dashboard"]

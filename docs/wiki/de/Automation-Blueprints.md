# Automation-Blueprints

**Nach 0.35.0 auf [main](https://github.com/Xerolux/idm-heatpump-hass/pull/815)** — Anlagenbericht, Zustandswert, drei weitere Blueprints, die spanische und rumänische Oberfläche sowie zusätzliche Assist-Sprachen kamen nach Version 0.35.0 hinzu. Prüfe die [Versionshinweise](https://github.com/Xerolux/idm-heatpump-hass/releases) für deine Installation.

Das Repository liefert zehn sofort importierbare Home-Assistant-Automation-Blueprints unter `blueprints/automation/idm_heatpump/`:

| Blueprint | Zweck |
|---|---|
| `pv_surplus_dhw_boost.yaml` | Startet `idm_heatpump.start_dhw_boost`, sobald der PV-Überschuss über dem Schwellwert liegt und Warmwasser unter dem Zielwert ist. |
| `dynamic_tariff_preheat.yaml` | Startet einen Warmwasser-Boost, sobald ein dynamischer Strompreis-Sensor (Tibber, Nordpool, ENTSO-E, aWATTar) unter den Schwellwert fällt. |
| `pv_cooling_summer.yaml` | Aktiviert den Kühlbetrieb an einer IDM-Klima-Entity bei Sommerhitze und ausreichendem PV-Überschuss. |
| `outdoor_night_setback.yaml` | Schaltet einen Heizkreis nachts nur bei milden Außentemperaturen in den Eco-Betrieb. |
| `away_eco_mode.yaml` | Schaltet bei Abwesenheit in den Eco-Modus und bei Rückkehr zurück auf Automatik. |
| `short_cycling_alert.yaml` | Meldet übermäßige Verdichterstarts (Taktungs-Warnung). |
| `fault_notification.yaml` | Benachrichtigt bei aktiven Störungen und optional bei Entwarnung. |
| `defrost_notification.yaml` | Benachrichtigt beim Start eines Abtauvorgangs (Zeit seit letztem Abtauen setzt zurück). |
| `cop_drop_alert.yaml` | Benachrichtigt, wenn der Momentan-COP für eine Mindestdauer unter einem Schwellwert bleibt. |
| `maintenance_reminder.yaml` | Benachrichtigt, wenn ein Betriebsstunden-Sensor einen Schwellwert überschreitet, optional mit jährlichem Datum. |

## Companion Flow Card

Für eine visuelle Energiefluss-Karte, die direkt mit dieser Integration und `idm_heatpump.generate_dashboard` harmoniert, siehe die zugehörige **[Heatpump Flow Card](https://github.com/Xerolux/heatpump-flow-card)**.

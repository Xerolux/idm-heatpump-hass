# Automation Blueprints

The repository ships seven ready-to-import Home Assistant automation blueprints under `blueprints/automation/idm_heatpump/`:

| Blueprint | Purpose |
|---|---|
| `pv_surplus_dhw_boost.yaml` | Starts `idm_heatpump.start_dhw_boost` when PV surplus stays above a threshold and DHW is below target. |
| `dynamic_tariff_preheat.yaml` | Starts a DHW boost when a dynamic electricity price sensor (Tibber, Nordpool, ENTSO-E, aWATTar) drops below your threshold. |
| `pv_cooling_summer.yaml` | Enables cooling mode on an IDM climate entity during summer heat with sufficient PV surplus. |
| `outdoor_night_setback.yaml` | Switches a heating circuit to Eco mode at night only when outdoor temperatures stay mild. |
| `away_eco_mode.yaml` | Switches a heating circuit to Eco mode when nobody is home and restores Automatic mode on return. |
| `short_cycling_alert.yaml` | Sends a notification when compressor starts exceed a configurable threshold. |
| `fault_notification.yaml` | Sends a notification on active fault alarms and optionally on recovery. |

## Companion Flow Card

For a visual energy-flow dashboard card that pairs with this integration and `idm_heatpump.generate_dashboard`, see the companion **[Heatpump Flow Card](https://github.com/Xerolux/heatpump-flow-card)**.

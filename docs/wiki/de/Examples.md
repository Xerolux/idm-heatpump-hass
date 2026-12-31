# Beispiel-Automationen

Hier findest du praktische Beispiele für den Einsatz der IDM-Wärmepumpen-Integration, insbesondere wie du Werte über Automationen schreibst.

---

## Werte über Automationen schreiben (Überblick)

In Home Assistant werden schreibbare Werte der Wärmepumpe als **Entitäten** dargestellt. Um diese Werte in Automationen zu ändern, verwendest du nicht `idm_heatpump.write_register`, sondern die Standard-Aktionen (Services) von Home Assistant:

- Für Temperaturen, Heizkurven oder Sollwerte (Typ `number`): Aktion `number.set_value`
- Für Betriebsmodi (Typ `select`): Aktion `select.select_option`
- Für Schalter (Typ `switch`): Aktion `switch.turn_on` oder `switch.turn_off`

Warte bei `climate.set_temperature`, bis der Profilwechsel des Heizkreises
abgeschlossen ist. Soll ausdrücklich der gespeicherte Eco- oder Normalwert
geändert werden, nutze die entsprechende Sollwert-Entität.

**Alternative (fortgeschritten):** Existiert für ein Register keine Entität, kannst du die Aktion `idm_heatpump.write_register` verwenden (siehe [Aktionen (Services) – Referenz](Services)).

Hier sind einige konkrete Anwendungsfälle:

---

## Urlaubsmodus automatisch aktivieren

Schaltet die Wärmepumpe in den Urlaubsmodus, sobald du das Haus verlässt:

```yaml
automation:
  - alias: "Heat pump: Holiday mode when away"
    trigger:
      - platform: state
        entity_id: person.me
        to: "not_home"
        for:
          hours: 2
    action:
      - service: idm_heatpump.set_system_mode
        data:
          mode: "holiday"
```

---

## Normalbetrieb bei Rückkehr

```yaml
automation:
  - alias: "Heat pump: Auto mode on return"
    trigger:
      - platform: state
        entity_id: person.me
        to: "home"
    action:
      - service: idm_heatpump.set_system_mode
        data:
          mode: "automatic"
```

---

## Anlagenereignisse und Geräte-Trigger

Die Integration feuert `idm_heatpump_event`, wenn ein Verdichter startet oder stoppt, eine Abtauung startet oder endet, die Betriebsart wechselt, die Sammelstörung auftritt oder behoben wird oder der Controller eine neue interne Meldung meldet. Die erste Abfrage nach einem Neuladen feuert nie ein Ereignis. Nach fehlgeschlagenen Abfragen meldet die nächste erfolgreiche Abfrage die Änderungen seit dem letzten vollständigen Schnappschuss.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/plant-events-de.png"><img src="../../images/plant-events-de.png" alt="Automations-Editor mit dem Geräte-Trigger „Verdichter gestartet“ im Sobald-Bereich" width="900" loading="lazy"></a><figcaption><strong>„Verdichter gestartet“ als Geräte-Trigger</strong> Der Automations-Editor bietet die Anlagen-Trigger des Geräts im Sobald-Bereich an; die Beispielwerte stammen von einer Demo-Anlage.</figcaption></figure>

`compressor_started` feuert, wenn ein vorher ausgeschalteter Verdichter jetzt läuft; bei einer Kaskade ist das Abmelden eines Verdichters kein Start. `compressors_on` listet jeden Verdichter, der jetzt läuft (nach einem Stopp leer). Ein nicht initialisierter Verdichter liest sich als nicht vorhanden und zählt nie. Ein Verdichter-Neustart innerhalb einer Abtauung gehört zum Abtau-Ereignis und ist kein Verdichterstart.

Betriebsart-Ereignisse gibt es nur für die einzelnen dokumentierten Werte des Registers 1090 (`standby`, `heating`, `cooling`, `dhw`, `defrost`); undokumentierte Werte und Kombinationen feuern kein Betriebsart-Ereignis.

| `type` | Nutzlast |
|---|---|
| `compressor_started` | `compressors_on` — die Verdichter, die jetzt laufen |
| `compressor_stopped` | `compressors_on` — leer |
| `defrost_started`, `defrost_ended` | keine |
| `operating_mode_changed` | `previous_mode`, `mode` — `standby`, `heating`, `cooling`, `dhw`, `defrost` |
| `fault_raised`, `fault_cleared` | keine |
| `internal_message_changed` | `message_code`, `message_text`, dazu `warning` und die Herstellertexte, wo mitgeliefert |

Das Abtaubit in Register 1090 löst auch bei kombinierten Werten Ereignisse aus. Der Übergang 1 → 9 startet das Abtauen, 9 → 1 beendet es. Ein benannter Moduswechsel erfordert zwei eindeutige Modi.

Jede Nutzlast trägt zusätzlich die `device_id` des Hauptgeräts des Eintrags.

Dasselbe Gerät bietet die drei **Advisor**-Trigger (unveröffentlicht): `advisor_anomaly`
(eine Auffälligkeit wurde ausgelöst oder geändert), `advisor_health` und
`advisor_efficiency` (der genannte Score fiel unter 60 oder erholte sich auf 70 oder mehr
mit `active: false`). Sie abonnieren ihre eigenen Ereignisse (`idm_advisor_anomaly`,
`idm_advisor_health_warning`, `idm_advisor_efficiency_warning`) und brauchen den
Predictive Advisor; siehe [Predictive Advisor](Predictive-Advisor).

Ereignis-Trigger:

```yaml
automation:
  - trigger:
      - platform: event
        event_type: idm_heatpump_event
        event_data:
          type: defrost_started
    action:
      - service: notify.notify
        data:
          message: "Defrost started"
```

Geräte-Trigger: Eine Automatisierung daran liest die Ereigniswerte unter
`trigger.event.data` — `trigger.event.data.type` und `trigger.event.data.device_id`
sind immer vorhanden, dazu die Nutzlast des Ereignistyps
(`trigger.event.data.compressors_on`, `trigger.event.data.previous_mode` und
`trigger.event.data.mode`, `trigger.event.data.message_code` und
`trigger.event.data.message_text`):

```yaml
automation:
  - trigger:
      - platform: device
        domain: idm_heatpump
        device_id: REPLACE_WITH_YOUR_DEVICE_ID
        type: operating_mode_changed
    action:
      - service: notify.notify
        data:
          message: >-
            {{ trigger.event.data.previous_mode }} changed to {{ trigger.event.data.mode }}
```

---

## Störungsmeldung

Sendet eine Push-Benachrichtigung, wenn eine Störung auftritt:

```yaml
automation:
  - alias: "Heat pump: Fault notification"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_heatpump_fault
        to: "on"
    action:
      - service: notify.mobile_app
        data:
          title: "⚠️ Heat Pump Fault"
          message: >
            IDM fault active. Error code: {{ states('sensor.idm_heatpump_error_code') }}
```

---

## Energiemanagement-Messwerte über die GLT-Aktion weiterleiten

Die Aktion `set_external_power` leitet jede verfügbare Teilmenge der PV-, Haus- und
Batteriemesswerte weiter, ohne von generierten `number`-Entitäten abzuhängen. Die
Integration behält Datentyp-, Registerverfügbarkeits- und Schreibsicherheitsprüfungen
im Schreibpfad bei. Ersetze die Beispiel-Sensor-IDs durch deine tatsächlichen IDs. Lasse
diese Automation nicht laufen, wenn ein Wechselrichter, ein E3DC, ein Smartfox oder ein
anderer Regler bereits dieselben Register schreibt.

```yaml
automation:
  - alias: "Heat pump: Forward external power measurements"
    mode: restart
    trigger:
      - platform: state
        entity_id: sensor.house_pv_surplus_kw
    action:
      - action: idm_heatpump.set_external_power
        data:
          pv_surplus: "{{ states('sensor.house_pv_surplus_kw') }}"
          pv_production: "{{ states('sensor.house_pv_production_kw') }}"
          house_consumption: "{{ states('sensor.house_consumption_kw') }}"
```

Ungültige, nicht verfügbare, NaN- oder unendliche Eingaben lehnt die Aktion ab. Kann ein
Quell-Sensor unabhängig davon nicht verfügbar sein, lasse das Feld in einem separaten
Aufruf weg oder baue die Aktionsdaten dynamisch auf, statt es durch null zu ersetzen.
Mehrere Felder werden vor dem Schreiben validiert, aber die einzelnen
Modbus-Schreibvorgänge sind nicht atomar; nach einem Verbindungsfehler sollte das nächste
zyklische Update das vollständige aktuelle Set erneut senden. Siehe
[Aktionen (Services) – Referenz](Services#set-external-power).

Bei welchen Schwellenwerten eine Wärmepumpe startet, stoppt oder moduliert, hängt vom
genauen Modell, der Firmware, den Temperaturen und der Reglerkonfiguration ab. Ein fester
Schwellenwert von 2–3 kW ist daher kein universeller Standard.

---

## Warmwasser-Ladung mit expliziten Sicherheitsstopps anfordern

Für eine temporäre externe Anforderung verwende bevorzugt den generierten Schalter für
Register 1712, statt wiederholt einen EEPROM-gestützten Warmwasser-Sollwert zu ändern.
Die unten stehenden Schwellenwerte sind nur Beispiele und müssen für die tatsächliche
hydraulische Anlage mit dem Installateur abgestimmt werden.

```yaml
automation:
  - alias: "Heat pump: Start DHW request from PV"
    trigger:
      - platform: numeric_state
        entity_id: sensor.house_pv_surplus_kw
        above: 3.0
        for:
          minutes: 10
    condition:
      - condition: numeric_state
        entity_id: sensor.idm_heatpump_dhw_temp_bottom
        below: 50
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.idm_heatpump_demand_dhw_charging

  - alias: "Heat pump: Stop external DHW request"
    mode: restart
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_dhw_temp_bottom
        above: 54
      - platform: numeric_state
        entity_id: sensor.house_pv_surplus_kw
        below: 0.5
        for:
          minutes: 10
      - platform: state
        entity_id: switch.idm_heatpump_demand_dhw_charging
        to: "on"
        for:
          minutes: 60
    action:
      - service: switch.turn_off
        target:
          entity_id: switch.idm_heatpump_demand_dhw_charging
```

Externe Anforderungen sollten immer Stopp-Pfade für Temperatur, nachlassenden Überschuss
und maximale Laufzeit haben. Prüfe das Verhalten mit dem Navigator-GLT-Monitor, bevor du
die Automation unbeaufsichtigt laufen lässt.

---

## PV-Überschussbetrieb als Zustand (Prognose-Helfer)

Der abgeleitete diagnostische **PV-Überschussbetrieb**
(`binary_sensor.<device>_pv_uberschussbetrieb`; siehe *Entitäten → PV /
Energiemanagement → PV-Überschussbetrieb*) ist `on`, solange dem Regler ein Überschuss
signalisiert wird *und* die Wärmepumpe elektrische Leistung aufnimmt. Er ersetzt
handgeschriebene Template-Logik, die PV- und Netz-Sensoren kombiniert, z. B. für
Energie-Prognose-Helfer:

```yaml
template:
  - sensor:
      - name: "Heat pump PV surplus consumption"
        unit_of_measurement: "kW"
        state: >-
          {% if is_state('binary_sensor.idm_heatpump_pv_uberschussbetrieb', 'on') %}
            {{ states('sensor.idm_heatpump_power_consumption_hp') | float(0) }}
          {% else %}
            0
          {% endif %}
```

Bei Anlagen, bei denen `pv_surplus` hinter dem Abzweig der Wärmepumpe gemessen wird und
während des Ladens gegen null fällt, speise stattdessen das SG-Ready-Signal *Supergreen*
in die Wärmepumpe ein (oder verlasse dich auf die Quelle `smart_grid_status`, die der
diagnostische Sensor bereits auswertet), anstatt auf den schrumpfenden Überschusswert zu
setzen.

---

## EEPROM-gestützter Warmwasser-Sollwert-Boost (sparsam einsetzen)

Diese Alternative ändert einen persistenten Sollwert. Sie eignet sich nur für gelegentliche
Moduswechsel, nicht zum schnellen Nachführen schwankender PV-Leistung:

```yaml
automation:
  - alias: "Heat pump: DHW boost on PV surplus"
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_pv_surplus
        above: 2.0
        for:
          minutes: 15
    action:
      - service: number.set_value
        target:
          entity_id: number.idm_heatpump_dhw_setpoint
        data:
          value: 60
  - alias: "Heat pump: End DHW boost"
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_pv_surplus
        below: 0.5
        for:
          minutes: 10
    action:
      - service: number.set_value
        target:
          entity_id: number.idm_heatpump_dhw_setpoint
        data:
          value: 48
```

---

## Heizkreis-Modus nach Zeitplan

Schaltet Heizkreis A täglich nach Zeitplan um:

```yaml
automation:
  - alias: "Heat pump: Circuit A – Schedule"
    trigger:
      - platform: time
        at: "22:00:00"
    action:
      - service: select.select_option
        target:
          entity_id: select.idm_heatpump_circuit_a_mode
        data:
          option: "Eco"
  - alias: "Heat pump: Circuit A – Normal operation"
    trigger:
      - platform: time
        at: "06:00:00"
    action:
      - service: select.select_option
        target:
          entity_id: select.idm_heatpump_circuit_a_mode
        data:
          option: "Normal"
```

---

## Energie-Dashboard

### Wärme-Tab und Fixkosten (Home Assistant 2027.1)

Home Assistant 2027.1 bekommt im Energy-Dashboard einen **Wärme**-Tab; die Wärme
einer Wärmepumpe muss nicht mehr als Gas eingetragen werden. Unter
**Einstellungen → Dashboards → Energie → Wärme** füge die Entität
*Thermische Energie der Wärmepumpe gesamt* der Integration (`energy_thermal_total`, kWh) als Wärmequelle hinzu
und wähle deinen Wärmepreis. Der Tab zeigt verbrauchte Wärme und ihre Kosten
neben Strom, Gas und Wasser. **Fixkosten** (Grundgebühren, Netzentgelte) lassen
sich dort für Strom, Gas, Wasser und Wärme pro Tag, Monat oder Jahr eintragen.
Wer bisher den Gas-Umweg nutzte, wird einmal gefragt, ob eine in kWh gemessene
Gasquelle in Wirklichkeit Wärme ist; sie wird samt Verlauf verschoben.

Verwende native IDM-Energiesensoren, wenn dein Gerät sie mit stabilen Werten liefert. Stellt
das Gerät nur Leistungen bereit, verwende Home-Assistant-Helfer, um Leistung über die Zeit
zu integrieren, statt einen Leistungssensor wie einen nativen Energiezähler zu behandeln.

```yaml
# Daily heating energy (in configuration.yaml or helpers)
sensor:
  - platform: integration
    source: sensor.idm_heatpump_current_heating_power
    name: Calculated heating energy
    unit_prefix: k
    round: 2
```

Bevorzuge für Dashboard-Karten Sensoren mit `kWh`- und `total_increasing`-Semantik. Liefert
ein Modell kein verlässliches Gesamtenergie-Register, lege einen HA-Integrations-Helfer an
und benenne ihn deutlich als berechneten Wert.

---

## Smart-Grid-Steuerung

Reagiert auf den Smart-Grid-Status der Wärmepumpe:

```yaml
automation:
  - alias: "SmartGrid: Read heat pump status"
    trigger:
      - platform: state
        entity_id: sensor.idm_heatpump_smart_grid_status
    action:
      - service: notify.persistent_notification
        data:
          title: "Smart Grid Status"
          message: "Current Smart Grid status: {{ states('sensor.idm_heatpump_smart_grid_status') }}"
```

---

## Temporäre Leistungsbegrenzung

Die eigene Leistungsgrenze der Wärmepumpe ist keine Home-Assistant-Zahl zum
Setzen: Die Integration reserviert Register 4108 (`power_limit_hp`) für ihren
experimentellen verleasten Bridge-Pfad, und jeder manuelle Schreibzugriff dorthin
— ein `number.set_value`-Aufruf eingeschlossen — wird mit einer übersetzten
Fehlermeldung abgelehnt. Ein `binary_sensor.grid_limit_active` existiert
ebenfalls nicht; die EVU-Sperre wird über `evu_lock` gelesen und die
SG-Ready-Stufe über `smart_grid_status`.

Automatisieren lässt sich ohne jeden Schreibzugriff die Beobachtung: festhalten,
wie oft die EVU-Sperre greift, während die Anlage laufen soll.

```yaml
automation:
  - alias: "Netz: EVU-Sperre im Heizbetrieb protokollieren"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_heatpump_web_ew_evu_lock_contact
        to: "on"
    action:
      - service: notify.persistent_notification
        data:
          title: "EVU-Sperre aktiv"
          message: "SG-Ready-Stufe: {{ states('sensor.idm_heatpump_smart_grid_status') }}"
```

Die Grenze befristet zu senken ist die experimentelle verleaste
Bridge-Steuerung — Opt-in, schlüsselgeschützt, nach jedem Schreiben
zurückgelesen und ohne Verlängerung nach fünf Minuten automatisch
freigegeben. Siehe
[Konfiguration → Eine Leistungsgrenze steuern](Configuration#eine-leistungsgrenze-steuern)
für Einrichtung und Protokoll und
[Steuerung durch den Netzbetreiber](Grid-Operator-Control) für die drei
Mechanismen des Reglers, ihre Grenzen und wie sich garantieren lässt, dass
Home Assistant überhaupt nie schreibt
([Anlagenschreibschutz](Configuration#anlagenschreibschutz)).

---

## Fehler manuell quittieren

Nutze den erzeugten Quittierbutton oder führe nach der Ursachenprüfung die
Aktion mit deinem tatsächlichen IDM-Gerät aus:

```yaml
action: idm_heatpump.acknowledge_errors
target:
  device_id: YOUR_IDM_DEVICE_ID
```

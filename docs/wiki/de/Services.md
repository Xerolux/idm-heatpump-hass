# Aktionen (Services) – Referenz

In dieser Integration gibt es mehrere Möglichkeiten, Werte in die Wärmepumpe zu schreiben:
1. **Über reguläre Entitäten (empfohlen):**
   Viele Werte (etwa Temperaturen, Sollwerte oder Modi) werden in Home Assistant als `number`-, `select`- oder `switch`-Entitäten dargestellt. Du kannst sie direkt in Dashboards ändern oder in Automationen mit Standard-Aktionen verwenden (z. B. `number.set_value` oder `select.select_option`). Eine Liste aller einstellbaren Entitäten findest du unter [Entitäten](Entities).
2. **Über spezifische Aktionen:**
   Für besondere Aktionen wie das Quittieren von Fehlern, das Setzen des Systemmodus, das Starten eines Warmwasser-Boosts oder das Weiterleiten externer Klimadaten gibt es dedizierte Aktionen (z. B. `idm_heatpump.set_system_mode`).
3. **Direkter Modbus-Zugriff (fortgeschritten / Alternative):**
   Wenn für ein bestimmtes Register keine Entität existiert oder du Register direkt ansprechen willst, kannst du mit der Aktion `idm_heatpump.write_register` Werte direkt in beliebige Modbus-Register schreiben. Eine Registerübersicht findest du unter [Modbus-Register](Modbus-Register). **Warnung:** Verwendung auf eigene Gefahr.

### Anlagenschreibschutz

Ist der [Anlagenschreibschutz](Configuration#anlagenschreibschutz) eingeschaltet, werden alle drei Wege mit der Meldung *Der Anlagenschreibschutz ist eingeschaltet; diese Integration schreibt nicht in die Wärmepumpe.* abgelehnt. Die Steuer-Entitäten, `write_register`, `set_system_mode`, `set_external_climate`, `set_external_power`, `set_controller_clock`, `acknowledge_errors` und `start_dhw_boost` verweigern, bevor etwas die Wärmepumpe erreicht – bei Modbus- wie bei reinen Web-Einträgen. Home Assistant zeigt die fehlgeschlagene Aktion; eine Automation, die eine davon aufruft, bricht mit dieser Meldung ab. `cancel_dhw_boost` funktioniert weiter, damit ein früher gestarteter Boost seinen gesicherten Zustand noch zurückgibt. Die schreibgeschützten Aktionen, Berichte und Exporte sind nicht betroffen.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/write-protection-de.png"><img src="../../images/write-protection-de.png" alt="Optionsdialog mit eingeschaltetem Anlagenschreibschutz" width="900" loading="lazy"></a><figcaption><strong>Anlagenschreibschutz in den Optionen</strong> Der Schalter steht unter Konfigurieren → Anlage & Sicherheit; eingeschaltet wird jeder Schreibzugriff dieser Integration abgelehnt, bevor er die Wärmepumpe erreicht.</figcaption></figure>

### Wo du schreibbare Steuerelemente in Home Assistant findest

Auf der IDM-Geräteseite erscheinen schreibbare Werte als `number`-, `select`- und
`switch`-Entitäten statt in einer separaten Aktorliste. Öffne in einer
Automation **Aktion hinzufügen**, suche nach der Entität oder nach IDM und
wähle die entsprechende Entitäts-Aktion. IDM-spezifische Aktionen wie die
Fehlerquittierung erscheinen im selben Aktions-Auswahldialog. Bevorzuge diese
generierten Entitäten, denn sie bewahren den Datentyp der Bibliothek, den
Wertebereich, die Modellverfügbarkeit sowie die Metadaten zu EEPROM und
zyklischem Schreiben.

### Welche Werte können geschrieben werden?
Mit dieser Integration kannst du im Wesentlichen die folgenden Werte ändern (siehe [Entitäten](Entities)):
- **Temperaturen & Sollwerte** über `number`-Entitäten (z. B. Warmwasser-Sollwert, Kreis-Sollwert, Heizgrenze).
- **Betriebsmodi** über `select`-Entitäten (z. B. System-Betriebsmodus, Kreis-Modus, Raum-Modus).
- **GLT-Temperaturanforderungen** über `switch`-Entitäten (das zyklische Schreiben der GLT-Register übernimmt die Integration automatisch).

---

## set_system_mode

Setzt den Betriebsmodus der Wärmepumpe.

**Aktion:** `idm_heatpump.set_system_mode`

**Ziel:** Entität der Integration

| Feld | Typ | Beschreibung |
|-------|------|-------------|
| `mode` | select | System-Betriebsmodus |

**Verfügbare Modi:**
- `Standby`
- `Auto`
- `Away`
- `Holiday`
- `DHW Only`
- `Heating/Cooling Only`

**Beispiel:**
```yaml
service: idm_heatpump.set_system_mode
target:
  entity_id: sensor.idm_navigator_system_mode
data:
  mode: "Holiday"
```

## Regler-Uhrzeit stellen

Stellt die Navigator-Uhrzeit auf eine angegebene Zeit (Standard: die aktuelle
Home-Assistant-Zeit) über die lokale Web-Oberfläche. Es gibt kein
Modbus-Register für die Uhrzeit, daher funktioniert der Dienst auf beiden
Web-Varianten — dem Navigator-10-WebSocket und der Navigator-2.0-
Weboberfläche. Ein Anwendungsfall ist die Uhr synchron zu halten, damit
Zeitprogramme korrekt bleiben.

**Dienst:** `idm_heatpump.set_controller_clock`

| Feld | Pflicht | Beschreibung |
|---|---|---|
| `datetime` | nein | Die zu setzende Zeit (ISO-Format) in der Home-Assistant-Zeitzone. Ohne Angabe die aktuelle Home-Assistant-Zeit. |
| `entity_id` / `entry_id` | nein | Zielwahl wie bei jedem anderen Dienst. |

```yaml
service: idm_heatpump.set_controller_clock
data:
  datetime: "2026-09-29 12:30:00"
```

Ein Wert ohne Zone wird als Home-Assistant-Ortszeit gelesen, ein Wert mit
Offset vor dem Senden in Ortszeit umgerechnet; der Regler erhält in beiden
Fällen die lokale Wanduhrzeit. Bis 0.28.3 ging der Wert genau so hinaus, wie er
angegeben war, sodass ein Zeitstempel mit Offset die Uhr auf die Wanduhrzeit
einer anderen Zone setzen konnte.

Der Dienst erfordert eine aktive Web-Ergänzung; ohne sie lehnt er mit einem
Validierungsfehler ab, statt etwas anzufassen.

## acknowledge_errors

Quittiert/löscht aktive Fehlermeldungen der Wärmepumpe.

**Aktion:** `idm_heatpump.acknowledge_errors`

**Ziel:** Gerät der Integration

**Beispiel:**
```yaml
service: idm_heatpump.acknowledge_errors
target:
  device_id: abc123def456
```

## set_external_climate

Für `set_external_climate` und `set_external_power` prüft die Integration alle
Werte und lokalen Schreibintervalle vor dem ersten Schreiben. Bei einer Sperre
wird kein Messwert gesendet. Senden Sie beim nächsten Aufruf aktuelle Werte.
Bei einem Verbindungsabbruch während der Übertragung können einzelne Register
bereits aktualisiert sein.

Schreibt eine externe Raumtemperatur und optional eine relative Luftfeuchtigkeit in die IDM-GLT-Register, ohne dass rohe Modbus-Adressen nötig sind. Die Aktion verwendet die bekannten Registerdefinitionen aus `idm-heatpump-api`, sodass Modellverfügbarkeit, Datentyp und Schreibsicherheitsprüfungen aktiv bleiben.

**Aktion:** `idm_heatpump.set_external_climate`

**Ziel:** Entität der Integration, oder gib `entry_id` an, wenn mehrere IDM-Einträge geladen sind

| Feld | Typ | Beschreibung |
|-------|------|-------------|
| `heating_circuit` | select | Heizkreis `A`–`G` für die externe Raumtemperatur |
| `room_temperature` | number | Externe Raumtemperatur in °C (`-20`…`60`) |
| `humidity` | number | Optionale externe relative Luftfeuchtigkeit in % (`0`…`100`) |

**Beispiel:**
```yaml
action: idm_heatpump.set_external_climate
data:
  heating_circuit: A
  room_temperature: 23.1
  humidity: 58.4
```

**Beispiel für eine zyklische Automation:**
```yaml
alias: Forward living room climate to IDM
trigger:
  - platform: time_pattern
    minutes: "/5"
  - platform: state
    entity_id:
      - sensor.living_room_temperature
      - sensor.living_room_humidity
action:
  - action: idm_heatpump.set_external_climate
    target:
      entity_id: sensor.idm_navigator_system_mode
    data:
      heating_circuit: A
      room_temperature: "{{ states('sensor.living_room_temperature') | float }}"
      humidity: "{{ states('sensor.living_room_humidity') | float }}"
```

## set_external_power

Schreibt externe PV-, Verbrauchs-, Batterie- und Elektroheizstab-Messwerte in
die bekannten IDM-GLT-Eingangsregister. Die Aktion adressiert die
Bibliotheks-Register direkt und hängt daher nicht davon ab, ob die
entsprechenden `number`-Entitäten aktiviert sind oder gerade einen Zustand
haben.

**Aktion:** `idm_heatpump.set_external_power`

**Ziel:** Entität der Integration, oder gib `entry_id` an, wenn mehrere IDM-Einträge geladen sind

| Feld | Typ | Beschreibung |
|-------|------|-------------|
| `pv_surplus` | number | Optionaler aktueller PV-Überschuss in kW |
| `pv_production` | number | Optionale aktuelle PV-Produktion in kW |
| `house_consumption` | number | Optionaler aktueller Hausverbrauch in kW |
| `battery_discharge` | number | Optionale aktuelle Entladeleistung der Batterie in kW |
| `battery_soc` | integer | Optionaler Ladezustand der Batterie (`0`…`100` %) |
| `electric_heater_power` | number | Optionale Leistung des Elektroheizstabs in kW |

Jedes Messwertfeld ist optional, aber jeder Aufruf muss mindestens einen
Messwert enthalten. Ein Energiemanager, der nur drei Werte kennt, kann
beispielsweise genau diese Werte senden:

```yaml
action: idm_heatpump.set_external_power
data:
  pv_surplus: 1.537
  pv_production: 1.686
  house_consumption: 0.386
```

### Validierung und API-Bereichsmetadaten

Der Kontrakt-Fixture der API 0.9.1 dieser Integration erfasst derzeit die
folgenden Bereichsmetadaten:

| Register | API `min_val` | API `max_val` | Validierung der Integration |
|----------|---------------|---------------|------------------------------|
| `pv_surplus` | nicht gesetzt | nicht gesetzt | endliche Zahl |
| `pv_production` | nicht gesetzt | nicht gesetzt | endliche Zahl |
| `house_consumption` | nicht gesetzt | nicht gesetzt | endliche Zahl |
| `battery_discharge` | nicht gesetzt | nicht gesetzt | endliche Zahl |
| `battery_soc` | nicht gesetzt | nicht gesetzt | ganze Zahl `0`…`100` |
| `electric_heater_power` | nicht gesetzt | nicht gesetzt | endliche Zahl |

Der gültige physikalische Bereich der fünf Leistungsmesswerte kann vom
angeschlossenen Energiemanager abhängen und davon, ob die Anlage einen
vorzeichenbehafteten Wert zur Beschreibung der Energieflussrichtung verwendet.
Die Integration erfindet daher keine universellen Grenzen für diese Felder;
sie lehnt nicht-numerische, NaN- und unendliche Werte ab und wendet
Bibliotheksgrenzen automatisch an, falls eine künftige getestete API-Version
sie liefert.

Die Tabelle wurde erneut mit dem veröffentlichten Artefakt
`idm-heatpump-api[web]==2.29.1` abgeglichen. Diese GLT-Leistungsregister
deklarieren weiterhin keine universellen Mindest- oder Höchstwerte; die
Integration behält daher die oben beschriebene Validierung auf endliche
Zahlen bei.

`battery_soc` ist ein vorzeichenbehaftetes INT16-Register, dessen dokumentierte
gültige Eingabe eine ganze Prozentzahl von `0` bis `100` ist; `-1` ist sein
Sentinel-Wert für „nicht verfügbar“. Die Aktion erzwingt `0`…`100` explizit,
statt den Sentinel-Wert als externe Eingabe zu akzeptieren. Siehe
[Modbus-Register](Modbus-Register#datentyp-referenz-fur-pv-energiemanagement)
für die Register-Datentypen.

### Mehrere Werte und Teilfehler

Die Aktion validiert **alle** angegebenen Werte und stellt sicher, dass alle
angeforderten Register verfügbar und beschreibbar sind, bevor der erste
Modbus-Schreibvorgang erfolgt. Tritt ein Validierungsfehler auf oder wird ein
Register nicht unterstützt, wird daher gar nichts geschrieben.

Die anschließenden Schreibvorgänge auf das Gerät sind einzelne
Modbus-Operationen und keine atomare Transaktion. Bricht die Verbindung nach
einem oder mehreren erfolgreichen Schreibvorgängen ab, können frühere Werte
die Wärmepumpe bereits erreicht haben, während spätere Werte nicht angekommen
sind. Home Assistant meldet den Schreibfehler; der Aufrufer sollte das
vollständige aktuelle Messwertset beim nächsten Update erneut senden. Diese
Aktion ist für zyklische Live-Messwerte gedacht, nicht für einmalige
transaktionale Änderungen.

## write_register

Schreibt einen Wert direkt in ein Modbus-Register (fortgeschritten).

**Aktion:** `idm_heatpump.write_register`

**Ziel:** Gerät der Integration

| Feld | Typ | Beschreibung |
|-------|------|-------------|
| `address` | number | Modbus-Registeradresse (0–10000) |
| `value` | text | Zu schreibender Wert |
| `datatype` | select | `uint16` (Standard), `int16`, `float`, `uchar` oder `bool` |
| `acknowledge_risk` | constant | Muss auf `true` gesetzt werden |

> **Warnung:** Direktes Schreiben von Registern kann deine Wärmepumpe
beschädigen. Verwende diese Aktion nur, wenn du genau weißt, was du tust. Die
Integration prüft die numerische Umwandlung und die Kodierung, aber eine frei
gewählte Adresse hat keine bekannten Bereichs-, Enum-, EEPROM- oder
semantischen Metadaten.

**Beispiel:**
```yaml
service: idm_heatpump.write_register
target:
  device_id: abc123def456
data:
  address: 1005
  value: "1"
  datatype: uchar
  acknowledge_risk: true
```

## start_dhw_boost

Startet eine zeitlich begrenzte Warmwasser-Schnellladung. Die Integration hebt
den Warmwasser-Sollwert auf das gewünschte Ziel und stößt die Ladung an; wenn
der Boost endet (Ziel erreicht, Timeout oder Abbruch), werden der exakte
vorherige Sollwert — und der Modus, falls er geändert wurde — wiederhergestellt.

Für eine einzelne Ladung mit den eingestellten Temperaturen schalte **Einmalige WW-Anforderung** einmal mit `switch.turn_on` ein (Register 1713, sofern vorhanden). Dabei bleiben Zapfsollwert, Ladegrenzen und Betriebsart erhalten. Der Regler entscheidet über Beginn und Ende der Ladung. Der Schalter zeigt den Zustand des Anforderungseingangs an.

**Aktion:** `idm_heatpump.start_dhw_boost`

Bei mehreren Anlagen unter `data.entry_id` den Konfigurationseintrag auswählen.

| Feld | Typ | Beschreibung |
|-------|------|-------------|
| `target_temperature` | number | Temporäres Warmwasser-Ziel in °C (35–65). Standard 60. |
| `timeout_minutes` | number | Maximale Laufzeit in Minuten (5–240) bis zur automatischen Rückstellung. Standard 60. |
| `entry_id` | string | Nur nötig, wenn mehrere IDM-Wärmepumpen geladen sind. |

**Beispiel:**
```yaml
service: idm_heatpump.start_dhw_boost
data:
  target_temperature: 60
  timeout_minutes: 90
```

Wie die Ladung ausgelöst wird, hängt vom Regler ab:

- **Navigator 2.0 / 10 / Pro:** beim Start setzt der Boost die einmalige WW-Anforderung
  (1713, `demand_onetime_dhw`, KNX-Objekt 383), sofern sie noch nicht aktiv ist,
  und lässt die Betriebsart unberührt — der Regler bleibt in
  Automatik. Der Regler kann die Heizkreispumpe während der Ladung anhalten. Das entspricht der nativen
  iDM-App (Issue #719: der frühere Wechsel in den Nur-Warmwasser-Modus
  stoppte die Heizung, ohne eine Ladung zu starten, an einem Navigator 10).
  Beim Navigator 10 der Referenzanlage war die Anforderung in zwei
  Fünf-Minuten-Tests lesbar, aber es startete keine Ladung. Automatik blieb
  aktiv und der ursprüngliche Sollwert wurde wiederhergestellt. Prüfe, ob
  dein Regler tatsächlich lädt, bevor du dich auf diese Aktion verlässt.
- **Navigator 1.x:** Für die Vorrangladung gibt es einen eigenen Taster (Coil 3003). Die aktuelle Registerkarte unterstützt den zeitbegrenzten Boost nicht. Wenn ein Navigator 10 das vorgesehene Einmalregister nicht bereitstellt, wird der Start abgelehnt.
- **Automatischer PV-Boost:** erhöht den Sollwert und fordert über 1713 einmalig eine Ladung an, sofern das Register verfügbar ist. Die Betriebsart bleibt erhalten.

Der Boost ist neustartsicher: Startet Home Assistant während eines Boosts neu,
wird der Snapshot (vorheriger Sollwert und Modus) aus dem persistenten Speicher
wiederhergestellt.

## cancel_dhw_boost

Bricht einen aktiven Warmwasser-Boost ab und stellt den vorherigen
Warmwasser-Sollwert wieder her — und die vorherige Betriebsart, falls der
Boost sie geändert hatte.

Drücke einmal auf „Abbrechen“. Solange die Schreibsperre gilt, bleibt die Rückstellung ausstehend. Die Integration versucht es bei den nächsten Aktualisierungen erneut und schreibt den vorherigen Sollwert, sobald es die Sperre zulässt. Bei aktivierter Debug-Protokollierung meldet die Integration die Wartezeit und das erfolgreiche Schreiben des vorherigen Sollwerts. Den am Regler angezeigten Sollwert kannst du am Navigator prüfen. Beim manuellen Abbruch nimmt die Integration zusätzlich ihre eigene Einmalanforderung zurück. Dazu muss der Eingang vor dem Boost aus gewesen sein und beim Abbruch weiterhin als eingeschaltet gelesen werden. War die Anforderung zuvor schon aktiv oder zwischenzeitlich aus, bleibt sie dem Regler überlassen. Über zeitgesteuerte Ladungen und das Ende einer bereits angenommenen Ladung entscheidet der Navigator.

**Aktion:** `idm_heatpump.cancel_dhw_boost`

Bei mehreren Anlagen unter `data.entry_id` den Konfigurationseintrag auswählen.

**Beispiel:**
```yaml
service: idm_heatpump.cancel_dhw_boost
```

## generate_dashboard

Seit Home Assistant 2027.1 beginnt die Übersicht mit der Markdown-Karte
**Energy flow**: ein Mermaid-Diagramm (Außen → Wärmepumpe → Warmwasser und jeder
Heizkreis mit Vorlaufsensor), dessen Knoten die aktuellen Temperaturen, Leistung
und COP per Template zeigen. Auf einem älteren Home Assistant erscheint der
Diagramm-Quelltext als Text; entferne die Karte dort. Knoten gibt es nur für
vorhandene Entitäten.

Liefert ein fertig verwendbares Lovelace-Dashboard für **deine** Anlage
zurück, zusammengesetzt aus der Live-Entity-Registry (deine Entity-IDs, deine
aktiven Heizkreise, Umbenennungen inklusive): eine Übersicht, Thermostat-
Karten je Heizkreis, eine Warmwasser-Ansicht mit den Boost-Buttons, die
persistenten Energie-Zähler und eine Diagnose-Ansicht. Nur-lesend: Home
Assistant bietet keine API, mit der eine Integration Dashboards anlegen oder
ändern könnte — es wird also nichts für dich verändert; du meldest oder
kopierst das Ergebnis selbst an.

**Service:** `idm_heatpump.generate_dashboard`

**Felder:**

| Feld | Pflicht | Beschreibung |
|------|---------|--------------|
| `entry_id` | ja | Der IDM-Integrationseintrag, für den das Dashboard erzeugt wird. |
| `include_flow_card` | nein | Bindet eine vorgemapte `custom:heatpump-flow-card`-Sektion in die Übersicht ein. Setzt die Companion-Karte Heatpump Flow Card aus HACS voraus; ohne sie würde die Karte als unbekannte Custom-Karte erscheinen. |

Die optionale Flow Card verwendet die Bereiche `heatpump` und `dhw`
der Companion-Karte mit den tatsächlichen Entity-IDs des ausgewählten
Integrationseintrags. Sie beginnt als einfache schreibgeschützte Skizze ohne
angenommene Heizkreise, Pufferspeicher oder PV-Erzeugung. Hydraulik und
Heizkreistypen können im Karteneditor angepasst werden. PV-Überschuss ist
keine PV-Erzeugung. Enthält ein älterer Export eine flache `entities:`-Liste
für diese Custom-Karte, das Dashboard neu erzeugen und nur diese Karte ersetzen
(eigene Anpassungen beibehalten). Bestehende Dashboards werden nie automatisch
verändert.

**Beispiel (Entwicklerwerkzeuge → Aktionen):**

Aktion ausführen und `dashboard_yaml` aus der Antwort kopieren. Für ein
eigenständiges Dashboard: als `lovelace/idm-heatpump.yaml` im
Konfigurationsverzeichnis speichern und den Schnipsel, mit dem die Antwort
beginnt, in `configuration.yaml` ergänzen:

```yaml
lovelace:
  mode: yaml
  dashboards:
    idm-lovelace:
      mode: yaml
      title: IDM Heatpump
      file: lovelace/idm-heatpump.yaml
```

Karten und Ansichten, die auf Entities verweisen, die deine Anlage nicht hat,
werden automatisch weggelassen; hat der Eintrag noch keine Entities (erste
Abfrage steht aus), meldet der Service das, statt ein leeres Dashboard
zurückzugeben.

## reset_maintenance

Startet das **Wartungsintervall** (ab 0.48.0-b1) ab dem aktuellen
Betriebsstundenstand des Reglers neu. Stelle `maintenance_interval_hours`
unter *Berater & KI → Anlagenzustand & Taktung* ein (0 hält den Hinweis aus);
der Sensor *Reststunden bis zur Wartung* (`maintenance_hours_remaining`) zählt
erst nach dem Speichern einer Referenz mit diesem Dienst herunter. Starte
die Überwachung ab einem aktuellen Messwert; nach der Wartung rufe diesen
Dienst auf oder nutze den Behebungsflow. Bevorzugt wird beim Reset die
Laufzeit der Verdichterstufe 1 (Web), sonst die Betriebsstunden der
Wärmequellenpumpe (Modbus). Beide messen unterschiedliche Größen. Die
Referenz bleibt an den gewählten Zähler gebunden. Fehlende/veraltete
Messwerte, ein anderer Zähler oder ein Wert unter der Referenz bleiben
unbekannt; sie starten kein neues Intervall und löschen keinen fälligen
Hinweis. Bei geändertem oder zurückgesetztem Zähler muss eine neue Referenz
explizit aus einem aktuellen Messwert gespeichert werden. Die lokale
Referenz wird beim Löschen des Integrationseintrags entfernt.

**Dienst:** `idm_heatpump.reset_maintenance`

| Feld | Erforderlich | Beschreibung |
|---|---|---|
| `entry_id` | ja | Der IDM-Integrationseintrag, dessen Intervall neu startet. |

```yaml
action: idm_heatpump.reset_maintenance
data:
  entry_id: YOUR_ENTRY_ID
response_variable: reset
```

Die Antwort enthält `counter`, `baseline_hours`, `interval_hours` und
`last_reset`; `write_actions` ist stets `False`.

## export_heatpump_monitor

**Aktion:** `idm_heatpump.export_heatpump_monitor`

Liefert einen standardisierten JSON-Snapshot, kompatibel mit
[OpenEnergyMonitor](https://docs.openenergymonitor.org) /
[HeatpumpMonitor.org](https://heatpumpmonitor.org): Vorlauf-, Rücklauf-,
Außen-, Wärmequellen- und Warmwassertemperaturen, elektrische und thermische
Leistung, COP, Carnot-Wirkungsgrad und die kumulierten Energiemengen, mit
Zeitstempel. Nur lesend: Die Aktion antwortet ausschließlich mit einer
Antwort, schreibt nichts auf die Wärmepumpe und legt keine Entität an.

| Feld | Pflicht | Beschreibung |
|------|---------|--------------|
| `entry_id` | ja | Der IDM-Wärmepumpen-Eintrag, der exportiert wird. |

```yaml
action: idm_heatpump.export_heatpump_monitor
data:
  entry_id: DEINE_ENTRY_ID
```

## generate_plant_report

Liefert eine schreibgeschützte Zusammenfassung der lokal erfassten Energie,
COP, Kosten, CO₂ und Betriebsanalyse als strukturierte Daten und Markdown. Sie
bündelt die persistenten `EnergyStatistics` und die neustartsichere
`OperationAnalysis` und deckt damit den Beobachtungszeitraum seit Aktivierung
dieser Zähler ab — sie ist **kein** Kalenderjahr und schreibt niemals in die
Wärmepumpe.

**Service:** `idm_heatpump.generate_plant_report`

| Feld | Erforderlich | Beschreibung |
|---|---|---|
| `entry_id` | ja | Der zusammenzufassende IDM-Integrationseintrag. |

```yaml
action: idm_heatpump.generate_plant_report
data:
  entry_id: YOUR_ENTRY_ID
response_variable: zusammenfassung
```

Die Antwort enthält `energy` (elektrische/thermische kWh-Summen, COP je
Bereich, geschätzte Kosten und CO₂), `operation` (Verdichter-/Abtau-/Alarmstarts,
mittlerer Takt, Betriebsanteile) und eine `report_markdown`-Darstellung.
`observation_scope` ist `since_trackers_enabled`; `write_actions` ist stets `False`.

## save_setpoint_snapshot

Speichert aktuell bestätigte schreibbare Sollwerte als Referenz für den
**Konfigurations-Wächter** (ab 0.48.0-b1): Heizkurven, Raum- und
Vorlaufsollwerte, Modi, Grenzen und Schalter. Von da an liest der
Enum-Sensor *Sollwert-Abweichung vom Snapshot* (`config_drift`) `ok` oder
`drift`, und ein Repairs-Hinweis nennt die Register, die vom Snapshot
abweichen — Installateur, Reglermenü, Firmware-Update oder eine andere
Integration haben sie geändert. Der Behebungsflow *Aktuelle Einstellungen als
Referenz übernehmen* speichert bestätigte Werte erneut; sie selbst
zurückzustellen bleibt deine Entscheidung. Ein unvollständiger oder
veralteter Snapshot kann die Referenz nicht ersetzen. In die Wärmepumpe
wird nichts geschrieben, der Snapshot bleibt in Home Assistant.

Nicht bewacht: Register, die die Integration selbst füllt (weitergegebene
Raum-, Feuchte-, Speicher- und Leistungswerte), die Ziele des aktiven
Warmwasser-Boosts (auch vom Energiemanager genutzt) und konfigurierte Heizkreise
des exklusiven Komfort-Zeitplans. Beim erneuten Speichern bleiben frühere
Referenzen dieser weiterhin vorhandenen Register erhalten; vorübergehende
Zielwerte werden nicht übernommen. Ausstehende Bedienwerte sind keine
bestätigten Reglerwerte. *Diagnose herunterladen* listet
jeden Sollwert mit Wert, Einheit und Bereich unter `setpoints`, zusammen mit
der gespeicherten Referenz.

**Dienst:** `idm_heatpump.save_setpoint_snapshot`

| Feld | Erforderlich | Beschreibung |
|---|---|---|
| `entry_id` | ja | Der IDM-Integrationseintrag, dessen Sollwerte die Referenz werden. |

```yaml
action: idm_heatpump.save_setpoint_snapshot
data:
  entry_id: YOUR_ENTRY_ID
response_variable: snapshot
```

Die Antwort enthält `saved` (Gesamtanzahl der Sollwerte in der Referenz),
`retained` (wegen vorübergehender Automatik unverändert übernommene
Referenzwerte) und `saved_at` (UTC).

## export_heatpump_monitor

Liefert eine standardisierte JSON-Momentaufnahme von Temperaturen,
thermischer/elektrischer Leistung, COP, Carnot-Effizienz und kumulierten
Energiewerten, kompatibel mit OpenEnergyMonitor / HeatpumpMonitor.org.
Schreibgeschützt; liefert eine Antwort.

**Service:** `idm_heatpump.export_heatpump_monitor`

| Feld | Erforderlich | Beschreibung |
|---|---|---|
| `entry_id` | ja | Der zu exportierende IDM-Integrationseintrag. |

## resend_knx_values

Sendet die aktuellen Werte der KNX-Bridge sofort erneut auf den Bus, ohne die
Wärmepumpe zu ändern. Siehe [KNX-Bridge](KNX-Bridge).

**Service:** `idm_heatpump.resend_knx_values`

**Ziel:** Entität oder Gerät der Integration

## export_knx_group_addresses

Gibt die IDM-KNX-Objekttabelle dieses Reglers zurück, damit sie in ETS
nachgebaut werden kann. Schreibgeschützt: Die Aktion berechnet Adressen und
sendet niemals etwas auf den Bus. Siehe [KNX-Bridge](KNX-Bridge) für die
Bridge selbst.

**Aktion:** `idm_heatpump.export_knx_group_addresses`

**Ziel:** Entität oder Gerät der Integration

**Felder:**

| Feld | Erforderlich | Beschreibung |
|-------|----------|-------------|
| `knx_base_address` | nein | Basisadresse, zu der die Objektnummern addiert werden. Standard ist die konfigurierte Bridge-Adresse. |
| `knx_groups` | nein | Beschränkt den Export auf diese Kataloggruppen. Standard ist die konfigurierte Auswahl. |

**Beispiel:**
```yaml
action: idm_heatpump.export_knx_group_addresses
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  knx_base_address: "8/0/0"
response_variable: knx_objects
```

**Antwort:**
```yaml
base_address: "8/0/0"
count: 187
objects:
  - object: 1
    group_address: "8/0/1"
    register: outdoor_temp
    dpt: "9.001"
    group: system
    writable: false
    unit: "°C"
```

## resend_knx_values

**Aktion:** `idm_heatpump.resend_knx_values`

Setzt eine aktivierte KNX-Brücke (experimentelle Option) voraus. Stellt alle
aktuell bekannten KNX-Objektwerte zur erneuten Veröffentlichung auf den Bus
in die Warteschlange — nützlich nach einem KNX-Bus-Reset oder einem
Gateway-Neustart, wenn
Taster und Visualisierungen Werte nachfragen, die die Brücke seit dem Start
noch nicht gesendet hat. Die Brücke sendet die Werte, die sie bereits hält;
es wird nichts von der Wärmepumpe abgefragt und nichts auf sie geschrieben.
Diagnose-Gegenstück zum Button **KNX-Werte erneut senden** am Gerät; siehe
[KNX-Brücke](KNX-Bridge).

**Ziel:** Entity oder Gerät der Integration

```yaml
action: idm_heatpump.resend_knx_values
target:
  entity_id: sensor.idm_waermepumpe_aussentemperatur
```

## get_logged_history

Liefert die eigene Historie des Reglers als Graph-Auszug, gelesen über die
lokale Weboberfläche eines Navigator 10. Eine SD-Karte wird nicht benötigt.
Nur lesend: Der Dienst sendet den `graph/detail`-Frame, den auch die
Weboberfläche des Herstellers für ihre Graphenseite verwendet, und sonst
nichts.

Das Fenster endet am *Jetzt* des Reglers; `window` ist seine Länge. Der
Regler liefert höchstens 1.000.000 Sekunden (rund 11,6 Tage), egal wie lang
ein Fenster angefragt wird, und dünnt es auf rund 100–120 Punkte je Kanal
aus. Die Antwort ist daher ein Auszug des 16-Sekunden-Logs, nicht das Log
selbst. Die Punktzeiten folgen der Regleruhr, die nach Neustarts in Sprüngen
korrigiert wird. Die Regleruhr zeigt die Ortszeit der Anlage; jede Zeit der
Antwort ist daher diese Wandzeit mit der Zeitzone von Home Assistant
stempelt (ein um 21:55 geloggter Punkt lautet im Winter `21:55:00+01:00`),
nicht UTC. Werte sind auf drei Nachkommastellen gerundet. Die volle
Auflösung steht nur auf der SD-Karte — siehe
[Rohlogformat](Navigator-Protocol-Analysis#rohlogformat-mal).

Die Antwort enthält die Kanäle der gewählten Graph-Vorlage. Unter `graphs`
listet sie die übrigen gespeicherten Vorlagen; `graph_id` wählt eine davon.
`channels` beschränkt die Antwort auf die aufgeführten Kanalnummern. Die
Kanalnummern, Namen und Einheiten sind der Graph-Katalog des Reglers: Der
Frame `graph/traverse` ist unter
[Verlauf und Statistik ohne SD-Karte](Navigator-Protocol-Analysis#verlauf-und-statistik-ohne-sd-karte-live-verifiziert-dezember-2026)
beschrieben.

**Dienst:** `idm_heatpump.get_logged_history`

**Ziel:** Entität oder Gerät der Integration

**Felder:**

| Feld | Pflicht | Beschreibung |
|-------|---------|--------------|
| `window` | nein | `40 min`, `2 h` (Standard), `30 h`, `4 d`, `8 d` oder `max` — das längste Fenster, das der Regler liefert. |
| `graph_id` | nein | Kennung einer auf dem Regler gespeicherten Graph-Vorlage, Standard `1`. |
| `channels` | nein | Zu übernehmende Kanalnummern. Leer für jeden Kanal des Graphen. |

Der Dienst antwortet nur mit einer Antwort: Ein Skript muss
`response_variable` setzen.

**Beispiel:**
```yaml
action: idm_heatpump.get_logged_history
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  window: "8 d"
  channels: [1, 2]
response_variable: history
```

**Antwort:**
```yaml
graph:
  id: 1
  name: "System"
graphs:
  - id: 1
    name: "System"
  - id: 100
    name: "Leistung"
window: "8 d"
window_seconds: 691200
window_start: "2026-11-26T15:20:00+01:00"
window_end: "2026-12-04T16:40:00+01:00"
channels:
  - id: 1
    name: "T25x_AIN_TAUS"
    label: "Außentemperatur"
    type: "line"
    unit: "N2_GRAD"
    code: "B32"
    points:
      - time: "2026-11-26T15:23:55+01:00"
        value: 0.75
      - time: "2026-11-26T22:58:29+01:00"
        value: 0.89
```

Ein Kanal, den die gewählte Vorlage nicht darstellt, fehlt in der Antwort.
Die Zeiten sind die Ortszeit der Anlage (Regleruhr) mit der Zeitzone von Home
Assistant.
`window_start` und `window_end` sind `null`, wenn der Regler keinen
Navigationsblock sendet.

## get_statistic_history

Liefert die Statistikhistorie des Reglers als datierte Zeilen, gelesen über
die lokale Weboberfläche eines Navigator 10. Nur lesend: Der Dienst sendet
den `statistic/detail`-Frame und sonst nichts.

`period` `daily` liefert 31 Tageszeilen, `weekly` die Wochenzeilen bis zur
ersten vom Regler aufgezeichneten Woche, beides älteste Zeile zuerst. Stunden
und kWh sind auf zwei Nachkommastellen gerundet.

**Dienst:** `idm_heatpump.get_statistic_history`

**Ziel:** Entität oder Gerät der Integration

**Felder:**

| Feld | Pflicht | Beschreibung |
|-------|---------|--------------|
| `block` | nein | `runtime_heat_pump` (Standard), `runtime_bivalence`, `energy_management_heat_pump`, `energy_management_heating_element` oder `heat_quantities`. |
| `period` | nein | `daily` (Standard) oder `weekly`. |

**Beispiel:**
```yaml
action: idm_heatpump.get_statistic_history
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  block: heat_quantities
  period: weekly
response_variable: statistic
```

**Antwort:**
```yaml
block: "heat_quantities"
period: "weekly"
name: "N2_HEATQUANTITIES"
labels:
  heating: "N2_HEATING"
  priority: "N2_HOTWATER"
rows:
  - date: "2025-02-09"
    heating: 833.88
    priority: 8.57
  - date: "2026-12-04"
    heating: 134.84
    priority: 4.43
```

Der Energiefluss-Block wird nicht angeboten, weil er seine Werte nach
Herkunfts- und Nutzungsgruppe schachtelt, statt sie aufzulisten. Einen Block,
den die Firmware nicht liefert, beantwortet der Dienst mit einem Fehler, der
den Hinweis des Reglers enthält.

## Automation-Beispiele (Werte schreiben)

Die folgenden Beispiele zeigen, wie du Werte über Automationen schreibst.

### Eine reguläre Entität ändern (empfohlene Methode)
Wenn du beispielsweise eine Zieltemperatur anpassen möchtest, verwende die Standard-Aktion `number.set_value`:
```yaml
action:
  - service: number.set_value
    target:
      entity_id: number.idm_navigator_dhw_setpoint
    data:
      value: "50"
```

Oder um einen Modus anzupassen (`select.select_option`):
```yaml
action:
  - service: select.select_option
    target:
      entity_id: select.idm_navigator_circuit_a_mode
    data:
      option: "Eco"
```

### Direkter Modbus-Schreibzugriff (write_register)
Um über eine Automation ein beliebiges Register zu beschreiben (hier Register 1005 für den Betriebsmodus), verwende die Aktion `idm_heatpump.write_register`:
```yaml
action:
  - service: idm_heatpump.write_register
    target:
      device_id: abc123def456
    data:
      address: 1005
      value: "1"
      datatype: uchar
      acknowledge_risk: true
```
*Der Datentyp ist immer anzugeben, wenn das Register keine vorzeichenlose 16-Bit-Ganzzahl ist. Nicht-numerische Werte und Werte, die sich mit dem gewählten Datentyp nicht darstellen lassen, werden vor dem Netzwerk-I/O abgelehnt.*

### Wärmepumpe auf Standby bei Abwesenheit

```yaml
automation:
  - alias: "Heat pump standby when away"
    trigger:
      - platform: state
        entity_id: input_boolean.home
        to: "off"
    action:
      - service: idm_heatpump.set_system_mode
        target:
          entity_id: sensor.idm_navigator_system_mode
        data:
          mode: "Away"
```

### Urlaubsmodus der Wärmepumpe

```yaml
automation:
  - alias: "Heat pump holiday mode"
    trigger:
      - platform: state
        entity_id: input_boolean.holiday
        to: "on"
    action:
      - service: idm_heatpump.set_system_mode
        target:
          entity_id: sensor.idm_navigator_system_mode
        data:
          mode: "Holiday"
```

### Fehler automatisch quittieren (mit Vorsicht verwenden!)

```yaml
automation:
  - alias: "Acknowledge errors"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_navigator_error_active
        to: "on"
        for:
          minutes: 5
    action:
      - service: idm_heatpump.acknowledge_errors
        target:
          device_id: abc123def456
```

## generate_ai_report

**Aktion:** `idm_heatpump.generate_ai_report`

Benötigt einen ausdrücklich aktivierten KI-Berater am geladenen Eintrag.
Die Integration erstellt immer einen lokalen Messwertbericht. Sind KI-Schwerpunkte
aktiviert, priorisiert der Anbieter Themen im Rahmen von Einwilligung, Zeitlimit
und Anfragebudget. Anlageneinstellungen werden nie geschrieben. Die Antwort enthält
Bericht, Zeitstempel und Eingabefakten. Gleichzeitige Anfragen und Anfragen
innerhalb der Sperrzeit von 60 Sekunden werden abgelehnt.
Siehe [KI-Berater](Experimental-AI-Adviser).

| Feld | Pflicht | Beschreibung |
|------|---------|--------------|
| `entry_id` | ja | Geladener IDM-Eintrag mit aktiviertem KI-Berater |
| `report_type` | nein | `daily` (Standard), `weekly`, `health` oder `efficiency` |

```yaml
action: idm_heatpump.generate_ai_report
data:
  entry_id: YOUR_ENTRY_ID
  report_type: daily
response_variable: plant_report
```

## export_ai_dashboard

**Aktion:** `idm_heatpump.export_ai_dashboard`

Benötigt `entry_id`, einen aktivierten KI-Berater und dessen registrierten
Berichtssensor. Liefert strukturierte Lovelace-Daten unter `dashboard` mit den
aktuellen Registry-IDs einschließlich umbenannter Entitäten. Übernimm die
Konfiguration in dein Dashboard; bestehende Dashboards werden nicht verändert.

## snooze_anomaly

**Aktion:** `idm_heatpump.snooze_anomaly`

Benötigt einen aktiven Predictive Advisor. Nimmt einen Auffälligkeitsgrund
vorübergehend aus Empfehlungen und Health-Score heraus. Behebt keine Störung,
unterdrückt keine Regleralarme und verändert keine Anlageneinstellung.
Siehe [Predictive Advisor](Predictive-Advisor).

| Feld | Pflicht | Beschreibung |
|------|---------|--------------|
| `entry_id` | ja | Geladener IDM-Eintrag mit Predictive Advisor |
| `reason` | ja | Einer der unten aufgeführten Codes |
| `days` | nein | 1–365 Tage, Standard 7 |

Unterstützte Gründe: `heat_circle_flow_below_baseline`, `spread_above_baseline`,
`compressor_starts_above_baseline`, `dhw_charge_time_above_baseline`,
`cooling_surface_below_dew_point` (seit v0.47.0).

```yaml
action: idm_heatpump.snooze_anomaly
data:
  entry_id: YOUR_ENTRY_ID
  reason: compressor_starts_above_baseline
  days: 7
```

## unsnooze_anomaly

**Aktion:** `idm_heatpump.unsnooze_anomaly`

Benötigt `entry_id` und `reason` aus der obigen Liste. Beendet die Pause für
diesen Grund vorzeitig, damit er wieder ausgewertet wird. Ein aktiver
Predictive Advisor ist erforderlich.

## send_telemetry

**Aktion:** `idm_heatpump.send_telemetry`

Benötigt `entry_id` und die bestehende Einwilligung zu Anlagen-Telemetrie.
Ohne Zustimmung lautet die Antwort `accepted: false`, `status: consent_required`,
ohne Übertragung. Bei aktivem Sammler bleiben die gespeicherte Report-ID gegen
Doppelübertragung und eine Minute Sperrzeit erhalten; ein erneuter Aufruf
innerhalb der Sperrzeit löst jetzt einen Validierungsfehler mit der
verbleibenden Wartezeit aus, statt stillschweigend `not_sent` zu liefern. Ein
manueller Bericht reserviert den nächsten zufällig verteilten Tagestermin. Die
Antwort enthält `accepted` und den echten `status` dieses Versands: `accepted`,
`rejected`, `unavailable` oder `not_sent`, wenn nichts gesendet wurde. Der
lokale Diagnose-Sensor **Telemetrie-Berichtsstatus** zeigt Lieferergebnisse
dauerhaft an. Siehe [Datenumfang und Widerruf](Telemetry).

```yaml
action: idm_heatpump.send_telemetry
data:
  entry_id: YOUR_ENTRY_ID
response_variable: submission
```

## check_firmware

**Aktion:** `idm_heatpump.check_firmware`

Benötigt `entry_id` und die separate Einwilligung zur Firmware-Abfrage.
Funktioniert ohne Telemetrie und ohne myIDM-ID. Ohne Zustimmung wird
`status: consent_required` ohne Kataloganfrage zurückgegeben. Mit Zustimmung
wird die Beobachtung aktualisiert und deren `status` zusammen mit `check`
zurückgegeben: `completed`, wenn dieser Aufruf eine validierte Antwort erhalten
hat; `unavailable`, wenn der Katalog nicht erreichbar war oder seine Antwort
nicht verwendbar war; `in_progress`, solange noch eine andere Prüfung läuft. In
den letzten beiden Fällen bleibt die bisherige Beobachtung stehen. Ein Treffer
ist eine unbestätigte Community-Beobachtung, kein offizielles Update-Angebot.
Die Aktion installiert keine Firmware.
Siehe [Firmware-Orientierung](Telemetry#firmware-orientierung).

## Experimenteller KI-Anlagenberater

Der optionale, nur lesende Berater erstellt tägliche und wöchentliche Berichte
sowie Anlagen- und Effizienzprüfungen. Standardmäßig entstehen lokale
Messdatenberichte ohne Modellaufruf. KI-Schwerpunkte und passende Prüfschritte über Ollama,
eine HA-AI-Task-Entität oder einen separat bestätigten Cloud-Anbieter sind
zusätzlich aktivierbar. Kein Bericht steuert die Anlage.
Siehe [Einrichtung, Aktionen, Datenabdeckung und Grenzen](Experimental-AI-Adviser).

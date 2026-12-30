# Entitäten

## Entitäten der Smart-Funktionen

Das optionale [Smart Energy & Comfort](Smart-Energy-and-Comfort)-Profil ergänzt elektrische und thermische Energiezähler für Gesamtlaufzeit, Tag und Monat, COP für dieselben Zeiträume, geschätzte Kosten, CO₂ und optionale PV-Nutzung sowie die Verdichterzyklus- und Betriebsanalyse. Es handelt sich um abgeleitete Werte, nicht um zusätzliche physische Zähler. Die erforderlichen Leistungsregister müssen verfügbar sein.

Der Health Monitor ergänzt acht Prüfungen auf Probleme und einen Berichtssensor. Heizkurven- und Wetterberater ergänzen schreibgeschützte Empfehlungen. Der [Predictive Advisor](Predictive-Advisor) ergänzt ein strikt schreibgeschütztes Empfehlungs-Framework (Status, Empfehlungen, Datenqualität). Der optionale Komfort-Zeitplan verändert den bestehenden Raum-Sollwert des Heizkreises; er erzeugt keine zweite Klima-Regelentität. Das automatische Warmwasserladen nutzt die bestehenden Boost-Bedienelemente und die bestehende Zustandsmaschine.

Jede Entität, die diese Pakete erzeugen können, steht mit ihrem exakten Namen unter [Entitäten der optionalen Funktionen](#entitaten-der-optionalen-funktionen); die Unterteilung in Untergeräte beschreibt [Gerätegruppen (Gerätehierarchie)](#gerategruppen-geratehierarchie).

Mit aktivierter Gerätehierarchie separieren **iDM Analytics**, **iDM Health Monitor**, **iDM Comfort** und **Diagnose** diese Funktionen von den Regler-Entitäten. Wird eine optionale Funktion deaktiviert, werden ihre Entitätsregistrierungen entfernt; beim erneuten Aktivieren werden dieselben IDs wiederhergestellt. Bestehende Regler-IDs bleiben erhalten.

Die Integration erzeugt Entitäten dynamisch auf Grundlage deiner Wärmepumpen-Konfiguration (Heizkreise, Zonen, optionale Funktionen).

## Entitäts-Plattformen

| Plattform | Anzahl | Beschreibung |
|----------|-------|-------------|
| **Sensor** | modellabhängig | Temperaturen, Drücke, Durchflussmengen, Energie, PV, Solar, Kaskade, Booster, Laufzeitversionen, Diagnose |
| **Binärsensor** | modellabhängig | Störalarme, Verdichterstatus, Heiz-/Kühl-/Warmwasseranforderung, Web-Zustände |
| **Zahl-Entität** | modellabhängig | Schreibbare Sollwerte, Temperaturgrenzen, GLT-Parameter, Leistungsgrenzen |
| **Auswahl-Entität** | modellabhängig | Systembetriebsart, Heizkreis-Modi, Solarbetriebsart, ISC-Modus |
| **Schalter-Entität** | modellabhängig | Externe Heiz-/Kühl-/Warmwasseranforderung, einmalige Warmwasserladung |
| **Klima-Entität** | pro Heizkreis + Zonenraum | Heiz-/Kühlmodus + Zieltemperatur für Heizkreise und Zonenmodul-Räume |
| **Warmwasserbereiter** | 1 | Warmwasser-Zieltemperatur mit Ist-Temperatur-Rückmeldung |
| **Button** | 1 (+1 mit KNX-Brücke) | Quittiert aktive Fehler an der Wärmepumpe; mit aktivierter KNX-Brücke zusätzlich der Diagnose-Button **KNX-Werte erneut senden** |

Die genauen Zahlen hängen vom erkannten Modell, den aktiven Heizkreisen, Zonen, Räumen und optionalen Funktionen ab. Das Hinzufügen von Heizkreisen, Zonen, Kaskade oder Web-Supplement-Daten kann zusätzliche Entitäten hinzufügen.

Entitäten werden in Home Assistant, wo möglich, nach Funktion gruppiert: Konfigurations-Entitäten zuerst, gefolgt von Schaltern, schreibbaren Werten, Live-Messwerten und Diagnose.

## Entitätsnamen und Sprachen

Entitätsnamen stammen aus den Übersetzungsdateien der Integration und folgen der in Home Assistant eingestellten Sprache: Eine englische Installation zeigt englische Namen, eine deutsche zeigt die deutschen Namen, die die Integration schon immer verwendet hat. Heizkreise und Zonenräume teilen sich jeweils einen Namen pro Messwert und ergänzen den Heizkreisbuchstaben oder die Zonen-/Raumnummer, zum Beispiel *Heizkreis A Vorlauftemperatur* und *Zone 1 Raum 2 Temperatur*.

Das Ändern der Home-Assistant-Sprache ändert nur die angezeigten Namen. Entitäts-IDs und Unique-IDs bleiben exakt, wie sie sind, sodass Dashboards, Automationen und Langzeitstatistiken weiter funktionieren. Eine Entität, die *nach* einem Sprachwechsel erstellt wird, leitet ihre Entitäts-ID vom Namen in dieser Sprache ab — wie bei jeder Home-Assistant-Integration.

---

## Sensoren

### Laufzeit-Diagnose

| Entität | Zustand | Attribute | Kategorie |
|--------|-------|------------|----------|
| IDM Heatpump API-Version | Installierte `idm-heatpump-api`-Version | `integration_version`, `modbus_connection_version`, `tmodbus_version`, `home_assistant_version`, `python_version` | Diagnose |

Dieser Sensor bleibt auch dann verfügbar, wenn die Abfrage der Wärmepumpe fehlschlägt, was ihn beim Zusammenstellen von Informationen für einen Fehlerbericht nützlich macht. Die direkte Socket-Laufzeit wird über die Attribute `modbus_connection_version` und `tmodbus_version` identifiziert.

### Systemtemperaturen & Drücke

| Entität | Register | Einheit |
|--------|----------|------|
| Außentemperatur | 1000 | °C |
| Gemittelte Außentemperatur | 1002 | °C |
| Wärmespeichertemperatur | 1008 | °C |
| Kältespeichertemperatur | 1010 | °C |
| Warmwasser unten | 1012 | °C |
| Warmwasser oben | 1014 | °C |
| Wärmepumpen Vorlauftemperatur | 1050 | °C |
| Wärmepumpen Rücklauftemperatur | 1052 | °C |
| HGL Vorlauftemperatur | 1054 | °C |
| Wärmequelleneintritt/-austritt | 1056/1058 | °C |
| Luftansaugtemperaturen | 1060/1064 | °C |
| Luftwärmetauscher Temperatur | 1062 | °C |

### Navigator 10 — Wärmesenke (Trennwärmetauscher)

| Entität | Register | Einheit |
|--------|----------|------|
| Rücklauftemperatur Wärmesenke (B124) | 1068 | °C |
| Vorlauftemperatur Wärmesenke (B125) | 1070 | °C |
| Durchfluss Wärmesenke (B2) | 1072 | L/min |
| Ladepumpe Wärmesenke (M73) | 1074 | % |

Register 1072 ist ein wortgetauschtes FLOAT32 — die offizielle IDM-Doku
nennt UCHAR, Feldmessungen haben aber den Float bewiesen (0.23.0-b8): Eine
Anlage mit livem Durchfluss zeigt echte L/min-Werte. Ohne
Trennwärmetauscher meldet der ganze Block „nicht vorhanden" (`-1.0`), und
diese Entitäten bleiben *nicht verfügbar*; liefert das Web-Supplement eine
eigene Durchflusszeile, füllt deren Wert den Durchfluss automatisch auf
(siehe [Bekannte Einschränkungen](Known-Limitations)).

### Verdichter & Pumpen

| Entität | Register |
|--------|----------|
| Verdichter 1–4 | 1100–1103 |
| Ladepumpe M73 | 1104 |
| Sole-/Zwischenkreispumpe (M16) | 1105 |
| Wärmequellenpumpe M15 | 1106 |
| ISC Kältespeicherpumpe M84 | 1108 |
| ISC Rückkühlpumpe M17 | 1109 |
| Zirkulationspumpe M64 | 1118 |

### Energie & Leistung

| Entität | Register | Einheit |
|--------|----------|------|
| Wärmemenge Heizen | 1748 | kWh |
| Wärmemenge Gesamt | 1750 | kWh |
| Wärmemenge Kühlen | 1752 | kWh |
| Wärmemenge Warmwasser | 1754 | kWh |
| Wärmemenge Abtauen | 1756 | kWh |
| Wärmemenge Passive Kühlung | 1758 | kWh |
| Wärmemenge Solar | 1760 | kWh |
| Wärmemenge E-Heizstab | 1762 | kWh |
| Momentanleistung | 1790 | kW |
| Aktuelle Solarleistung | 1792 | kW |
| Elektrische Leistungsaufnahme Wärmepumpe | 4122 | kW |
| Thermische Leistung | 4126 | kW |

`energy_electric_heater` (1762) liest −1,0 auf einer Anlage, die ihren
Heizstab nicht messtechnisch erfasst; die Entität ist dort nicht verfügbar
(Navigator 10, 2026-12-23). Auf demselben Regler glich
`power_consumption_hp_smartfox` (4124) in jeder Probe `power_consumption_hp`
(4122), und eine Probe nach einem Verdichterstart glich `current_power` (1790)
`thermal_power_flow_sensor` (4126). Die thermische Leistung las ab diesem
Start bis zum Ende der Minute negativ (−6,75 bis −2,54 kW); der COP-Schutz für
thermische Leistung ≤ 0 veröffentlicht dort keinen Wert.

### PV / Energiemanagement

| Entität | Register | Datentyp | Einheit |
|--------|----------|----------|------|
| PV Überschuss | 74 | FLOAT, wortvertauscht | kW |
| E-Heizstab Leistung | 76 | FLOAT, wortvertauscht | kW |
| PV Produktion | 78 | FLOAT, wortvertauscht | kW |
| Hausverbrauch | 82 | FLOAT, wortvertauscht | kW |
| Batterie Entladung | 84 | FLOAT, wortvertauscht | kW |
| Batterie SOC | 86 | signed INT16, ein Register | % |

Der Batterie SOC akzeptiert `0–100`; `-1` bedeutet, dass kein Batteriewert vorliegt. Wer Adresse 86 wie die umgebenden FLOAT-Werte über zwei Register behandelt, erhält ein unplausibles Ergebnis. Wenn eine Batterie genutzt wird, verlangt der IDM-Support zusätzlich das Schreiben von Register 84 (`battery_discharge`); nur den SOC zuzuordnen reicht nicht ([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)).

Alle sieben Register existieren auf einem Navigator 10 und antworten auf beiden Funktionscodes (gelesen am 2026-12-23). Register 76 ist der Eingang *Leistung E-Heizstab* des Reglers: Der Wert wird angenommen und zurückgegeben, keine dokumentierte Ansicht zeigt ihn, und ein Schreibzugriff mit 0,10 und 0,20 kW nachts bewegte nichts in der Karte — was die Firmware damit tut, steht unter [Smart Energy & Comfort](Smart-Energy-and-Comfort#leistung-des-e-heizstabs-register-76).

#### PV-Überschussbetrieb (abgeleitete Diagnose)

Die Navigator-Regler legen kein internes Statusregister „PV-Überschussladen aktiv“ offen — der gesamte PV-Block (74–88) besteht aus GLT-Messeingängen, die ein externer Energiemanager beschreibt. Die Integration stellt deshalb den abgeleiteten diagnostischen Binärsensor **PV-Überschussbetrieb** (`calculated_pv_surplus_operation`, Issue #353) bereit. Er ist `on`, wenn beide Hälften des Zustands zutreffen:

1. Dem Regler wird aktuell Überschuss signalisiert: `pv_surplus` (Register 74)
   ≥ 0,05 kW **oder** das SG-Ready-Signal `smart_grid_status` (Register 90)
   meldet *Supergreen*.
2. Die Wärmepumpe zieht tatsächlich elektrische Leistung:
   `power_consumption_hp` (Register 4122) ≥ 0,05 kW, mit Rückfall auf
   `hp_operating_mode` (Register 1090) ≠ *Aus* bei Anlagen ohne die
   Nav-10-Leistungsmessung.

Die Entität wird nur erzeugt, wenn an der erkannten Anlage mindestens eine Quelle pro Hälfte existiert; Schwellenwerte und die aktuell aktiven Quellen werden als Attribute offengelegt. Hinweis für Anlagen, bei denen der Überschuss hinter dem Abzweig der Wärmepumpe gemessen wird: `pv_surplus` fällt gegen null, solange die Wärmepumpe den Überschuss aufnimmt, mit dem sie versorgt wird — dort bleibt das SG-Ready-Signal (oder `pv_production`) der verlässliche Indikator, und die SG-Ready-Quelle hält die Diagnose aussagekräftig.

### Solarthermie

| Entität | Register | Einheit |
|--------|----------|------|
| Solar Kollektortemperatur | 1850 | °C |
| Solar Rücklauftemperatur | 1852 | °C |
| Solar Ladetemperatur | 1854 | °C |
| Solar WQ-Referenz / Pooltemperatur | 1857 | °C |

Diese Entitäten existieren nur, solange die Option **Solaranlage** aktiviert ist (Standard). Anlagen ohne Kollektoren können die Option in den Einstellungen der Integration abschalten: Die Solarregister verlassen die Abfrage, und die leere Gerätegruppe *Solaranlage* verschwindet nach einem Neuladen. Erneutes Aktivieren stellt die Entitäten mit ihren bisherigen IDs wieder her.

Die Integration bemerkt es auch von selbst: Wenn jedes Solarregister einen ganzen Tag lang „nicht konfiguriert“ meldet, bietet ein Reparaturvorschlag an, das Modul abzuschalten (oder zu behalten, was diese Runde des Vorschlags verwirft).

### ISC (Intelligent Surface Cooling)

| Entität | Register | Einheit |
|--------|----------|------|
| ISC Ladetemperatur Kühlen | 1870 | °C |
| ISC Rückkühltemperatur | 1872 | °C |

### Booster A/B (2. Wärmeerzeuger)

| Entität | Register |
|--------|----------|
| Booster Störung | 4001 |
| Booster Verriegelung | 4002 |
| Booster A: Temperaturen Wärmequellen-Ein-/Austritt, Speicher, Vorlauf, Rücklauf | 4010–4018 |
| Booster A: Wärmequellenpumpe, Ladepumpe, Verdichter | 4020–4022 |
| Booster B: entsprechende Register | 4040–4052 |

### Kaskade (mehrere Wärmepumpen)

| Entität | Register |
|--------|----------|
| Kaskade verfügbar Heizen/Kühlen/Warmwasser | 1147–1149 |
| Kaskade in Betrieb Heizen/Kühlen/Warmwasser | 1150–1152 |
| Kaskade angeforderte Temperaturen (Heizen/Kühlen/Warmwasser) | 1200–1204 |
| Kaskade gemittelte Vorlauftemperaturen | 1206–1210 |
| Kaskade Min-/Max-Leistung | 1220–1225 |
| Kaskade Bivalenz-Einstellungen | 1226–1231 |

### Heizkreis-Sensoren (pro Heizkreis A–G)

| Entität | Beschreibung |
|--------|-------------|
| `hc_{x}_flow_temp` | Vorlauftemperatur |
| `hc_{x}_room_temp` | Raumtemperatur; nicht verfügbar, wenn kein Raumfühler angeschlossen ist (siehe [Erkenntnisse](Findings-and-Documentation)) |
| `hc_{x}_setpoint_flow_temp` | Aktueller Vorlauf-Sollwert |
| `hc_{x}_active_mode` | Aktiver Betriebsmodus: `off`, `heating`, `cooling` (`not_configured`, wenn nicht belegt) — die Nur-Lese-Statusregister 1498–1504 tragen diese Wertemenge, abweichend von der gewählten Betriebsart `hc_{x}_mode` (1393–1399) |

### Entität finden und Wert einordnen

Unter **Einstellungen → Geräte & Dienste → IDM Heatpump → Entitäten** findest
du die Entität deiner Anlage. In **Entwicklerwerkzeuge → Zustände** stehen
Einheit, Zustand und Attribute. Die Referenz nennt technische Schlüssel, damit
du Werte auch nach einer Umbenennung oder in einer anderen Sprache findest.

| Anzeige | Bedeutung |
| --- | --- |
| Entität fehlt in der Liste | Prüfe, ob Funktion, Heizkreis oder Modul eingerichtet sind und ob dein Navigator die Plattform unterstützt. Für Registerwerte hilft der Lesebericht in der Integrationsdiagnose. |
| Entität ist deaktiviert | Bei Bedarf in den Entitätseinstellungen aktivieren. Entitätsprofil und Diagnose-Standardeinstellungen bestimmen, welche optionalen Entitäten anfangs aktiv sind. |
| `unavailable` oder `unknown` | Die Quelle kann fehlen, veraltet sein, nicht unterstützt werden oder noch zu wenig gültige Daten liefern. Prüfe die Voraussetzungen im passenden Abschnitt unten. |
| Null | Der Betriebszustand entscheidet. Durchfluss null kann Stillstand bedeuten. Vorlaufsollwert null bedeutet, dass der Heizkreis gerade keinen Vorlauf anfordert. Ein plausibler Nullwert und ein fehlender Fühler sind unterschiedliche Zustände. |
| Leistung in kW und Energie in kWh | Leistung ist ein Momentanwert. Energie summiert sich über die Zeit. Für Zeiträume einen passenden Energiezähler verwenden und zwischen Stromaufnahme und abgegebener Wärme unterscheiden. |

Rohwerte stehen im [Modbus-Registerkatalog](Modbus-Register).
Firmwareabhängige Web-Werte stehen im Abschnitt unten und im
[Leitfaden zur lokalen Web-Schnittstelle](Local-Web-Interface).

### Berechnete Sensoren

Diese Sensoren werden aus Registerwerten desselben Schnappschusses abgeleitet. Nichts wird geschätzt: Jeder Operand ist ein dekodierter Registerwert, und der Sensor meldet lieber gar keinen Wert als eine Vermutung, wenn seine Quellen nicht aussagekräftig sind.

| Entität | Beschreibung |
|--------|-------------|
| `calculated_hp_temperature_delta` | Spreizung der Wärmepumpe (Vorlauf minus Rücklauf) |
| `calculated_heat_source_temperature_delta` | Spreizung der Wärmequelle (Eintritt minus Austritt) |
| `calculated_dhw_setpoint_deviation` | Warmwasser Ist minus Soll |
| `calculated_cop` | Momentaner COP ohne Einheit. Nutzt positive `thermal_power_flow_sensor`, ersatzweise `current_power` und beim Navigator 1.0/1.7 `thermal_power_total`, geteilt durch `power_consumption_hp`. Erfordert positive Wärmeleistung und mindestens 0,05 kW Stromaufnahme. Für den COP über einen Zeitraum die Energiestatistik verwenden. |
| `calculated_carnot_efficiency` | Carnot-Wirkungsgrad als Gütegrad in %: aktueller COP geteilt durch den Carnot-COP aus Live-Vorlauftemperatur und bester verfügbarer Wärmequellentemperatur (Sole-Eintritt, sonst außen). Attribute zeigen Carnot-COP, tatsächlichen COP, beide Temperaturen und das Quellregister. Liefert keinen Wert bei unbrauchbaren Messwerten. |
| `calculated_hc_{x}_heating_curve_preview` | Heizkurven-Vorschau je Heizkreis: Was der Live-Sollwert und die Kurvensteigung bei −15 °C bis +20 °C außen in 5-K-Schritten verlangen würden, verankert am aktuellen Außendurchschnitt. Der Name hebt den Auslegungspunkt −10 °C hervor; alle acht Punkte stehen in den Attributen. |
| `calculated_hc_{x}_flow_deviation` | Vorlauf-Abweichung je Heizkreis |
| `calculated_hp_flow_deviation` | Wärmepumpenvorlauf minus höchster aktiver Heizkreis-Vorlaufsollwert, nur im reinen Heizbetrieb. |
| `hc_{x}_temperature_difference` | Nur Differenztemperatur-Heizkreis. Referenztemperatur minus Speichertemperatur in K. Beide Heizkreiswerte sind erforderlich. |

Die **Vorlauf-Abweichung je Heizkreis** vergleicht die gemessene Vorlauftemperatur eines Heizkreises (`hc_{x}_flow_temp`) mit dem Vorlauf-Sollwert, den der Regler für diesen Heizkreis aktuell anfordert (`hc_{x}_setpoint_flow_temp`):

- **Positiv** — der Heizkreis läuft über dem angeforderten Sollwert (Zuvielregelung, typischerweise eine zu hoch eingestellte Heizkurve oder ein Mischer, der zu weit öffnet).
- **Um null** — der Heizkreis folgt seiner Heizkurve.
- **Negativ** — der Heizkreis erreicht seinen Sollwert nicht (unterdimensionierte Wärmequelle, hohe Last, Abtauen oder eine begrenzende Einstellung).

Der Sensor wird **nicht verfügbar**, während der Heizkreis ruht (der Regler meldet `0.0`), und bei nicht konfigurierten Heizkreisen (`-1.0`). Das ist beabsichtigt: Eine Abweichung, die aus einem Platzhalterwert berechnet würde, wäre bedeutungslos. Die Entität selbst wird erzeugt, sobald beide Register existieren, sodass ein Home-Assistant-Neustart im Standby sie nicht verschwinden lässt.

Die **Vorlauf-Abweichung der Wärmepumpe** (`calculated_hp_flow_deviation`) vergleicht den Vorlauf der Wärmepumpe selbst (`hp_flow_temp`, Register 1050) mit dem **höchsten Kreis-Sollwert, der aktuell Vorlauf anfordert**. Ein Register für einen Wärmepumpen-Sollwert existiert nicht (gegen die komplette Navigator-10-Registerkarte verifiziert), deshalb wird der angeforderte Wert aus den aktiven Kreis-Sollwerten abgeleitet — ruhende Kreise mit `0.0` und nicht konfigurierte Kreise mit `-1.0` bleiben außen vor. Der Sensor meldet **ausschließlich im reinen Heizbetrieb** (Register 1090): Während einer Warmwasser-Ladung steigt der Wärmepumpen-Vorlauf auf Ladetemperatur, während die Kreis-Sollwerte ihren Kurvenwerten folgen — diese Differenz als „Abweichung" zu melden wäre irreführend; dasselbe gilt für Kühlen, Abtauen, Standby und Kombinationen, die stattdessen gar keinen Wert melden. Feldbelege: Sonde vom 2026-10-20 auf der Referenzanlage, siehe `docs/dev/open-work-audit.md`.

Die elf berechneten vorzeichenbehafteten Temperaturdifferenzen verwenden die
Home-Assistant-Geräteklasse `temperature_delta` (#886). Native Werte und
Entitäts-IDs bleiben unverändert. Eine Differenz von 0,43 °C bzw. K entspricht
vor der Anzeigerundung 0,774 °F statt 32,774 °F. Die Einheit lässt sich in
den Entitätseinstellungen wählen. Bereits falsch gespeicherte Historienwerte
werden nicht automatisch korrigiert.

Bei Anlagen mit Trennwärmetauscher können Wärmepumpenvorlauf und Wärmesenke B125
(Register 1070 beim Navigator 10) abweichen. Die Vorlauf-Abweichung setzt nicht
B125 ein und behauptet nicht, der höchste Heizkreis-Sollwert sei ein eigener
Wärmepumpen-Sollwert. Die Zustandsattribute weisen `flow_temperature_c`,
`flow_temperature_source` (Modbus oder konkreter Web-Schlüssel),
`reference_temperature_c`, `reference_kind` und `reference_registers` aus.
Im Mischbetrieb kann ausschließlich diese Diagnose bei fehlendem WP-Vorlauf
und fehlendem einfachem Web-Vorlauf den Zwischenkreis B33/B113 aus der
erfolgreichen Web-Abfrage verwenden. Dann steht in `flow_temperature_source`
der Wert `web:intermediate_flow_temperature`. Bei 50,90 °C und 38,18 °C
Sollvorlauf ergibt das +12,72 K. Die hydraulische Trennung kann den Unterschied
erklären. Er allein belegt keinen Regelfehler. Fehlt im reinen Heizbetrieb
bei positiver Anforderung auch diese Messung, erscheint `unknown` mit
`diagnostic_reason: no_usable_flow_temperature` (#887).

### Optionale Web-Supplement-Sensoren

Wenn **Web-Supplement-Daten** aktiviert sind und eine lokale Navigator-Web-PIN konfiguriert ist, ergänzt die Integration schreibgeschützte Diagnosesensoren aus der lokalen Web-API. Diese Sensoren sind rein ergänzend; die Modbus-Entitäten bleiben die primäre Datenquelle.

Typische reine Web-Sensoren sind unter anderem:

| Entität | Beschreibung |
|--------|-------------|
| Navigator-Version (Web) | Erkannte Navigator-Generation, zum Beispiel Navigator 2.0 oder Navigator 10; trägt das Wärmepumpenmodell als Attribut, wo die Firmware es meldet |
| Software-Version (Web) | Software-Version des Reglers, gemeldet von der lokalen Weboberfläche |
| myIDM-ID (Web) | Kompakte myIDM-ID, abgeleitet vom lokalen Web-Kontowert vor dem `@` |
| Anzahl Infosystem-Meldungen (Web) | Anzahl aktiver Navigator-10-Infosystem-Meldungen |
| Anforderungsgrund (Web) | Nur Navigator 10: der vom Regler selbst gemeldete Anforderungsgrund (Issue #353) |
| Durchflussmesser (Web) | Durchfluss der Wärmesenke in L/min aus der eigenen Durchflusszeile des Reglers; meldet das Modbus-Register 1072 „nicht vorhanden“ (ohne Trennwärmetauscher), füllt dieser Wert automatisch die Entität *Durchfluss Wärmesenke (B2)* auf. Ohne passendes Modbus-Register steht *Durchflussmesser (Web)* zur Verfügung (#909). |
| Vorlauftemperatur Zwischenkreis (Web) | Vorlauftemperatur des Zwischenkreises bei Anlagen mit Trennwärmetauscher; die Weboberfläche meldet den Sensor unter dem Doppellabel B33/B113. Bestet zusätzlich zu den Modbus-Vorlauf/Rücklauf-Entitäten, da es sich um einen eigenen physikalischen Sensor handelt (Issue #598) |
| Rücklauftemperatur Zwischenkreis (Web) | Rücklauftemperatur des Zwischenkreises (Doppellabel B34/B114); siehe oben |
| Warmwasserstation Durchfluss (Web) | Trinkwasser-Durchfluss (Zapfstrom) durch die Warmwasserstation in L/min aus der Weboberfläche; meldet 0,0, wenn nichts gezapft wird. Der Recorder-Verlauf einer Navigator-10-Anlage (2026-11) zeigt: Der Wert folgt dem Hahn — typische Duschen häufen sich bei 5,5–6,1 L/min, eine voll geöffnete Badewanne erreichte 19,4 L/min. Stationsnamen wie „35 l“ bezeichnen die Zapfleistung (35 L/min), keinen Messwert dieses Sensors. Siehe [Erkenntnisse](Findings-and-Documentation). Wird nur angelegt, wenn die Einstellungen des Reglers eine Warmwasserstation zeigen; eine Speicheranlage ohne Station bekommt keine der drei Stations-Entitäten ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)) |

Das Wärmepumpenmodell ist bewusst keine eigene Entität: Die Navigator-10-
Firmware 20.24-1580 (ab 29.09.2026 installiert) hat die Modell-Zeile aus der
Sensor-Seite entfernt, und kein anderes zugängliches Web-Frame meldet das
Modell — live am Regler verifiziert; eine Entität würde auf aktueller
Firmware dauerhaft nicht verfügbar sein. Wo eine Firmware die Zeile noch
liefert (Navigator-2.0-Web, ältere Navigator-10-Firmware), erscheint der Wert
als `heatpump_model`-Attribut am Sensor *Navigator-Version (Web)*.

#### Anforderungsgrund aus der Weboberfläche (nur Navigator 10)

Die Navigator-Regler legen über Modbus kein internes Statusregister für den PV-Modus offen, aber die Weboberfläche des Navigator 10 rendert den „Anforderungsgrund“ der Anzeige — einschließlich **PV** — aus einer Bitmaske im WebSocket-Frame `home/detail`. Ist das Web-Supplement auf einem Navigator 10 aktiv, wertet die Integration diesen Frame bei jeder Web-Abfrage aus und stellt bereit:

- **Anforderungsgrund (Web)** (`web_demand_reason`): der lesbare Anforderungsgrund, formuliert wie die Anzeige des Reglers selbst — zum Beispiel *PV*, *Heizkreis A*, *Zeitprogramm*, *Mehrere Anforderungen*, *Keine Anforderung* oder *Aus* — mit den rohen `operationMode`/`info`-Werten aller beitragenden Widgets als Attribute.
- **PV-Anforderungsgrund (Web)** (`web_demand_reason_pv`): Binärsensor, der `on` ist, solange der Regler selbst PV als Anforderungsgrund meldet (Bit 32), sowohl in der Tabelle der Heiz- als auch der Warmwasser-Anforderungsgründe.

Dies ist das vom Gerät gemeldete Gegenstück zur abgeleiteten Diagnose [`calculated_pv_surplus_operation`](#pv-uberschussbetrieb-abgeleitete-diagnose): Die Web-Entität bildet ab, was der Regler entschieden hat, die Modbus-Entität funktioniert ohne Web-PIN. Auf dem Navigator 2.0 (andere, PHP-basierte Weboberfläche) steht nur die abgeleitete Modbus-Entität zur Verfügung.

Mit aktivierter **Gerätehierarchie** teilen sich alle PV-Entitäten — die PV-Register (`pv_surplus`, `pv_production`, `pv_target_value`), `smart_grid_status`, die abgeleitete Diagnose und die beiden Web-Entitäten — das dedizierte Untergerät **Photovoltaik** statt des Hauptgeräts.

#### Hydraulik-Visualisierung (nur Navigator 10)

Für ein hydraulisches Live-Schema stellen sechs rein lesende Web-Entitäten Ausgänge bereit, die die Modbus-Map nicht führt (Issue #750, verifiziert gegen einen Mitschnitt eines SLM 6-17 auf Firmware `NAV10_20.24-1124`):

- **Fühler Differenztemperaturregelung (B84, Web)** (`web_diff_temp_buffer_temp`) und **Referenz Differenztemperaturregelung (Web)** (`web_diff_temp_reference_temp`): die beiden Seiten der geregelten Differenz, aus dem strukturierten `system.diffTempControl`-Block des Frames `system/overview` — ohne zusätzlichen Abruf.
- **Pumpe Differenztemperaturregelung (Web)** (`web_diff_temp_pump_active`): Binärsensor für den Pumpenlaufzustand aus demselben Block.
- **Pumpe Differenztemperaturregelung Signal (M88, Web)** (`web_diff_temp_pump_signal`): das analoge Steuersignal der Pumpe in %; der Regler meldet `-1`, während die Pumpe aus ist, und der Sensor bleibt dann nicht verfügbar.
- **HGL-Mischer Steuersignal (M71, Web)** (`web_hgl_mixer_signal`): die Stellspannung des Mischerantriebs in V, aus der Einstellseite der analogen Ausgänge.
- **Ventil Heizen/Kühlen (Web)** (`web_valve_heating_cooling`): die M61-Ventilstellung in der Wortwahl des Reglers (zum Beispiel *Heizen*), aus der Einstellseite der digitalen Ausgänge. Das Schwester-Ventil M63 existiert als *Ventil Heizung/Warmwasser (Web)*; auf Modbus-Anlagen sind beide Ventile zusätzlich als die registerbasierten Entitäten `valve_hc_heat_cool` und `valve_heat_dhw` verfügbar.

Alle sechs Werte reiten auf den Web-Abrufen, die jeder Poll ohnehin ausführt. Die Entitäten erscheinen auf Navigator-10-Anlagen mit aktiviertem Web-Supplement und bleiben auf Anlagen, deren Regler die Zeile nicht liefert, dauerhaft nicht verfügbar.

| Infosystem-Meldungen (Web) | Zusammenfassung aktiver Navigator-10-Infosystem-Meldungen |
| Heißgastemperatur (Web) | Reine Web-Diagnosetemperatur, wenn verfügbar |
| Verdampferdruck (Web) | Reiner Web-Wert des Kältemitteldrucks, wenn verfügbar |
| Platinentemperatur (Web) | Temperatur der Reglerplatine, wenn verfügbar |
| Momentane/prognostizierte Leistung Heizen / Kühlen / Warmwasser (Web) | Die aktuelle **oder prognostizierte** thermische Leistung des Reglers für diesen Modus |

#### „Momentane/prognostizierte Leistung“ ist keine Live-Messung

Der Navigator bezeichnet diese drei Werte als `mom./prog. Leistung Heizen`, `mom./prog. Leistung Kühlen` und `mom./prog. Leistung Vorrang` — *momentane bzw. prognostizierte* Leistung. Sie melden, was der Regler für diesen Modus aktuell zu liefern erwartet; ein Wert ungleich null bei ausgeschaltetem Heizen oder Kühlen ist deshalb normal und kein Fehler. Ein Wert, der sich ändert, während der Verdichter ruht, ist eine Neuplanung des Reglers, kein laufender Betrieb der Wärmepumpe.

Für die tatsächliche elektrische Leistungsaufnahme verwende stattdessen **Elektrische Leistungsaufnahme Wärmepumpe** / `current_electrical_power`.

#### Geräteseitige Wärmemengen, Warmwasser-Detail und Regler-Uhrzeit (nur Navigator 10)

Drei weitere read-only-WebSocket-Controller werden bei jedem Web-Poll
ausgewertet (live verifiziert auf Firmware jsonVersion 11, September 2026):

- **Wärmemenge Heizen/Warmwasser gesamt und heute (Web)**
  (`web_heat_quantity_heating_total`, `web_heat_quantity_hotwater_total`,
  `web_heat_quantity_heating_today`, `web_heat_quantity_hotwater_today`): der
  `statistic/detail`-Wärmemengenblock des Reglers — die Gesamtwerte und die
  Werte des heutigen Tages in kWh. Sie sind ein unabhängiger Gegencheck für
  die [eigenen Energiestatistiken](Smart-Energy-and-Comfort) der Integration
  und funktionieren ohne jeden Modbus-Zugriff. Zwischen 23:55 und 00:05 Uhr
  prüft die Integration einen Anstieg des Gesamtzählers anhand des zugehörigen
  Tageszählers. Erklärt der Tageswert den Anstieg nicht, behält der Sensor
  seinen letzten Stand. Bei einem Neustart in diesem Zeitraum bleibt der
  Gesamtwert bis 00:05 Uhr unverfügbar. Der Tageszähler kann um Mitternacht
  weiterhin auf null zurückspringen.
- **Warmwasser-Zirkulation (Web)** (`web_dhw_circulation_active`):
  Binärsensor der Warmwasser-Zirkulationspumpe aus dem Frame
  `system.freshwater/overview` — ein Zustand, den die Modbus-Map nicht
  bereitstellt.
- **Warmwasser Statusinfo (Web)** (`web_dhw_status_info`): die numerische
  Statusinformation des Freshwater-Blocks, Diagnose-Kategorie.
- **Regler-Uhrzeit (Web)** (`web_controller_clock`): die eigene Uhr des
  Reglers als Zeitstempel-Sensor, mit `jsonVersion`, aktiver Benutzerebene,
  Sprache, Meldungsanzahl, Frostschutz-Flag und Netzwerk-Flag als Attribute.
  Sensor und Diagnose interpretieren die lokale Reglerzeit mit der in
  Home Assistant eingestellten Zeitzone. Sie muss zur Anlage passen.
- **Warmwasserstation Pumpe (Web)** zeigt die gemeldete Leistung in Prozent.
  Der beobachtete M22-Wert `-1 %` gilt als nicht verfügbar. `0 %` ist gültig.
  Wie Stationsdurchfluss und Strömungsschalter gibt es diese Entität nur, wenn
  die Einstellungen des Reglers eine Warmwasserstation zeigen ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)). Der
  Regler listet die drei Stationszeilen unabhängig davon, ob eine Station
  verbaut ist, und eine ruhende Station liest sich wie eine fehlende: 0,0 l/min,
  Schalter aus, Ausgang aus. Der Einstellungsbaum ist es, der die Anlagen
  unterscheidet. Zeigt der vollständig gelesene Baum weder die Stationsseite
  noch ihren Sollwert, lässt die Integration die drei Entitäten weg, entfernt
  von einer älteren Version angelegte Reste und protokolliert das einmal pro
  Verbindung.
- **Regler-Onlinezeit (Web)** ist ein kumulativer Zähler. Seine bestehende
  einheitenlose Recorder-Statistik bleibt erhalten.

Meldet der Navigator ausdrücklich, dass Heizkreis A nicht verfügbar ist,
sucht die Web-Erkennung bei den weiteren Heizkreisen weiter.

#### Verbindungsstatus

Diagnostische Entitäten machen die tatsächliche Verbindung auf dem
Dashboard sichtbar — sie existieren in jedem Verbindungsmodus, ein Fallback
fällt so sofort ins Auge:

- **Verbindungsmodus** (`connection_mode`): welche Transporte gerade
  tatsächlich leben — *Modbus + Web*, *Modbus only* oder *Web only*. Die
  Web-Hälfte folgt dem letzten Web-Abruf (ein Supplement, das nicht mehr
  antwortet, kippt den Zustand auf *Modbus only* und bei Erholung
  zurück). Die Attribute führen den konfigurierten Modus (die Option
  `connection_mode` unter *Konfigurieren* → Modbus-Sektion, Standard
  *auto*) und die erkannte Web-Variante (`nav10` oder `nav20`). Jeder
  Transportwechsel wird zusätzlich als INFO-Zeile ins Log geschrieben
  (`IDM connection state changed: …`), damit Support-Fälle die Frage
  „seit wann antwortet der Web-Pfad nicht" beantworten können — ohne
  Log-Spam.
- **Verbindung neu laden** (`connection_reload`, diagnostischer Button):
  Ein Tipp lädt den Konfigurationseintrag der Integration neu. Für die
  Momente, in denen Home Assistant sonst auf seinen Setup-Wiederholungs-
  Backoff wartet — nach einem Aus der Wärmepumpe startet der Tipp
  Erkennung, Abfrage und Web-Supplement sofort neu und räumt damit auch
  die „Nicht erreichbar"-Reparaturkarte weg. Dasselbe erreicht man über
  *Reparaturen → Erneut versuchen* oder ein manuelles Neuladen; der Button
  legt es einfach aufs Dashboard.
- **Letzte Web-Aktualisierung (Web)** (`web_last_success`): wann die lokale
  Weboberfläche zuletzt erfolgreich geantwortet hat — das Web-Gegenstück
  zur Modbus-*Letzter Erfolg*-Diagnose, immer vorhanden, wenn ein Web-PIN
  konfiguriert ist.
- **Anlagenschreibschutz** (`write_protection_active`): `an`, wenn die Option
  [Anlagenschreibschutz](Configuration#anlagenschreibschutz) eingeschaltet ist
  und diese Integration jeden Schreibzugriff auf die Wärmepumpe ablehnt.
  Attribute: `background_writers_running` (`false` beim Schutz — der Start
  legt keinen automatischen Schreiber an), `restores_own_changes` (`true` —
  eine früher gestartete Warmwasser-Aufladung oder eine verleaste
  Bridge-Grenze lässt sich weiterhin beenden). Existiert für jeden Eintrag,
  in jedem Verbindungsmodus.

#### System-Controller (nur Navigator 10)

Vier nur lesende WebSocket-Controller, die das mitgelieferte Frontend für
seine Leistungsseite, Wetterkachel, den iON-Status und das Energiefluss-Widget
nutzt, sind Teil des Web-Supplements (`idm-heatpump-api` 2.12.0 oder neuer).
Sie sind additiv — die Frames werden mit dem regulären Web-Poll gelesen, und
jede Entität meldet *unavailable*, bis ihr Frame angekommen ist:

- **Wärmepumpen-Verbrauchsleistung (Web)** (`web_hp_power_consumption`): die
  momentane elektrische Verbrauchsleistung in kW, mit Leistungsmodus,
  Betriebsart, Messquelle, Batterie-Flag und der Produktions-Vorlauftemperatur
  als Attribute.
- **Wärmepumpen-Umgebungsleistung (Web)** (`web_hp_power_environment`): die
  leistungsseitige Quellenleistung in kW, mit der Quellen-Messquelle und der
  Quellen-Eintrittstemperatur als Attribute.
- **Heizstab (Web)** (`web_hp_heating_rod`): Binärsensor für den Heizstab-
  Zustand der Leistungsseite.
- **Netzleistung (Web)** (`web_energyflow_grid`) und **PV-Leistung (Web)**
  (`web_energyflow_pv`): Netz- und PV-Leistung des Energiefluss-Widgets in
  kW — beim aktivierten Geräte-Hierarchie-Modus auf dem PV-Subgerät. Die
  Firmware `T_NAV10_20.24-1580` hat den `house`-Kanal aus dem Frame entfernt;
  liefern ältere Firmware-Versionen ihn noch, steht er als Attribut bereit.
- **Wettervorhersage (Web)** (`web_weather_forecast`): die eigene Vorhersage
  des Reglers, die er über den myiDM-Dienst bezieht — die heutige Temperatur
  als Zustand, heute plus bis zu sechs Prognosetage (Temperatur min/max/ist,
  Bewölkung, Regenwahrscheinlichkeit, Sonnenminuten, Wettersymbol, Wind) als
  Attribute.
- **iON-Optimierung aktiv (Web)** (`web_ion_active`): diagnostischer
  Binärsensor für IDMs Cloud-Energioptimierung, mit aktivierter Einstellung
  und Abo-Status als Attribute.

#### Web-only-Steuerung (Navigator 10, Phase 4)

Ein **Nur-Web**-Eintrag ist nicht mehr rein lesend: Mit verbundener
WebSocket-Variante erhält er zwei Steuerelemente, die über die lokale
Web-Oberfläche schreiben — jeder andere Verbindungsmodus schreibt weiterhin
genauso wie bisher über Modbus:

- **Betriebsart (Web)** (`web_system_mode`): Auswahleinheit für die
  Betriebsart. Sie liest den aktuellen Modus und die vom Regler selbst
  vorgegebenen wählbaren Werte aus der `home/overview`-Kachel und schreibt
  über `home/save` — dieselbe Numerierung wie das Modbus-Register
  `system_mode`, vor dem Senden validiert. Ein abgelehnter Schreibvorgang
  meldet einen Fehler, statt still zu scheitern.
- **Fehler quittieren (Web)** (`web_acknowledge_errors`): der
  Quittieren-Knopf, schreibt `notification/save`.
- **Warmwasser-Solltemperatur (Web)** (`web_dhw_setpoint`): die
  Warmwasser-Solltemperatur als Zahl-Entität. Grenzen, Schrittweite und der
  aktuelle Wert stammen aus der vom Gerät selbst deklarierten
  Parameterdefinition, und jeder Schreibvorgang wird vor dem Senden gegen
  genau diese Grenzen validiert — dieselbe Schreibsicherheit wie im
  Register-Pfad. Der Parameter wird über seinen Namen im eigenen
  Einstellungsbaum des Reglers gefunden (`N2_HOT_WATER_DESIRED_TEMP`, Alias
  `FW030`); eine Anlage, die ihn unter einer anderen numerischen ID führt,
  wird also ebenfalls bedient. Ein Regler, dessen Endnutzer-Einstellungsbaum
  den Parameter nicht führt — etwa eine Anlage ohne Frischwasserstation —,
  hat keine Web-Warmwassersteuerung: Die Zahl-Entität bleibt unverfügbar, die
  Water-Heater-Karte wird nicht angelegt, und das Protokoll meldet das einmal
  pro Verbindung
  ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- **Heizkreis X (Web)** Climate-Karte je Heizkreis (Raumtemperatur,
  Solltemperatur, Betriebsart; `HVACAction` aus dem Pumpenstatus) und die
  **Warmwasser (Web)** Water-Heater-Karte (Speichertemperatur oben +
  Sollwert) — dieselben validierten Web-Schreibvorgänge, als Standard-
  Home-Assistant-Karten.
- **Heizkreis X Raumsolltemperatur (Web)** / **Heizkreis X Betriebsart
  (Web)** (je konfiguriertem Heizkreis): die normale Raumsolltemperatur
  (Parameter `HK<x>04`) als Zahl und die Heizkreis-Betriebsart (Parameter
  `HK<x>01`) als Auswahl, mit den vom Gerät selbst deklarierten Grenzen
  bzw. Optionen. Der bearbeitete Sollwert folgt der Heizkreis-Betriebsart
  ([#890](https://github.com/Xerolux/idm-heatpump-hass/issues/890)): In Eco
  wird der Eco-Raumsollwert bearbeitet und der normale unverändert gelassen,
  in jeder anderen Heiz-Betriebsart der normale Sollwert. Der Web-Detailabruf
  liefert nur Heizparameter, darum hat ein Heizkreis, der manuell kühlt oder
  dessen Betriebsart die Integration nicht kennt, keinen anzeigbaren
  Raumsollwert: Die Sollwertkarte ist dann nicht verfügbar, und die
  Climate-Karte teilt sich diese Entscheidung, damit beide nicht
  auseinanderlaufen. Die Betriebsart-Auswahl bietet den Wert *nicht
  konfiguriert* des Reglers nicht mehr an. Ein
  `system.heatingcircuit/detail`-Rahmen je Heizkreis
  liefert zusätzlich Raumtemperatur und Pumpenstatus. Der einmalige
  Warmwasser-Boost bleibt bewusst vom Web-Pfad fern: Diese Firmware bietet
  ihn nur als Wochen-Zeitplan an, und das Schreiben ganzer
  Zeitplan-Zeichenketten ist ausgeschlossen.

Die Dienste `set_system_mode` und `acknowledge_errors` nutzen für
Nur-Web-Einträge automatisch denselben Web-Pfad. Schreibvorgänge verwenden
die autorisierte Web-Sitzung des Abfragezyklus und lesen den Zustand nach
jedem Schreiben zurück, wie die offizielle Web-Oberfläche. Sollwerte und
weitere Steuermöglichkeiten erfordern weiterhin Modbus.

Auf dem Navigator 2.0 liefern die Statistik-Seiten dieselbe Form aus der
älteren Weboberfläche: Sensoren **Laufzeit / Wärmemenge / elektrische
Energie, gesamt je Kategorie (Web 2.0)** — Stunden für Laufzeiten, kWh für
die Energiemengen, normalisiert mit der Einheitenskala der Seite selbst.

Antwortet eine Firmware auf einen dieser Controller nicht, bleiben die
betroffenen Entitäten einfach nicht verfügbar; der Rest der Web-Snapshots ist
unbeeinflusst.

Existiert das entsprechende Register in der konfigurierten Modbus-Karte, entfällt der doppelte Web-Sensor. Andere Modbus-Register allein blenden einen Webwert nicht aus (#909). Das verhindert doppelte Dashboard-Werte und hält Modbus als maßgebliche Quelle für registergestützte Daten.

Verfügbar sind nur Werte, die der aktuelle lokale Web-Schnappschuss zurückliefert. Optionale Navigator-10-Infosystem-Meldungen werden unabhängig gelesen; schlägt diese optionale Anfrage fehl, bleiben die anderen gültigen Webwerte verfügbar. Siehe [Lokale Navigator-Weboberfläche](Local-Web-Interface) für Details zum Protokoll und zum reinen Web-Betrieb.

### Interner Meldungs-Sensor

Der Diagnosesensor `internal_message` gibt die aktive IDM-interne Meldung als lesbaren Text aus, zum Beispiel einen Code plus Meldungsbeschreibung. Er stellt zusätzlich die strukturierten Attribute `message_code` und `message_text` bereit, sodass Automationen sowohl auf den numerischen Code als auch auf die lesbare Beschreibung reagieren können.

Die Codes **996–999** sind Ereigniseinträge, keine Störungen: Die
Navigator-10-Bedienungsanleitung von iDM (`ba_de_812650` Rev 0, Vorab-Fassung,
S. 74) führt sie als ausgeschalteten Regler, Neustart, gelöschten
Fehlerspeicher und quittierte Störung und warnt davor, sie mit einer
Störungsmeldung zu verwechseln. Der Sensor zeigt sie mit dem Text des Reglers.
Die Anleitung stellt außerdem fest, dass sich eine
Störung beim erstmaligen Auftreten quittieren lässt und beim wiederholten
Auftreten der Heizungsinstallateur oder Service zu kontaktieren ist.

---

## Binärsensoren

| Entität | Register | Beschreibung |
|--------|----------|-------------|
| `hp_sum_alarm` | 1099 | Summenstörung (Gesamtstörung) |
| `compressor_status_1` | 1100 | Verdichter 1 läuft |
| `compressor_status_2` | 1101 | Verdichter 2 läuft |
| `compressor_status_3` | 1102 | Verdichter 3 läuft |
| `compressor_status_4` | 1103 | Verdichter 4 läuft |
| `heating_demand` | 1091 | Heizanforderung aktiv |
| `cooling_demand` | 1092 | Kühlanforderung aktiv |
| `dhw_demand` | 1093 | Warmwasseranforderung aktiv |
| `calculated_pv_surplus_operation` | abgeleitet | Wärmepumpe läuft am signalisierten PV-Überschuss (siehe PV / Energiemanagement) |

### Navigator 1.0/1.7 — Momentary-Coils (c3000/c3003)

Der 1.x-Coil-Block (ma_de_812049 Rev.1) besteht aus momentanen Kommandobits,
keinen Statussignalen: Der Regler führt eine Anforderung aus, sobald das Bit
gesetzt ist, und das Bit fällt sofort auf 0 zurück (auf realer 1.7-Hardware
bestätigt, Issue #319). Die Coils tragen deshalb keine Zustands-Entitäten:

- **c3003 — Anforderung Vorrangladung** trägt den Button **Vorrangladung
  anfordern** (siehe Abschnitt *Button*): ein einzelner Single-Coil-Write von
  ON (Function Code 05), der 1.x-Warmwasser-Boost. Ein Switch wird
  bewusst nicht angeboten — ein Switch würde auch OFF schreiben, was ein
  momentanes Kommandobit niemals erhalten darf.
- **c3000 — Störung quittieren** trägt den **Störung quittieren**-Button
  (siehe [Dienste](Services)), auf der 1.x-Familie ein Single-Coil-Write
  (Function Code 05) und auf der gemeinsamen Navigator-2.0/10-Familie ein
  Holding-Register-Write.
- **c3001/c3002 — Anforderung Heizen/Kühlen** werden nicht exponiert: Heizen
  oder Kühlen anfordern ist Aufgabe der Betriebsart-Selects.

---

## Zahl-Entitäten (schreibbar)

### Warmwasser

| Entität | Register | Bereich |
|--------|----------|-------|
| `dhw_setpoint` | 1032 | 35–95 °C |
| `dhw_charge_on_temp` | 1033 | 30–50 °C |
| `dhw_charge_off_temp` | 1034 | 46–67 °C |

### Heizkreis (pro Heizkreis)

| Entität | Register | Bereich |
|--------|----------|-------|
| `hc_{x}_room_setpoint_heat_normal` | 1401+ | 15–30 °C |
| `hc_{x}_room_setpoint_heat_eco` | 1415+ | 10–25 °C |
| `hc_{x}_room_setpoint_cool_normal` | 1457+ | 15–30 °C |
| `hc_{x}_room_setpoint_cool_eco` | 1471+ | 15–30 °C |
| `hc_{x}_heating_curve` | 1429+ | 0,1–3,5 (Schritt 0,1, Experte) |
| `hc_{x}_heating_limit` | 1442+ | 0–50 °C |
| `hc_{x}_cooling_limit` | 1484+ | 0–36 °C |
| `hc_{x}_parallel_shift` | 1505+ | 0–30 (Experte) |
| `hc_{x}_ext_room_temp` | 1650+ | 15–30 °C |

Als *Experte* markierte Einträge formen die Heizkurve der gesamten Anlage und schreiben in EEPROM-Register. Sie werden bei neuen Installationen deaktiviert erzeugt — aktiviere sie unter Einstellungen -> Geräte & Dienste -> IDM Heatpump -> Entitäten. Bestehende Installationen behalten den Zustand, den die Entität bereits hatte. `hc_{x}_setpoint_flow_constant` und `hc_{x}_setpoint_flow_cooling` sind aus demselben Grund Experte-Entitäten.

`hc_{x}_ext_room_temp` lässt sich manuell wie jede andere Zahl-Entität steuern oder wird automatisch durch die optionale Raumtemperatur-Weiterleitung gefüllt. Ist die Weiterleitung aktiviert, werden ausgewählte Home-Assistant-Temperatursensoren bei Zustandsänderungen und periodisch (Standardintervall: 300 Sekunden) in diese externen Raumtemperatur-Register geschrieben.

### GLT / externe Steuerung

| Entität | Register |
|--------|----------|
| `ext_outdoor_temp` | 1690 |
| `ext_humidity` | 1692 |
| `ext_demand_temp_heating` | 1694 |
| `ext_demand_temp_cooling` | 1695 |
| `glt_temp_demand_heating` | 1696 |
| `glt_temp_demand_cooling` | 1698 |
| `glt_heat_storage_temp` | 1716 |
| `glt_cold_storage_temp` | 1718 |
| `glt_dhw_temp_bottom` | 1720 |
| `glt_dhw_temp_top` | 1722 |

### Leistungsgrenzen

Diese Register sind modellabhängig und standardmäßig deaktiviert. Verwende sie nicht für gesetzliche oder vertragliche Laststeuerung, bevor das Verhalten für deine genaue Hardware und Firmware verifiziert ist.

| Entität | Register |
|--------|----------|
| `power_limit_hp` | 4108 |
| `power_limit_cascade` | 4112 |

---

## Auswahl-Entitäten

| Entität | Register | Optionen |
|--------|----------|---------|
| `system_mode` | 1005 | Standby, Automatik, Abwesend, Nur Warmwasser, Nur Heizen/Kühlen |
| `hc_{x}_mode` | 1393+ | Aus, Zeitprogramm, Normal, Eco, Manuell Heizen, Manuell Kühlen |
| `solar_mode` | 1856 | Aus, Automatik, Manuell |
| `isc_mode` | 1874 | Aus, Automatik, Manuell |

---

## Schalter-Entitäten

| Entität | Register | Beschreibung |
|--------|----------|-------------|
| `demand_heating` | 1710 | Externe Heizanforderung |
| `demand_cooling` | 1711 | Externe Kühlanforderung |
| `demand_dhw_charging` | 1712 | Externe WW-Ladeanforderung |
| `demand_onetime_dhw` | 1713 | Einmalige WW-Anforderung |
| `room_temp_forwarding_active` | — | Hauptschalter der externen Raumtemperatur-Weiterleitung: pausiert oder setzt jede Raumtemperatur-Schreiboperation fort, ohne den Eintrag neu zu laden; Attribute zeigen das Saisonfenster und den wirksamen Zustand. Existiert nur, solange die Raumtemperatur-Weiterleitung konfiguriert ist |
| `room_temp_source` | — | Ein Schalter je konfigurierter Raumtemperatur-Quelle; nimmt diesen Sensor aus dem Mittelwert seines Heizkreises auf oder heraus. Wird die letzte Quelle abgeschaltet, wird der Kein-Wert-Sentinel sofort geschrieben |

---

## Klima-Entitäten

Klima-Entitäten kombinieren eine Modusauswahl und eine Zieltemperatur in der Standard-Thermostatkarte von Home Assistant. Zwei Typen werden erstellt:

### Heizkreis-Klima-Entität (`climate.hc_x`)

Heizkreise A–G verwenden für Anzeige und Änderungen denselben Sollwert. Eco wählt
`hc_{x}_room_setpoint_heat_eco`, manuelles Kühlen `hc_{x}_room_setpoint_cool_normal`.
In den übrigen Modi einschließlich Zeitprogramm bearbeitet die Karte den
Normalwert Heizen (`hc_{x}_room_setpoint_heat_normal`). Das Zeitprogramm gibt
hier keine aktive Eco-Phase an. Fehlt der gewählte Wert, bleibt das Ziel leer.
Die reine Web-Karte verwendet in Eco den Eco-Heizparameter und bietet beim
manuellen Kühlen oder bei unbekannter Betriebsart keinen Heizsollwert an —
die Web-only-Klimakarte und die Sollwertkarte teilen sich diese Entscheidung.
Kühlen ist nur auswählbar, wenn der Regler es als Betriebsart anbietet.

Die Voreinstellungen des Thermostats (*Normal*, *Eco*) sind Komfortstufen,
keine Betriebsarten: Ihre Auswahl schreibt die Heizkreis-Betriebsart, die
diese Komfortstufe wählt. Während der Heizkreis aus ist, seinem Zeitprogramm
folgt oder manuell kühlt, lehnt der Thermostat eine Voreinstellung mit einer
übersetzten Fehlermeldung ab, die den Heizkreis nennt und bittet, zuerst die
Heiz-Betriebsart zu wählen — in den ersten beiden Fällen würde die
Voreinstellung den Heizkreis starten oder aus seinem Programm nehmen. Der
HVAC-Modus des Thermostats bleibt der Weg, um zu ändern, wie der Heizkreis
betrieben wird.

Nur Heizmodi bieten die Voreinstellungen an. Bei Aus, Zeitprogramm,
manuellem Kühlen und unbekannter Betriebsart blendet die Karte sie aus; die
Schreibprüfungen bleiben aktiv. Der separate Kühl-Eco-Sollwert ist ein
gespeicherter Sollwert, keine eigene manuelle Betriebsart. Aus ihm lässt sich
die verfügbare Modbus-Betriebsart nicht ableiten.

Im Modbus/Web-Mischbetrieb des Navigator 10 nutzen Thermostat und zugehörige
Betriebsart-Auswahl die Heizkreis-Auswahlliste aus `system.heatingcircuit/detail`.
Fehlt in einer passenden, auswertbaren Liste das manuelle Kühlen, wird diese
Option ausgeblendet und die Anforderung über diese Bedienelemente abgelehnt,
auch vor einer verzögerten Übertragung. Ein bereits gemeldeter Kühlbetrieb
bleibt sichtbar, bis der Regler eine andere Betriebsart meldet. Ohne
auswertbare Liste bleiben die Modbus-Auswahlmöglichkeiten unverändert; dies
ist kein Nachweis einer Kühlfreigabe. Gespeicherte Kühlsollwerte, Entitäts-IDs,
Zeitprogramm und explizite Registerdienste bleiben unverändert.

Weicht das angezeigte Profil vom zuletzt übertragenen Modus ab, lehnt die
Thermostatkarte eine Sollwertänderung mit einem Wartehinweis ab. Vor dem
verzögerten Schreiben wird ein vorgemerkter Thermostat-Sollwert erneut geprüft;
er wird nicht auf ein anderes Profil umgeleitet. Separate Sollwert-Entitäten
bleiben unverändert.

`hc_{x}_mode` steuert Aus, Zeitprogramm, Normal, Eco, manuelles Heizen und
manuelles Kühlen. Die Raumtemperatur stammt aus `hc_{x}_room_temp`, die
Aktivität aus `hc_{x}_active_mode` oder ersatzweise aus `hp_operating_mode`.

### Zonenraum-Klima-Entität (`climate.zm{z}_room{r}`)

Je eine pro konfiguriertem Raum in jedem Zonenmodul. Steuert den Betriebsmodus des Raums und seinen Temperatur-Sollwert. Die Voreinstellungen des Raums (*Normal*, *Eco*, *Komfort*) sind Komfortstufen, keine Betriebsarten: Ihre Auswahl schreibt die Raum-Betriebsart, die diese Komfortstufe wählt. Ein Zonenraum, der ausgeschaltet ist oder seinem automatischen Programm folgt, lehnt die Voreinstellung mit einer übersetzten Fehlermeldung ab, die Zone und Raum nennt; schalte ihn zuerst in den Heizmodus.

| Steuerung | Register | Hinweise |
|---------|----------|-------|
| HVAC-Modus | `zm{z}_room{r}_mode` | Aus, Zeitprogramm, Normal, Eco, Manuell Heizen, Manuell Kühlen |
| Zieltemperatur | `zm{z}_room{r}_setpoint` | Bereich hängt von der Zonen-Konfiguration ab; 10–35 °C, wenn die Controller-Definition keine Grenzen vorgibt |
| Aktuelle Temperatur | `zm{z}_room{r}_temp` | Raumtemperatursensor |
| HVAC-Aktion | `hp_operating_mode` | Leitet HEATING/COOLING/IDLE aus dem Wärmepumpenstatus ab |

Schreibvorgänge laufen über den zentralen Schreibpfad des Koordinators mit optimistischen Updates und übersetzten Fehlermeldungen.

---

## Warmwasserbereiter

Eine einzige Warmwasserbereiter-Entität (`water_heater.idm_heatpump`) stellt die Steuerung der Warmwasser-Zieltemperatur mit Rückmeldung der Ist-Temperatur bereit. Sie wird erzeugt, wenn das Zielregister (`dhw_setpoint`) und ein Warmwasser-Temperaturregister existieren — die gemeinsame Familie meldet `dhw_temp_top`, die Navigator-1.0/1.7-Karte bietet stattdessen `dhw_temp` (Trinkwassererwärmertemperatur, Adresse 1012).

| Eigenschaft | Register | Hinweise |
|----------|----------|-------|
| Aktuelle Temperatur | `dhw_temp_top` / `dhw_temp` | Gemeinsame Familie: Warmwassertemperatur oben im Speicher; Navigator 1.x: `dhw_temp` (Trinkwassererwärmertemperatur) |
| Zieltemperatur | `dhw_setpoint` | Schreibbarer Sollwert (gemeinsame Familie typisch 35–95 °C; Navigator 1.x 35–60 °C, Float-Paar 2152–2153) |
| Betriebsmodus | k. A. | Immer „Wärmepumpe“ |

Nutzt denselben Schreibpfad des Koordinators wie die Klima-Entitäten.

---

## Button

Buttons sind Einmal-Aktionen. Welche Buttons existieren, hängt vom Navigator-Modell, vom Funktionsprofil und vom Verbindungsmodus ab:

| Button | Erstellt wenn | Aktion |
|--------|---------------|--------|
| Fehler quittieren | Die Registerkarte enthält ein schreibbares `error_acknowledge` (alle Modelle) | Schreibt `1` und quittiert aktive Fehler |
| Vorrangladung anfordern | Navigator 1.0/1.7 (schreibbarer `demand_dhw_17`-Coil c3003) | Ein einzelner FC05-Write von ON zur Vorrangladung |
| Warmwasser-Boost starten | Smart-Profil, schreibbarer Systemmodus, Warmwasser-Sollwert und `dhw_temp_top` | Startet die restart-sichere Warmwasser-Boost-Zustandsmaschine |
| Warmwasser-Boost abbrechen | dieselben Bedingungen wie beim Start | Bricht einen aktiven Boost ab und stellt den vorherigen Zustand wieder her |
| KI-Tagesbericht (experimentell) | KI-Anlagenberater aktiviert | Erzeugt den Tagesbericht auf Abruf |
| KI-Wochenbericht (experimentell) | KI-Anlagenberater aktiviert | Erzeugt den Wochenbericht auf Abruf |
| KI-Zustand erklären (experimentell) | KI-Anlagenberater aktiviert | Erklärt die Zustandsbefunde in freiem Text |
| KI-Effizienz erklären (experimentell) | KI-Anlagenberater aktiviert | Erklärt die Effizienzbefunde in freiem Text |
| Verbindung neu laden | immer (Diagnose) | Lädt den Konfigurationseintrag sofort neu, statt den Setup-Wiederholungs-Backoff abzuwarten |
| KNX-Werte erneut senden | KNX-Brücke aktiv (Diagnose, seit 0.33.0) | Stellt alle aktuell bekannten KNX-Objektwerte zur erneuten Veröffentlichung auf den Bus in die Warteschlange; siehe [KNX-Brücke](KNX-Bridge) |

In einem Web-only-Eintrag am Navigator 10 ergänzt das Web-Supplement einen eigenen Quittieren-Button mit demselben Namen, der über die Weboberfläche statt über Modbus arbeitet. Die Modbus-Buttons werden im Web-only-Modus nicht erstellt.

Der Hauptbutton (`button.idm_heatpump_acknowledge_errors`) quittiert aktive Fehler an der Wärmepumpe, indem er `1` in das Nur-Schreib-Register `error_acknowledge` schreibt. Er ist immer verfügbar, damit Automationen auf Änderungen des Alarmzustands reagieren können.

Bei erkanntem Navigator 1.0/1.7 kommt ein zweiter Button hinzu (`button.idm_heatpump_request_dhw_priority_charge`, *Vorrangladung anfordern*): Er fordert eine Warmwasser-Vorrangladung an — ein einzelner FC05-Write von ON auf Coil c3003. Nur für manuelle Nutzung — die offizielle Tabelle stellt den Coil-Block unter den EEPROM-Hinweis, also kein Zeitplan und keine getaktete Automation.

Auf mindestens einer 1.x-Firmware endet die per Coil angeforderte Vorrangladung nicht von selbst: Der Regler bleibt im Warmwassermodus, bis der Fehler 020 (*Wärmepumpenvorlauf Maximaltemperatur*) auslöst ([Issue #319](https://github.com/Xerolux/idm-heatpump-hass/issues/319)). Verhält sich deine Anlage so, nutze stattdessen die Betriebsart *Warmwasser einmalig* (der `system_mode`-Select oder der Warmwasser-Boost) — dieser Weg beendet die Ladung auf der betroffenen Hardware normal. Auf verifizierter Firmware fällt der Coil unmittelbar nach dem Schreiben auf 0 zurück, deshalb schreibt der Button niemals OFF; melde das Verhalten deiner Firmware gerne im Issue.

---

## Entitäten der optionalen Funktionen

Die optionalen Funktionspakete ergänzen die folgenden Entitäten. Die Tabellen listen jede Entität, die jedes Paket erzeugen kann, mit dem exakten Namen, den Home Assistant in einer deutschen Installation zeigt (englische Installationen zeigen die englischen Namen aus den Übersetzungsdateien). Entitäten einer deaktivierten Funktion werden aus der Registry entfernt; beim erneuten Aktivieren werden dieselben Entitäts-IDs wiederhergestellt.

### Betriebsanalyse (Smart-Profil)

Abgeleitet aus beobachteten Verdichter-, Abtau- und Betriebsart-Übergängen. Restart-sicher: Die Zähler überleben Home-Assistant-Neustarts, und Kommunikationslücken werden nie als Betriebsereignisse gewertet.

Die Wärmepumpe gilt als aktiv, sobald mindestens einer der erfassten Verdichter läuft. Der Zähler steigt, wenn aus dem Zustand „alle aus“ mindestens ein Verdichter anläuft. Der Takt endet, sobald alle erfassten Verdichter wieder aus sind. Das Zuschalten eines weiteren Verdichters oder ein Betriebsartwechsel bei laufendem Verdichter erzeugt keinen zusätzlichen Start. Die Zähler erfassen Heizen, Kühlen und Warmwasser gemeinsam. Die Betriebsanteile zeigen, wie viel Zeit auf die einzelnen Betriebsarten entfällt.

Seit 0.28.10 bleiben Verdichterläufe, die in der gemeldeten Betriebsart *Abtauung* beginnen, bei Startzählern und Taktlaufzeiten außen vor. Abtauvorgänge haben eigene Zähler. Ein Verdichterstopp vor der Abtauung beendet den vorherigen Takt. Ein beobachteter Neustart nach der Abtauung zählt als neuer Start. Läuft ein während der Abtauung gestarteter Verdichter nach dem Betriebsartwechsel über das Fenster für die Neustartverzögerung hinaus weiter, beginnt die erfasste Taktlaufzeit beim ersten Messwert nach dem Verlassen der Abtauung. Der Startzähler bleibt dabei auf seinem bisherigen Stand. Fehlt beim Start die Betriebsart, zählt die Auswertung den beobachteten Start wie üblich. Siehe [Issue #757](https://github.com/Xerolux/idm-heatpump-hass/issues/757). Schaltet der Filter ungenutzter Register aus, wertet die Aufzeichnung auch eine 255 eines fehlenden Verdichters, des Sammelalarms oder des Warmwasser-Bedarfsbits als keinen gültigen Zustand statt als ein; fehlende Einheiten starten so keine Takte und erfinden weder Alarmstarts noch Warmwasserladungen.

Die durchschnittliche Taktlaufzeit verwendet bis zu 100 abgeschlossene Taktlaufzeiten. Die Summe dieser Laufzeiten wird durch die Anzahl der gespeicherten Laufzeiten geteilt. Die letzte Taktlaufzeit und der Kurztakt-Indikator verwenden die zuletzt abgeschlossene Laufzeit. Beim Upgrade von einer Version vor 0.28.10 werden die gespeicherten Laufzeiten einmalig verworfen. Die Werte stehen nach dem ersten abgeschlossenen Takt wieder zur Verfügung. Der Gesamtzähler behält die zuvor erfassten Starts einschließlich früher mitgezählter Abtaustarts. Auch im Tageszähler und in den rollierenden Zeitfenstern können diese Starts noch erscheinen, bis sie aus dem jeweiligen Zeitraum fallen.

| Entität | Beschreibung |
|---------|--------------|
| Wärmepumpentakte erfasst (`analysis_heat_pump_cycles_recorded`) | Beobachtete Starts seit Beginn der Betriebsanalyse |
| Wärmepumpentakte heute (`analysis_heat_pump_cycles_today`) | Beobachtete Starts seit Mitternacht (Ortszeit) |
| Wärmepumpentakte letzte 2 Stunden (`analysis_heat_pump_cycles_2h`) | Beobachtete Starts in den letzten 2 Stunden |
| Wärmepumpentakte letzte 4 Stunden (`analysis_heat_pump_cycles_4h`) | Beobachtete Starts in den letzten 4 Stunden |
| Aktuelle Taktlaufzeit (`analysis_current_cycle_duration`) | Laufzeit des laufenden Verdichtertakts; während eines Abtaulaufs 0 |
| Durchschnittliche Taktlaufzeit (`analysis_average_cycle_duration`) | Mittlere Laufzeit aus bis zu 100 abgeschlossenen Takten |
| Letzter Verdichterstart (`analysis_last_compressor_start`) | Zeitstempel des zuletzt beobachteten Starts |
| Letzte Taktlaufzeit (`analysis_last_cycle_duration`) | Laufzeit des letzten abgeschlossenen Takts |
| Letzter Verdichtertakt zu kurz (`analysis_last_cycle_short`) | Binär: Der letzte Takt blieb unter der konfigurierten Kurzzyklus-Schwelle |
| Abtauvorgänge erfasst (`analysis_defrost_starts_recorded`) | Insgesamt beobachtete Abtaustarts |
| Abtauvorgänge heute (`analysis_defrost_starts_today`) | Abtaustarts seit Mitternacht |
| Letzter Abtaustart (`analysis_last_defrost_start`) | Zeitstempel des letzten Abtaustarts |
| Zeit seit letztem Abtaustart (`analysis_time_since_last_defrost`) | Zeit seit dem letzten Abtaustart |
| Betriebsanteil Heizen (`analysis_operating_share_heating`) | Anteil des Beobachtungsfensters im Heizbetrieb |
| Betriebsanteil Warmwasser (`analysis_operating_share_dhw`) | Anteil im Warmwasserbetrieb |
| Betriebsanteil Kühlen (`analysis_operating_share_cooling`) | Anteil im Kühlbetrieb |
| Betriebsanteil Abtauen (`analysis_operating_share_defrost`) | Anteil im Abtaubetrieb |

Die Taktfiguren des Smart-Profils — kürzeste Pause, kurze und kritische Takte
(`analysis_critical_runs_24h`), Minuten pro Takt, Abtau-Minuten und die Takte
von gestern und der Saison — sowie der Markierer
`analysis_conspicuous_cycling` sind unter
[Taktfiguren und auffälliges Takten](Smart-Energy-and-Comfort#taktfiguren-und-auffalliges-takten)
beschrieben und im Entitäts-Schlüsselverzeichnis unten gelistet.

### Energiestatistik (Smart-Profil)

Persistente Summen, berechnet aus den Leistungsregistern und pro Konfigurationseintrag gespeichert — Tag, Monat und Lebenszeit. Sie überstehen Neustarts; die Registerzähler des Geräts (Wärmemenge Heizen, Wärmemenge Warmwasser, …) sind eigene Entitäten unter [Energie & Leistung](#energie-leistung). Kosten und CO₂ nutzen die optionalen Preis- und Emissionsfaktoren aus dem Smart-Profil.

| Entität | Beschreibung |
|---------|--------------|
| Elektrische Energie Wärmepumpe heute / diesen Monat / gesamt (`energy_electrical_today` …) | Elektrische Energie, die die Wärmepumpe im Zeitraum bezogen hat |
| Thermische Energie Wärmepumpe heute / diesen Monat / gesamt (`energy_thermal_today` …) | Abgegebene thermische Energie im Zeitraum |
| Jahresarbeitszahl Wärmepumpe heute / diesen Monat / gesamt (`energy_cop_today` …) | Arbeitszahl über den Zeitraum |
| Jahresarbeitszahl Wärmepumpe Heizen heute / diesen Monat / gesamt (`energy_cop_heating_today` …) | Arbeitszahl über die reinen Heiz-Intervalle des Zeitraums; die elektrische/thermische Energie des Modus stehen als Attribute bereit. Intervalle mit gemischtem Modus, Abtauen, Kühlen oder unbekanntem Modus fließen nur in die Gesamt-Arbeitszahl und verfälschen die Modus-Werte nicht. Der Modus-Zähler beginnt mit der Installation der Funktion — ältere Gesamtsummen werden nicht zurückgerechnet |
| Jahresarbeitszahl Wärmepumpe Warmwasser heute / diesen Monat / gesamt (`energy_cop_dhw_today` …) | Wie die Zeile Heizen, für reine Warmwasser-Lade-Intervalle |
| Jahresarbeitszahl Wärmepumpe gestern / Saison (`energy_cop_yesterday`, `energy_cop_season` …) | Arbeitszahl von gestern und der zwölfmonatigen Heizsaison (Startmonat konfigurierbar, Standard Oktober); der Saison-Sensor zeigt erfasste Energien, erfasste Tage, den Saisonbeginn und die Arbeitszahl der Vor-Saison als Attribute, der Gestern-Sensor seine Energien und die Heiz-/Warmwasser-Arbeitszahlen des Tages. Eine Zeitraum-Arbeitszahl erscheint erst nach der konfigurierten Mindestenergie (`energy_min_period_kwh`) |
| Jahresarbeitszahl Wärmepumpe Heizen Saison / Heizen gestern (`energy_cop_heating_season`, `energy_cop_heating_yesterday`) | Wie oben, beschränkt auf die reinen Heiz-Intervalle des Zeitraums |
| Jahresarbeitszahl Wärmepumpe Warmwasser Saison / Warmwasser gestern (`energy_cop_dhw_season`, `energy_cop_dhw_yesterday`) | Wie oben, beschränkt auf die reinen Warmwasser-Lade-Intervalle des Zeitraums |
| Standby-Strom Wärmepumpe gesamt (`energy_electrical_standby_total`) | Lebenslang integrierte elektrische Energie, während der rohe Betriebsmodus an beiden Intervallenden Aus war; die Standby-Energie und mittlere Standby-Leistung der rollierenden Woche stehen als Attribute |
| Standby-Leistung Wärmepumpe Woche (`energy_standby_power_week`) | Mittlere elektrische Leistung während der Aus-Intervalle der letzten sieben vollen Tage; verfügbar nach einem voll beobachteten Standby-Tag |
| Heizstab-Anteil Monat / Saison (`energy_heater_share_month`, `energy_heater_share_season`) | Kilowattstunden des Heizstabs als Anteil an der Elektrizität des Zeitraums; angelegt, sobald die Daten der Anlage den Heizstab-Zähler führen, verfügbar ab der ersten verwertbaren Zählerdifferenz, mit beiden Energien als Attributen |
| Stromkosten Wärmepumpe Saison (`energy_cost_season`) | Stromkosten der Saison; nicht verfügbar, solange mehr als ein Zehntel der Saison-Elektrizität unbepreist blieb (der unbepreiste Anteil ist ein Attribut) |
| Wärmekosten Monat / Saison (`energy_heat_cost_month`, `energy_heat_cost_season`) | Stromkosten des Zeitraums je gelieferter Wärme-Kilowattstunde; verborgen, solange die Kosten des Zeitraums unzuverlässig sind oder seine Wärme unter der Mindestenergie liegt |
| Wärmepumpen-Carnot-Wirkungsgrad Saison (`energy_carnot_factor_season`) | Reale Elektrizität der Saison als Anteil am idealen Carnot-Bedarf (wärmegewichtet, nur Betriebsintervalle); Vorjahresfaktor, Saisonenergien und Saisonbeginn sind Attribute |
| Heizgradtage Saison (`energy_degree_days_season`) | Heizgradtage der Saison nach VDI 3807 (20 °C innen, 15 °C Grenze, 18 h Außentemperatur-Abdeckung je gezähltem Tag); Vorjahr, gezählte und ausgeschlossene Tage sowie der Saisonbeginn sind Attribute |
| Wärme pro Heizgradtag Saison (`energy_heat_per_degree_day_season`) | Heizwärme der Saison je gezähltem Heizgradtag — der spezifische Wärmebedarf des Gebäudes; Vorjahr und Heizwärme der Saison sind Attribute |
| Referenz-Heizungskosten Saison (`energy_reference_heater_cost_season`) | Was eine konfigurierte Gas- oder Öl-Referenz-Heizung über die Saisonwärme gekostet hätte — eine Schätzung, nie eine Messung; nur mit gültiger Referenz-Heizung, Konfiguration und Brennstoffeinsatz als Attribute |
| Referenz-Heizung Ersparnis Saison (`energy_reference_heater_savings_season`) | Geschätzte Ersparnis gegen die realen Stromkosten der Saison (erst bei verlässlichen Kosten), mit der geschätzten CO₂-Ersparnis als Attribut; nur mit gültiger Referenz-Heizung |
| Stromkosten Wärmepumpe heute / diesen Monat / gesamt (`energy_cost_today` …) | Stromkosten des Zeitraums |
| CO₂-Emissionen Wärmepumpe diesen Monat / gesamt (`energy_co2_month`, `energy_co2_total`) | CO₂-Emissionen des Zeitraums |
| PV-Eigenverbrauch Wärmepumpe heute / diesen Monat / gesamt (`energy_pv_self_consumed_today` …) | Elektrische Energie, die im Zeitraum dem PV-Überschuss zugeordnet wird |

### Health Monitor (Smart-Profil-Option)

Schreibgeschützte Problemprüfungen plus ein kombinierter Bericht. Jede Prüfung ist ein Binärsensor, der `an` wird, wenn ihr Kriterium erfüllt ist; der Bericht bündelt die Befunde als Attribute.

| Entität | Beschreibung |
|---------|--------------|
| Anlagen-Gesundheitswert (`health_score`) | Eine Zahl 0–100 aus den Snapshot-Prüfungen: 100 minus der summierten Schwere jedes aktiven Befunds, mit `top_issues` als Attributen. Eine Heuristik, keine Garantie |
| iDM-Gesundheitsbericht (`health_report`) | Kombinierter Bericht aller Befunde, Details als Attribute |
| Kommunikationsproblem (`health_communication`) | Wiederholte Modbus-Kommunikationsfehler |
| Wiederkehrende Wärmepumpen-Alarme (`health_recurrent_alarms`) | Das Alarmsignal kehrt wiederholt zurück |
| Warmwasser erreicht Sollwert nicht (`health_dhw_not_reaching_target`) | Eine Ladung erreicht die Warmwasserladung-Ausschalttemperatur nicht — steckengebliebene oder wiederholt fehlgeschlagene Ladungen; normales Abkühlen zwischen den Ladungen löst nicht aus |
| COP ungewöhnlich niedrig (`health_low_cop`) | Der beobachtete COP liegt unter dem erwarteten Bereich |
| Zu viele Verdichterstarts (`health_many_compressor_starts`) | Die Startanzahl übersteigt das konfigurierte Limit |
| Verdichtertakte werden kürzer (`health_shortening_cycles`) | Taktlaufzeiten schrumpfen über die Zeit — klassischer Verschleißindikator |
| Abtauvorgang ungewöhnlich lang (`health_long_defrost`) | Ein Abtauvorgang läuft deutlich länger als üblich |
| Unplausibler Sensorwert (`health_implausible_sensor`) | Ein Sensor meldet einen physikalisch unplausiblen Wert |
| Standby-Leistung gestiegen (`health_standby_power_rise`) | Die Standby-Leistung der letzten Woche liegt klar über der des Vormonats (1,5× und +10 W); je Fenster brauchen fünf qualifizierte Standby-Tage |
| Heizstab an milden Tagen (`health_heater_on_mild_days`) | Der Heizstab hat milde Tage (Außentemperaturmittel ≥ 5 °C) der letzten Woche mit 2 kWh oder mehr abgedeckt; braucht den Heizstabzähler und drei milde Tage |
| Effizienz unter der Vorsaison (`health_efficiency_drop`) | Diese Saison verbraucht 15 % oder mehr Strom als die Vorsaison bei denselben Außentemperaturen; braucht 14 verglichene Tage und genug Energie auf beiden Seiten |
| Warmwasser-Effizienz unter dem Vorjahr (`health_dhw_efficiency_drop`) | Die Warmwasser-COP der letzten 30 Tage liegt 15 % oder mehr unter demselben Fenster im Vorjahr; beide Fenster brauchen 10 kWh |

Die vier saisonalen Prüfungen lesen das Energie-Buch, bleiben ohne genug
Aufzeichnungen `unbekannt` und veröffentlichen die Zahlen hinter ihrem Urteil
als Attribute (siehe
[Fehlerbehebung](Troubleshooting#saisonale-health-prufungen-uber-das-energie-buch)).

### Komfortberatung (Smart-Profil-Optionen)

Schreibgeschützte Empfehlungen, je eine Entität:

| Entität | Beschreibung |
|---------|--------------|
| Heizkurven-Empfehlung (`heating_curve_advice`) | Vergleicht Vorlauftemperatur mit dem angeforderten Sollwert: *erhöhen*, *senken* oder *stabil* |
| Wetter-Vorheizen-Empfehlung (`weather_preheat_advice`) | Beobachtet die konfigurierte HA-Wetterentität und empfiehlt Vorheizen vor einer prognostizierten Kältewelle |

Die Heizkurven-Entität wird für den im Komfort-Zeitplan ausgewählten Heizkreis erzeugt; die Wetter-Entität erfordert eine konfigurierte Wetter-Integration.

### Predictive Advisor (Smart-Profil-Option)

Strikt schreibgeschütztes Empfehlungs-Framework — der Advisor schreibt niemals auf die Wärmepumpe. Siehe [Predictive Advisor](Predictive-Advisor) für Schwellwerte, Beobachtungsstufen und das `idm_advisor_recommendation`-Ereignis.

| Entität | Beschreibung |
|---------|--------------|
| Advisor-Status (`advisor_status`) | Lebenszyklus: Aufwärmen, Lernen, Aktiv, unzureichende Daten |
| Advisor-Empfehlungen (`advisor_recommendations`) | Aktuelle Empfehlungen als Text |
| Advisor-Konfidenz (`advisor_confidence`) | Konfidenzstufe der aktuellen Empfehlungen |
| Advisor-Anforderungsgrund (`advisor_operation_reason`) | Warum die Wärmepumpe gerade läuft |
| Advisor-Anlagenzustand (`advisor_health_score`) | Zustandswert der Anlage |
| Advisor-Effizienzwert (`advisor_efficiency_score`) | Effizienzwert |
| Advisor-Erwartungs-COP (`advisor_expected_cop`) | Vom gelernten Gebäudemodell erwarteter COP; die gelernte `cop_curve` (ein wärmegewichtetes COP je 2-K-Außenbin) liegt als Attribut bei |
| Advisor-Gebäudewärmeverlust (`advisor_building_heat_loss`) | Gelernter Wärmeverlust in kW |
| Advisor-Thermische Trägheit (`advisor_building_thermal_inertia`) | Gelernte thermische Trägheit |
| Advisor-Optimale Vorlauftemperatur (`advisor_optimal_flow_temp`) | Modell-optimale Vorlauftemperatur |
| Advisor-Heizgrenze (`advisor_heating_limit`) | Außentemperatur, bei der der gefittete Wärmebedarf null erreicht (20 °C Innenreferenz); bleibt verborgen, bis der Fit plausibel durch null geht |
| Advisor-Norm-Heizlast (`advisor_design_heat_load`) | Gefitteter Wärmebedarf an der konfigurierten Norm-Außentemperatur; Auslegungspunkt, Innenreferenz und gelernter Wärmeverlust sind Attribute |
| Advisor-Überdimensionierung (`advisor_oversize_factor`) | Nenn-Heizleistung geteilt durch die Norm-Heizlast; nur erzeugt, wenn `advisor_rated_power_kw` über 0 liegt |
| Advisor-Heizkurve {circuit} Empfehlung (`advisor_curve_recommendation`) | Heizkurven-Empfehlung pro Heizkreis |
| Advisor-Warmwasser-Empfehlung (`advisor_dhw_recommendation`) | Empfehlung eines PV-/preis-optimierten Warmwasserfensters |
| Advisor-Wärmebedarf 24 h (`advisor_predicted_heat_demand`) | Prognostizierter Wärmebedarf für die nächsten 24 Stunden |
| Advisor-24-Stunden-Plan (`advisor_next_24h`) | Der 24-Stunden-Plan des Advisors |
| Advisor-Optimierung verfügbar (`advisor_optimization_available`) | Binär: Eine Empfehlung ist anwendbar |
| Advisor-Anomalie erkannt (`advisor_anomaly_detected`) | Binär: Das aktuelle Verhalten weicht von der gelernten Baseline ab |

### KI-Anlagenberater (experimentell, standardmäßig aus)

Deterministische Berichte aus Messwerten mit optionalen KI-Schwerpunkten über lokales Ollama, eine HA-AI-Task-Entität oder ausdrücklich genehmigte Cloud-Anfragen. Siehe [Experimenteller KI-Berater](Experimental-AI-Adviser) und [Lokales Ollama](Local-Ollama) für die Datenschutzgrenze.

| Entität | Beschreibung |
|---------|--------------|
| KI-Bericht (experimentell) (`ai_report`) | Der zuletzt erzeugte Bericht; Abdeckungsdetails als Attribute |
| KI-Lernstatus (`ai_learning_status`) | Zustand des begrenzten lokalen Lernens |
| KI-Speicherverbrauch (`ai_storage_used`) | Speicherbedarf der gelernten Baselines |
| KI-Datenabdeckung (`ai_coverage`) | Anteil der Berichtsdaten, den der Berater tatsächlich beobachten konnte |
| KI-Beobachtungs-COP (`ai_observed_cop`) | COP aus dem beobachteten Datenfenster |
| KI-Tagesbericht (experimentell) (`ai_report_daily`) | Button: Tagesbericht auf Abruf erzeugen |
| KI-Wochenbericht (experimentell) (`ai_report_weekly`) | Button: Wochenbericht auf Abruf erzeugen |
| KI-Zustand erklären (experimentell) (`ai_report_health`) | Button: Zustandsbefunde erklären |
| KI-Effizienz erklären (experimentell) (`ai_report_efficiency`) | Button: Effizienzbefunde erklären |

Vier bei Neuanlage standardmäßig deaktivierte **Lesen**-Buttons (`ai_report_daily_read`, `ai_report_weekly_read`,
`ai_report_health_read`, `ai_report_efficiency_read`) zeigen den letzten
gespeicherten Bericht ihres Typs in den Home-Assistant-Benachrichtigungen an.

Die Buttons zum Erzeugen stehen auch unter [Button](#button). Bei deaktivierter Gerätehierarchie ziehen die KI-Entitäten trotzdem auf ihr eigenes Gerät **iDM KI-Anlagenberater** um — die KI-Gruppe ist das einzige Untergerät, das unabhängig von der Hierarchie-Option existiert.

---

### Assist-Agent (immer aktiv)

Eine lokale, deterministische Konversations-Entität. Sie beantwortet
Fragen in natürlicher Sprache zur laufenden Anlage — warum die Wärmepumpe
läuft, Advisor-Empfehlungen, Temperaturen, Warmwasser, Verbrauch/COP und
Status — auf main in folgenden Sprachen: Deutsch, Englisch, Französisch, Spanisch, Italienisch, Niederländisch, Polnisch, Tschechisch und Rumänisch. Alles wird aus dem lokalen
Coordinator-Snapshot per Keyword-Routing berechnet; keine Anfrage verlässt
die Instanz, kein Sprachmodell ist beteiligt. Siehe [Konfiguration →
Assist](Configuration#assist-text-und-sprache).

| Entität | Beschreibung |
|---------|--------------|
| Assistent (`assist_agent`) | Konversations-Agent: frage in Assist (Text oder Sprache) über die Anlage |

---

## Gerätegruppen (Gerätehierarchie)

Mit aktivierter **Gerätehierarchie** (Konfigurieren → Funktionen) verteilt die Integration ihre Entitäten auf Untergeräte, damit das Hauptgerät der Wärmepumpe beim Regler bleibt. Diese Gruppen sind *Child-Devices* der Wärmepumpe; ein Upgrade von einer älteren Integrationsversion konvertiert die vorher über `via_device` verknüpften Geräte an Ort und Stelle und behält ihre Geräte-IDs. Zonenmodule bleiben gewöhnliche verknüpfte Geräte — eigene Hardware, kein logischer Teil — und ihre Räume sind Kinder des Moduls.

| Gruppe | Erstellt wenn | Enthält |
|--------|---------------|---------|
| Heizkreis A–G | Heizkreis in der Anlagenkonfiguration aktiviert | Alle `hc_{x}_`-Register plus Web-Vorlauf-, Raum-, Mischer- und Pumpenwerte dieses Heizkreises |
| Zonenmodul (z. B. Zonenmodul 1) | Zonenmodul mit konfigurierten Räumen | Register auf Modulebene `zm{z}_*`; verknüpftes Gerät (`via_device`), kein Child |
| Zonenraum | Raum in seinem Zonenmodul konfiguriert | `zm{z}_room{r}_*`-Entitäten als Kinder des Zonenmoduls |
| Solaranlage | Solar-Register vorhanden | `solar_*`-Entitäten |
| IDM ISC | ISC-Register vorhanden | `isc_*`-Entitäten |
| IDM Kaskade | Kaskade aktiviert | `cascade_*`-Entitäten |
| Zusatzwärmeerzeuger | Booster-/Bivalenz-/Zweitwärmeerzeuger-/E-Heizungs-Register vorhanden | `booster_*`, `bivalence_*`, `second_heat_generator_*`, `eheating_*`, `electric_heater_*` |
| Warmwasser | Warmwasser-Register vorhanden | `dhw_*`, `hotwater_*`, `water_temp_*` und verwandte Schlüssel |
| Photovoltaik | PV-Register oder SG-Ready vorhanden | `pv_*`, `smart_grid_status`, PV-Überschussbetrieb, Web-Anforderungsgrund und Web-Energiefluss |
| Diagnose | immer | Versionen, interne Meldung, Modbus-Poll-Gesundheit, Regler-Online-Zeit |
| iDM Analytics | Smart-Profil | Berechnete Sensoren, Betriebsanalyse, Energiestatistik |
| iDM Health Monitor | Health Monitor aktiviert | Alle `health_*`-Entitäten |
| iDM Comfort | Komfortberatung aktiviert | Heizkurven-Empfehlung, Wetter-Vorheizen-Empfehlung |
| iDM KI-Anlagenberater | KI-Berater aktiviert | Alle `ai_*`-Entitäten — auch ohne die Hierarchie-Option |

Die Entitäten des Predictive Advisor (`advisor_*`) bleiben bewusst auf dem **Hauptgerät der Wärmepumpe**: Sie beschreiben die Anlage als Ganzes, nicht ein entfernbares Modul. Wird die Hierarchie deaktiviert, wandert jede Gruppe zurück auf das Hauptgerät (außer der KI-Gruppe); die Entitäts-IDs ändern sich dabei nie.

---

## Zonenmodule

Für jedes aktivierte Zonenmodul (bis zu 10) werden Entitäten auf Raumebene erstellt:

| Entität pro Raum | Beschreibung |
|-----------------|-------------|
| `zm{z}_room{r}_temp` | Raumtemperatur |
| `zm{z}_room{r}_setpoint` | Raum-Sollwert (schreibbar); die Zahl-Karte verwendet 10–35 °C, wenn die Controller-Definition keine Grenzen dafür vorgibt |
| `zm{z}_room{r}_humidity` | Raumluftfeuchte |
| `zm{z}_room{r}_mode` | Raum-Betriebsmodus |
| `zm{z}_room{r}_relay` | Relaisstatus (Binärsensor: an/aus) |

Zusätzlich pro Zone: `zm{z}_mode_heat_cool`, `zm{z}_dehumidification`
## Differenztemperaturgeregelte Heizkreise

Ist ein Navigator-10-Heizkreis als **Differenztemperaturgeregelt** eingerichtet,
wähle ihn unter **Konfigurieren → Anlage → Differenztemperaturgeregelte
Heizkreise** und zusätzlich in der Liste installierter Heizkreise aus. Im
erweiterten Formular steht die Auswahl neben **Heizkreise**. Standardmäßig ist
sie leer; normale Heizkreise behalten ihr Verhalten. Die manuelle Auswahl ist
maßgeblich und unabhängig vom separaten Modul für die interne
Differenztemperaturregelung; mit konfiguriertem Web-PIN werden Kreise dieses
Typs am Navigator 10 zusätzlich automatisch über die lokale
Webschnittstelle erkannt.

Die in [Issue #429](https://github.com/Xerolux/idm-heatpump-hass/issues/429)
gemeldeten Messwerte für HK D werden folgendermaßen zugeordnet. Andere
ausgewählte Kreise verwenden die entsprechenden Register der Bibliothek:

| Entität | Quelle bei HK D | Bedeutung |
| --- | --- | --- |
| Speichertemperatur | `hc_d_flow_temp` (1356) | Gemessene Speichertemperatur |
| Referenztemperatur | `hc_d_room_temp` (1370) | Gemessene Referenztemperatur |
| Temperaturdifferenz | Referenz minus Speicher | Differenz in K; 22,63 − 41,83 = −19,20 K |
| Status Differenztemperaturregelung | `hc_d_active_mode` (1501) | 255 bedeutet in diesem Kontext Standby; 0/1/2 behalten die dokumentierte Bedeutung Aus/Heizen/Kühlen |
| Heizkreispumpe | `pump_heating_circuitD` | Tatsächlicher Pumpenzustand, sofern die lokale Web-Ergänzung ihn liefert |

Die Temperaturdifferenz steht in jedem Funktionsprofil zur Verfügung.
Fehlende, nicht unterstützte oder ungültige Messwerte ergeben keine nutzbare
Differenz. Der Status ersetzt keine Pumpenmessung; aus der Differenz wird
kein Ladezustand abgeleitet.

**Umstellung:** Speicher- und Referenzsensor behalten ihre bisherigen Unique-IDs
und Entity-IDs (`hc_d_flow_temp` / `hc_d_room_temp`). Nur ihre Standardnamen
ändern sich; selbst vergebene Namen bleiben bestehen. Automationen mit diesen
IDs funktionieren weiter. Normale Heizkreis-Sollwerte, Heizkurve,
Heiz-/Kühlgrenzen, externe Raumtemperaturvorgaben, Climate-Entitäten,
Vorlaufabweichung und Web-Mischer-/Vorlaufsensoren werden für ausgewählte
Differenzkreise aus der Registry entfernt. Passe betroffene Dashboards und
Automationen an. Beim Abwählen entstehen normale Heizkreis-Entitäten erneut;
der Differenzsensor entfällt. Anpassungen entfernter Regler bleiben nicht erhalten.

**Entity-IDs:** Das Gerät des Kreises heißt `Heizkreis D` und trägt den Typ als
Modell (*Differential temperature control*), denn Home Assistant stellt jeder
neuen Entity-ID eines Geräts den Namens-Slug voran — ein Typ-Suffix im Namen
verdoppelte die Länge aller IDs. Entity-IDs, die registriert wurden, solange der
Gerätename noch mit `(Differenztemperaturgeregelt)` endete (0.20.1-b1…b4),
werden beim nächsten Start automatisch gekürzt:
`sensor.heizkreis_d_differenztemperaturgeregelt_temperaturdifferenz_hk_d`
wird zu `sensor.heizkreis_d_temperaturdifferenz_hk_d`. Passe Dashboards an, die
mit den langen Vorab-IDs erstellt wurden; selbst umbenannte Entity-IDs und kurz
vergebene IDs, die bereits einem anderen Objekt gehören, bleiben unangetastet.

**Unbestätigte Parameter:** Die API enthält keine bestätigten Register zur
Heizkreistyp-Erkennung oder für Hysterese, Schwellwert und Maximaltemperatur
dieses Typs. Der gemeldete Wert 60 °C bei `hc_d_setpoint_flow_constant` (1452)
belegt nicht dessen Bedeutung als Schwellwert. Diese Parameter werden daher
nicht unter vermuteten Namen angezeigt. Es kommen keine neuen Schreibzugriffe
hinzu. Die Zuordnung basiert auf dem Navigator-10-Bericht in #429 und muss
noch an der Anlage des Melders bestätigt werden.

Die iDM-Bedienungsanleitung `ba_de_812650` Rev 0 (Vorab-Fassung, S. 41 und 69)
nennt die reglerseitigen Einstellungen, die eine bestätigte Zuordnung abbilden
müsste — Schwellwert, Maximalwert und Hysterese der Differenzregelung —, und
führt die Heizsystemtypen in der Reihenfolge auf, die die Weberkennung annimmt.
Sie enthält keine Registeradressen; die Parameter werden deshalb weiterhin nicht
angeboten. Siehe [Konfiguration](Configuration#differenztemperaturgeregelte-heizkreise).


## Unabhängige Firmware-Beobachtungen

Unter **Neu konfigurieren → Firmware teilen und vergleichen** aktiviert ein eigener freiwilliger
Schalter den Sensor **Neueste gemeldete Firmware**, den Indikator **Neuere Firmware
gesichtet (unbestätigt)** und den Sensor **Firmware-Prüfstatus**. Er ist standardmäßig aus und
übernimmt keine Telemetrie-Einwilligung. Die Firmware-Abfrage funktioniert ohne
myIDM-ID und ohne Telemetrie. Telemetrie auszuschalten beendet eine separat
freigegebene Firmware-Abfrage nicht. Ausschalten der Firmware-Abfrage bricht
laufende Anfragen ab und entfernt die Sensoren samt Registry-Einträgen sofort. Ohne diese
Einwilligung gibt es keinen Kontakt zum Firmware-Katalog.

Übertragen werden ausschließlich Navigator-Familie, Regler-/Anlagenmodell und
installierte Firmware, nach bis zu 15 Minuten zufälliger Startverzögerung, danach alle sechs
Stunden zuzüglich bis zu 30 Minuten zufälliger Verzögerung. Eine geänderte installierte
Firmware wird stattdessen bei der nächsten Minutenprüfung verglichen, aber nie öfter als
alle 15 Minuten. Keine myIDM-ID,
Betriebszähler, Temperaturen, Zugangsdaten oder fremden HA-Daten. Es gibt keine
dauerhafte Firmware-Warteschlange; die Integration hält nur das aktuelle Ergebnis.
HA kann Sensorzustände gemäß deiner Recorder-/Backup-Konfiguration speichern. Der
Server verarbeitet die Abfrage vorübergehend und speichert keinen Anlagenbericht.
Die Verbindungs-IP ist technisch sichtbar; kurzlebige Ratenkennungen verfallen
nach spätestens zwei Stunden beim nächsten stündlichen Bereinigungslauf. Beide
Funktionen verlinken vor ihrem Zustimmungsschalter deutlich auf die vollständigen
Datenschutzhinweise.

Der Katalog kombiniert freigegebene Telemetrie-Beobachtungen, unabhängige
Firmware-Sichtungen und ausdrückliche Firmware-Metadaten privater Diagnose-ZIPs.
Navigator/Regler, bekanntes Anlagenmodell, Firmware-Präfix/Kanal und
Hauptreihe müssen passen. Fehlende Anlagenmodelle werden nur mit anderen Meldungen
ohne Typangabe innerhalb derselben bekannten Regler-/Firmware-Reihe verglichen.
Test- und stabile Kanäle bleiben getrennt; Buildnummern werden numerisch verglichen.
Unbekannte Zuordnung oder fehlende Meldungen liefern keine Versionsempfehlung.

Das ist keine offizielle IDM-Verfügbarkeit, Installationsberechtigung oder
Kompatibilitätsfreigabe. Eignungsprüfung und Installation bleiben bei IDM/Fachbetrieb.
Telemetrie hilft beim Aufbau des Katalogs, ist aber keine Voraussetzung für seine
Abfrage. Telemetrie verwendet weiterhin Hinweisfassung v3, die unabhängige
Firmware-Einwilligung `idm-firmware-v1`. Deren Zeitpunkt und Fassung werden nur
lokal gespeichert und nicht bei der Firmware-Abfrage übertragen.

[Datenschutz und Übertragung](Telemetry).

**Firmware-Prüfstatus** ist eine lokale Diagnose: `not_checked` bis zur ersten
Prüfung, danach `completed` oder `unavailable`, mit dem Antwortstatus des Katalogs
und den Prüfzeiten als Attribute. Eine fehlgeschlagene Prüfung lässt die letzte
Beobachtung stehen und wird nur mit HTTP-Status oder Ausnahmeart protokolliert.

Bei aktivierter Gerätehierarchie liegen die Firmware-Entitäten und der
**Telemetrie-Berichtsstatus** im Untergerät **Telemetrie** unter der Anlage; die
installierte Softwareversion bleibt in **Diagnose**. Ohne Hierarchie bleiben es
Diagnose-Entitäten am Anlagengerät. Unique-IDs und Entitätshistorie bleiben
erhalten. Eine passende neuere Beobachtung kann einen Reparaturhinweis auslösen;
die Bestätigung wird je Gerät/Version gespeichert.
Siehe [Aktivierung und Einordnung](Telemetry#firmware-orientierung).

## Verzeichnis der Entitätsschlüssel

Das Verzeichnis listet die Namensvorlagen der integrationsspezifischen Entitäten. `{circuit}` und `{source}` stehen für die jeweilige Instanz einer Vorlage. Suche hier nach Schlüssel oder Anzeigename. Quelle, Voraussetzungen und Bedeutung findest du in den Funktionsabschnitten oben. Modbus-Schlüssel stehen im [Registerkatalog](Modbus-Register).

<!-- BEGIN GENERATED ENTITY KEY INDEX -->
| Plattform | Schlüssel | Anzeigename |
| --- | --- | --- |
| `sensor` | `telemetry_latest_firmware` | Neueste gemeldete Firmware |
| `sensor` | `telemetry_report_status` | Telemetrie-Berichtsstatus |
| `sensor` | `firmware_check_status` | Firmware-Prüfstatus |
| `sensor` | `hc_storage_temp` | Speichertemperatur HK {circuit} |
| `sensor` | `hc_reference_temp` | Referenztemperatur HK {circuit} |
| `sensor` | `hc_temperature_difference` | Temperaturdifferenz HK {circuit} |
| `sensor` | `hc_differential_status` | Status Differenztemperaturregelung HK {circuit} |
| `sensor` | `ai_learning_status` | KI-Lernstatus |
| `sensor` | `ai_storage_used` | KI-Speicherverbrauch |
| `sensor` | `ai_coverage` | KI-Datenabdeckung |
| `sensor` | `ai_observed_cop` | KI-Beobachtungs-COP |
| `sensor` | `ai_report` | KI-Bericht (experimentell) |
| `sensor` | `advisor_status` | Advisor-Status |
| `sensor` | `advisor_recommendations` | Advisor-Empfehlungen |
| `sensor` | `advisor_confidence` | Advisor-Konfidenz |
| `sensor` | `bridge_link` | Bridge-Meldung |
| `sensor` | `bridge_phase` | LPC-Status |
| `sensor` | `bridge_requested` | Gemeldete Grenze |
| `sensor` | `bridge_owned` | Eigene Begrenzung |
| `sensor` | `bridge_actual` | Leistungsaufnahme |
| `sensor` | `bridge_lease` | Restlaufzeit |
| `sensor` | `bridge_heartbeat` | Heartbeat-Alter |
| `sensor` | `bridge_failsafe` | Rückfallbetrieb |
| `sensor` | `bridge_comparison` | Grenzwertvergleich |
| `sensor` | `bridge_last_command` | Letzter lokaler Befehl |
| `sensor` | `bridge_manual` | Eingriff |
| `sensor` | `bridge_restart` | Geschätzte Wiederanlaufsperre |
| `sensor` | `advisor_operation_reason` | Advisor-Anforderungsgrund |
| `sensor` | `advisor_health_score` | Advisor-Anlagenzustand |
| `sensor` | `advisor_efficiency_score` | Advisor-Effizienzwert |
| `sensor` | `advisor_expected_cop` | Advisor-Erwartungs-COP |
| `sensor` | `advisor_building_heat_loss` | Advisor-Gebäudewärmeverlust |
| `sensor` | `advisor_building_thermal_inertia` | Advisor-Thermische Trägheit |
| `sensor` | `advisor_optimal_flow_temp` | Advisor-Optimale Vorlauftemperatur |
| `sensor` | `advisor_heating_limit` | Advisor-Heizgrenze |
| `sensor` | `advisor_design_heat_load` | Advisor-Norm-Heizlast |
| `sensor` | `advisor_oversize_factor` | Advisor-Überdimensionierung |
| `sensor` | `advisor_curve_recommendation` | Advisor-Heizkurve {circuit} Empfehlung |
| `sensor` | `advisor_dhw_recommendation` | Advisor-Warmwasser-Empfehlung |
| `sensor` | `advisor_predicted_heat_demand` | Advisor-Wärmebedarf 24 h |
| `sensor` | `advisor_next_24h` | Advisor-24-Stunden-Plan |
| `sensor` | `advisor_changes` | Advisor-Veränderungen |
| `sensor` | `advisor_optimization_review` | Advisor-Optimierungsbewertung |
| `sensor` | `calculated_hp_temperature_delta` | Wärmepumpen-Spreizung |
| `sensor` | `calculated_heat_source_temperature_delta` | Wärmequellen-Spreizung |
| `sensor` | `calculated_dhw_setpoint_deviation` | Warmwasser-Abweichung Ist zu Soll |
| `sensor` | `calculated_cop` | Jahresarbeitszahl (COP, momentan) |
| `sensor` | `calculated_carnot_efficiency` | Carnot-Wirkungsgrad (Gütegrad) |
| `sensor` | `calculated_hc_flow_deviation` | Heizkreis {circuit} Vorlauf-Abweichung |
| `sensor` | `calculated_hc_heating_curve_preview` | Heizkreis {circuit} Heizkurven-Vorschau (-10 °C) |
| `sensor` | `calculated_hp_flow_deviation` | Wärmepumpen Vorlauf-Abweichung |
| `sensor` | `analysis_heat_pump_cycles_recorded` | Wärmepumpentakte erfasst |
| `sensor` | `analysis_heat_pump_cycles_today` | Wärmepumpentakte heute |
| `sensor` | `analysis_heat_pump_cycles_2h` | Wärmepumpentakte letzte 2 Stunden |
| `sensor` | `analysis_heat_pump_cycles_4h` | Wärmepumpentakte letzte 4 Stunden |
| `sensor` | `analysis_current_cycle_duration` | Aktuelle Taktlaufzeit |
| `sensor` | `analysis_average_cycle_duration` | Durchschnittliche Taktlaufzeit |
| `sensor` | `analysis_last_compressor_start` | Letzter Verdichterstart |
| `sensor` | `analysis_last_cycle_duration` | Letzte Taktlaufzeit |
| `sensor` | `analysis_defrost_starts_recorded` | Abtauvorgänge erfasst |
| `sensor` | `analysis_defrost_starts_today` | Abtauvorgänge heute |
| `sensor` | `analysis_last_defrost_start` | Letzter Abtaustart |
| `sensor` | `analysis_time_since_last_defrost` | Zeit seit letztem Abtaustart |
| `sensor` | `analysis_operating_share_heating` | Betriebsanteil Heizen |
| `sensor` | `analysis_operating_share_dhw` | Betriebsanteil Warmwasser |
| `sensor` | `analysis_operating_share_cooling` | Betriebsanteil Kühlen |
| `sensor` | `analysis_operating_share_defrost` | Betriebsanteil Abtauen |
| `sensor` | `analysis_cycles_yesterday` | Wärmepumpentakte gestern |
| `sensor` | `analysis_cycles_season` | Wärmepumpentakte Saison |
| `sensor` | `analysis_critical_runs_24h` | Kritische Verdichtertakte 24 h |
| `sensor` | `analysis_defrost_minutes_today` | Abtau-Minuten heute |
| `sensor` | `analysis_defrosts_yesterday` | Abtauungen gestern |
| `sensor` | `analysis_minutes_per_start_week` | Verdichterminuten pro Takt Woche |
| `sensor` | `analysis_minutes_per_start_month` | Verdichterminuten pro Takt Monat |
| `sensor` | `analysis_short_runs_today` | Kurze Verdichtertakte heute |
| `sensor` | `analysis_shortest_pause_today` | Kürzeste Verdichterpause heute |
| `sensor` | `health_score` | Anlagen-Gesundheitswert |
| `sensor` | `web_4way_valve_circuit1` | 4-Wege-Ventil Kreis 1 (Web) |
| `sensor` | `web_airsource_temperature` | Luftquellen Temperatur (Web) |
| `sensor` | `web_battery_voltage_central_unit` | Batteriespannung Zentraleinheit (Web) |
| `sensor` | `web_board_temperature` | Platinentemperatur (Web) |
| `sensor` | `web_cold_water_temperature` | Kaltwasser Temperatur (Web) |
| `sensor` | `web_condenser_pressure` | Kondensator Druck (Web) |
| `sensor` | `web_condenser_temperature` | Kondensator Temperatur (Web) |
| `sensor` | `web_controller_online_hours` | Regler-Onlinezeit (Web) |
| `sensor` | `web_controller_clock` | Regler-Uhrzeit (Web) |
| `sensor` | `web_last_success` | Letzte Web-Aktualisierung (Web) |
| `sensor` | `web_dhw_status_info` | Warmwasser Statusinfo (Web) |
| `sensor` | `web_diff_temp_buffer_temp` | Fühler Differenztemperaturregelung (B84, Web) |
| `sensor` | `web_diff_temp_pump_signal` | Pumpe Differenztemperaturregelung Signal (M88, Web) |
| `sensor` | `web_diff_temp_reference_temp` | Referenz Differenztemperaturregelung (Web) |
| `sensor` | `web_hgl_mixer_signal` | HGL-Mischer Steuersignal (M71, Web) |
| `sensor` | `web_valve_heating_cooling` | Ventil Heizen/Kühlen (Web) |
| `sensor` | `connection_mode` | Verbindungsmodus |
| `sensor` | `web_energyflow_grid` | Netzleistung (Web) |
| `sensor` | `web_energyflow_pv` | PV-Leistung (Web) |
| `sensor` | `web_heat_quantity_heating_today` | Wärmemenge Heizen heute (Web) |
| `sensor` | `web_heat_quantity_heating_total` | Wärmemenge Heizen gesamt (Web) |
| `sensor` | `web_heat_quantity_hotwater_today` | Wärmemenge Warmwasser heute (Web) |
| `sensor` | `web_heat_quantity_hotwater_total` | Wärmemenge Warmwasser gesamt (Web) |
| `sensor` | `web_current_electrical_power` | Aktuelle elektrische Leistung (Web) |
| `sensor` | `web_current_expected_power_cooling` | Momentane/prognostizierte Leistung Kühlen (Web) |
| `sensor` | `web_current_expected_power_heating` | Momentane/prognostizierte Leistung Heizen (Web) |
| `sensor` | `web_current_expected_power_hotwater` | Momentane/prognostizierte Leistung Warmwasser (Web) |
| `sensor` | `web_evaporation_temperature` | Verdampfungstemperatur (Web) |
| `sensor` | `web_evaporator_outlet_temperature` | Verdampfer Austrittstemperatur (Web) |
| `sensor` | `web_ext_switch_heating_cooling` | Externe Umschaltung Heizen/Kühlen (Web) |
| `sensor` | `web_flow_pump_output` | Durchflusspumpe Ausgang (Web) |
| `sensor` | `web_flow_pump_percentage` | Durchflusspumpe Signal (Web) |
| `sensor` | `web_flow_temp_hc` | Vorlauftemperatur HK {circuit} (Web) |
| `sensor` | `web_flow_temperature` | Vorlauftemperatur (Web) |
| `sensor` | `web_flowmeter` | Durchflussmesser (Web) |
| `sensor` | `web_demand_reason` | Anforderungsgrund (Web) |
| `sensor` | `web_heat_sink_intermediate_circuit_pump_signal` | Wärmesenke Zwischenkreispumpe Signal (Web) |
| `sensor` | `web_intermediate_flow_temperature` | Vorlauftemperatur Zwischenkreis (Web) |
| `sensor` | `web_intermediate_return_temperature` | Rücklauftemperatur Zwischenkreis (Web) |
| `sensor` | `web_heating_water_outlet_temperature` | Heizwasser Austrittstemperatur (Web) |
| `sensor` | `web_heatstore_temperature` | Wärmespeichertemperatur (Web) |
| `sensor` | `web_hotgas_temperature` | Heißgastemperatur (Web) |
| `sensor` | `web_hotwater_circulation_heat_quantity` | Wärmemenge Zirkulation (Web) |
| `sensor` | `web_hotwater_station_flowmeter` | Warmwasserstation Durchfluss (Web) |
| `sensor` | `web_hotwater_station_pump_percentage` | Warmwasserstation Pumpe (Web) |
| `sensor` | `web_hotwater_tapping_heat_quantity` | Wärmemenge Zapfung (Web) |
| `sensor` | `web_hp_power_consumption` | Wärmepumpen-Verbrauchsleistung (Web) |
| `sensor` | `web_hp_power_environment` | Wärmepumpen-Umgebungsleistung (Web) |
| `sensor` | `web_hotwater_temperature` | Warmwassertemperatur (Web) |
| `sensor` | `web_infosystem_notification_count` | Infosystem Meldungen Anzahl (Web) |
| `sensor` | `web_infosystem_notifications` | Infosystem Meldungen (Web) |
| `sensor` | `web_stat_runtime_total_heating` | Laufzeit Heizen, gesamt (Web 2.0) |
| `sensor` | `web_stat_runtime_total_cooling` | Laufzeit Kühlen, gesamt (Web 2.0) |
| `sensor` | `web_stat_runtime_total_hotwater` | Laufzeit Warmwasser, gesamt (Web 2.0) |
| `sensor` | `web_stat_runtime_total_defrost` | Laufzeit Abtauen, gesamt (Web 2.0) |
| `sensor` | `web_stat_genheat_total_heating` | Wärmemenge Heizen, gesamt (Web 2.0) |
| `sensor` | `web_stat_genheat_total_cooling` | Wärmemenge Kühlen, gesamt (Web 2.0) |
| `sensor` | `web_stat_genheat_total_hotwater` | Wärmemenge Warmwasser, gesamt (Web 2.0) |
| `sensor` | `web_stat_genheat_total_defrost` | Wärmemenge Abtauen, gesamt (Web 2.0) |
| `sensor` | `web_stat_elcons_total_heating` | Elektrische Energie Heizen, gesamt (Web 2.0) |
| `sensor` | `web_stat_elcons_total_cooling` | Elektrische Energie Kühlen, gesamt (Web 2.0) |
| `sensor` | `web_stat_elcons_total_hotwater` | Elektrische Energie Warmwasser, gesamt (Web 2.0) |
| `sensor` | `web_stat_elcons_total_defrost` | Elektrische Energie Abtauen, gesamt (Web 2.0) |
| `sensor` | `web_liquid_line_temperature` | Flüssigkeitsleitung Temperatur (Web) |
| `sensor` | `web_loading_temperature` | Ladetemperatur (Web) |
| `sensor` | `web_mixer_heating_circuit` | Mischer Heizkreis {circuit} (Web) |
| `sensor` | `web_myidm_id` | myIDM ID (Web) |
| `sensor` | `web_nav10_dhw_charge_on_temp` | Warmwasser-Einschalttemperatur (Web) |
| `sensor` | `web_nav10_dhw_charge_off_temp` | Warmwasser-Ausschalttemperatur (Web) |
| `sensor` | `web_nav10_hc_c_mode` | Heizkreis C Betriebsart (Code) (Web) |
| `sensor` | `web_nav10_hc_c_room_setpoint_heat_normal` | Heizkreis C Normal-Solltemperatur (Web) |
| `sensor` | `web_nav10_hc_c_room_setpoint_heat_eco` | Heizkreis C Eco-Solltemperatur (Web) |
| `sensor` | `web_nav20_dhw_charge_on_temp` | Warmwasser-Einschalttemperatur (Web) |
| `sensor` | `web_nav20_dhw_charge_off_temp` | Warmwasser-Ausschalttemperatur (Web) |
| `sensor` | `web_nav20_heat_source_inlet_temp` | Wärmequelle Eintrittstemperatur (Web) |
| `sensor` | `web_nav20_heat_source_outlet_temp` | Wärmequelle Austrittstemperatur (Web) |
| `sensor` | `web_nav20_solar_collector_temp` | Solarkollektortemperatur (Web) |
| `sensor` | `web_nav20_solar_return_temp` | Solarkollektor Rücklauftemperatur (Web) |
| `sensor` | `web_nav20_solar_charging_temp` | Solarladetemperatur (Web) |
| `sensor` | `web_nav20_solar_dhw_r2` | Solar Warmwassertemperatur R2 (Web) |
| `sensor` | `web_nav20_solar_buffer_r2` | Solar Puffertemperatur R2 (Web) |
| `sensor` | `web_nav20_solar_dhw_max` | Solar Warmwasser-Maximaltemperatur (Web) |
| `sensor` | `web_nav20_solar_buffer_max` | Solar Pufferspeicher-Maximaltemperatur (Web) |
| `sensor` | `web_nav20_solar_mode` | Solar Betriebsart (Code) (Web) |
| `sensor` | `web_nav20_solar_sensor_type` | Kollektorfühlertyp (Code) (Web) |
| `sensor` | `web_nav20_solar_defrost_minutes` | Solar Rückkühl- oder Abtauzeit (Web) |
| `sensor` | `web_nav20_solar_defrost_mode` | Solar Rückkühlen oder Abtauen (Code) (Web) |
| `sensor` | `web_nav20_groundwater_pump_output` | Grundwasserpumpe Ausgang M15 (Web) |
| `sensor` | `web_nav20_source_pump_output` | Wärmequellenpumpe Ausgang M16 (Web) |
| `sensor` | `web_nav20_dhw_setpoint` | Warmwasser-Solltemperatur (Web) |
| `sensor` | `web_nav20_hc_a_heat_normal_setpoint` | Heizkreis A Heiz-Solltemperatur Normal (Web) |
| `sensor` | `web_nav20_hc_a_heat_eco_setpoint` | Heizkreis A Heiz-Solltemperatur Eco (Web) |
| `sensor` | `web_nav20_dhw_boost_target` | Warmwasser-Boost-Solltemperatur (Web) |
| `sensor` | `web_nav20_hc_a_cooling_normal_setpoint` | Heizkreis A Kühl-Solltemperatur Normal (Web) |
| `sensor` | `web_nav20_hc_a_cooling_eco_setpoint` | Heizkreis A Kühl-Solltemperatur Eco (Web) |
| `sensor` | `web_navigator_version` | Navigator Version (Web) |
| `sensor` | `web_outside_air_temperature` | Außenlufttemperatur (Web) |
| `sensor` | `web_time_program_level_hc` | Zeitprogramm-Stufe Heizkreis {circuit} (Web) |
| `sensor` | `web_time_program_level_hot_water` | Zeitprogramm-Stufe Warmwasser (Web) |
| `sensor` | `web_time_program_level_circulation` | Zeitprogramm-Stufe Zirkulation (Web) |
| `sensor` | `web_time_program_level_grid_lock` | Zeitprogramm-Stufe EVU-Sperre (Web) |
| `sensor` | `web_return_temperature` | Rücklauftemperatur (Web) |
| `sensor` | `web_room_temperature_hc` | Raumtemperatur HK {circuit} (Web) |
| `sensor` | `web_runtime_cooling_hours` | Laufzeit Kühlen (Web) |
| `sensor` | `web_runtime_defrosting_hours` | Laufzeit Abtauen (Web) |
| `sensor` | `web_runtime_heating_hours` | Laufzeit Heizen (Web) |
| `sensor` | `web_runtime_hotwater_hours` | Laufzeit Warmwasser (Web) |
| `sensor` | `web_runtime_second_heat_generator_hours` | Laufzeit 2. Wärmeerzeuger (Web) |
| `sensor` | `web_runtime_stage_1_hours` | Laufzeit Stufe 1 (Web) |
| `sensor` | `web_software_version` | Software Version (Web) |
| `sensor` | `web_switch_cycles_second_heat_generator` | Schaltzyklen 2. Wärmeerzeuger (Web) |
| `sensor` | `web_switch_cycles_stage_1` | Schaltzyklen Stufe 1 (Web) |
| `sensor` | `web_valve_heating_hotwater` | Ventil Heizung/Warmwasser (Web) |
| `sensor` | `web_ventilator_direction_1` | Ventilator Richtung 1 (Web) |
| `sensor` | `web_ventilator_voltage` | Ventilator Spannung (Web) |
| `sensor` | `web_verdamper_pressure` | Verdampfer Druck (Web) |
| `sensor` | `web_water_temp_bottom` | Speichertemperatur unten (Web) |
| `sensor` | `web_water_temp_top` | Speichertemperatur oben (Web) |
| `sensor` | `web_weather_forecast` | Wettervorhersage (Web) |
| `number` | `web_dhw_setpoint` | Warmwasser-Solltemperatur (Web) |
| `number` | `web_hc_room_setpoint` | Heizkreis {circuit} Raumsolltemperatur (Web) |
| `climate` | `web_hc_climate` | Heizkreis {circuit} (Web) |
| `water_heater` | `web_water_heater` | Warmwasser (Web) |
| `select` | `web_hc_mode` | Heizkreis {circuit} Betriebsart (Web) |
| `switch` | `room_temp_forwarding_active` | Raumtemperatur-Weiterleitung |
| `switch` | `room_temp_source` | Raumtemperatur-Quelle {circuit} {source} |
| `button` | `connection_reload` | Verbindung neu laden |
| `button` | `bridge_revoke` | Steuerzugang der Bridge sperren |
| `button` | `knx_resend_values` | KNX-Werte erneut senden |
| `button` | `dhw_priority_charge` | Vorrangladung anfordern |
| `button` | `ai_report_daily` | KI-Tagesbericht (experimentell) |
| `button` | `ai_report_weekly` | KI-Wochenbericht (experimentell) |
| `button` | `ai_report_health` | KI-Zustand erklären (experimentell) |
| `button` | `ai_report_efficiency` | KI-Effizienz erklären (experimentell) |
| `button` | `ai_report_daily_read` | KI-Tagesbericht lesen (experimentell) |
| `button` | `ai_report_weekly_read` | KI-Wochenbericht lesen (experimentell) |
| `button` | `ai_report_health_read` | KI-Zustandsbericht lesen (experimentell) |
| `button` | `ai_report_efficiency_read` | KI-Effizienzbericht lesen (experimentell) |
| `conversation` | `assist_agent` | Assistent |
| `binary_sensor` | `firmware_update_observed` | Neuere Firmware gesichtet (unbestätigt) |
| `binary_sensor` | `write_protection_active` | Anlagenschreibschutz |
| `binary_sensor` | `analysis_last_cycle_short` | Letzter Verdichtertakt zu kurz |
| `binary_sensor` | `analysis_conspicuous_cycling` | Auffälliges Takten |
| `binary_sensor` | `advisor_optimization_available` | Advisor-Optimierung verfügbar |
| `binary_sensor` | `advisor_anomaly_detected` | Advisor-Anomalie erkannt |
| `binary_sensor` | `calculated_pv_surplus_operation` | PV-Überschussbetrieb |
| `binary_sensor` | `web_demand_reason_pv` | PV-Anforderungsgrund (Web) |
| `binary_sensor` | `web_dhw_circulation_active` | Warmwasser-Zirkulation (Web) |
| `binary_sensor` | `web_diff_temp_pump_active` | Pumpe Differenztemperaturregelung (Web) |
| `binary_sensor` | `web_compressor_1` | Verdichter 1 (Web) |
| `binary_sensor` | `web_compressor_heating` | Verdichterheizung (Web) |
| `binary_sensor` | `web_dewpoint_humidity_alarm` | Taupunkt-Feuchtealarm (Web) |
| `binary_sensor` | `web_ew_evu_lock_contact` | EVU-Sperrkontakt (Web) |
| `binary_sensor` | `web_ext_hotwater_signal` | Externe Warmwasseranforderung (Web) |
| `binary_sensor` | `web_external_request` | Externe Anforderung (Web) |
| `binary_sensor` | `web_failure_eheating` | Störung E-Heizung (Web) |
| `binary_sensor` | `web_flow_pump_on` | Durchflusspumpe (Web) |
| `binary_sensor` | `web_heat_generator_2nd` | Zweiter Wärmeerzeuger (Web) |
| `binary_sensor` | `web_heat_generator_2nd_3rd` | Zweiter oder dritter Wärmeerzeuger (Web) |
| `binary_sensor` | `web_high_pressure_error` | Hochdruckstörung (Web) |
| `binary_sensor` | `web_hp_heating_rod` | Heizstab (Web) |
| `binary_sensor` | `web_ion_active` | iON-Optimierung aktiv (Web) |
| `binary_sensor` | `web_hotwater_circulation_pump` | Warmwasser-Zirkulationspumpe (Web) |
| `binary_sensor` | `web_hotwater_station_flow_switch` | Warmwasserstation Strömungsschalter (Web) |
| `binary_sensor` | `web_siphon_heating` | Siphonheizung (Web) |
| `binary_sensor` | `web_pump_heating_circuit` | Pumpe Heizkreis {circuit} (Web) |
| `calendar` | `web_time_program_calendar_hc` | Zeitprogramm Heizkreis {circuit} (Web) |
| `calendar` | `web_time_program_calendar_hot_water` | Zeitprogramm Warmwasser (Web) |
| `calendar` | `web_time_program_calendar_circulation` | Zeitprogramm Zirkulation (Web) |
| `calendar` | `web_time_program_calendar_grid_lock` | Zeitprogramm EVU-Sperre (Web) |
<!-- END GENERATED ENTITY KEY INDEX -->

# Konfiguration

**[Video und bebilderte Anleitung](Configuration-Walkthrough)** · Sieh dir den Rundgang in 1:48 Minuten an oder öffne die 44 Screenshots mit allen aufklappbaren Abschnitten.

## Verbindungsparameter

| Parameter | Beschreibung | Standard |
|-----------|-------------|---------|
| **Host (IP)** | IP-Adresse des IDM Navigator | - (erforderlich) |
| **Port** | Modbus-TCP-Port | 502 |
| **Slave-ID** | Modbus-Slave-ID | 1 |
| **Name** | Name der Integration (zur Unterscheidung mehrerer Instanzen) | IDM Navigator |
| **Lokaler Web-PIN** | Optionaler PIN für lokale Daten des Navigator-Web-Supplements | leer |

Lass den Web-PIN leer, wenn du die Integration nur per Modbus betreiben
möchtest. Modbus bleibt der Basispfad und funktioniert ohne PIN. Wenn du einen
PIN angibst, kann der Einrichtungsfluss zusätzlich einen eingeschränkten
Fallback im reinen Web-Betrieb anbieten, wenn Modbus nicht verfügbar ist.

Der lokale Modbus-Transport verwendet `modbus-connection` mit tmodbus.
Einträge nutzen die gemeinsame Verbindung von Home Assistant, wenn deren
Unit-API verfügbar ist. Ein fehlgeschlagener Anspruch fällt auf einen eigenen
Socket zurück. Siehe [Verbindungsdiagnose](#versionspaarung-von-integration-und-api).

## Optionen

Öffne **Konfigurieren** oder **Neu konfigurieren → Funktionen**. Das Menü zeigt den Status von Schreibschutz, Webzugriff und KI. Wähle einen Bereich und speichere das Formular. Weitere Einstellungen kannst du abschnittsweise aufklappen.

- **Anlage & Sicherheit** enthält Schreibschutz, Heizkreise, Abfrageintervall und Web-Zeitprogramme. Lass Heizkreis A ausgewählt. Der Kalender hat einen eigenen Schalter.
- **Energie, PV & Tarife** bündelt Tarif, Prognose, Saisonstart sowie Brennstoff, Preis und Wirkungsgrad der Referenzheizung. Für automatisches Warmwasser und Leistungsweiterleitung öffnest du die jeweiligen Abschnitte.
- **Sensoren & Weiterleitungen** enthält Raumquellen, Korrekturwerte, Saisonfenster, Luftfeuchte, Speichersensoren und KNX.
- **Berater & KI** umfasst Prognosen, Raumquellen, KI, Anlagenzustand und die Beobachtung im Smart Energy Optimizer. Einwilligung und Budget findest du beim Anbieter. Ein leeres Schlüsselfeld behält den gespeicherten Wert. Mit `-` löschst du ihn auch bei deaktivierter KI.
- **Externe Schnittstellen** verwaltet Lese- und Steuerschlüssel für EEBUS getrennt. Wähle unter **Zugriff widerrufen** die zu entfernenden Schlüssel aus.

Adresse und PIN änderst du unter **Neu konfigurieren → Verbindung**. Die Verbindungsdiagnose lässt die Einstellungen unverändert.

Wenn Beta-Funktionen neu aktiviert werden, erscheint vor dem Speichern eine
zusätzliche Bestätigungsseite. Sie ist getrennt von der Bestätigung der
alleinigen Steuerung, die der automatische Warmwasser-Manager und der
Komfortzeitplan verlangen.

### Differenztemperaturgeregelte Heizkreise

In der aktuellen stabilen Integration verfügbar; die unten beschriebenen Hardware-Grenzen gelten weiterhin.

Wenn das Heizsystem eines Kreises im Navigator bereits auf
**Differenztemperaturgeregelt** steht, kann Home Assistant Speicher- und
Referenztemperatur, ihre vorzeichenbehaftete Differenz und den Kreisstatus
anzeigen. Das ist beispielsweise für einen Holzofenkreis mit Speicher sinnvoll.

1. Öffne **Konfigurieren → Anlage & Sicherheit**.
2. Lass den Kreis unter **Heizkreise** ausgewählt und wähle ihn zusätzlich unter
   **Differenztemperaturgeregelte Heizkreise**. Im erweiterten Optionsformular
   steht dieselbe Auswahl neben den installierten Heizkreisen.
3. Speichere und warte auf das Neuladen. Vergleiche Speicher- und
   Referenztemperatur mit deinem Regler. Die Differenz ist **Referenz minus
   Speicher**, angegeben in K.

Die Auswahl ist standardmäßig leer und funktioniert in beiden Funktionsprofilen.
Mit konfiguriertem Web-PIN an einem Navigator 10 werden Differenzkreise
**automatisch erkannt**: jeder Web-Poll wertet den `system/overview`-Frame
des Reglers aus, der auf der reinen Endanwender-Ebene jeden Heizkreis mit
seiner Regelart auflistet. Die manuelle Auswahl bleibt maßgeblich — sie deckt
Anlagen ohne Web-Supplement ab und überschreibt die Erkennung. Die Auswahl
ändert die Darstellung in Home Assistant, nicht das Heizsystem am Regler, und
ist vom internen Differenzregelungsmodul des Navigators getrennt.

Normale Heizungsregler und Climate-Entitäten entfallen für ausgewählte Kreise.
Prüfe vor dem Speichern darauf zugreifende Dashboards und Automationen. Die
beiden Temperatursensoren behalten ihre Entity-IDs. Zurückschalten stellt normale
Regler wieder her; Anpassungen entfernter Regler bleiben dabei nicht erhalten.
Hysterese, Schwellen und Maximaltemperatur werden wegen unbestätigter Register
nicht angeboten. Die Nachprüfung für 0.21.1 fand weder im API-Katalog noch
in der verfügbaren Modbus-Tabelle eine bestätigte Parameterzuordnung.
Insbesondere ist `hc_d_setpoint_flow_constant` als Sollwert eines Konstantkreises
dokumentiert; ein gleicher Messwert beweist keine Zuordnung zum Differenzschwellwert.
Die Zuordnung basiert auf dem Navigator-10-Bericht in Issue
#429 und muss noch auf Hardware mit Differenzregelung bestätigt werden.
Siehe [Entitäten, Statuswerte und Migration](Entities#differenztemperaturgeregelte-heizkreise).

Die iDM-Bedienungsanleitung `ba_de_812650` Rev 0 (Vorab-Fassung, S. 41 und 69)
nennt die reglerseitigen Einstellungen, die eine bestätigte Zuordnung abbilden
müsste: für einen Kreis mit der Einstellung *Differenztemperaturgeregelt* einen
Schwellwert, einen Maximalwert und eine Hysterese — als *DeltaT Regelung
Schwellwert*, *Maximalwert* und *Hysterese* für die interne Regelung, die die
Pumpe per PWM- oder 0–10-V-Signal ansteuert, und dieselben drei Größen für
einen Kreis, dessen Pumpe mit 230 V ein- und ausgeschaltet wird. Die Anleitung
führt die Heizsystemtypen als *Ungeregelt*, *Geregelt*, *Konstant* und
*Differenztemperaturgeregelt* auf — in der Reihenfolge, die die automatische
Erkennung annimmt —, aber keine Registeradressen; deshalb wird weiterhin nichts
davon angeboten.

### Funktionsprofil

Das **Funktionsprofil** steuert optionale IDM-spezifische Entitäten:

| Profil | Aktivierte Funktionalität |
|---------|-----------------------|
| `iDM Smart Energy & Comfort` | Berechnete COP- und Abweichungssensoren, Verdichter-Zyklusanalyse, persistente Energie-, COP- und Kostenstatistiken, Kurzzyklus-Erkennung und Warmwasser-Boost-Steuerungen; optionale Health- und Komfortfunktionen |
| `Vanilla` | Zentrale IDM-Register-Entitäten, Klima-Steuerungen, Warmwasserbereiter, Diagnose und konfigurierte Webdaten |

Nach der Erkennung ist bei neuen Anlagen **Standard** (Vanilla) vorausgewählt.
Beide Profile erlauben lokales Lesen und Steuern. Für reinen Lesebetrieb
aktiviere den Anlagenschreibschutz. **Erweitert** (Smart) ergänzt den lokalen
Predictive Advisor und die Analysen nach Bestätigung des Beta-Hinweises.
KI-Berichte, Telemetrie und Flottenvergleich bleiben bei der Installation aus.
Bestehende Anlagen behalten ihr Profil. Ein späterer Profilwechsel lädt den
Eintrag neu und kann optionale Entitäten entfernen oder neu erstellen.
Die IDs der Kernentitäten bleiben erhalten.

Das Profil schreibt von sich aus keine Energiewerte und verändert die Heizkurve
nicht. Externe PV-, Batterie-, Raumtemperatur-, Feuchtigkeits- und
Speicher-Weiterleitung bleiben separate Opt-in-Funktionen und sind in ihren
eigenen Abschnitten dokumentiert.

Smart stellt außerdem persistente Energie-, COP-, Kosten-, CO₂- und optionale
PV-Eigenverbrauchs-Statistiken bereit, wenn die benötigten Leistungsregister
verfügbar sind. Strompreis und CO₂-Faktor werden lokal in den Optionen
konfiguriert; sie werden von keinem externen Dienst abgerufen. Zwei weitere
Optionen formen die Zeitraumwerte: **Beginn der Heizsaison**
(`season_start_month`, 1–12, Standard Oktober) legt den Monat fest, in dem die
zwölfmonatige Heizsaison beginnt, und **Mindestenergie pro Zeitraum**
(`energy_min_period_kwh`, 0–10 kWh, Standard 0,5) verbirgt die Heute-,
Monats-, Gestern- und Saison-Arbeitszahlen, bis der Zeitraum mindestens so
viel Strom integriert hat. Was die Werte umfassen, steht unter
[Smart Energy & Comfort](Smart-Energy-and-Comfort#zeitraume-standby-und-heizstab).

Drei weitere Optionen konfigurieren die **Referenz-Heizungsschätzung** — was
eine Gas- oder Ölheizung über dieselbe Saison gekostet hätte.
**Referenz-Heizung Brennstoff** (`reference_heater_fuel`, Aus / Gas / Öl;
„Aus“ hält den Vergleich aus), **Brennstoffpreis** (`reference_heater_price`,
0–5, EUR je kWh bei Gas bzw. je Liter bei Öl, Standard 0) und
**Kesselwirkungsgrad** (`reference_heater_efficiency`, 50–110 %, Standard 90).
Das Ergebnis ist eine Schätzung aus der Saisonwärme, dem Preis und dem
Wirkungsgrad — nie eine Messung; siehe
[Smart Energy & Comfort](Smart-Energy-and-Comfort#referenz-heizungsschatzung).

Zwei erweiterte Advisor-Optionen speisen die rein lesenden Auswertungen des
[Predictive Advisor](Predictive-Advisor#heizgrenze-norm-heizlast-uberdimensionierung-und-die-cop-kurve):
**Norm-Außentemperatur** (`advisor_design_outdoor_temp`, −30..10 °C, Standard
−12 °C, der Auslegungspunkt der örtlichen Heizlast-Norm) und
**Nenn-Heizleistung** (`advisor_rated_power_kw`, 0–50 kW, Standard 0 — der
Überdimensionierungsfaktor bleibt aus).

Wenn die **Gerätehierarchie** aktiviert ist, werden optionale Entitäten in
eigenen logischen Gruppen geführt: **iDM Analytics**, **iDM Health Monitor**
und **iDM Comfort**. Bestehende Regler-, Heizkreis-, Warmwasser- und
Web-Entitäten bleiben in ihren bisherigen Gruppen und behalten ihre
Entitäts-IDs.

### Zuordnung und Weiterleitung externer Leistung

Bei ModBridge oder einem anderen Modbus-Proxy müssen Modbus-Host und -Port dessen
Listener benennen; der Web-Host bleibt der tatsächliche Navigator. Beispielsweise
kann `192.0.2.10:5020` auf einen Navigator unter `192.0.2.20:502` weiterleiten,
während das Web-Supplement `192.0.2.20` verwendet. Ein Port wie 5020 ist nicht
grundsätzlich falsch; maßgeblich ist die konfigurierte Proxy-Route. Bei
Verbindungsfehlern sind diese Route und deren Verfügbarkeit zu prüfen, nicht die
Registerfreigabe. Die Schreibwarnung verschwindet nach einem erfolgreichen
Schreibvorgang auf ihr Register. Erfolg auf einem anderen Register entfernt sie nicht.

Bestehende externe Leistungsquellen können wieder geleert werden. Entferne die
Auswahl und speichere, um die automatische Weiterleitung dieses Registers zu
stoppen; andere ausgewählte Quellen bleiben erhalten. Das Entfernen von Batterie-
SOC entfernt auch die optionale SOC-Bedingung im HA-Energiemanager. Es wird kein
Ersatzwert ins Register geschrieben. SOC mit Nachkommastellen wird akzeptiert
und für den ganzzahligen GLT-Eingang gerundet.

Die übrigen Entitätsauswahlen in den Optionen verhalten sich jetzt genauso
([#489](https://github.com/Xerolux/idm-heatpump-hass/issues/489)): Eine
gespeicherte Auswahl wird als Vorschlag angeboten, und wer die Auswahlliste
leert und speichert, entfernt die Quelle, statt sie wiederherzustellen. Das
betrifft die Raumtemperatur-Quellen je Heizkreis, die Luftfeuchte-Quelle, die
Speichertemperatur-Quellen, die Raumquellen des Advisors, die Wetter-Entität,
den Strompreis-Sensor, den PV-Prognose-Sensor, die KI-Task-Entität und die
Prognosequellen der Bridge und des Optimierers. Eine nicht gesetzte
Leistungsquelle bietet in ihrer Auswahlliste nichts an. In 0.44.0 bis 0.44.3
bot sie stattdessen einen leeren Vorschlag an, und das Speichern des
Energie-Bereichs scheiterte dann mit einer Entitäts-Prüfmeldung, wann immer
eine Leistungsquelle nicht gesetzt war.

Die Kategorie **Externe Leistungsweiterleitung** ordnet bestehende
Home-Assistant-Sensoren PV-Überschuss, PV-Produktion, Hausverbrauch, Batterie
Laden/Entladen, Batterie-SOC und Heizstab-Leistung zu. Der
Weiterleitungsschalter ist standardmäßig aus. Wenn aktiviert, werden gültige
Werte bei Änderungen der Quelle und mit einer nominellen zyklischen
Auffrischung alle drei Sekunden in die entsprechenden IDM-GLT-Register
geschrieben, auch bei unveränderten Werten. Diese Auffrischung hat Vorrang vor
dem einstellbaren Intervall von 30–3600 Sekunden (Standard: 60 Sekunden). Die
tatsächlichen Abschlusszeiten hängen von Verbindungslast und Schreibsperrzeiten ab.

Leistungssensoren müssen W, kW oder MW liefern; die Weiterleitung rechnet in kW
um. Der Batterie-SOC muss ein endlicher Prozentsatz von 0 bis 100 sein; Nachkommastellen werden für GLT gerundet. Das
Batterievorzeichen kann beibehalten oder invertiert werden, um zur Konvention
der Quelle zu passen. Ungültige oder außerhalb des Bereichs liegende Werte
werden übersprungen; eine nicht verfügbare Quelle schreibt keinen Ersatzwert
Null. Leere Felder lassen ihre Register unangetastet. Sorge dafür, dass nicht
gleichzeitig ein anderer Energiemanager dasselbe Register beschreibt.

Wenn eine Batterie genutzt wird, zusätzlich Batterie Laden/Entladen zuordnen,
damit Register 84 zusammen mit dem Batterie-SOC (Register 86) geschrieben
wird. Der IDM-Support hat diese Anforderung bestätigt; nur den SOC zu
schreiben reicht nicht
([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)).

Die gespeicherte Zuordnung versorgt auch die optionale PV-Schätzung und den
automatischen Warmwasser-Manager. Sie können eine bestehende Zuordnung lesen,
während die Weiterleitung aus ist. Lege die Quellen unter **Energie, PV & Tarife → Externe Leistungsweiterleitung** fest. Siehe
[Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#automatische-externe-leistungsweiterleitung-von-home-assistant)
zur Vorbereitung des Reglers und zu den Feldzuordnungen.
Für einen SolarEdge-Wechselrichter mit Batterie und weitere Wechselrichter siehe
[GLT-Anleitung und Template-Generator](Smart-Energy-and-Comfort#solaredge-mit-batterie-und-mehreren-wechselrichtern-uber-glt).

### Optionaler Workaround für PV-Meldung 20300 bei Nullleistung

Einige Navigator-Regler melden nachts oder bei wenig Licht **20300:
Photovoltaik nicht verbunden**, obwohl gültige Nullwerte wiederholt erfolgreich
über GLT geschrieben werden. Eine kontrollierte Versuchsreihe vom 10.11.2026 an
einem Navigator 10 mit Firmware `T_NAV10_20.24-1580-g02a20b66f` hat den
Mechanismus geklärt: Der Regler bemängelt einen **eingefrorenen**
pv_production-Wert — nach rund zehn Minuten ohne Register*änderung* erscheint
Meldung 20300, unabhängig vom Pegel (statisch 10 W, 20 W und 50 W latchten
alle), während **jede Wertänderung — hoch oder runter, 10 W oder 50 W — sie
in Sekunden löscht**. Es gibt keinen Watt-Schwellwert; eine konstante
Ersatzleistung beliebiger Größe hält die Meldung daher nicht fern.

Aktiviere unter **Energie, PV & Tarife → Externe Leistungsweiterleitung** bei Bedarf den **PV-Nullleistungs-Workaround**. Er ist standardmäßig aus.

Ist der Workaround aktiv, wird eine gültige PV-Produktionsquelle, die auf die
10-W-Auflösung des Registers rundet — alles unter 5 W, positiv wie ein
Dämmerungswert von 3 W oder negativ wie ein kleiner Standby-Wert des
Wechselrichters —, als **alternierender 10/20-W-Herzschlag** übertragen: Der
Ersatzwert wechselt jede Minute, damit das Register nie lange genug einfriert,
um die Meldung auszulösen (die längste ohne Latch verifizierte eingefrorene
Spanne beträgt 127 Sekunden). Sobald die Quelle 5 W oder mehr meldet, werden
wieder die Live-Werte mit der üblichen GLT-Rundung übertragen. Nicht
verfügbare, ungültige oder nicht zugeordnete Quellen werden nicht ersetzt.
PV-Überschuss, Batteriewerte, Hausverbrauchsberechnung und der ursprüngliche
HA-Quellsensor bleiben unverändert; der Herzschlag erzeugt kein künstliches
Überschusssignal. Die Steuerung und ihre PV-Anzeigen beziehungsweise
Statistiken sehen nachts eine künstliche Produktion von im Mittel 15 W.
Verdeck damit keine echten Kommunikationsausfälle. Ausschalten stellt die
normale Nullwertübertragung wieder her; die Controller-Firmware wird nicht
verändert.

### Optionaler PV-Energiemanager

Die Option **Automatisches Warmwasser-Laden mit PV-Überschuss** ist
standardmäßig aus. Sie startet nur den bestehenden sicheren Warmwasser-Boost,
wenn der ausgewählte PV-Überschuss verfügbar ist. Sie setzt die Zuordnung der
externen Leistungsquellen und die ausdrückliche Bestätigung voraus, dass Home
Assistant der einzige Warmwasser-Regler ist. Das ist eine Erklärung der
alleinigen Steuerung, keine automatische Erkennung von Smartfox, openWB oder
einem anderen Regler. Deaktiviere konkurrierende Warmwasser-Steuerung, bevor
du sie bestätigst.

Fehlende, nicht verfügbare oder ungültige Quellwerte führen zum sicheren
Abschalten (fail closed). Der Manager schreibt keine GLT-Energiregister und
verändert weder das normale Heizen noch die Heizkurve oder den Heizstab.
Tarif-, Wetter- und Heiz-Vorsteuerungen werden durch diese Option nicht
aktiviert. Ein ausgewählter Tarifsensor verändert nur die Kostenrechnung; eine
automatische preisbasierte Heizsteuerung ist nicht implementiert. Siehe
[Smart Energy & Comfort](Smart-Energy-and-Comfort#optionale-pv-uberschuss-warmwasser-automation)
zu Quellenrangfolge, Standardwerten und dem Verhalten eines bereits laufenden
Boosts.

### Optionaler Komfortzeitplan und Berater

Der Komfortzeitplan ist standardmäßig deaktiviert und erfordert die
ausdrückliche Bestätigung, dass nur ein einziger Regler aktiv ist. Er schreibt
nur das Raumtemperatur-Soll des ausgewählten Heizkreises innerhalb des
konfigurierten Tagesfensters und stellt danach den vorherigen Sollwert wieder
her, wenn der aktuelle Wert noch dem geplanten Sollwert entspricht. Eine
manuelle Änderung, die während eines aktiven Zeitplans erfolgt, bleibt
unangetastet. Der erweiterte Modus bietet bis zu 16 Tagesfenster über alle
konfigurierten Heizkreise hinweg, auch über Nacht, in der in Home Assistant
konfigurierten Zeitzone. Siehe
[Zeitplan-Beispiele](Smart-Energy-and-Comfort#komfort-zeitplan-und-schreibgeschutzte-berater).

Der Heizkurven-Assistent und der Wetter-Vorheiz-Berater sind schreibgeschützt.
Sie veröffentlichen Empfehlungen, ohne ein IDM-Register zu verändern. Der
Wetterberater erfordert eine ausgewählte Home-Assistant-`weather`-Entität.
Alle Komfort-Entitäten erscheinen unter **iDM Comfort**, wenn die
Gerätehierarchie aktiviert ist.

### Optionaler iDM Health Monitor

Der **iDM Health Monitor** ist standardmäßig deaktiviert und fügt
schreibgeschützte Diagnose-Entitäten hinzu. Er prüft Kommunikationsfehler,
die Verdichter-Startfrequenz, einen aktuell niedrigen COP, die
Warmwasser-Temperaturabweichung und unplausible Temperaturwerte. Der Sensor
`iDM health report` zeigt `ok` oder `problem` und listet aktive Prüfungen in
seinen Attributen auf. Er verändert keine Wärmepumpen-Einstellung.

### Taktfiguren und auffälliges Takten

Sobald das Smart-Profil aktiv ist, zeichnet die Taktanalyse abgeschlossene
Verdichtertakte (35 Tage, bis zu 2 000), je einen Startzähler pro lokalem
Monat (25 Monate) und die Abtausekunden jedes lokalen Tags (35 Tage) auf.
Neben der bekannten Grenze für kurze Takte (`short_cycle_minutes`, Standard
15, Bereich 5–60 Minuten) entscheiden drei Grenzen, wann der **Auffälliges
Takten**-Problembinärsensor einschaltet:

| Option | Beschreibung | Standard |
|--------|-------------|----------|
| `cycling_starts_per_hour` | Mehr Verdichterstarts innerhalb einer laufenden Stunde als dieser Wert gelten als auffälliges Takten | 3 (1–12) |
| `cycling_critical_run_minutes` | Ein kürzerer Verdichtertakt gilt als kritisch; ein kritischer Takt in 24 Stunden gilt als auffälliges Takten | 6 (1–30) |
| `cycling_starts_per_day` | Mehr Verdichterstarts innerhalb von 24 Stunden als dieser Wert gelten als auffälliges Takten; 0 schaltet diese Grenze ab | 0 (aus; 0–100 in Fünferschritten) |
| `legionella_temperature` | Temperaturschwelle des oberen Speicherfühlers zur Beobachtung, keine Trinkwasserhygieneprüfung (ab 0.48.0-b1) | 60 (45–75 °C) |
| `legionella_hold_minutes` | Summierte Minuten pro Tag an oder über der Schwelle, keine durchgehende Haltezeit (ab 0.48.0-b1) | 10 (1–120) |
| `maintenance_interval_hours` | Betriebsstunden nach bestätigter Referenz; Überwachung mit `reset_maintenance` starten; 0 schaltet ihn aus (ab 0.48.0-b1) | 0 (aus; 0–50.000 in Schritten von 100) |

Die Taktgrenzen findest du unter **Berater & KI → Anlagenzustand & Taktung**. Die Kennzahlen sind unter
[Taktfiguren und auffälliges Takten](Smart-Energy-and-Comfort#taktfiguren-und-auffalliges-takten)
beschrieben.

### Predictive Advisor

Der **Predictive Advisor** ist eine strikt schreibgeschützte Analyse- und
Empfehlungsebene und mit dem Smart-Profil standardmäßig aktiviert. Er
erklärt, warum die Wärmepumpe läuft, erkennt Anomalien gegen die eigenen
Baselines der Anlage, bewertet Zustand und Effizienz, lernt eine COP-Karte
und ein Gebäudemodell und empfiehlt Heizkurven-Schritte, Warmwasser-Fenster
und einen 24-Stunden-Plan. Details: [Predictive Advisor](Predictive-Advisor).

| Option | Beschreibung | Standard |
|--------|-------------|----------|
| Predictive Advisor aktivieren | Schreibgeschützte Analyse und Empfehlungen; beim Deaktivieren werden alle zugehörigen Entitäten entfernt | an (mit Smart-Profil) |
| PV-Prognose-Sensor für den Predictive Advisor | Optionaler Sensor mit stündlicher PV-Prognose (PVForecast- oder Solcast-Attribute); Grundlage für PV-basierte Warmwasser-Fenster | aus |
| Dynamischer Strompreis-Sensor | Bestehende Option; liefert auch zukünftige Stundenpreise für die Wärmekosten-Optimierung | aus |

Der Advisor arbeitet vollständig lokal und deterministisch — ohne KI, Cloud
oder LLM. Der Strompreis-Sensor und die Wetter-Entität werden zusätzlich von
den Energie-Statistiken bzw. dem Wetter-Hinweis genutzt.

### Abfrageintervall

Das Abfrageintervall legt fest, wie oft Register abgefragt werden.

| Wert | Empfehlung |
|-------|---------------|
| 10 Sekunden | Für aktives Monitoring (Standard) |
| 30 Sekunden | Ausgewogen |
| 60 Sekunden | Für ruhigere Systeme |

### Anlagenschreibschutz

**Anlagenschreibschutz** (Option *Anlagenschreibschutz*, standardmäßig aus)
macht diese Integration zum Beobachter. Ist er eingeschaltet, lehnt die
Integration jeden Schreibzugriff auf die Wärmepumpe ab:

- Steuer-Entitäten (Zahlen, Auswahlen, Schalter, Klima- und
  Warmwasser-Sollwerte, Aktionsknöpfe) lehnen mit der übersetzten Meldung ab
  (*Der Anlagenschreibschutz ist eingeschaltet; diese Integration schreibt
  nicht in die Wärmepumpe.*).
- Die Dienste `write_register`, `set_system_mode`, `set_external_climate`,
  `set_external_power`, `start_dhw_boost`, `set_controller_clock` und
  `acknowledge_errors` lehnen ebenso ab, bevor überhaupt ein Transportaufruf
  entsteht.
- Die automatischen Weitergaben (Raumtemperatur, Feuchte,
  Speichertemperatur, externe Leistung), die Komfortzeitpläne, der
  PV-Energiemanager und der KNX-Empfangspfad werden nicht gestartet.
  Nur-Lese-Teile funktionieren weiter: Die KNX-Bridge stellt
  Registerwerte weiter auf den Bus, und die Laufzeit-Schalter der Weitergabe
  zeigen ihren gesicherten Zustand.
- Web-only-Steuerungen (Modus-Auswahl, Warmwasser-Sollwert, Quittierung,
  Heizkreis-Sollwerte) lehnen wie die Modbus-Wege ab.
- Die experimentelle Bridge-Steuerung kann bei eingeschaltetem Schutz keine
  neue Leistungsgrenze leasen; eine früher verleaste Grenze wird trotzdem
  freigegeben.

Wiederherstellungen bleiben erlaubt: Eine Warmwasser-Aufladung, die vor dem
Einschalten der Option gestartet wurde, lässt sich weiterhin abbrechen und
stellt ihren gesicherten früheren Zustand wieder her, eine verleaste
Bridge-Grenze gibt die Wiederherstellung weiterhin frei, und ein
Raum-Sollwert, den ein Komfortzeitfenster vor dem Einschalten der Option
angehoben hat, wird beim nächsten Setup zurückgegeben (eine Wiederherstellung,
die scheitert, wird beim nächsten Neuladen erneut versucht; ein Sollwert, den
du inzwischen geändert hast, bleibt unangetastet). Unter dem Schreibschutz wird
kein neues Komfortzeitfenster gestartet. Messwerte, berechnete Sensoren,
Berater und Diagnose sind nicht betroffen.

Die Laufzeit-Schalter der Weitergaben verhalten sich entsprechend: Einschalten
wird mit der Meldung des Schreibschutzes abgelehnt und der Schalter bleibt aus,
Ausschalten funktioniert weiterhin.

Wähle **Konfigurieren → Anlage & Sicherheit → Schreibschutz**. Beim Speichern wird der Eintrag wie bei
jeder Option neu geladen, sodass Ablehnung und Abschalten der Schreiber
sofort gelten. Der Diagnose-Binärsensor
[`write_protection_active`](Entities#verbindungsstatus) zeigt den Zustand.
Siehe auch [Steuerung durch den Netzbetreiber](Grid-Operator-Control#garantieren-dass-home-assistant-nie-schreibt).

### Web-Supplement-Daten

Die Integration kann optional zusätzliche lokale Navigator-Webdaten über
`idm-heatpump-api` lesen. Dies ist schreibgeschützt und additiv. Verwendet
wird es für Werte wie die Navigator-Generation, die Softwareversion,
ausgewählte Web-UI-Diagnosen und Infosystem-Meldungen des
Navigator 10. (Das Wärmepumpenmodell ist, wo die Firmware es meldet, ein
Attribut am Sensor *Navigator-Version (Web)* — siehe [Entitäten](Entities).)

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| Web-Supplement-Daten | Aktiviert die optionale lokale Web-Abfrage; sie wird nur mit einem gültigen PIN aktiv | ein |
| Zeitprogramme des Reglers | Liest die wöchentlichen Zeitprogramme des Reglers (Heizkreise, Warmwasser, Zirkulation, EVU-Sperre) und zeigt die aktuelle Stufe und den nächsten Wechsel als Stufen-Sensoren; nur Navigator 10 mit Web-Zugriff | aus |
| Zeitprogramm-Kalender | Zeigt die Regler-Wochenprogramme zusätzlich als schreibgeschützte Kalender im Home-Assistant-Kalender; braucht die eingeschalteten Zeitprogramme des Reglers | aus |
| Web-Supplement-Intervall | Separates Abfrageintervall für Webdaten | 30 Sekunden |
| Web-Host | Optionaler separater Host für das Navigator-Webinterface, nützlich, wenn Modbus über einen Proxy läuft | Modbus-Host |

**Wichtiges Verhalten:**

- Wenn kein PIN konfiguriert ist, wird kein Web-Client erstellt und die
  Integration bleibt im reinen Modbus-Betrieb.
- Während Einrichtung, Neukonfiguration und Reparatur wird das Modbus-Modell
  nur dazu verwendet zu wählen, welches lokale Webprotokoll zuerst versucht
  wird. Schlägt dieser Versuch fehl, wird auch das andere unterstützte
  Protokoll getestet. Das tatsächlich erfolgreiche Protokoll wird mit dem
  Konfigurationseintrag gespeichert.
- Während der normalen Abfrage wird der erfolgreiche, authentifizierte Client
  wiederverwendet. Läuft seine Sitzung ab oder schlägt die Verbindung fehl,
  wird der Client geschlossen und dasselbe bekannte Protokoll sofort neu
  aufgebaut. Die andere Navigator-Generation wird bei der routinemäßigen
  Laufzeitwiederherstellung nicht geprüft.
- Nach dem Austausch des Navigators, einer Änderung des Web-Endpunkts oder
  einer Firmware-Änderung, die das lokale Interface verändert, führe
  **Neu konfigurieren → Verbindungseinstellungen ändern** aus, damit die
  Protokollerkennung erneut laufen kann.
- Ist der PIN während Einrichtung oder Neukonfiguration falsch, zeigt das
  Formular den PIN-Fehler sofort an. Nach einem Modbus-Fehler kann der PIN
  direkt im Wiederherstellungsformular korrigiert werden, ohne die Einrichtung
  neu zu starten.
- Ist das Webinterface später nicht erreichbar, läuft die Modbus-Abfrage
  weiter.
- Die Web-Abfrage läuft separat und startet kurz nach der Modbus-Abfrage, damit
  nicht beide Protokolle exakt im selben Moment den Regler belasten.
- Modbus-Registerwerte haben immer Vorrang. Web-Sensoren werden nur für
  zusätzliche Werte oder Werte ohne bestehende Modbus-Entität erstellt.
  Web-Metadaten zu Modell/Firmware können ein unbekanntes Modbus-Ergebnis
  ergänzen, ein eindeutiger Familienkonflikt wird aber ignoriert.
- Wird ein Modbus-Proxy verwendet, trage die Proxy-IP als **Host** und die
  ursprüngliche Wärmepumpen-IP als **Web-Host** ein, damit das lokale
  Navigator-Webinterface weiterhin erreichbar bleibt.

Navigator 2.0 verwendet HTTP, Navigator 10 nutzt WebSocket. Pro-Zonenregelung ist bei beiden Protokollen möglich. Siehe
[Lokales Navigator-Webinterface](Local-Web-Interface) für die vollständige
Zustandsmaschine aus Erkennung und Wiederherstellung.

Auf einem Navigator 10 mit gültigem PIN liest **Zeitprogramme des Reglers**
zusätzlich die wöchentlichen Programme des Reglers und zeigt die aktuelle
Stufe und den nächsten Wechsel als Stufen-Sensoren; **Zeitprogramm-Kalender**
bestimmt, ob sie zusätzlich als Kalender im Home-Assistant-Kalender erscheinen
— siehe [Zeitprogramme des Reglers](Time-Programs).

### Raumtemperatur-Weiterleitung

Die Raumtemperatur-Weiterleitung ist optional und standardmäßig deaktiviert.
Wenn aktiviert, kann die Integration ausgewählte Home-Assistant-Temperatursensoren
in die externen IDM-Raumtemperatur-Register der aktiven Heizkreise schreiben,
zum Beispiel `hc_a_ext_room_temp`.

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| Raumtemperatur-Weiterleitung | Aktiviert die Weiterleitung für ausgewählte Heizkreise | aus |
| Weiterleitungsintervall | Periodisches Aktualisierungsintervall für ausgewählte Raumtemperaturen | 300 Sekunden |
| Weiterleitungstoleranz | Minimale Änderung, bevor ein wiederholter Wert erneut geschrieben wird | 0.2 °C |
| Sensoren je Heizkreis | Eine oder mehrere Home-Assistant-Temperatur-Entitäten; ihr Mittelwert wird weitergeleitet | leer |
| Offset je Heizkreis | Offset in K, der nach der Mittelung addiert wird | 0 K |
| Saisonbeginn (Monat/Tag) | Erster Tag der Weiterleitungssaison; für ganzjährige Weiterleitung leer lassen | leer |
| Saisonende (Monat/Tag) | Letzter Tag der Weiterleitungssaison; ein Zeitraum über den Jahreswechsel (Oktober bis April) wird unterstützt | leer |

**Wichtiges Verhalten:**

- Werte werden bei Zustandsänderungen des Sensors geschrieben und zusätzlich
  periodisch aktualisiert.
- Mehrere Sensoren je Heizkreis werden gemittelt (auf 0,1 K gerundet);
  nicht verfügbare oder ungültige Sensoren werden übersprungen, ein einzelner
  ausgefallener Sensor blockiert also nie einen Heizkreis.
- Sind alle Quellen eines Heizkreises nicht verfügbar oder abgeschaltet, wird
  der dokumentierte Kein-Wert-Sentinel des Registers geschrieben, damit der
  Regler auf seine eigene Regelung zurückfällt, statt einer veralteten
  Raumtemperatur zu vertrauen. Dieser Sentinel liegt außerhalb des zulässigen
  Wertebereichs des Registers (eine Raumtemperatur ist ab 15 °C gültig, ihr
  Sentinel ist -1), deshalb trägt der Schreibvorgang das ausdrückliche Opt-in
  der Gerätebibliothek für einen deklarierten Sentinel. Bis 0.35.0 lehnte die
  Bereichsprüfung den Schreibvorgang ab: Der letzte Wert blieb stehen, und in
  jedem Intervall erschien eine Warnung
  ([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819)). Lehnt die
  Bibliothek oder der Regler den Sentinel ab, erscheint das je Heizkreis einmal
  als Warnung; erneut versucht wird er erst wieder, nachdem eine Quelle gültig
  war ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- Der optionale Offset je Heizkreis wird nach der Mittelung addiert und auf
  ±5 K begrenzt; ein Ergebnis außerhalb der Registergrenzen wird nie
  geschrieben.
- Ungültige, nicht verfügbare, nicht numerische oder außerhalb des Bereichs
  liegende Werte werden übersprungen.
- Ein Heizkreis ohne ausgewählten Sensor bleibt unangetastet.
- Für ganzjährige Weitergabe lassen sich alle vier Saisonfelder leer. Ein
  allein gesetzter Rand ist eine offene Saison: Ein Beginn ohne Ende läuft bis
  31. Dezember, ein Ende ohne Beginn ab 1. Januar. Bis 0.28.3 verwarf ein
  halb ausgefülltes Paar das ganze Fenster still und gab ganzjährig weiter.
- Diese Funktion schreibt Modbus-Werte. Verwende Sensoren, die die
  tatsächliche Raumtemperatur abbilden, die die Wärmepumpe sehen soll.

Reglerseitige Einstellung (Navigator 10, von iDM dokumentiert): Der Heizkreis
hat eine Quelle für seine Raumtemperatur, die festlegt, woher sie stammt. Die
iDM-Bedienungsanleitung `ba_de_812650` Rev 0 (Vorab-Fassung, S. 42) führt als
Optionen der **Raumtemperaturfassung** *Nein*, *Ja*, *Thermostat*, *GLT
Raumsensor*, *Summensignal Zonenventile* und *Navigator 2.0* auf; *GLT
Raumsensor* steht für eine Raumtemperatur, die über Modbus TCP, BACnet IP oder
KNX geliefert wird. Ob eine Raumtemperatur die Vorlauftemperatur überhaupt
verändert, hängt vom Raumeinflussfaktor des Kreises ab (0,0–4,0): Bei 0,0
korrigiert sie den Vorlaufsollwert nicht (S. 40). Die
**Raumtemperaturfassung** liegt auf der Installateur-Ebene; die Integration ändert
beide Einstellungen nicht, und es gibt keinen Feldbericht über eine
Weiterleitung mit anders gewählter Quelle — wird ein Wert geschrieben, aber
nicht genutzt, bitte deinen Installateur, sie zu prüfen.

#### Laufzeitsteuerung

Solange die Weiterleitung konfiguriert ist, existieren zwei Arten von
Schalter-Entitäten. Sie wirken direkt auf den laufenden Forwarder — ohne
Optionsdialog und ohne Neuladen des Eintrags — und überstehen einen
Home-Assistant-Neustart über eine lokale Speichersammlung:

- **Raumtemperatur-Weiterleitung** (`switch.<eintrag>_room_temp_forwarding_active`,
  Konfigurations-Kategorie): der Hauptschalter. Aus pausiert sofort jede
  Raumtemperatur-Schreiboperation des Eintrags; An führt einen sofortigen
  Durchlauf aus. Die Attribute zeigen das konfigurierte Saisonfenster
  (`season_start` / `season_end` als MM-TT), ob heute darin liegt
  (`in_season`) und ob die Weiterleitung aktuell wirksam ist
  (`forwarding_active`).
- **Raumtemperatur-Quelle** (`switch.<eintrag>_room_temp_source_<heizkreis>_<sensor>`,
  eine je konfigurierter Quelle): nimmt diesen Sensor in den Mittelwert seines
  Heizkreises auf oder nimmt ihn heraus. Wird die letzte Quelle eines
  Heizkreises abgeschaltet, wird der Kein-Wert-Sentinel sofort geschrieben.

Solange der Hauptschalter aus ist oder heute außerhalb des Saisonfensters
liegt, wird nichts geschrieben und auch kein Sentinel gesendet: Pause heißt
Hände weg — ein reglerseitiger Wert oder ein manuell geschriebenes Register
übersteht die Pause.

### Externe Feuchtigkeits-Weiterleitung

Die externe Feuchtigkeits-Weiterleitung ist optional und standardmäßig
deaktiviert. Wenn aktiviert, leitet die Integration einen ausgewählten
Home-Assistant-Feuchtigkeitssensor in das globale IDM-GLT-Feuchtigkeitsregister
(`ext_humidity`) weiter. Anders als die Raumtemperatur hat die Feuchtigkeit
kein Register je Heizkreis, daher kann nur ein einziger Sensor ausgewählt
werden.

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| Feuchtigkeits-Weiterleitung | Aktiviert die Weiterleitung des ausgewählten Sensors | aus |
| Weiterleitungsintervall | Periodisches Aktualisierungsintervall | 300 Sekunden |
| Weiterleitungstoleranz | Minimale Änderung, bevor ein wiederholter Wert erneut geschrieben wird | 2.0 % |
| Feuchtigkeitssensor | Home-Assistant-Feuchtigkeits-Entität, die weitergeleitet wird | leer |

Dieselben Verhaltenshinweise wie bei der Raumtemperatur-Weiterleitung gelten:
Werte werden bei Zustandsänderungen geschrieben und periodisch aktualisiert,
ungültige oder außerhalb des Bereichs liegende Werte werden übersprungen, und
ein leeres Sensorfeld deaktiviert die Weiterleitung.

Reglerseitige Freigabe und Nutzung (Navigator 10, von iDM dokumentiert): Der
Regler nutzt einen Feuchtigkeitswert aus der Gebäudeleittechnik nur, wenn im
Menü **Gebäudeleittechnik** **GLT Feuchtewert** auf **Ja** steht (siehe
[Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#idm-navigator-vorbereiten)).
Dieselbe Anleitung beschreibt einen Taupunktschutz, der den Kühlvorlaufsollwert
anhebt, wenn der aus der Raumfeuchte berechnete Taupunkt nahe herankommt
(iDM-Bedienungsanleitung `ba_de_812650` Rev 0, Vorab-Fassung, S. 40, 68). Ob der
GLT-Feuchtewert in diese Berechnung eingeht, ist nicht getestet.

### Externe Speichertemperatur-Weiterleitung

Die externe Speichertemperatur-Weiterleitung ist optional und standardmäßig
deaktiviert. Wenn aktiviert, leitet die Integration bis zu vier ausgewählte
Home-Assistant-Temperatursensoren in die festen IDM-GLT-Speicherregister
weiter: Wärmespeicher (`glt_heat_storage_temp`), Kältespeicher
(`glt_cold_storage_temp`) sowie Warmwasserspeicher unten/oben
(`glt_dhw_temp_bottom` / `glt_dhw_temp_top`).

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| Speichertemperatur-Weiterleitung | Aktiviert die Weiterleitung für ausgewählte Register | aus |
| Weiterleitungsintervall | Periodisches Aktualisierungsintervall | 300 Sekunden |
| Weiterleitungstoleranz | Minimale Änderung, bevor ein wiederholter Wert erneut geschrieben wird | 0.5 °C |
| Sensor je Speicherregister | Home-Assistant-Temperatur-Entität, die weitergeleitet wird | leer |

Dieselben Verhaltenshinweise wie bei der Raumtemperatur-Weiterleitung gelten:
Werte werden bei Zustandsänderungen geschrieben und periodisch aktualisiert,
ungültige oder außerhalb des Bereichs liegende Werte werden übersprungen, und
ein leeres Feld eines Registers lässt dieses unangetastet.

Reglerseitige Freigabe (Navigator 10, von iDM dokumentiert): Der Regler nutzt
eine Wärme- oder Kältespeichertemperatur aus der Gebäudeleittechnik nur, wenn im
Menü **Gebäudeleittechnik** **GLT Wärmespeichertemperatur** bzw. **GLT
Kältespeichertemperatur** auf **Ja** steht (iDM-Bedienungsanleitung
`ba_de_812650` Rev 0, Vorab-Fassung, S. 68; siehe
[Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#idm-navigator-vorbereiten)).
Für die Warmwasserspeichertemperaturen nennt die Anleitung keine Quelle aus der
Gebäudeleittechnik.

### Externe Leistungs-Weiterleitung (PV & Stromzähler)

Die externe Leistungs-Weiterleitung ist optional und standardmäßig deaktiviert.
Wenn aktiviert, leitet die Integration ausgewählte Home-Assistant-Leistungs- und
Batteriesensoren — oder direkt einen Zweirichtungs-Netzstromzähler zusammen mit
der PV-Erzeugung — in die IDM-GLT-Leistungsregister (`pv_surplus`,
`pv_production`, `house_consumption`, `battery_discharge`,
`battery_fill_level`) weiter.

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| Externe Leistungs-Weiterleitung | Aktiviert die Weiterleitung für ausgewählte Leistungs-/Batteriequellen | aus |
| Netzstromzähler-Sensor | Optionaler Zweirichtungszähler (Netzbezug/Netzeinspeisung) zur automatischen Berechnung von `pv_surplus` und `house_consumption` | leer |
| Zähler-Vorzeichenkonvention | Vorzeichenkonvention des Zweirichtungszählers (`positive_import` oder `positive_export`) | `positive_import` |

**Wichtiges Verhalten:**

- Die externe Leistungs-Weiterleitung hat keine Intervall- und keine
  Toleranzoption. Sensoraktualisierungen werden sofort weitergegeben, und ein
  periodischer Durchlauf schreibt jede gültig zugeordnete Eingabe alle drei
  Sekunden neu, auch unveränderte Werte: Manche Navigator-Firmwares verwerfen
  GLT-RAM-Eingaben rund zehn Sekunden nach dem letzten Schreiben
  ([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)). Das bis
  0.28.3 angebotene *Weiterleitungsintervall* wurde gespeichert, aber nie
  gelesen, und ist deshalb entfernt; ein gespeicherter Wert fällt beim nächsten
  Speichern der Optionen weg. Siehe
  [Smart Energy & Comfort](Smart-Energy-and-Comfort#optionale-pv-uberschuss-warmwasser-automation).
- Wenn ein **Netzstromzähler-Sensor** und ein **PV-Erzeugungs-Sensor**
  ausgewählt sind, berechnet die Integration automatisch den PV-Überschuss
  (`pv_surplus`) und den Hausverbrauch (`house_consumption`), sofern deren
  direkte Sensorfelder leer gelassen werden (#519).
- Wenn eine Batterie genutzt wird, Batterie Laden/Entladen und Batterie-SOC
  zuordnen, damit Register 84 zusammen mit Register 86 geschrieben wird. Der
  IDM-Support verlangt diesen Schreibzugriff; siehe
  [Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#automatische-externe-leistungsweiterleitung-von-home-assistant)
  und [#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493).
- Die iDM-Dokumentation nennt zwei reglerseitige PV-Einstellungen des Navigator
  10: Die Wärmepumpe nutzt PV-Strom erst oberhalb eines Mindest-Ladezustands der
  Batterie (*Mindest-Batterieladestand*, nur vorhanden, wenn Batteriewerte
  übermittelt werden), und der Regler mittelt die PV-Leistung über eine
  Zeitkonstante der Installateur-Ebene. Siehe
  [Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#idm-navigator-vorbereiten).
- Die weitergeleiteten Werte werden in die GLT-Eingangsregister des Reglers
  geschrieben (z. B. Register 74 `pv_surplus` und Register 82
  `house_consumption`). In Home Assistant sind diese beschreibbaren
  GLT-Eingangsregister als `number`-Entitäten mit dem Zusatz **(Vorgabe)**
  angelegt (z. B. *Hausverbrauch (Vorgabe)*, standardmäßig in der
  Entitätsregistrierung deaktiviert), während die gleichnamigen `sensor`-Entitäten
  ohne diesen Zusatz (z. B. *Hausverbrauch*) den vom Regler zurückgemeldeten
  Messwert anzeigen. Um den exakt per Weiterleitung geschriebenen GLT-Wert in
  Home Assistant zu prüfen, aktiviere die entsprechende `number`-Entität mit
  dem Zusatz *(Vorgabe)*. Bei Messwerten — PV-Überschuss, Hausverbrauch,
  E-Heizstab-Leistung — bezeichnet *(Vorgabe)* den Wert, der der Regelung als
  Leittechnik-Eingang übergeben wird. Es ist kein Befehl, den die Regelung an
  ein anderes Gerät weitergibt; siehe
  [Smart Energy & Comfort](Smart-Energy-and-Comfort#leistung-des-e-heizstabs-register-76).

GLT-Sensoren für externe Leistung werden auch angelegt, wenn ihr erster
unterstützter Rücklesewert „nicht gesetzt“ meldet. Sie bleiben bis zu einem
gültigen Rücklesewert nicht verfügbar und erholen sich dann ohne Neuladen.
Die beschreibbare Number bleibt bei einem nicht gesetzten Wert mit unbekanntem
Zustand bedienbar. Bei eingeschaltetem Debug-Protokoll schreibt diese Number
eine `unset sentinel`-Zeile, wenn sie erstmals als nicht gesetzt gesehen wird,
und je eine weitere, sobald ein weitergeleiteter Wert wieder gelöscht wird —
nicht bei jeder Aktualisierung
([#805](https://github.com/Xerolux/idm-heatpump-hass/issues/805)). Dies gilt unabhängig von der automatischen Weiterleitung.
Fehlende oder nicht unterstützte Register bleiben ausgefiltert. Das Abschalten
der Weiterleitung beendet Schreibzugriffe; es setzt den Reglereingang nicht
zurück und garantiert keine Aufbewahrungsdauer.

### KNX-Bridge

Die KNX-Bridge ist optional und standardmäßig deaktiviert. Wenn aktiviert,
veröffentlicht die Integration die IDM-KNX-Kommunikationsobjekte auf einem
KNX-Bus und nimmt Befehle von ihm entgegen — sie ersetzt das
Weinzierl-KNX-IP-BAOS-Gateway-Modul, das IDM für den Navigator vertreibt. Sie
steuert die Home-Assistant-[KNX-Integration](https://www.home-assistant.io/integrations/knx/)
an, die eingerichtet sein muss: Gateway, Tunnelling und KNX Secure kommen von
dort.

| Option | Beschreibung | Standard |
|--------|-------------|---------|
| KNX-Bridge aktivieren | Schaltet die Bridge ein und zeigt den Schritt für die Gruppenadressen | aus |
| Werte an KNX senden | Veröffentlicht bei jeder Wertänderung ein Telegramm | ein |
| Befehle von KNX annehmen | Schreibt eingehende Werte auf beschreibbaren Objekten in die Wärmepumpe | ein |
| Leseanforderungen beantworten | Antwortet auf ein KNX-Lesetelegramm mit dem aktuellen Wert | ein |
| Vollständiges Wiederholungsintervall | Sendet jeden Wert periodisch erneut; 0 sendet nur bei Änderung | 0 Sekunden |
| Änderungstoleranz | Minimale Änderung, bevor ein numerischer Wert erneut gesendet wird | 0.1 |
| Basis-Gruppenadresse | Objektnummern werden zu dieser Adresse addiert | `8/0/0` |
| Objektgruppen | Welche Teile des Katalogs teilnehmen | alle |
| Gruppenadressen-Overrides | `register = address` pro Zeile für abweichend adressierte Objekte | leer |

Gruppenadressen werden als `Basisadresse + IDM-Objektnummer` abgeleitet; mit
der Standardbasis landet Objekt 1 (Außentemperatur) auf `8/0/1` und Objekt 222
(Modus Heizkreis A) auf `8/0/222`. Der gesamte Katalog passt in eine
Hauptgruppe. Verwende `idm_heatpump.export_knx_group_addresses`, um die
vollständige Tabelle für deinen Regler zu erhalten.

Alle Details, einschließlich der Objektgruppen und Datenpunkttypen, stehen in
[KNX-Bridge](KNX-Bridge).

### Heizkreise

Wähle die aktiven Heizkreise (A bis G). Nur aktivierte Heizkreise erzeugen Entitäten in Home Assistant.

### Zonen

Gib die Anzahl der Zonenmodule (0–10) und die aktiven Räume je Modul an. Die Integration unterstützt bis zu 8 Räume je Zone; 6 ist der API-Standard für die aktuelle Navigator-10-Hardware. Konfiguriere nur physisch vorhandene Räume, um unnötigen Validierungsverkehr für einzelne Raummodi zu vermeiden.

### Raumnamen

Für jeden Raum in jeder Zone kannst du einen eigenen Namen vergeben. Diese Namen werden als Entitätsnamen in Home Assistant verwendet.

## Neukonfiguration

**Wo diese Punkte zu finden sind:** Aktuelle Home-Assistant-Versionen zeigen
keinen beschrifteten Button „Konfigurieren“ mehr — das Optionsfenster öffnet
das **Zahnrad-Symbol (⚙)** am rechten Ende der Zeile deines Anlagen-Eintrags
unter **Einstellungen → Geräte & Dienste → IDM Wärmepumpe**. Der beschriftete
Punkt **Neu konfigurieren** liegt im Drei-Punkte-Menü (⋮) derselben Zeile und
öffnet den Verbindungs-Assistenten; dessen Aktion **Funktionen konfigurieren**
führt zu denselben Optionen. Solange der Eintrag einen Fehlerzustand anzeigt,
ist das Zahnrad ausgeblendet — benutze in dem Fall den Weg über **Neu
konfigurieren**.

1. Öffne **Einstellungen → Geräte & Dienste**
2. Klicke auf **IDM Heatpump**
3. Öffne das Drei-Punkte-Menü (⋮) deiner Eintragszeile und klicke auf
   **Neu konfigurieren**
4. Wähle die benötigte Aktion:
   - **Funktionen** öffnet die fünf Bereiche der Konfiguration.
   - **Verbindungseinstellungen ändern** aktualisiert nach Prüfung Host, Port,
     Slave-ID, lokalen Web-PIN und Proxy-Einstellungen.
   - **Wärmepumpen-Modell** wählt zunächst die Baureihe und dann das Modell aus
     dem IDM-Katalog (168 Modelle, 14 Baureihen) oder nimmt ein eingetragenes
     Modell für nicht gelistete Anlagen. Die Auswahl speist den optionalen
     Firmware-Vergleich und die Anlagen-Telemetrie; sie erreicht die
     Wärmepumpe nie. Ein Verbindungsformular ohne Modellfeld behält das
     gespeicherte Override, statt den Eintrag auf die automatische Erkennung
     zurückzusetzen.
   - **Aktuelle Verbindung testen** führt eine schreibgeschützte Prüfung mit
     den gespeicherten Einstellungen durch. Es wird nichts gespeichert und
     niemals in Modbus-Register geschrieben.

```mermaid
flowchart TD
    reconf["IDM Heatpump → Neu konfigurieren<br/>(Verbindung und Diagnose)"] --> choice{"Aktion wählen"}
    choice -- "Verbindungseinstellungen ändern" --> conn["Host, Port, Slave-ID, Web-PIN,<br/>Proxy — Prüfung beim Absenden"]
    conn --> ctest{"Prüfung"}
    ctest -- "Modbus schlägt fehl,<br/>Web-PIN gültig" --> wofallback{"Web-only-Fallback angeboten"}
    wofallback -- "annehmen" --> webonly["Web-only-Modus; bestehende Heizkreise, Zonen<br/>und Optionen bleiben erhalten"]
    wofallback -- "Modbus erneut versuchen" --> conn
    ctest -- "ok" --> applied["Eintrag mit den neuen<br/>Einstellungen neu geladen"]
    webonly --> applied
    choice -- "Funktionen" --> areas["Bereich wählen und speichern"] --> applied
    choice -- "Aktuelle Verbindung testen" --> diag["Schreibgeschützte Diagnose: DNS/TCP,<br/>ein bekanntes IDM-Register, optionaler Web-Endpunkt.<br/>Es wird nichts gespeichert oder geschrieben"]
    diag --> result{"Ergebnis"}
    result -- "ok" --> okmsg["Erfolg bestätigt"]
    result -- "Fehler" --> errmsg["Genannte Ursache + Empfehlungen;<br/>Formular erneut absenden, um den Test zu wiederholen"]
    result -.-> diag
```

Der Test liest ein bekanntes IDM-Modbus-Register. Schlägt das fehl, grenzt
eine kurze DNS/TCP-Prüfung den Netzwerkfehler genauer ein. Ist ein lokaler
Web-PIN konfiguriert, prüft er zusätzlich den Navigator-Web-Endpunkt und die
Anmeldung. Das Ergebnis unterscheidet Hostname, abgelehnte Verbindung,
Timeout, nicht erreichbaren Endpunkt, fehlende Modbus-Antwort, ungültigen PIN
und Webinterface-Fehler. Sende das Ergebnisformular erneut ab, um den Test zu
wiederholen.

Ein falscher Web-PIN wird beim Ändern der Verbindung direkt abgelehnt. Bleibt
das Feld leer, bleibt der Eintrag im reinen Modbus-Betrieb.

Ein Formular, das nach einem Fehler erneut gezeigt wird, behält deine
Eingaben. Das betrifft das Wiederherstellungsformular nach einer
fehlgeschlagenen Modbus-Prüfung (gewählte Aktion und Web-PIN bleiben
eingetragen), das manuelle Formular beim Wiederholungsversuch (der
Web-Zugriff-Schalter bleibt an, solange ein PIN eingetragen ist, und geht aus,
wenn der PIN geleert wurde), den eingegebenen Teilnetz-Wert des Netzscans,
die Telemetrie-Zustimmung (Schalter und myIDM-ID), die Client-IP-Adresse im
Bridge-Steuerungsformular und das frei eingetragene Anlagenmodell.

Schlägt Modbus fehl, während ein gültiger Web-PIN vorliegt, bietet der Fluss
den reinen Web-Betrieb an und listet dessen Einschränkungen klar auf.
**Modbus-Verbindung erneut versuchen** führt zurück zum richtigen
Neukonfigurationsformular; das Zurückschalten aus dem reinen Web-Betrieb
löscht die Fallback-Kennzeichnung nach einer erfolgreichen Modbus-Prüfung.
Bestehende Heizkreis-, Zonen- und erweiterte Modbus-Optionen bleiben
erhalten, während der reine Web-Betrieb aktiv ist, und stehen nach der
Wiederherstellung von Modbus wieder zur Verfügung — einschließlich der
Quellen aktuell pausierter Weiterleitungen. Ein eingetragenes Modell-Override
wird auch auf diesem Weg gespeichert, wo es früher still verworfen wurde. Da
der gewählte reine Web-Betrieb wirksam werden muss, geht eine ausdrückliche
Verbindungsart **Modbus + Web-Ergänzung** oder **Nur Modbus** hier auf
**Automatisch** zurück. Ein später erfolgreicher Verbindungstest beendet den
reinen Web-Betrieb wie bisher. Nach jeder Neukonfiguration lautet die
Bestätigung *Einstellungen aktualisiert. Die Integration wird neu
gestartet.*; die KI-Berichtart-Auswahl und die Komfort-Heizkreis-Auswahl
zeigen übersetzte Beschriftungen.

Verwende **Konfigurieren** (das Zahnrad-Symbol in der Eintragszeile) oder
**Neu konfigurieren → Funktionen konfigurieren**, um das vollständige
Optionsformular zu bearbeiten, einschließlich Abfrageintervall, Heizkreisen,
Zonen, Smart Energy & Comfort, Gesundheitsüberwachung, Weiterleitungen und
automatischen Steuerungen. Das Speichern lädt die Integration neu, sodass
optionale Entitäten den ausgewählten Einstellungen folgen. Neu aktivierte
Beta-Funktionen erfordern vor dem Speichern eine ausdrückliche Bestätigung.

### Erweiterte Modbus-Optionen

Der eingeklappte Abschnitt **Erweiterte Modbus-Einstellungen** bietet
zusätzlich zu Timeout- und Wiederholungseinstellungen auch Steuerung für
fortgeschrittene Nutzer:

- **Pause zwischen Anforderungen (0–0.5 Sekunden)** ist der minimale
  Abstand, den die Verbindung zwischen zwei Modbus-Anforderungen einhält,
  gemessen vom Ende einer Anforderung bis zum Beginn der nächsten. `0 s`
  (Standard) sendet Anforderungen unmittelbar hintereinander, wie jede
  Version vor dieser Option. Erhöhe sie, wenn der Regler oder ein
  Modbus-Gateway mit „device busy" antwortet, Anforderungen verwirft oder
  unter einer dichten Anforderungsfolge in einen Timeout läuft. Die Pause
  gilt für jede Anforderung, sodass ein vollständiger Abfragezyklus
  entsprechend länger dauert: bei rund 40 Batches verlängert `0.1 s` einen
  Zyklus um etwa 4 Sekunden. Beginne bei `0.05 s`.
- **Pause nach dem Verbinden (0–5 Sekunden)** wird einmal nach dem Aufbau
  der Verbindung abgewartet, bevor die erste Anforderung gesendet wird — beim
  ersten Verbinden und bei jedem Wiederverbinden, nicht je Anforderung. `0 s`
  (Standard) sendet sofort. Erhöhe sie für Gateways, die eine Verbindung
  annehmen, bevor sie antworten können.
- **Abfrage-Jitter (0–20%)** fügt jeder Abfrage eine zufällige Verzögerung
  von bis zum ausgewählten Prozentsatz des Abfrageintervalls hinzu. Das
  verteilt Netzwerk- und Reglerlast, wenn mehrere Wärmepumpen gleichzeitig
  mit der Abfrage beginnen. `0%` deaktiviert den Jitter.
- **Erweiterte Kommunikationsdiagnose** erstellt Diagnose-Entitäten für die
  letzte erfolgreiche Abfrage, die Abfragedauer, aufeinanderfolgende
  Fehlschläge und die Anzahl aktiver Register. Abfragen und Fehlschläge
  insgesamt sind als Attribute und in der heruntergeladenen Diagnose
  enthalten.
  Der vorhandene Sensor **Modbus-Anfragedauer (Zeitfenster)** ergänzt ab 0.27.1
  datensparsame Ursachenzähler unter `network_error_reasons`. Siehe
  [Kennzahlen pro Anfrage](Troubleshooting#kennzahlen-pro-anfrage).

- **Schreib-Cooldown (0–600 Sekunden)** gilt je Registeradresse. Standard sind
  5 Sekunden. Bei 0 bleibt der separate EEPROM-Schutz aktiv (Standard 60 Sekunden).

Für lesbare Modbus-EEPROM-Einstellungen und die Sollwerte und Modi der Zonenräume
zeigen die Bedienelemente die letzte Auswahl während der Wartezeit vorläufig an.
Das gilt auch für `set_system_mode` mit bekanntem EEPROM-Register. Die Integration
merkt sich je Adresse nur die letzte Eingabe. Der Diagnosesensor für den
Anlagenschreibschutz zeigt in `pending_write_count` die Anzahl und in
`pending_writes` Register, Wert und nächsten Versuch (`retry_at`, UTC).

Vor dem erneuten Schreiben liest die Integration das Register direkt aus.
Bei geändertem Wert, fehlender Verbindung, Anlagenschreibschutz oder Entladen
verwirft sie den Auftrag. Ein Echo des eigenen Schreibvorgangs jedoch nicht:
Nach dem Schreiben kann der Regler für ein oder zwei Abfragen noch den
vorherigen Wert melden, und während eine Auswahl wartet, zählen sowohl der
geschriebene Wert als auch der Wert davor als unverändert. Jede andere
Lesung zählt weiterhin als anderswo gemachte Änderung und verwirft die
Auswahl. Aufeinanderfolgende Sperren erlauben höchstens zwei
weitere Versuche. Bei einem Gerätefehler fordert die Integration aktuelle Daten an.
Rohschreibzugriffe, Taster und externe Messwerte werden nicht vorgemerkt.

Bevor die verzögerte Auswahl endgültig geschrieben wird, liest die Integration
das Register zurück. Meldet der Regler dann noch den Wert von vor dem letzten
Schreibvorgang, verwirft die Integration die Auswahl mit einer Warnung im
Protokoll, statt sie zu schreiben; jeder andere als der erwartete Wert
verwirft sie ebenfalls.

Voreinstellungen im Heizkreis-Thermostat stehen nur bei Heizmodi zur
Verfügung. Ein gespeicherter Kühl-Sollwert belegt keine Kühlfreigabe.

Beim Heizkreis-Thermostat müssen das gewählte und das zuletzt übertragene
Temperaturprofil vor der Sollwertänderung übereinstimmen. Ein vorgemerkter
Sollwert wird bei abweichendem Profil verworfen. Die Schreibintervalle pro
Register, separate Sollwert-Entitäten und der Anlagenschreibschutz bleiben erhalten.

### Verbindungsmodus

Das erste Feld des erweiterten Abschnitts wählt, welche Datenpfade der Eintrag
nutzen darf:

- **Automatisch (empfohlen)** behält das bisherige Verhalten: Modbus für
  Register und alle Schreibvorgänge, die lokale Web-Ergänzung für zusätzliche
  Werte, wenn eine Web-PIN konfiguriert ist, und den Web-only-Fallback beim
  Einrichten, wenn Modbus nicht erreichbar ist, aber eine gültige PIN
  vorliegt.
- **Modbus + Web-Ergänzung** legt beide Pfade fest und deaktiviert den
  Web-only-Fallback beim Einrichten: Eine scheiternde Modbus-Verbindung wird
  erneut versucht, statt auf Web-only zurückzufallen.
- **Nur Web** verwendet die lokale PIN und baut keine Modbus-Verbindung auf. Mit Navigator-10-WebSocket sind je nach Anlage Betriebsart, Störungsquittierung, Warmwassertemperatur sowie Modus und Sollwert der Heizkreise verfügbar. Navigator 2.0 kann Sollwerte über HTTP auslesen, aber nicht ändern. Beide Webclients unterstützen eine separate Aktion zum Stellen der Regleruhr. GLT-Weiterleitung und einmaliger Warmwasser-Boost benötigen Modbus.
- **Nur Modbus** kontaktiert niemals die Web-Oberfläche, auch nicht mit
  konfigurierter PIN; die Web-Entitäten werden für diesen Eintrag nicht
  erstellt.

Die Auswahl bleibt über Neuladen hinweg bestehen. Ein expliziter Modus
übersteuert den alten Web-only-Schalter, den der Einrichtungs-Fallback
einstmals gesetzt hat — **Modbus + Web-Ergänzung** stellt auf einem solchen
Eintrag also den vollen Modbus-Betrieb wieder her. Der
Diagnose-Export berichtet den aktiven Modus im Block `connection` zusammen mit
der erkannten Controller-Familie, der Firmware-Version und ob eine Web-PIN
konfiguriert ist (nur die Angabe, nie die PIN selbst).

## Laufzeit- und API-Versionen

IDM Heatpump ist eine benutzerdefinierte Home-Assistant-Integration und kein
Add-on. Die Integration erstellt einen Diagnosesensor mit dem Namen
**IDM-Heatpump-API-Version** (Englisch: **IDM Heatpump API version**). Sein
Zustand ist die tatsächlich installierte Version der `idm-heatpump-api`-Distribution.
Die Sensor-Attribute zeigen außerdem:

- `integration_version`: installierte Version der benutzerdefinierten Integration
- `modbus_connection_version`: installierte Version der Verbindungsbibliothek
- `tmodbus_version`: installierte Version des direkten Socket-Backends
- `home_assistant_version`: installierte Home-Assistant-Core-Version
- `python_version`: Version der Python-Laufzeit

Dieselbe Versionsmenge ist in der heruntergeladenen Diagnose enthalten. Die
Integration und die Versionen ihrer direkten Abhängigkeiten werden beim Start
des Eintrags zusätzlich protokolliert. Das ist der maßgebliche Weg, die
Laufzeit zu prüfen; die in
`custom_components/idm_heatpump/manifest.json` gepinnte Version beschreibt,
was installiert sein sollte, während der Sensor zeigt, was tatsächlich
geladen ist.

### Versionspaarung von Integration und API

Dieses Projekt hat zwei unabhängig versionierte Pakete:

| Paket | Aktuell getestete Version | Wann eine neue Version nötig wird |
|---------|------------------------|-----------------------------|
| Benutzerdefinierte Home-Assistant-Integration | Aktueller Quellstand: siehe [Übersicht](Home) | Änderungen an Integrationscode, Konfigurationsfluss, Diagnose, Entitäten oder der mitgelieferten Nutzerdokumentation |
| Verbindungsbibliothek | `modbus-connection>=4.12.7` | Änderungen am Transportvertrag, am Verbindungslebenszyklus oder an der Fehlersemantik |
| Direktes Socket-Backend | `tmodbus[async-serial]>=1.1.0` | Änderungen an der Leitungs-/Backend-Implementierung |
| Python-Register-/Web-Bibliothek | `idm-heatpump-api[web]==2.29.1` | Änderungen an Registerschema, Kodierung/Dekodierung, Batching, Modellerkennung, Schreibsicherheit oder der wiederverwendbaren Web-Client-Implementierung |

Das Manifest listet die getestete Laufzeit in dieser Reihenfolge:
`modbus-connection>=4.12.7`, `tmodbus[async-serial]>=1.1.0`
und `idm-heatpump-api[web]==2.29.1`. Die ersten beiden Pakete besitzen den
direkten Socket. `idm-heatpump-api` bleibt für die IDM-spezifische
Gerätelogik verantwortlich und besitzt ihre eigene Ausnahmehierarchie; die
Integration installiert kein pymodbus mehr. `4.12.7` ist die Version von
`modbus-connection`, keine Version der IDM-Integration. Der Transport wurde
erstmals mit der IDM-Integrations-Beta `0.11.0-beta.1` ausgeliefert.

Der Adapter ist implementiert, durch automatisierte Tests abgedeckt und auf
einem Navigator 10 live verifiziert. Seine geschwärzte Diagnose meldet die
aktive Transportquelle. Ab Home Assistant 2026.10 beansprucht jeder
Konfigurationseintrag die zentrale geteilte Modbus-Verbindung von Home
Assistant: Die Diagnose meldet dann `source: homeassistant.modbus`,
`owns_socket: false` und `supports_shared_connection: true`, mehrere
Einträge an einem Regler teilen sich ein einziges Socket, und der
konfigurierte Modbus-Timeout wird auf die geteilte Verbindung verhandelt. Auf
älteren Releases — und immer dann, wenn der geteilte Anspruch nicht zustande
kommt — meldet die Diagnose `source: modbus_connection.tmodbus`,
`owns_socket: true` und `supports_shared_connection: false`, was ein privates
Socket pro Konfigurationseintrag bedeutet. Die Abdeckung für Navigator 2.0/Pro und
ein absichtlicher Verbindungstrennungs-/Wiederverbindungstest stehen noch
aus; Schreibzugriffe auf echter Hardware bleiben außerhalb des Umfangs, sofern
nicht ausdrücklich autorisiert. IDM Heatpump ist eine benutzerdefinierte
Integration, kein Home-Assistant-Add-on.

## Assist (Text und Sprache)

Bei „Gibt es eine Störung beim Warmwasser?“ prüft Assist zuerst die Störungsmeldungen. Die Antwort bezieht sich auf die gesamte Anlage. Aus dem Fehlercode allein lässt sich die Ursache nicht ableiten. Assist überspringt ungültige Außenwerte wie −327 °C und nennt echte Frostwerte weiterhin.

Die Integration bringt einen lokalen Assist-Agenten mit (Entität *Assistent*
unter dem Wärmepumpen-Gerät). Wähle ihn unter **Einstellungen → Geräte &
Dienste → Assist** als bevorzugten Agenten — oder sprich ihn gezielt an — und
frage auf main in einer dieser Sprachen: Deutsch, Englisch, Französisch, Spanisch, Italienisch, Niederländisch, Polnisch, Tschechisch und Rumänisch.

- „Warum läuft die Wärmepumpe gerade?" — beantwortet vom Betriebsgrund-
  Erklärer: Betriebsmodus, Leistungsaufnahme, Temperaturen und der eigene
  Anforderungsgrund des Reglers, wenn das Web-Supplement ihn liefert.
- „Welche Empfehlung gibt es?" — die obersten nur-lesenden Empfehlungen des
  predictive Advisors.
- „Was ist die wichtigste Empfehlung?" (v0.46.0) — eine kurze Antwort mit der
  schwerwiegendsten aktiven Empfehlung, ihrem Vertrauen und ersten Prüfschritt.
- „Wie ist der Warmwasserzustand?", „Wie sind die Temperaturen?", „Wie ist der
  Verbrauch?", „Wie ist der Status?".

Jede Antwort wird lokal aus dem aktuellen Coordinator-Snapshot per
deterministischem Keyword-Routing erzeugt. Keine Anfrage verlässt die
Instanz, kein Sprachmodell ist beteiligt.

### Gemeinsame Evidenz in Assist

Zusätzlich beantwortet der lokale Agent Fragen wie „Was hat sich geändert?“,
„Ist der Verbrauch gestiegen?“, „Wie hat sich das Takten entwickelt?“,
„Welche Nachweise fehlen?“ oder „Hat die Änderung geholfen?“ anhand derselben
begrenzten Historie wie Berichte und Predictive Advisor. Fehlende oder nicht
vergleichbare Daten werden benannt. Beobachtete Zusammenhänge sind kein
Nachweis für Ursache oder Einsparung.
Siehe [Evidenz und Optimierungsbeobachtung](Predictive-Advisor).

## Debug-Protokollierung

Aktiviere erweiterte Protokollierung für die Fehlerbehebung:

```yaml
logger:
  default: info
  logs:
    custom_components.idm_heatpump: debug
```

## EEPROM-Hinweis

Bestimmte Register sind **EEPROM-sensitiv** (insgesamt 88). Diese Register werden beim Schreiben im EEPROM gespeichert und haben eine begrenzte Anzahl Schreibzyklen. Die Integration warnt vor übermäßigem Schreiben dieser Register.

## Zyklisches GLT-Schreiben

Die Register 1696 und 1698 (GLT-Temperaturanforderungen) müssen zyklisch alle 10 Minuten geschrieben werden, um aktiv zu bleiben. Die Schalter-Entitäten für GLT-Anforderungen erledigen das automatisch.

## Experimenteller KI-Anlagenberater

Der optionale, nur lesende Berater erstellt tägliche und wöchentliche Berichte
sowie Anlagen- und Effizienzprüfungen. Standardmäßig entstehen lokale
Messdatenberichte ohne Modellaufruf. KI-Schwerpunkte über Ollama,
eine HA-AI-Task-Entität oder einen separat bestätigten Cloud-Anbieter sind
zusätzlich aktivierbar. Kein Bericht steuert die Anlage.
Siehe [Einrichtung, Aktionen, Datenabdeckung und Grenzen](Experimental-AI-Adviser).

## Experimentelle lokale Bridge-Schnittstelle

Beide Berechtigungen sind unabhängig und **standardmäßig ausgeschaltet**. Verfügbar ab 0.39.0. EEBUS-Simulator und Beobachtungsmodus senden keine Steuerbefehle.

### Leistung und Preise lesen

Unter **Externe Schnittstellen → Experimentell · EEBUS lesen** wählen. Bereits zum Einrichten HTTPS nutzen. Anlagen-ID und neuen Leseschlüssel in die private Konfiguration des vertrauenswürdigen Clients übernehmen. Beim Speichern bleibt der Schlüssel erhalten, außer du wählst ausdrücklich den Austausch. Zum Entfernen **Zugriff widerrufen** wählen. Home Assistant speichert nur den Hash des Schlüssels.

Den Leseschlüssel im Header `X-IDM-Bridge-Key` über HTTPS mit Zertifikatsprüfung senden. HTTP ist nur über Loopback erlaubt. Alle Pfade beginnen mit `/api/idm_heatpump/bridge/v1/{entry_id}`.

- `GET /power` liefert `electrical_power_w` und `observed_at`. Fehlt der Leistungswert, ist die letzte Abfrage fehlgeschlagen oder älter als 60 Sekunden, kommt 503.
- `GET /prices` liefert den konfigurierten dynamischen Tarif und verfügbare Stundenpreise in EUR/kWh, einschließlich negativer Preise. Zur Aktualität den Zeitstempel des Sensors prüfen. Fehlende oder ungeeignete Tarife ergeben 503.

### Eine Leistungsgrenze steuern

**Wer den Steuerschlüssel auf dem zugelassenen Gerät nutzt, kann durch die Begrenzung den Verdichter zum Stillstand bringen.** Der [Hardwaretest](Findings-and-Documentation) zeigt, warum sich der Wiederanlauf verzögern kann. Vor einem beaufsichtigten Versuch separate Leistungsmessung und manuelle Freigabe klären. Ob der Heizstab erfasst wird, ist offen. Die experimentelle Schnittstelle garantiert weder die tatsächliche Leistungsbegrenzung noch die Erfüllung von Netzbetreibervorgaben.

1. Ein vertrauenswürdiges privates Netz, ein eigenes Bridge-Gerät mit fester Adresse und direktes HTTPS zu Home Assistant mit gültigem Zertifikat verwenden. Port intern halten und per Firewall einschränken. Keinen Zugriff über unverschlüsseltes HTTP, Reverse Proxy oder einen fremden Browser einrichten. Auch das Modbus-Netz absichern. TLS endet bei Home Assistant.
2. Unter **Externe Schnittstellen → Experimentell · EEBUS Leistungsgrenze (4108)** öffnen. Private Client-IP und die übliche erlaubte Grenze in ganzen Watt eintragen (1000–20000, reine Eingabegrenzen). Neuen Steuerschlüssel sicher übernehmen. Ausdrücklich aktivieren und speichern. Wähle den Austausch ausdrücklich aus, um den Schlüssel zu wechseln. Zum Entfernen **Zugriff widerrufen** wählen. Die Restlaufzeit einer automatischen Begrenzung bleibt erhalten. Der Leseschlüssel bleibt unabhängig.
3. Eigene Schlüsseldatei mit Zugriff nur für den Besitzer oder den [interaktiven Client](https://github.com/Xerolux/idm-heatpump-hass/blob/main/scripts/idm_bridge_limit.py) verwenden. Keine Schlüssel in URLs, Befehlsargumenten, Protokollen, Screenshots oder Supportdateien ablegen. Keine Netzwerk-PIN, keinen Fachmanncode und kein HA-Token einsetzen. Header nicht protokollieren. Ein kompromittierter Client kann die Grenze dauerhaft verlängern. Schlüssel widerrufen und Register lokal prüfen.
4. Verbindung ohne Schreibzugriff mit `python scripts/idm_bridge_limit.py https://ha.example.org:8123 ENTRY_ID status` prüfen. Eigene Adresse und Anlagen-ID einsetzen. Steuerschlüssel verdeckt eingeben. Der Status zeigt den erlaubten Grenzwert, keinen aktuellen Messwert. Statt `status` den exakten Wattwert zum Begrenzen oder `release` zur Freigabe einsetzen.

### Steuerprotokoll und Wiederherstellung

- Bei beiden Aufrufen `X-IDM-Control-Key` mitsenden. `GET /limit` liefert einen einmaligen, 15 Sekunden gültigen Wert `nonce`, dazu `limit_w` und `lease_seconds`. Jede neue Abfrage ersetzt die vorherige Freigabenummer.
- Leeres `POST /limit` mit `X-IDM-Nonce` und `X-IDM-Limit-W` senden. Erlaubt sind der konfigurierte ganzzahlige Wattwert oder `release`. Keine Browser-, Weiterleitungs- oder URL-Parameter und keinen Anfragetext mitsenden. Bei unklarem Ergebnis keine automatischen Schreibwiederholungen auslösen.
- Nur das unterstützte, beschreibbare Modbus-Register 4108 in kW ist freigegeben. Der Ausgangswert muss −1 kW sein. Nach dem Schreiben liest die Integration das Register zurück. Wiederholen verlängert die fünf Minuten ohne erneutes Schreiben. Die Freigabe setzt nur eine passende eigene Grenze auf −1 kW zurück. Bei einer externen Änderung endet die Zuständigkeit. Beide Wörter von 4108 sind für gewöhnliche HA-Schreibbefehle einschließlich Rohzugriff gesperrt. Nur die ursprüngliche automatische Sitzung kann vorzeitig freigeben. Ein identischer Schreibvorgang außerhalb der Integration ist nicht erkennbar. Parallele Steuerungen vermeiden.
- Fehlende oder falsche Schlüssel, fremde Geräte, abgelaufene Freigabenummern und konkurrierende Grenzen werden abgewiesen. Bei 503 oder fehlender Antwort ist der Anlagenzustand unklar. Register 4108 lokal prüfen. Erfolgreiches Rücklesen bestätigt allein den Registerwert.
- Home Assistant versucht die Freigabe nach fünf Minuten ohne Verlängerung. Automatische Sitzungen ab 0.41.1 behalten ihre Restlaufzeit bei Neuladen und Neustart. Ausfälle, Schreibsperren, Entfernen der Integration oder verlorene Speicherdaten können die Freigabe verzögern oder verhindern. **Eine automatische Rückstellung durch die Wärmepumpe ist über diese API nicht garantiert.** Bei Ausfall von Home Assistant oder Modbus am Regler prüfen. Integration erst nach bestätigter Rückstellung entfernen.
- Der Status zeigt die von der Bridge verwaltete Grenze (`owned_limit_w`) und eine ausstehende Freigabe (`release_pending`). Bei offener Freigabe sind Verlängerungen gesperrt. Wiederholte Anfragen verschieben den nächsten Freigabeversuch nicht.

### Automatisches LPC im Labor

Nur mit [Bridge 0.0.2](https://github.com/Xerolux/eebus-heatpump-bridge/blob/v0.0.2/docs/lpc.md) im Modus `lpc_control` und zusätzlicher ausdrücklicher Freigabe. Bei der Einrichtung beide Schlüssel getrennt speichern. Der konfigurierte HA-Wert muss mit `failsafe_w` und dem angeforderten Wattwert übereinstimmen. Andere aktive Vorgaben werden abgelehnt. Start und Verbindungsaufbau allein schreiben nichts. Bei Heartbeat-Ausfall kann eine bestehende Begrenzung bis zum Ende der Failsafe-Zeit weiterlaufen.

Die Abfrage liefert `lease_protocol: 1`. Für automatische Befehle stehen `X-IDM-Lease` (32 zufällige Hex-Zeichen in Kleinschreibung) und `X-IDM-Operation` (`acquire`, `renew`, `release`) zusammen im POST. Nur der ursprüngliche Vorgang darf die Begrenzung verlängern oder freigeben. Bei Bedarf die Bridge stoppen, den Steuerschlüssel widerrufen und die Freigabe am Regler prüfen.

### Erweiterungen ab 0.40.0

Im Lesemenü die Diagnose aktivieren. Speichern ersetzt oder widerruft den Leseschlüssel. Die Gruppe **EEBUS & Netzsteuerung** zeigt Bridge-Meldungen, Alter des LPC-Heartbeat, Leistung und Restzeit der HA-Freigabe. Die Meldung über X-IDM-Status ist eine unverbindliche Angabe des Leseklienten. Nach 35 Sekunden ist sie veraltet. Die geprüfte Mindeststillstandszeit in Minuten ermöglicht eine Schätzung nach erfasstem Zyklusende. Null schaltet die Schätzung aus. Eine fehlende oder abgelaufene Schätzung bestätigt keine Startfreigabe. Der Knopf sperrt den Zugang. Er beendet keine automatische Sitzung vorzeitig. Bei Störungen Register lokal prüfen.

Mit Bridge 0.0.3 erlaubt eine Untergrenze zusätzlich kleinere Werte bis zur Obergrenze. Null behält die feste Grenze bei. Vor einem Wechsel zuerst freigeben. Nach fünf falschen Schlüsseln in einer Minute pausiert der jeweilige Zugang eine Minute.

Für gegenseitiges TLS je Eintrag einen eigenen Port ab 1024 wählen. Vorher in `/config/bridge_tls/ENTRY_ID/` Serverkette `server.pem`, privaten Schlüssel `server.key` und ausschließlich die Client-CA dieser Bridge `client-ca.pem` ablegen. Der Listener bindet alle IPv4-Adressen. Firewall auf die Bridge begrenzen. Nur dieser Port bedient dann beide Schlüssel. Bei Fehlern gibt es keinen Rückfall. Nach Zertifikatswechsel neu laden.

Im Quellverzeichnis mit installierter API einmalig `python scripts/idm_technician_report.py --host LAN_IP --de neu` ausführen. Codes nur im lokalen Terminal eingeben. Auch bei Fehler sofort unter Infosystem 20005 löschen und SERVICE prüfen. Zum Offlinevergleich `python scripts/idm_technician_report.py --snapshot neu/snapshot.json --compare alt/snapshot.json --de vergleich` ausführen. report.html lokal öffnen und als PDF drucken. Δ zeigt Änderungen, der Strich fehlende Daten. Hinweise am Gerät prüfen. Berichte vertraulich behandeln.

### Automatischer Schlüsselwechsel ab 0.40.1

Im Lesemenü ausdrücklich freigeben. Die App 0.0.4 erneuert die Schlüssel nach 30 Tagen. Nur der Leseschlüssel darf direkt über 127.0.0.1 auf demselben Host erneuert werden. Für andere Verbindungen und jeden Steuerschlüssel ist der eigene mTLS-Port erforderlich. Während einer aktiven Begrenzung wartet die App. Der Wechsel ersetzt den bisherigen Schlüssel unmittelbar. Nur einen Client pro Freigabe verwenden. Bei Fehlern den Zugang widerrufen und neu einrichten. Der persönliche Home-Assistant-Zugang bleibt davon getrennt.

### Live-Prognose im frühen Versuchsstadium

Für ältere Bridge-Versionen bis 0.0.5. Seit 0.0.6 läuft die Beobachtung in der Integration. Sie benötigt keine Wetterfreigabe für die Bridge.

<a id="idm-smart-energy-optimizer"></a>

## iDM Predictive Advisor

[Acht Ansichten mit Beispieldaten ansehen](Predictive-Advisor#screenshots)

Seit 0.41.0 ein **frühes Experiment zur Beobachtung**. Standardmäßig aus. Updates behalten die bisherige Auswahl bei. Die Prognose kann falsch liegen. Es gibt keinen automatischen Wechsel zur Steuerung. Sollwerte, Register 4108 und Heizpläne bleiben unberührt. Andere Automationen laufen unabhängig weiter.

Unter **Einstellungen → Geräte & Dienste → IDM Heatpump → Konfigurieren → Berater & KI → Smart Energy Optimizer** Beobachten oder Simulieren wählen und `PROGNOSE` eingeben. Entitäts-IDs eintragen. Erforderlich ist stündliches Wetter in °C mit Bewölkung. Ergänzend lassen sich Einspeisung, PV-Erzeugung, Batterieentladung, AC THOR und der separate bivalente Heizstab (positive W oder kW), Ladestand (%), Verdichterlaufzeit (min), eine binäre Störmeldung und ein Warmwasserbereiter mit Ist- und Solltemperatur in °C angeben. Leistungswerte älter als 15 Minuten gelten als fehlend. Der dynamische Tarif der Integration unterstützt EUR/kWh und ct/kWh. Ein PV-Prognosesensor kann im Attribut `watts` ISO-Zeitstempel mit Zeitzone auf Watt abbilden.

Bei aktivem Predictive Advisor zeigt die Ansicht seinen 24-Stunden-Plan, sein Warmwasserfenster und seine Hinweise. Nach einer Heizkurvenänderung zeigt der Plan je Heizkreis den Fortschritt der [Beobachtungsphase](Predictive-Advisor) und den frühesten Bewertungstermin. Sie prüft alle 15 Minuten die aktuellen Messwerte. Die Freigabe zur Beobachtung ist separat und schaltet den Advisor weder ein noch aus. Die folgenden Regeln für die Bewertung der Wetterstunden gelten nur ohne aktiven Advisor. Dann bewertet die Integration Temperatur, Bewölkung oder PV-Prognose und bei vollständiger Abdeckung den Preis. Ab acht Messungen pro Ortsstunde lernt sie die durchschnittliche Einspeisung abzüglich Batterieentladung. Das beste Zeitfenster ist eine Schätzung fürs Heizen. Datenlücken, unbekannte oder aktive Leistungsgrenzen, EVU-Sperre, Störungen, Heizstabbetrieb, kurze Laufzeiten oder Batterieentladung können Empfehlungen verhindern. Standardmäßig sind für eine Warmwasserempfehlung mindestens 1 kW PV und Einspeisung, 30 % Ladestand und 2 °C Abstand zum Soll nötig. Daraus lässt sich keine Einsparung ableiten.

Administratoren sehen unter **iDM Predictive Advisor** in der Seitenleiste 14 Tage lokalen Verlauf und Begründungen. Ausschalten beendet die Erfassung und blendet die Anlage aus. Die gespeicherten Daten bleiben während der Pause auf dem Gerät. Alte Einträge entfallen beim nächsten aktiven Speichern.

Die erste Karte erklärt die letzte Empfehlung. Darunter stehen die Leistung der Wärmepumpe, PV-Erzeugung, Einspeisung und Akkustand zum Messzeitpunkt. Ohne aktiven Advisor zeigt das Wetterfenster die bestbewertete Stunde und löst keinen Start aus. Der Verlauf zeigt die elektrische Aufnahme in Watt. Zum Nachlesen der Begründungen einen Tag öffnen. Alte Messwerte zählen zum Verlauf. Nur neue vollständige Werte für Einspeisung und Batterieentladung fließen in das Stundenprofil ein.

Für den normalen Betrieb ist kein Import nötig. Die Funktion läuft ohne EEBUS-App und ohne API-Schlüssel. Zum Umzug zuerst das bisherige Journal exportieren. Dann die alte Prognosefreigabe entziehen. Angemeldete Administratoren können per POST an `/api/idm_heatpump/optimizer` JSON mit `entry_id` und `records` (bis zu 2.000 Journalzeilen mit je drei Feldern) senden. Nur aktuelle Prognosen und Ausfälle werden übernommen. Importe sind gekennzeichnet und vom Lernen ausgeschlossen. GET liefert die aktiven Verläufe. Bridge-Schlüssel bleiben getrennt.

### Betriebsarten und Auswertung ab 0.42.0

**Aus** ist der Standard. **Beobachten** behält einen bereits freigegebenen Verlauf bei. **Simulieren** ergänzt alle 15 Minuten eine hypothetische Entscheidung. **Automatik** ist reserviert. Es gibt weder eine Auswahl noch einen Befehl dafür. Nur die beiden lesenden Betriebsarten lassen sich mit `PROGNOSE` aktivieren. Der Advisor sendet auch bei positivem Ergebnis keine Befehle. Andere Automationen bleiben unabhängig.

Für die Hauslast den Verbrauch einschließlich Wallbox und weiterer Verbraucher ohne Wärmepumpe und Akku wählen. Separate Lastwerte dienen der Erklärung. Die gemessene Einspeisung enthält diese Lasten bereits. Nach acht Nachtwerten schätzt der Advisor aus dem Median zwischen 0 und 6 Uhr den Bedarf für sechs Stunden. Bei bekannter nutzbarer Kapazität kann das die Mindestreserve erhöhen. Die 24-Stunden-Vorschau braucht vier Messungen je Ortsstunde und vollständige PV-Stundenwerte. Sie zieht Hausprofil und fehlende Akkureserve ab.

Im Heizbetrieb prüft die Simulation Freigabe, Störung, Heizstäbe, Laufzeit, Akku, Tarif, Komfort und Überschuss. Unklare Netzlage oder eine Leistungsgrenze verhindern ein Lastfenster. Eine Zusatzlast von 0 W nutzt den größeren Wert aus aktueller WP-Leistung und Mindestüberschuss als Annahme. Höchstens einmal pro Stunde wird ein virtuelles 15-Minuten-Fenster gerechnet. Beispiel mit 1.200 W, 30 Cent Bezug und bestätigten 10 Cent Einspeisung ergibt 0,3 kWh und theoretisch 6 Cent. Das setzt später vermiedenen Bezug voraus. Der nächste Messpunkt nach 13 bis 20 Minuten prüft den Überschuss erneut. Zwischenwerte und reale Einsparungen sind unbekannt.

Die Berichte zeigen rollierende 24 Stunden und sieben Tage. Laufzeit, Komfort und Heizstäbe sind Stichproben. Lücken über 20 Minuten zählen nicht. Für die Prognoseprüfung gelten lokale Kalendertage mit mindestens 90 % Abdeckung. Ab drei geeigneten Tagen korrigiert der Advisor Heizwärme und Heizstrom getrennt um höchstens 20 %. Der COP folgt aus beiden. Das Gebäudemodell vergleicht Raumtemperatur und Normalsoll des ersten verfügbaren Heizkreises. Ab acht Intervallen pro Gruppe zeigt es Abkühlung, Nachwärme und Zusammenhänge mit Sonne und Wind. Die geschätzte Zeit bis zur Komfortgrenze ist auf zwölf Stunden begrenzt und keine Garantie.

Lokale HA-Hinweise sind optional und standardmäßig aus. Je Anlass gibt es höchstens einen Hinweis in 24 Stunden, etwa bei vier Starts in einer Stunde, Kälte, Mehrverbrauch oder Netzgrenze. Es gibt keinen Versand an externe Dienste.

### Netzsignale und Ausblick

Die geöffnete Ansicht prüft die vorhandenen Messwerte jede Minute. Alle 15 Minuten wird eine Einschätzung gespeichert. Bei SG Rot pausiert die Empfehlung. Fehlender SG-Status verhindert einen positiven Warmwasserhinweis. Der 24-Stunden-Plan ist eine Prognose und hat keine Steuerfreigabe.

Die Live-Beobachtung protokolliert für bis zu 14 Tage maximal 4.096 Ereignisse. SG-Ready zeigt die vom Regler gemeldeten Farbwechsel ab dem ersten gültigen Messwert. Startwerte, Lücken und identische Meldungen zählen nicht. Zwischen zwei Abfragen können kurze Signale fehlen. Der Status allein beweist weder einen externen Schaltbefehl noch dessen Wirkung. Die Bridge-Schnittstelle protokolliert bestätigte Änderungen von Register 4108 in Watt. Eine Verlängerung zählt nicht erneut. Eine Freigabe und eine extern beobachtete Änderung sind getrennte Ereignisse. Die Herkunft eines API-Aufrufs ist damit nicht bewiesen. Simulationen und abgelehnte Anfragen stehen gegebenenfalls im App-Journal.

Bei aktivem Advisor lassen sich ab morgen 1, 3 oder 7 Kalendertage anzeigen. Grundlage sind stündliche Außentemperaturen oder ersatzweise der Mittelwert aus Tagesminimum und Maximum. Wärmebedarf ergibt sich aus der positiven Temperaturdifferenz zur Raumtemperatur (ersatzweise 21 °C), dem gelernten Wärmeverlust und der Tageslänge. Die Heizstromschätzung teilt den Wärmebedarf durch den beobachteten Heiz-COP. Warmwasser und Heizstab sind nicht eingerechnet. PV erscheint nur bei vollständiger Tagesabdeckung. Fehlende Daten werden nicht hochgerechnet. Die Ansicht ist experimentell und steuert nichts.

## Konfigurations-Wächter (ab 0.48.0-b1)

Rufe den Dienst `idm_heatpump.save_setpoint_snapshot` einmal auf, wenn die
Anlage so eingestellt ist, wie du sie haben willst. Von da an liest der
Enum-Sensor *Sollwert-Abweichung vom Snapshot* (`config_drift`) `ok`, solange
jeder bewachte Sollwert zum Snapshot passt, und `drift`, sobald einer
abweicht — Installateur, Reglermenü, Firmware-Update oder eine andere
Integration haben ihn geändert. Ein Repairs-Hinweis nennt die geänderten
Register; sein Behebungsflow übernimmt bestätigte Werte als neue Referenz.
Fehlende weiterhin bewachte Werte bleiben unbekannt statt übereinstimmend.
Der Repairs-Hinweis bleibt erhalten; ein lückenhafter oder veralteter
Snapshot kann die Referenz nicht ersetzen. Es werden keine zusätzlichen Register
abgefragt; nicht mehr beobachtete Referenzwerte bleiben unbekannt.
Zurückstellen bleibt deine Entscheidung.

Bewacht werden die schreibbaren Einstellungen, die die Anlage führt:
Heizkurven, Raum- und Vorlaufsollwerte, Modi, Grenzen, Schalter. Nicht bewacht
sind die Register, die die Integration aus Home-Assistant-Sensoren füllt
(Raumtemperatur, Feuchte, Speichertemperatur, Leistung), die Ziele des aktiven
Warmwasser-Boosts (auch vom Energiemanager genutzt) und die konfigurierten
Heizkreise des exklusiven Komfort-Zeitplans. Wird währenddessen ein neuer
Snapshot gespeichert, bleiben bisher gespeicherte Referenzen dieser weiterhin
vorhandenen Register unverändert; vorübergehende Zielwerte ersetzen sie nicht.
Ohne frühere Referenz bleibt ein solcher Sollwert ungespeichert, bis er außerhalb
der Automatik beobachtet werden kann. Ausstehende Bedienwerte sind keine Reglermesswerte. Zwei Gleitkommawerte unter 0,05 Abstand gelten als
derselbe Sollwert. *Diagnose herunterladen* listet jeden Sollwert mit Wert,
Einheit und Bereich unter `setpoints`, neben der gespeicherten Referenz — der
lokale Export der Anlageneinstellungen. Die lokale Referenz bleibt beim
Neuladen erhalten und wird nur beim Löschen dieses Integrationseintrags entfernt.

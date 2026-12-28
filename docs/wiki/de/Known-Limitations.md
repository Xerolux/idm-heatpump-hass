# Bekannte Einschränkungen

## Gerätekompatibilität

- Für den Navigator 10 liegt eine direkte Hardware-Bestätigung der Maintainer vor.
  Navigator 2.0 und Navigator Pro werden aufgrund des typisierten Registermodells
  erwartet, benötigen aber noch vollständige Diagnosen über aktuelle
  Firmware-Varianten hinweg.
- Ältere IDM-Regler ohne Navigator-Firmware werden **nicht** unterstützt
- Die Modbus-Registerzuordnung kann sich zwischen Firmware-Versionen leicht
  unterscheiden

## Modbus TCP

- Registerzugriffe benötigen **Modbus TCP**. Serielles Modbus RTU wird nicht unterstützt. Der Webzugriff bietet eigene Funktionen.
- Port und Slave-ID müssen korrekt konfiguriert sein
- Manche Regler-/Firmware-Kombinationen erlauben nur begrenzt parallele Modbus-Clients. Wenn Timeouts mit einem anderen Automationssystem zusammenhängen, teste mit gestopptem Client oder erhöhe das Abfrageintervall

## Schreibfrequenz

- Einige Modbus-Register liegen im EEPROM-Speicher des Reglers und erlauben über
  die Hardware-Lebensdauer nur begrenzte Schreibzyklen.
- Die Integration protokolliert eine Warnung, wenn dieselbe Registeradresse
  innerhalb von 5 Sekunden mehrfach beschrieben wird; das hilft, durchlaufende
  Automationsschleifen zu erkennen.
- Bei der rohen `write_register`-Aktion müssen Nutzer das Risiko ausdrücklich
  bestätigen. Kein automatischer Hard-Block verhindert häufige
  EEPROM-Schreibvorgänge — gehe mit unbekannten Adressen sorgfältig um.
- KNX-Befehle und im UI vorgemerkte Auswahlen für dasselbe Register werden
  getrennt vorgehalten. Beide laufen über denselben gesicherten Schreibpfad und
  werden nacheinander ausgeführt; der spätere Schreibzugriff gewinnt. Eine
  wartende Auswahl wird verworfen, wenn das Rücklesen einen Wert zeigt, den sie
  nicht erwartet.

## Ein Gerät pro Konfigurationseintrag

- Mehrere IDM-Wärmepumpen werden unterstützt. Jede Verbindung muss eine eindeutige Kombination aus Host, Port und Slave-ID haben.
- Bei mehreren Wärmepumpen am selben Bus: verwende separate Slave-IDs und lege für jede einen eigenen Eintrag an

## Schreibgeschützter Zugriff auf bestimmte Register

- Einige Register sind **schreibgeschützt** (z. B. Energiezähler, Temperaturfühler)
- Schreibversuche auf schreibgeschützte Register können einen Modbus-Fehler zurückgeben
- Die `write_register`-Aktion erlaubt absichtlich eine ausdrücklich bestätigte benutzerdefinierte Adresse, prüft aber weiterhin Datentyp und numerische Kodierung. Sichere Bereiche, EEPROM-Verhalten oder die Semantik unbekannter Adressen kann sie nicht ableiten — **nur für erfahrene Nutzer**

## Zonenmodule

- Unterstützt werden maximal **10 Zonenmodule** mit jeweils bis zu **8 konfigurierbaren Räumen**. Sechs Räume sind die aktuelle Navigator-10-Standardeinstellung; konfiguriere nur physisch vorhandene Räume.

## Modell- und Firmware-Nachweise

- Für den Navigator 10 liegt direkte Hardware-Abdeckung durch die Maintainer vor.
- Navigator 2.0 und Navigator Pro bleiben abhängig von vollständigen Community-Diagnosen über Firmware-Varianten hinweg.
- Eine antwortende Probe-Adresse allein beweist nicht zwingend, dass ein optionales Feature existiert; Sentinelwerte für Nicht-Verfügbarkeit werden berücksichtigt, wo Hardware-Nachweise existieren.
- Was der Regler mit einem Wert in `electric_heater_power` (76) tut, ist nur teilweise beobachtet: Auf dem Navigator 10 des Maintainers wurde ein Schreibzugriff mit 0,10 und 0,20 kW nachts ohne Überschuss (2026-12-23, mit Einverständnis des Besitzers) angenommen und zurückgegeben und bewegte nichts in der Modbus-Karte. Die Seite *PV Leistung*, das Verhalten bei echtem Überschuss und Werte nahe einer Heizstabstufe sind unbeobachtet; iDM dokumentiert eine Verwendung nur für den nativen Fronius-Ohmpilot-Weg ([#839](https://github.com/Xerolux/idm-heatpump-hass/issues/839)). Siehe [Smart Energy & Comfort](Smart-Energy-and-Comfort#leistung-des-e-heizstabs-register-76).
- Ein Heizkreis, der seinem Zeitprogramm folgt und gerade kühlt, zeigt seinen Heizsollwert weiter auf der Zahl-Karte und den Web-only-Karten, während die `hvac_action` des Thermostats für ihn Kühlen meldet. Die Kühl-/Heiz-Bedeutung des aktiven Modus des Kreises ist noch nicht beobachtet, darum wird kein betriebsartabhängiger Sollwert daraus abgeleitet (aus der Registerkarte gefolgert; nicht an der Anlage verifiziert).
- Siehe [Stabilität & Release-Reife](Stability-and-Release-Readiness) für die aktuellen Blocker, bevor das Beta-Label entfernt wird.
- Die Zonenmodul-Konfiguration ist nach der Ersteinrichtung über die Optionen anpassbar
- Räume ohne physischen Sensor können `-1.0` als Wert liefern (als nicht verfügbar markiert)

## Geplante Updates statt HA-Push-Updates

- Der Home-Assistant-Zustand wird über geplante Modbus- und optionale
  Web-Aktualisierungen aktualisiert. Die Integration stellt unangeforderte
  Regler-Ereignisse derzeit nicht als unmittelbare Home-Assistant-Push-Updates
  bereit.
- Änderungen, die anderswo vorgenommen werden, werden nach dem jeweiligen
  Aktualisierungsintervall sichtbar.

## Firmware-Version

- Die aktuelle Firmware-Version wird als Diagnose-Sensor (`firmware_version`) gelesen
- Auf dem Navigator 10 des Maintainers lehnt der Regler Register 4120 ab (Exception 2, gelesen am 2026-12-23); `firmware_version` ist dort nicht verfügbar, und die Version ist nur über die lokale Weboberfläche bekannt
- Firmware-Updates direkt aus Home Assistant sind **nicht** möglich
- Updates erfolgen über das **myIDM-Cloud-Portal** oder über einen **USB-Stick
  über das Service-Menü des Regler-Displays**, das dein Heizungsinstallateur
  oder der iDM-Service auf der Installateur-Ebene des Reglers bedient.
- Die drei vom Regler bereitgestellten lokalen Schnittstellen (Modbus TCP 502,
  Navigator HTTP 80, Navigator 10 WebSocket 61220) tragen **keinen**
  Firmware-Update-Endpunkt. Alle in Betracht kommenden WebSocket-Controller
  (`firmware`, `update`, `upgrade`, `software`, `usb`, `upload`,
  `maintenance`, `system.update`, `system.firmware`, `system.software`,
  `system.usb`) antworten mit `provided controller [...] is not supported!`.
  Siehe die [Navigator-Protokollanalyse](Navigator-Protocol-Analysis) für den
  vollständigen verifizierten Controller-Katalog.

## Wärmesenken-Sensoren ohne Trennwärmetauscher

Der Wärmesenken-Block (Rücklauf-/Vorlauftemperatur, Durchfluss,
Ladepumpen-Signal) existiert nur an Anlagen mit Trennwärmetauscher. Ohne ihn
meldet der Regler den Nicht-vorhanden-Sentinel (`-1.0`) für den ganzen Block,
und die Entities zeigen korrekt *nicht verfügbar*.

Das Durchfluss-Register (`heat_sink_flow_rate`, Adresse 1072) ist in den
älteren Revisionen der offiziellen IDM-Doku als UCHAR gelistet (Navigator 2.0
bis rev 12, Navigator 10 rev 0); neuere Revisionen haben es auf FLOAT
korrigiert — passend zum **wortgetauschten FLOAT32**, das Feldmessungen
(Diskussion #516) nachgewiesen haben. Vor Integration 0.23.0-b8 (idm-heatpump-api 2.14.4) las die
UCHAR-Dekodierung ein Byte des Low-Words des Floats: Auf Anlagen ohne
Trennwärmetauscher erschien ein scheinbares **0,0 L/min**, auf Anlagen mit
liveem Durchfluss signal wild springende, viel zu hohe Werte. Das Register
wird jetzt als Float gelesen: Echte Durchflusswerte werden korrekt angezeigt,
Anlagen ohne TWT melden *nicht verfügbar*, und wenn das Web-Supplement einen
Durchflusswert liefert, füllt er das nicht vorhandene Register automatisch
auf. An Anlagen ohne TWT und ohne Web-Durchflusszeile kann das Entity einfach
deaktiviert werden — mit der Wärmepumpe ist alles in Ordnung.

## Bewusst nicht implementiert

- **Kein vollständiger Modbus-Ersatz durch Web-only:** Navigator 10/Pro
  unterstützt ausgewählte Schreibaktionen, Klima- und Warmwasserkarten sowie
  KNX-Daten aus Web-Snapshots. Leistungsregister für berechneten COP,
  GLT-Weiterleitung und einmaliger Warmwasser-Boost benötigen weiter Modbus.
  Navigator 2.0 HTTP dient überwiegend als lesendes Supplement; die
  Uhrzeitaktion ist separat unterstützt. Siehe [Protokollfähigkeiten](Protocol-Capabilities).
- **Globales `force_update`:** Standardmäßig nicht aktiviert. Externe
  Zeitreihensysteme sollten Recorder-/InfluxDB-Konfiguration oder ausgewählte
  Hilfs-Sensoren verwenden, um unnötige Home-Assistant-Datenbanklast zu
  vermeiden.

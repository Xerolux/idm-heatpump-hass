# Datenaktualisierung

## Wie werden die Daten abgerufen?

Die Integration nutzt Modbus TCP, um Registerdaten direkt von der IDM-Wärmepumpe zu lesen. Anlagenkommunikation und Steuerung laufen **lokal**. Separat aktivierte KI-Anbieter, Telemetrie und Firmware-Abfragen haben eigene Einwilligungs- und Datenschutzgrenzen; siehe [KI-Berater](Experimental-AI-Adviser) und [Telemetrie](Telemetry).

Der Transport führt zusätzlich ein passives Zeitfenster der letzten 100 Anfragen. Seit 0.27.1 ergänzen typisierte Netzwerkfehler datensparsame Ursachenzähler unter `network_error_reasons`, neben den bisherigen Fehlerklassen. Wiederholungen und Anlagenabfragen bleiben unverändert. Sichtbar sind die Werte in der lokalen Diagnose oder mit erweiterter Kommunikationsdiagnose im Anfragedauer-Sensor. Siehe [Kennzahlen pro Anfrage](Troubleshooting#kennzahlen-pro-anfrage).

## Abfrage-Mechanismus

Die Integration verwendet den **DataUpdateCoordinator** von Home Assistant:

- Modbus-gestützte Entitäten teilen sich **eine koordinierte Aktualisierung**, die aus mehreren gruppierten Modbus-Anfragen besteht
- Modbus-Register werden nur gruppiert, wenn ihre Bereiche **exakt angrenzend und nicht überlappend** sind, mit bis zu 40 Modbus-Wörtern pro Anfrage
- Werte außerhalb der deklarierten Enum- oder numerischen Metadaten werden einzeln neu gelesen; bestätigte Problemregister bleiben für die aktuelle Client-Sitzung im Pfad der Einzelablesung
- Bekannte `sentinel_values` wie `-1`, `254` oder `255` bedeuten dort nicht verfügbar/ungenutzt, wo sie von den Register-Metadaten deklariert werden, und gelten nicht als korrupte Werte
- Der Koordinator aktualisiert nach jeder erfolgreichen Abfrage alle Entitäten gleichzeitig
- Optionale Web-Supplement-Daten nutzen einen eigenen Abfragezyklus und starten etwas nach der Modbus-Abfrage, damit beide Protokolle den Regler nicht exakt zur gleichen Zeit belasten.

## Entitätsbewusste Abfrage und Smart-Verbraucher

Bei Reglern mit Einmalanforderung für Warmwasser wird Register 1713 auch bei deaktiviertem Schalter abgefragt. Anhand des Zustands entscheidet die Integration, ob sie die Anforderung beim manuellen Boost-Abbruch zurücknehmen kann.

Der Abfrageplan behält die Register, die aktivierte Entitäten und deklarierte Hintergrund-Verbraucher benötigen. Die Smart-Energiestatistiken halten beide Leistungseingänge vor, selbst wenn ihre rohen Sensoren deaktiviert sind. Ein aktiver Komfort-Zeitplan behält ebenfalls seinen Heizkreis-Sollwert und gibt diese Anforderung beim Beenden wieder frei. Eine rohe Entität zu deaktivieren deaktiviert daher weder eine aktive Automation noch den Energiezähler; schalte stattdessen die entsprechende Funktion aus.

## Anlagenereignisse und Geräte-Trigger

Nach jeder erfolgreichen Abfrage – und nach jedem reinen Web-Schnappschuss im Web-only-Betrieb – vergleicht der Koordinator den neuen vollständigen Schnappschuss mit dem vorherigen und feuert für jede erkannte Kante ein `idm_heatpump_event`-Ereignis auf dem Home-Assistant-Ereignisbus: Verdichter gestartet/gestoppt, Abtauung gestartet/beendet, Betriebsart geändert, Störung aufgetreten/behoben und Controller-Meldung geändert. Die Ereignis-Nutzlast trägt die Registry-ID des Hauptgeräts des Eintrags sowie den Ereignistyp und seine Details (zum Beispiel die zugeschalteten Verdichter, die bisherige und die neue Betriebsart oder den internen Meldungscode mit seinem decodierten Text).

Der Vergleich braucht einen vorherigen Schnappschuss: Die erste Abfrage nach einem Neuladen gleicht nur ab und meldet nichts. Nach fehlgeschlagenen Abfragen meldet die nächste erfolgreiche Abfrage die Änderungen seit dem letzten vollständigen Schnappschuss. Weil der Regler für jede Abtauung den Verdichter stoppt und neu startet, gehört dieser Neustart zu den Abtau-Ereignissen und wird nicht als separater Verdichterstart gemeldet. Die Funktion beobachtet nur Register; sie schreibt nie in die Wärmepumpe.

In einem reinen Web-Eintrag existieren nur die Verdichter-Ereignisse, weil die Weboberfläche des Reglers nur den Verdichterzustand in den Snapshot übernimmt; die Abtau-, Betriebsart-, Stör- und Meldungs-Ereignisse benötigen die Modbus-Registerkarte.

Jeder Ereignistyp wird im Automations-Editor als Geräte-Trigger des Hauptgeräts des Eintrags angeboten (mit übersetzten Namen). Optionale Sub-Geräte des Eintrags bieten bewusst keine Trigger, weil die Ereignisse immer die ID des Hauptgeräts tragen. Automatisierungen, die rohe Trigger bevorzugen, können direkt auf den Ereignistyp `idm_heatpump_event` lauschen und auf `event_data` filtern.

## Konfiguriertes Intervall

Das Abfrageintervall ist **frei konfigurierbar** (5–300 Sekunden, Standard: 10 Sekunden):

- **Einstellungen → IDM Heatpump → Konfigurieren → Abfrageintervall**
- Kürzere Intervalle liefern schnellere Updates, erzeugen aber mehr Netzwerkverkehr
- Empfehlung: 10–30 Sekunden für den normalen Betrieb

Optionale Web-Supplement-Daten haben ein eigenes Intervall (Standard: 30 Sekunden). Sie werden nur verwendet, wenn Web-Supplement-Daten aktiviert sind und eine lokale Navigator-Web-PIN konfiguriert ist.

Der erfolgreiche Web-Client für Navigator 2.0 oder Navigator 10/Pro wird zwischen den Web-Abfragen wiederverwendet. Eine fehlgeschlagene oder abgelaufene Sitzung wird verworfen und mit demselben bekannten Protokoll neu aufgebaut. Beide Protokolle werden nur getestet, solange die Variante unbekannt ist, oder wenn Einrichtung/Rekonfiguration/Reparatur eine frische Verbindungsvalidierung durchführt.

Die Raumtemperatur-Weiterleitung wird, wenn aktiviert, außerhalb der normalen Lese-Abfrage behandelt. Ausgewählte Home-Assistant-Temperatursensoren werden bei Zustandsänderungen in die passenden externen Raumtemperatur-Register geschrieben und periodisch aufgefrischt (Standard: 300 Sekunden).

## Verfügbarkeit von Entitäten

Eine Entität wird als **nicht verfügbar** markiert, wenn:
- die Verbindung zur Wärmepumpe unterbrochen ist
- das Modbus-Register einen seiner deklarierten Nicht-verfügbar-Sentinelwerte zurückgibt (zum Beispiel `-1.0`, `254` oder `255`, je nach Register)
- die Option „Unbenutzte Sensoren ausblenden“ eine bereits als ungenutzt bekannte Entität bei der Einrichtung auslässt; eine Entität, die später einen deklarierten Sentinelwert zurückgibt, wird nicht verfügbar
- ein Web-Supplement-Sensor im letzten erfolgreichen Web-Schnappschuss keinen Wert hat

## Schreiboperationen (schreibbare Entitäten)

Zahl-, Auswahl- und Schalter-Entitäten können Werte auf die Wärmepumpe schreiben:
1. Der neue Wert wird sofort **optimistisch** in der Benutzeroberfläche angezeigt
2. Danach wird eine vollständige Aktualisierung ausgelöst, um den tatsächlichen Gerätezustand zu bestätigen
3. **EEPROM-geschützte Register** dürfen nur einmal pro Minute beschrieben werden, um Hardwareverschleiß zu vermeiden

Heizkreis-Thermostate setzen außerdem voraus, dass das gewählte Profil zum
übertragenen Modus passt. Das wird in der Schreibwarteschlange und vor einem
erneuten Versuch geprüft, ohne das Schreibintervall zu verkürzen.

## Fehlerbehandlung

- Bei Verbindungsfehlern wird automatisch ein **Reparaturproblem** in Home Assistant erstellt
- Sobald die Verbindung wiederhergestellt ist, verschwindet das Reparaturproblem automatisch
- Der DataUpdateCoordinator protokolliert Verbindungsfehler einmalig (nicht in jedem fehlgeschlagenen Zyklus)
- Füllt das Web-Supplement Register, die Modbus als nicht vorhanden meldet, wird der gefüllte Satz in einer Debug-Zeile genannt, sobald er sich ändert — nicht bei jeder Abfrage ([#516](https://github.com/Xerolux/idm-heatpump-hass/discussions/516), [#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804))
- Nur einfache B33/B34-Webwerte dürfen fehlende Wärmepumpenregister im Mischbetrieb ergänzen; separate Zwischenkreiswerte werden nicht eingesetzt. Die reine Web-Brücke besitzt einen expliziten Paarvorrang und Quellenmetadaten (#887). Siehe [Lokale Weboberfläche](Local-Web-Interface).
- Ausgeschöpfte Timeout-/Keine-Antwort-Fehlschläge brechen die Abfrage ab und lösen den normalen Reparaturablauf aus; sie zählen nie als dauerhafte Fehler einzelner Register
- Gateway-Exceptions (0x0A/0x0B) – ein Proxy, der den Regler nicht erreicht, oder dessen Schutzschalter offen ist – brechen die Abfrage ebenso ab und zählen nie gegen einzelne Register. Register, die die Bibliothek während eines Ausfalls aufgegeben hat, werden gelesen, sobald die Verbindung wieder steht ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278))
- Acknowledge und Server Device Busy (0x05/0x06) werden auf derselben Verbindung wiederholt und brechen die Abfrage dann ebenso ab. Seit idm-heatpump-api 2.26.0 bewirken sie nicht mehr, dass die Bibliothek jedes Register der Gruppe einzeln liest und die Register nach drei Abfragen streicht
- Nicht unterstützte optionale Adressen werden isoliert und bei späteren Abfragen übersprungen, statt sämtliche unterstützten Daten fehlschlagen zu lassen
- Web-Supplement-Fehler werden separat protokolliert und brechen den Modbus-Aktualisierungspfad nie ab. Eine falsche PIN wird direkt während der Einrichtung/Rekonfiguration gemeldet.

## Raumtemperatur-Weiterleitung

Die optionale Raumtemperatur-Weiterleitung schreibt Home-Assistant-Sensorwerte in die externen IDM-Raumtemperatur-Register je aktivem Heizkreis. Sie nutzt eine Standardtoleranz von 0,2 °C, um unnötige wiederholte Schreibvorgänge zu vermeiden, und überspringt ungültige, nicht verfügbare, nicht-numerische oder außerhalb des Bereichs liegende Werte.

Die Weiterleitung ist standardmäßig deaktiviert und startet erst, wenn mindestens ein Heizkreis in den Integrationsoptionen eine ausgewählte Home-Assistant-Temperatur-Entität hat.

Jeder Heizkreis akzeptiert mehrere Quell-Entitäten; der Forwarder mittelt sie (auf 0,1 K gerundet), addiert den konfigurierten Offset des Heizkreises und schreibt das Ergebnis. Sind alle Quellen eines Heizkreises nicht verfügbar oder abgeschaltet, wird stattdessen der dokumentierte Kein-Wert-Sentinel des Registers geschrieben, damit der Regler auf seine eigene Regelung zurückfällt, statt einer veralteten Raumtemperatur zu vertrauen. Lehnt die Bibliothek oder der Regler den Sentinel ab, wird das je Heizkreis einmal gemeldet und nicht in jedem Intervall wiederholt ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)). Der Sentinel liegt unterhalb des zulässigen Bereichs des Registers, deshalb trägt der Schreibvorgang das ausdrückliche Opt-in der Gerätebibliothek; bis 0.35.0 lehnte die Bereichsprüfung ihn ab ([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819)). Ein Laufzeit-Hauptschalter und ein Schalter je Quelle pausieren oder formen die Weiterleitung, ohne den Eintrag neu zu laden; ein konfiguriertes Saisonfenster begrenzt die Schreibvorgänge zusätzlich nach Datum. Siehe [Konfiguration](/docs/de/Configuration/#raumtemperatur-weiterleitung) für Optionen und Laufzeitsteuerung.

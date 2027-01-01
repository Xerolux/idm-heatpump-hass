# Einrichtung und Konfiguration Schritt für Schritt

Folge der Ersteinrichtung der Reihe nach oder springe direkt zum gewünschten Bereich. Die Bilder zeigen **IDM Heatpump 0.44.0–0.44.1** in Home Assistant 2026.11.0 mit einem simulierten Navigator 10. Adressen, Sensoren und Suchergebnisse sind Beispiele. Verwende die Werte deiner Anlage.

<video class="flow-video" controls playsinline preload="none" width="100%" poster="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/poster.jpg" aria-label="Einrichtung und Konfiguration Schritt für Schritt"><source src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/walkthrough.mp4" type="video/mp4"><track kind="captions" src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/walkthrough.vtt" srclang="de" label="Deutsch"></video>

[Video ansehen oder herunterladen](https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/walkthrough.mp4) · [Untertitel](https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/walkthrough.vtt) · 1:48 · Deutscher Kommentar mit synthetischer Stimme

**Videokapitel** · 0:00 Einrichtung · 0:30 Optionen · 0:39 Kalender · 0:50 Energie · 1:00 Sensoren · 1:11 Berater · 1:21 Freigaben · 1:38 Diagnose

Für den ersten Überblick aktiviere in der Zusammenfassung den **Anlagenschreibschutz**. Klappe unten die gewünschten Bilder auf. Ein Klick öffnet die volle Größe. Die [Konfigurationsreferenz](Configuration) erklärt die einzelnen Werte.

## Erste Verbindung

**Einrichtungsweg wählen**

Öffne nach der [Installation](Installation-and-Setup) **Einstellungen → Geräte & Dienste → Integration hinzufügen** und suche nach **IDM**. Kennst du die Adresse, wähle die manuelle Eingabe. Bei einem automatisch gefundenen Regler kann das Formular schon vorausgefüllt sein.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/start.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/start.png" alt="Einrichtungsweg wählen" width="560" loading="lazy"></a></figure>

**Lokales Netz durchsuchen**

Gib das Netz der Wärmepumpe in CIDR-Schreibweise an. Prüfe den Vorschlag besonders bei Home Assistant im Container. Durchsuche nur eigene oder von dir betreute Netze.

<details class="flow-shot"><summary>Bild 02 · Lokales Netz durchsuchen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/scan.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/scan.png" alt="Lokales Netz durchsuchen" width="560" loading="lazy"></a>

</details>

**Treffer auswählen**

Ein offener Modbus-Port ergibt zunächst einen möglichen Treffer. Wähle die passende Adresse. Im nächsten Formular kannst du sie prüfen und die Verbindung testen.

<details class="flow-shot"><summary>Bild 03 · Treffer auswählen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/results.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/results.png" alt="Treffer auswählen" width="560" loading="lazy"></a>

</details>

**Verbindungsdaten eintragen**

Vergib einen eindeutigen Namen. Trage Regleradresse, TCP-Port und Slave-ID ein. Häufig passen **502** und **1**. Bei einem Proxy trägst du dessen Modbus-Adresse ein und für den Webzugriff die direkte Adresse des Reglers. Die Web-PIN ist der lokale Netzwerkcode vom Navigator-Display.

<details class="flow-shot"><summary>Bild 04 · Verbindungsdaten eintragen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/manual.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/manual.png" alt="Verbindungsdaten eintragen" width="560" loading="lazy"></a>

</details>

**Fehlende PIN korrigieren**

Bei eingeschaltetem Webzugriff ist die lokale PIN erforderlich. Für reinen Modbus-Betrieb schaltest du den Webzugriff aus. Halte die PIN geheim. Das myIDM-Passwort und Einmalcodes funktionieren hier nicht.

<details class="flow-shot"><summary>Bild 05 · Fehlende PIN korrigieren</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/validation.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/validation.png" alt="Fehlende PIN korrigieren" width="560" loading="lazy"></a>

</details>

**Erkennung und Schreibschutz prüfen**

Mit Modbus ist **Standard** für lokales Lesen und Steuern vorausgewählt. **Erweitert** ergänzt lokale Analysen und den Predictive Advisor. Prüfe Heizkreise und Anzahl der Zonenmodule. Lass die Navigator-Auswahl auf Automatik, sofern die Erkennung stimmt. Im Beispiel erkennt Modbus zwei Kreise, während die Softwareversion über Web fehlt. Aktiviere für den Einstieg den **Anlagenschreibschutz**. Bereits gestartete Aktionen dürfen ihren Ausgangszustand wiederherstellen.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/review.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/review.png" alt="Erkennung und Schreibschutz prüfen" width="560" loading="lazy"></a></figure>

**Baureihe auswählen**

Nutze die Baureihe vom Typenschild. Sie beschreibt die Wärmepumpe für den optionalen Firmwarevergleich und die Telemetrie. Den Navigator-Reglertyp wählst du separat.

<details class="flow-shot"><summary>Bild 07 · Baureihe auswählen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/family.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/family.png" alt="Baureihe auswählen" width="560" loading="lazy"></a>

</details>

**Genaues Modell auswählen**

Wenn eine Rückfrage erscheint, wähle die genaue Leistungsvariante aus. Bei einem bereits erkannten Modell derselben Serie entfällt diese Seite.

<details class="flow-shot"><summary>Bild 08 · Genaues Modell auswählen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/model.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/model.png" alt="Genaues Modell auswählen" width="560" loading="lazy"></a>

</details>

**Anderes Modell angeben**

Wähle **Anderes Modell** und übernimm die Typbezeichnung. Lass Seriennummern, Adressen und Namen weg.

<details class="flow-shot"><summary>Bild 09 · Anderes Modell angeben</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/custom.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/custom.png" alt="Anderes Modell angeben" width="560" loading="lazy"></a>

</details>

**Bereiche zuordnen und abschließen**

Nach dem Speichern bietet Home Assistant gegebenenfalls Gerätenamen und Bereiche an. Ordne sie zu oder überspringe den Schritt. Prüfe anschließend unter Geräte & Dienste, ob der Eintrag erscheint.

<details class="flow-shot"><summary>Bild 10 · Bereiche zuordnen und abschließen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/finish.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/finish.png" alt="Bereiche zuordnen und abschließen" width="560" loading="lazy"></a>

</details>

## Wenn Modbus nicht antwortet

**Erneut versuchen oder Webzugriff nutzen**

Prüfe zuerst, ob Modbus TCP am Regler aktiviert ist. Kontrolliere dann Host, Port und Slave-ID. Mit PIN kann der Dialog den reinen Webbetrieb anbieten. Das Bild zeigt eine simulierte Ablehnung. Aktiviere für reines Mitlesen im nächsten Schritt den Schreibschutz. Welche Bedienelemente dein Regler unterstützt, steht unter [Lokale Weboberfläche](Local-Web-Interface).

<details class="flow-shot"><summary>Bild 11 · Erneut versuchen oder Webzugriff nutzen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/fallback.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/fallback.png" alt="Erneut versuchen oder Webzugriff nutzen" width="560" loading="lazy"></a>

</details>

**Web-Abfrage einstellen**

Wähle Web-Abfrageintervall und Schreibschutz. Verfügbar sind nur Daten der Weboberfläche. Sobald Modbus funktioniert, öffne **Neu konfigurieren → Verbindungseinstellungen ändern** und teste erneut.

<details class="flow-shot"><summary>Bild 12 · Web-Abfrage einstellen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/web-only.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/web-only.png" alt="Web-Abfrage einstellen" width="560" loading="lazy"></a>

</details>

## Die richtige Einstellung finden

**Zahnrad oder Drei-Punkte-Menü?**

Öffne **Einstellungen → Geräte & Dienste → IDM Heatpump**. Das Zahnrad am Eintrag öffnet die Optionen. Die drei Punkte direkt daneben führen zu **Neu konfigurieren**. Die Demo zeigt mehrere Untergeräte.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/entry.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/entry.png" alt="Zahnrad oder Drei-Punkte-Menü?" width="760" loading="lazy"></a></figure>

**Einen von fünf Bereichen öffnen**

Ein Häkchen bedeutet eingeschaltet, ein Strich ausgeschaltet. Die Symbole zeigen die Konfiguration. Die aktuelle Verbindung prüfst du über die Diagnose. Öffne einen Bereich und klappe die benötigten Zeilen auf. Speichern lädt den Eintrag neu.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/menu.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/menu.png" alt="Einen von fünf Bereichen öffnen" width="560" loading="lazy"></a></figure>

**Neue Schreib- oder Beta-Funktion prüfen**

Lies bei einer Rückfrage, was die neu eingeschaltete Funktion verändern kann. Steuert bereits ein anderes System dieselbe Funktion, schließe den Dialog und kläre zuerst die Zuständigkeit. Gewöhnliche Änderungen lassen sich direkt speichern.

<details class="flow-shot"><summary>Bild 15 · Neue Schreib- oder Beta-Funktion prüfen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/notice.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/notice.png" alt="Neue Schreib- oder Beta-Funktion prüfen" width="560" loading="lazy"></a>

</details>

## 1 · Anlage und Sicherheit

**Heizkreise, Intervall und Schreibschutz**

Lass **A** ausgewählt und ergänze nur verbaute Kreise. Starte mit dem bisherigen Abfrageintervall. Für reine Beobachtung bleibt der Schreibschutz an. Um nur das Intervall zu ändern, genügt dieses Formular.

<details class="flow-shot"><summary>Bild 16 · Heizkreise, Intervall und Schreibschutz</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/plant.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/plant.png" alt="Heizkreise, Intervall und Schreibschutz" width="560" loading="lazy"></a>

</details>

**Kalender wieder einblenden**

Hinterlege beim unterstützten Navigator 10 die PIN über die Neukonfiguration. Aktiviere zusätzliche Webdaten, **Zeitprogramme des Reglers** und **Zeitprogramm-Kalender**. Für Stufensensoren allein bleibt der letzte Schalter aus. Prüfe die [Zeitprogramme](Time-Programs) nach der nächsten Aktualisierung.

<details class="flow-shot"><summary>Bild 17 · Kalender wieder einblenden</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/calendars.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/calendars.png" alt="Kalender wieder einblenden" width="560" loading="lazy"></a>

</details>

**Ausstattung und Zonen**

Wähle Standard (Vanilla) oder Erweitert (Smart). Gleiche Kaskade, Zonen und aktive Räume mit der Anlage ab. Raumzahlen oberhalb der gewählten Modulanzahl bleiben unberücksichtigt. Nutze den Differenzbetrieb nur für passende Kreise.

<details class="flow-shot"><summary>Bild 18 · Ausstattung und Zonen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/equipment.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/equipment.png" alt="Ausstattung und Zonen" width="560" loading="lazy"></a>

</details>

**Verbindungsart und Abfrage**

Prüfe vor Änderungen an Wiederholungen und Wartezeiten die Verbindungsart. Im reinen Modbus-Betrieb bleiben Webabfragen aus. Ändere jeweils einen Zeitwert und prüfe das Ergebnis in der Diagnose.

<details class="flow-shot"><summary>Bild 19 · Verbindungsart und Abfrage</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/transport.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/transport.png" alt="Verbindungsart und Abfrage" width="560" loading="lazy"></a>

</details>

**Komfortzeitplan**

Prüfe Kreis, Zeitfenster und Solltemperatur. Der automatische Zeitplan kann Sollwerte schreiben. Bestätige die alleinige Steuerung nur, wenn kein anderer Zeitplan diese Werte regelt.

<details class="flow-shot"><summary>Bild 20 · Komfortzeitplan</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/comfort.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/comfort.png" alt="Komfortzeitplan" width="560" loading="lazy"></a>

</details>

## 2 · Energie, PV und Tarife

**Tarif und Heizkostenvergleich**

Wähle Strompreis und optional die PV-Prognose aus. Lege den Saisonstart fest und trage für die Vergleichsheizung Brennstoff, Preis und Wirkungsgrad ein. Ohne Vergleich lässt du die Brennstoffwahl aus.

<details class="flow-shot"><summary>Bild 21 · Tarif und Heizkostenvergleich</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/energy.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/energy.png" alt="Tarif und Heizkostenvergleich" width="560" loading="lazy"></a>

</details>

**Kosten und Mindestenergie**

Prüfe den festen Strompreis und den CO₂-Faktor. Die Mindestenergiegrenze verzögert die Anzeige von Perioden-Leistungszahlen, bis genug Energie erfasst ist.

<details class="flow-shot"><summary>Bild 22 · Kosten und Mindestenergie</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/costs.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/costs.png" alt="Kosten und Mindestenergie" width="560" loading="lazy"></a>

</details>

**Warmwasser mit Überschuss**

Prüfe zuerst die Quelle, dann Mindestüberschuss, Batteriereserve, Zieltemperatur und maximale Dauer. Die Automatik kann eine Warmwasserladung starten. Details unter [Smart Energy & Comfort](Smart-Energy-and-Comfort).

<details class="flow-shot"><summary>Bild 23 · Warmwasser mit Überschuss</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/surplus.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/surplus.png" alt="Warmwasser mit Überschuss" width="560" loading="lazy"></a>

</details>

**Leistungswerte weiterleiten**

Prüfe W und kW sowie die Vorzeichen von Batterieentladung und Netzbezug. Vergleiche die gewählten Werte mit dem Zähler, bevor du Schreibzugriffe aktivierst. Lass ungenutzte Quellen leer.

<details class="flow-shot"><summary>Bild 24 · Leistungswerte weiterleiten</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/power.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/power.png" alt="Leistungswerte weiterleiten" width="560" loading="lazy"></a>

</details>

## 3 · Sensoren und Weiterleitungen

**Werte zur Übertragung auswählen**

Die drei Schalter aktivieren Raumtemperatur, Luftfeuchte und Speichertemperatur getrennt. Richte zuerst die Quellen bei ausgeschalteter Weiterleitung ein.

<details class="flow-shot"><summary>Bild 25 · Werte zur Übertragung auswählen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/sensors.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/sensors.png" alt="Werte zur Übertragung auswählen" width="560" loading="lazy"></a>

</details>

**Raumfühler und Korrekturen zuordnen**

Ordne jeden Fühler seinem Heizkreis zu. Prüfe Saisonbeginn und -ende. Trage einen Korrekturwert nur bei bekannter Messabweichung ein. Er verändert den an den Regler gesendeten Wert.

<details class="flow-shot"><summary>Bild 26 · Raumfühler und Korrekturen zuordnen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/rooms.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/rooms.png" alt="Raumfühler und Korrekturen zuordnen" width="560" loading="lazy"></a>

</details>

**Feuchte- und Speichersensoren**

Wähle die Feuchtequelle aus und prüfe die Einbauposition jedes Speicherfühlers. Oben und unten sind getrennte Messpunkte. Entferne ungenutzte Zuordnungen.

<details class="flow-shot"><summary>Bild 27 · Feuchte- und Speichersensoren</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/sources.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/sources.png" alt="Feuchte- und Speichersensoren" width="560" loading="lazy"></a>

</details>

**Intervalle und Toleranzen**

Beginne mit den Vorgaben. Das Intervall bestimmt den Aktualisierungstakt, die Toleranz filtert kleine Änderungen. Prüfe nach dem Aktivieren die tatsächlich am Regler angezeigten Werte.

<details class="flow-shot"><summary>Bild 28 · Intervalle und Toleranzen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/timing.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/timing.png" alt="Intervalle und Toleranzen" width="560" loading="lazy"></a>

</details>

**KNX-Bridge**

Prüfe Senden und Empfangen getrennt. Empfangene Befehle können Einstellungen der Wärmepumpe ändern. Vergleiche Basisadresse und Überschreibungen mit ETS. Der Link unter der Basisadresse öffnet den [Gruppenadressgenerator](https://xerolux.github.io/idm-heatpump-hass/docs/knx-generator/) direkt.

<details class="flow-shot"><summary>Bild 29 · KNX-Bridge</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/knx.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/knx.png" alt="KNX-Bridge" width="560" loading="lazy"></a>

</details>

## 4 · Berater und KI

**Beratung und Automatik unterscheiden**

Wähle den vorausschauenden Berater und bei Bedarf Raumquellen aus. Diese Sensoren dienen den Empfehlungen. Temperaturen sendest du über Sensoren und Weiterleitungen an den Regler. Der experimentelle KI-Berater hat eigene Einstellungen.

<details class="flow-shot"><summary>Bild 30 · Beratung und Automatik unterscheiden</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/advice.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/advice.png" alt="Beratung und Automatik unterscheiden" width="560" loading="lazy"></a>

</details>

**Gebäude und Wetter**

Trage nur bekannte Auslegungswerte ein. Wähle für den Wetterhinweis eine verfügbare Wetter-Entität. Die Angaben helfen bei der Einschätzung des Wärmebedarfs.

<details class="flow-shot"><summary>Bild 31 · Gebäude und Wetter</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/building.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/building.png" alt="Gebäude und Wetter" width="560" loading="lazy"></a>

</details>

**Anlagenzustand und Taktung**

Betrachte Verdichterstarts und kurze Laufzeiten gemeinsam. Die Schwellen markieren auffällige Muster für die Prüfung. Sie begrenzen den Verdichter nicht.

<details class="flow-shot"><summary>Bild 32 · Anlagenzustand und Taktung</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/health.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/health.png" alt="Anlagenzustand und Taktung" width="560" loading="lazy"></a>

</details>

**Berichte und Lernen**

Lege Benachrichtigungen, Zeitplan, Lernen und Speicherlimit fest. Prüfe Sprache und Daten zuerst mit einem manuellen Bericht.

<details class="flow-shot"><summary>Bild 33 · Berichte und Lernen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/reports.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/reports.png" alt="Berichte und Lernen" width="560" loading="lazy"></a>

</details>

**Anbieter und Einwilligung**

Prüfe vor der Cloud-Einwilligung, welcher Dienst Daten erhält. Kontrolliere bei lokalem Betrieb die lokale Adresse. Veröffentliche keine Zugangsdaten oder Screenshots mit Schlüsseln. Siehe [KI-Berater](Experimental-AI-Adviser).

<details class="flow-shot"><summary>Bild 34 · Anbieter und Einwilligung</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/provider.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/provider.png" alt="Anbieter und Einwilligung" width="560" loading="lazy"></a>

</details>

**Beobachten oder simulieren**

Wähle den Modus oben im Formular. Öffne den Beobachtungsabschnitt, wähle eine Wetterquelle und bestätige das Einschalten oder Wechseln mit **PROGNOSE**. Beginne mit Beobachten. Die Simulation bewertet mögliche Aktionen ohne Eingriff in die Anlage.

<details class="flow-shot"><summary>Bild 35 · Beobachten oder simulieren</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/optimizer.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/optimizer.png" alt="Beobachten oder simulieren" width="560" loading="lazy"></a>

</details>

## 5 · Externe Schnittstellen

**Bestehende Rechte prüfen**

Das Menü zeigt Lese- und Steuerfreigaben getrennt. Lass beide aus, solange keine vertrauenswürdige Bridge sie benötigt. Die dunklen Balken in den nächsten beiden Bildern verdecken Eintrags-ID und erzeugte Schlüssel.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/interfaces.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/interfaces.png" alt="Bestehende Rechte prüfen" width="560" loading="lazy"></a></figure>

**Leistungs- und Tarifdaten lesen**

Nutze HTTPS. Aktiviere nur die benötigten Daten. Ein bestehender Schlüssel bleibt bis zum ausdrücklichen Austausch oder Widerruf gültig. Hinterlege einen Ersatz auch im Client und prüfe die Messwerte.

<details class="flow-shot"><summary>Bild 37 · Leistungs- und Tarifdaten lesen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/bridge-read.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/bridge-read.png" alt="Leistungs- und Tarifdaten lesen" width="560" loading="lazy"></a>

</details>

**Experimentelle Leistungsgrenze**

Eine Lesefreigabe erlaubt keine Steuerung. Mit dem Steuerschlüssel lässt sich die Leistung begrenzen und der Verdichter stoppen. Bei Verbindungsverlust kann die Grenze bestehen bleiben. Prüfe vor der Freigabe den erlaubten Client, die Grenzwerte und den Weg zur Rücknahme.

<details class="flow-shot"><summary>Bild 38 · Experimentelle Leistungsgrenze</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/bridge-control.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/bridge-control.png" alt="Experimentelle Leistungsgrenze" width="560" loading="lazy"></a>

</details>

**Einzelne oder beide Rechte widerrufen**

Wähle **Zugriff widerrufen** und markiere nur die zu entfernenden Schlüssel. Speichere und kontrolliere den Status im Menü. Prüfe eine aktive Begrenzung gesondert an der Anlage.

<details class="flow-shot"><summary>Bild 39 · Einzelne oder beide Rechte widerrufen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/revoke.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/revoke.png" alt="Einzelne oder beide Rechte widerrufen" width="560" loading="lazy"></a>

</details>

## Bestehenden Eintrag neu konfigurieren

**Wartungsaufgabe wählen**

Öffne die drei Punkte am Eintrag und **Neu konfigurieren**. Funktionen führt zu denselben fünf Bereichen. Wärmepumpen-Modell öffnet die oben gezeigte Baureihen- und Modellauswahl.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/reconfigure.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/reconfigure.png" alt="Wartungsaufgabe wählen" width="560" loading="lazy"></a></figure>

**Adresse oder PIN ändern**

Hat der Router eine neue Adresse vergeben, bearbeite hier den vorhandenen Eintrag. Prüfe bei Proxy-Betrieb den direkten Web-Host. Wenn du hier den Webzugriff abschaltest und speicherst, wird die hinterlegte PIN entfernt.

<details class="flow-shot"><summary>Bild 41 · Adresse oder PIN ändern</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/connection.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/connection.png" alt="Adresse oder PIN ändern" width="560" loading="lazy"></a>

</details>

**Ohne Speichern testen**

Wähle **Aktuelle Verbindung testen**. Lies die Ergebnisse für Modbus und Web getrennt. Im Beispiel antwortet Modbus erfolgreich. Der Webtest entfällt wegen der fehlenden PIN. Der Test lässt alle Einstellungen unverändert.

<details class="flow-shot"><summary>Bild 42 · Ohne Speichern testen</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/diagnostics.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/diagnostics.png" alt="Ohne Speichern testen" width="560" loading="lazy"></a>

</details>

**Optionale Anlagenberichte**

Lies vor der Entscheidung die Liste der übertragenen Felder. Die unveränderte myIDM-ID ordnet Berichte derselben Anlage zu. Der lokale Betrieb funktioniert auch ohne Berichte.

<details class="flow-shot"><summary>Bild 43 · Optionale Anlagenberichte</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/telemetry.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/telemetry.png" alt="Optionale Anlagenberichte" width="560" loading="lazy"></a>

</details>

**Optionaler Firmwarevergleich**

Prüfe diese Einwilligung getrennt. Der Vergleich beruht auf Beobachtungen aus der Community. Eine gemeldete Version ist weder ein offizielles Updateangebot noch eine Aufforderung zur Installation.

<details class="flow-shot"><summary>Bild 44 · Optionaler Firmwarevergleich</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/firmware.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/de/firmware.png" alt="Optionaler Firmwarevergleich" width="560" loading="lazy"></a>

</details>

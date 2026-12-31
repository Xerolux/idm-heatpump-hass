# Fehlerbehebung

Bei der Fehlersuche maskiert der Protokollfilter den Web-PIN im URL-Parameter `auth_code` auch bei abweichender Großschreibung, benannten Platzhaltern und als Argument übergebenen Ausnahmen. Prüfe Protokolle vor dem Teilen auf weitere persönliche Daten.

## Smart-Funktionen und Beta-Upgrades

| Symptom | Was du prüfen solltest |
|---------|------------------------|
| Die neuen Funktionsseiten fehlen | Prüfe die installierte Version in der Diagnose. Diese Anleitung beschreibt die Beta 0.17.2-b6. Der Download der Dokumentation oder eines ZIP aktualisiert HA nicht, solange die Integrationsdateien nicht installiert und HA nicht neu gestartet wurde. |
| Analytics-, Health- oder Comfort-Entitäten fehlen | Prüfe das Smart-/Vanilla-Profil und jeden optionalen Schalter. Mit aktivierter Gerätehierarchie findest du sie in der entsprechenden Funktionsgruppe. Deaktivierte optionale Funktionen entfernen ihre Registrierungen. |
| Energie- oder COP-Statistiken stoppen | Sowohl die elektrische als auch die thermische Leistungsmessung muss gültig sein. Lange Lücken werden ausgeschlossen; Zähler schätzen fehlenden Verbrauch nicht. Beta 6 hält benötigte Leistungsregister in der Abfrage, auch wenn die rohen Entitäten deaktiviert sind. |
| PV-Laden startet nicht | Prüfe das Smart-Profil, den Energy-Manager-Schalter, die Bestätigung der alleinigen Steuerung, die Leistungseinheiten, die Überschuss-/SOC-Schwellen, einen bestehenden Boost und die Sperrzeit der Automatik. Ein ausgewählter, aber nicht verfügbarer Überschuss-Sensor verhindert den Start. |
| PV-Laden läuft weiter, obwohl der Überschuss sinkt | Der Überschuss steuert nur den Start, nicht den weiteren Betrieb. Ein aktiver Boost folgt seiner Zieltemperatur, seinem Timeout und seinen Wiederherstellungsregeln. |
| Comfort läuft zu einem unerwarteten Zeitpunkt | Prüfe die Zeitzone von HA, die konfigurierten Heizkreise und sich nicht überschneidende tägliche Zeitfenster. Beta 6 verwendet die Zeitzone von HA; die Auswertung erfolgt ungefähr einmal pro Minute. |
| Der vorherige Raum-Sollwert wurde nicht wiederhergestellt | Eine manuelle Änderung verhindert die Wiederherstellung, wenn der aktuelle Sollwert vom zuletzt geplanten Wert abweicht. Prüfe den aktuellen Wert und konkurrierende Automations. |
| Health meldet beim Start kurzzeitig einen niedrigen COP | Sieh dir Leistung, Betriebsart und die nachfolgenden Messwerte an. Die aktuelle Prüfung ist eine Momentaufnahme und kann die Anlaufphase anzeigen. Ein kurzzeitiger Hinweis allein ist noch keine Fehlerdiagnose. |
| Wetterempfehlungen sind nicht verfügbar | Die ausgewählte Wetter-Entität muss brauchbare stündliche Vorhersagen für die nächsten sechs Stunden liefern. Der Berater kann fehlende Vorhersagedaten nicht ableiten. |

Verwende für eine Supportanfrage **Diagnose herunterladen** auf der IDM-Integration.
Sie enthält einen Installateurbericht, Laufzeitversionen, Abfragefehler und aktive
Health-Prüfungen mit geschwärzten Verbindungsgeheimnissen. Siehe
[Smart Energy & Comfort](Smart-Energy-and-Comfort) für Konfigurationsbeispiele.

## Saisonale Health-Prüfungen über das Energie-Buch

Mit aktiver Energietastatistik des Smart-Profils ergänzt der optionale
Health-Monitor vier Prüfungen, die das tageweise Energie-Buch lesen. Jede
bleibt konservativ: ohne Buch, ohne genug aufgezeichnete Tage oder ohne genug
Energie hinter dem Vergleich bleibt sie `unbekannt`, statt zu raten, und die
Attribute des Binärsensors zeigen die Zahlen hinter jedem Urteil.

| Prüfung | Schaltet ein, wenn | Evidence-Attribute |
|---------|--------------------|--------------------|
| **Standby-Leistung gestiegen** | Die mittlere Standby-Leistung der letzten Woche liegt mindestens 1,5× über dem Median des Vormonats **und** mindestens 10 W darüber — eins allein reicht nicht. Jedes Fenster braucht mindestens fünf volle Standby-Tage (ein Tag mit 4 h oder mehr Standby zählt). | `recent_power_w`, `reference_power_w`, `recent_days`, `reference_days`, Fenstertagen |
| **Heizstab an milden Tagen** | An milden Tagen (voll beobachtetes Außentemperaturmittel von mindestens 5 °C) der letzten Woche hat der Heizstab insgesamt 2 kWh oder mehr verbraucht. Unter drei milden Tagen gibt es kein Urteil. Anlagen ohne gelesenen Heizstabzähler bleiben still. | `heater_kwh`, `mild_days`, Schwellen |
| **Effizienz unter der Vorsaison** | Der Strom dieser Saison liegt, binweise gegen die kWh-je-kWh-Wärme der Vorsaison bei gleicher Außentemperatur verglichen, 15 % oder mehr über der Erwartung. Das Urteil öffnet erst mit mindestens 14 verglichenen Tagen, 10 kWh verglichener Elektrizität und 10 kWh Vorjahreswärme; zwischen 10 % und 15 % bleibt es offen. | `drop_percent`, `compared_days`, `compared_electrical_kwh` |
| **Warmwasser-Effizienz unter dem Vorjahr** | Die Warmwasser-COP der letzten 30 Tage liegt 15 % oder mehr unter demselben Kalenderfenster im Vorjahr. Beide Fenster brauchen mindestens 10 kWh Warmwasser-Strom. | `current_cop`, `previous_cop`, `drop_percent`, `window_days` |

Alle vier ziehen ihr Gewicht vom Gesundheitswert ab (15 Punkte für den
Saison-Effizienzvergleich, 10 Punkte für die anderen drei) und nennen sich in
den `top_issues` des Wert-Sensors. Sie beobachten nur — in die Wärmepumpe wird
nichts geschrieben.

## Verbindungsprobleme

### Den integrierten Verbindungstest ausführen

Öffne **Einstellungen → Geräte & Dienste → IDM Heatpump → Neu konfigurieren → Aktuelle
Verbindung testen**. Dies führt einen schreibgeschützten Test mit den gespeicherten
Einstellungen durch:

1. Ein bekanntes IDM-Modbus-Register wird mit der konfigurierten Slave-ID gelesen.
2. Schlägt das fehl, wird eine kurze DNS-/TCP-Prüfung durchgeführt, um die Netzwerkursache zu bestimmen.
3. Ist ein lokaler Web-PIN vorhanden, werden der Web-Endpunkt des Navigators und der PIN überprüft.

Der Test verändert weder den Konfigurationseintrag noch schreibt er auf die Wärmepumpe. Das
übersetzte Ergebnis benennt die fehlschlagende Stufe, und das Absenden des Ergebnisformulars
führt den Test erneut aus. Derselbe kategorisierte Grund wird ins Protokoll geschrieben, ohne
den PIN preiszugeben.

### „Hostname konnte nicht aufgelöst werden“

- Prüfe die Schreibweise des konfigurierten Hostnamens
- Stelle sicher, dass Home Assistant denselben lokalen DNS-/mDNS-Server wie dein Browser verwenden kann
- Konfiguriere die Integration mit der festen IP-Adresse der Wärmepumpe neu, um DNS-Probleme auszuschließen

### „Modbus-TCP-Verbindung abgelehnt“

Das Zielgerät hat TCP aktiv abgelehnt. Das ist das stärkste verfügbare Anzeichen dafür, dass
**Modbus TCP nicht aktiviert** ist oder der falsche Port verwendet wurde.

- Öffne auf dem Navigator/Regler **Gebäudeleittechnik
  (GLT) → Modbus TCP** und stelle es auf **Ein**
- Dieses Menü liegt auf der Installateur-Ebene des Reglers: **Bitte deinen
  Heizungsinstallateur bzw. den iDM-Service, Modbus TCP zu aktivieren** — die
  Integration schaltet es nie frei und stellt keinen Zugangscode bereit.
  Sobald dein Installateur die Aktivierung bestätigt, gehe unten weiter
- Verwende den TCP-Port **502**, sofern der Regler oder ein Proxy nicht anders konfiguriert wurde
- Starte den Navigator/Regler nach dem Aktivieren von Modbus neu, falls die Einstellung nicht sofort wirksam wird
- Wird ein Proxy verwendet, vergewissere dich, dass er auf dem eingegebenen Host und Port lauscht

Diese Einstellung muss an der **Wärmepumpe/dem Navigator** aktiviert werden, nicht an einem
PV-Wechselrichter. Siehe [Modbus TCP an der IDM-Wärmepumpe aktivieren](Installation-and-Setup#modbus-tcp-an-der-idm-warmepumpe-aktivieren)
für die vollständige Checkliste und offizielle iDM-Referenzen.

### „Zeitüberschreitung der Modbus-TCP-Verbindung“ oder „Endpunkt ist nicht erreichbar“

- Prüfe die **IP-Adresse** des IDM Navigators
- Stelle sicher, dass der Regler eingeschaltet ist
- Prüfe, ob eine Firewall, ein VLAN, ein Subnetz oder eine Routing-Regel Port 502 blockiert
- Pinge die IP-Adresse an: `ping <ip-of-navigator>`

Eine Zeitüberschreitung bedeutet, dass innerhalb von fünf Sekunden keine Antwort eingegangen
ist. „Nicht erreichbar“ bedeutet, dass das Betriebssystem einen Netzwerk-/Routing-Fehler
gemeldet hat.

### Verbindungsabbrüche

- Prüfe die Netzwerkverbindung (LAN-Kabel empfohlen)
- Erhöhe das Abfrageintervall (z. B. auf 30 Sekunden)
- Aktiviere die Debug-Protokollierung (siehe [Konfiguration](Configuration))
- Die auf tmodbus basierende Verbindung markiert eine abgebrochene Verbindung als getrennt und
  baut sie beim nächsten Vorgang wieder auf; die Wiederholungs-/Backoff-Strategie der API bleibt
  dabei wirksam. Treten weiterhin Abbrüche auf, prüfe die Stabilität des lokalen Netzwerks oder des WLAN.

Die Integration nutzt die gemeinsame Modbus-Verbindung von Home Assistant,
wenn deren Unit-API verfügbar ist: `source: homeassistant.modbus`,
`owns_socket: false`, `supports_shared_connection: true`. Falls der Anspruch
fehlschlägt, zeigen `source: modbus_connection.tmodbus`, `owns_socket: true`
und `supports_shared_connection: false` den privaten Fallback. Unterscheide
beide Fälle in der Diagnose, bevor du parallele Clients untersuchst.
Andere eigenständige Modbus-Clients können den Regler weiterhin zusätzlich belasten.

Sobald die Verbindung wieder steht, werden Register wieder gelesen, die die
Gerätebibliothek während des Ausfalls nach wiederholten Fehlerantworten nicht
mehr angefragt hat. Das Protokoll sagt das einmal an: `Reading 2 IDM register(s)
again that the library had given up on while the connection was down: ...`.
Ohne das blieben ihre Entitäten bis zum Neuladen der Integration nicht verfügbar.

### „Modbus-Gateway oder Proxy meldet, der IDM-Regler hat nicht geantwortet“

Die Exception-Codes 0x0A (*Gateway Path Unavailable*) und 0x0B (*Gateway Target
Device Failed to Respond*) stammen vom Gateway zwischen Home Assistant und der
Wärmepumpe, nie von der Wärmepumpe selbst: Die Anfrage hat kein Gerät erreicht,
das hätte antworten können. Ein Proxy antwortet so, wenn er sein Ziel nicht
erreicht oder wenn sein eigener Schutzschalter (Circuit Breaker) offen ist.
ModBridge öffnet den Breaker zum Beispiel nach fünf fehlgeschlagenen Anfragen
in Folge und beantwortet jede weitere mit 0x0B, bis seine Wartezeit vorbei ist
oder das Ziel wieder Verbindungen annimmt.

Die Integration behandelt eine solche Antwort als Verbindungsausfall, nicht als
Registerproblem:

- Kurze Ausfälle werden still wiederholt, und die Entitäten behalten ihren letzten
  Wert; ein längerer Ausfall löst wie sonst die Verbindungs-Reparaturmeldung aus,
  und die Entitäten sind bis zur nächsten erfolgreichen Abfrage nicht verfügbar.
- Ein Schreibvorgang, der auf diese Antwort trifft, gilt als *nicht zugestellt*
  (*IDM-Verbindung beim Registerschreiben fehlgeschlagen*), nicht als abgelehntes
  Register. Prüfe den Proxy, nicht die GLT-Freigabeliste.
- Danach bleibt kein Register übersprungen. Vor 0.37.1 rechnete die Bibliothek
  diese Antworten den Registern der ersten Abfragegruppe an und las sie bis zum
  Neuladen nicht mehr; dadurch wechselten diese Entitäten bei jedem Abfrageintervall
  zwischen nicht verfügbar und einem Wert.

Die Ursache steht im Protokoll des Proxys. Bei ModBridge nennt `Forward error:
failed after ...`, was das Ziel getan hat (zum Beispiel `connect: connection
refused`), und `Circuit breaker is OPEN` sagt, wann der Proxy das Weiterleiten
eingestellt hat. Prüfe danach die Route vom Proxy zum Navigator.

### „Keine gültige IDM-Registerantwort“

- Prüfe die **Slave-ID** (Standard: 1)
- Bestätige, dass Modbus-Zugriff aktiviert bzw. für externe Clients freigegeben ist
- Prüfe, ob andere Modbus-Clients gleichzeitig auf denselben Port zugreifen
- Starte den IDM Navigator nach dem Aktivieren von Modbus neu

Diese Meldung bedeutet, dass der TCP-Endpunkt erreicht wurde, die Einrichtungs-Abfrage aber
keine verwertbaren IDM-Registerdaten erhalten hat. Sie unterscheidet sich daher von einem
Netzwerk- oder Firewall-Fehler.

### Modbus ist an der Wärmepumpe nicht verfügbar

Gib während der Einrichtung die lokale Navigator-Web-PIN ein. Nach erfolgreicher
Authentifizierung kann `web_only` gewählt werden oder `auto` darauf zurückfallen.
Navigator 10/Pro bietet Web-Sensoren und unterstützte Betriebsarten-, Warmwasser-
und Heizkreissteuerungen einschließlich Störungsquittierung und Klima-/
Warmwasserkarten. Navigator 2.0 HTTP bleibt bis auf die gesonderte Uhrzeitaktion
auf den lesenden Betrieb beschränkt. Rohe Registerzugriffe, GLT-Weiterleitung
und einmaliger Warmwasser-Boost benötigen Modbus. Welche Entitäten verfügbar
sind, hängt auch von den tatsächlich gelieferten Web-Daten ab.
Siehe [Protokollfähigkeiten](Protocol-Capabilities).

### „Navigator-Web-PIN abgelehnt“

- Unter **Einstellungen → Reparaturen** öffnet die Schaltfläche *Beheben* des Hinweises
  direkt den PIN-Dialog: dort den aktuellen Code lokales Netzwerk eingeben oder die
  optionalen Web-Daten deaktivieren
- Oder öffne **Einstellungen → Geräte & Dienste → IDM Heatpump → Neu konfigurieren → Verbindungseinstellungen ändern**
- Prüfe am Navigator-Display **Einstellungen → Allgemeine
  Einstellungen → Netzwerkeinstellungen → Code lokales Netzwerk**
  (englisch: **Settings → General settings → Network settings → Local network code**)
- Gib diesen Code für das lokale Netzwerk in Home Assistant ein
- Verwende kein Cloud-/App-Passwort und keinen Zwei-Faktor-Authentifizierungscode
- Ein leerer Code für das lokale Netzwerk oder `0` deaktiviert den lokalen Web-Zugriff des Navigators
- Leere den PIN, wenn du bewusst nur mit Modbus betreiben willst

Die Reparaturbenachrichtigung und das Protokoll zur Laufzeit unterscheiden
Authentifizierungsfehler von Netzwerkfehlern. Die Reparaturaktion kann einen neuen PIN
überprüfen oder die optionalen Web-Daten deaktivieren. Der PIN selbst wird niemals protokolliert.

Nachdem ein Protokoll einmal funktioniert hat, wiederholt die normale Laufzeit-Wiederherstellung
bewusst nur genau dieses Navigator-2.0- bzw. Navigator-10/Pro-Protokoll. Sie schließt eine
fehlgeschlagene Sitzung und baut denselben Client neu auf, statt unbemerkt auf eine andere
Reglergeneration umzuschalten. Haben sich der Regler, das Firmware-Verhalten oder der
Web-Endpunkt geändert, führe **Neu konfigurieren → Verbindungseinstellungen ändern** aus, um
eine neue Erkennung durchzuführen.

### „Navigator-Weboberfläche konnte nicht gelesen werden“

- Bei direktem Modbus-Zugriff ist der Web-Host normalerweise dieselbe Wärmepumpen-IP
- Bei einem Modbus-Proxy aktiviere die Proxy-Option und gib die **ursprüngliche Wärmepumpenadresse** als Web-Host ein
- Stelle sicher, dass Home Assistant die lokale Weboberfläche des Navigators erreichen kann
- Leere den Web-PIN, um nur mit Modbus fortzufahren

Web-Authentifizierungsfehler und allgemeine Web-Verbindungsfehler erzeugen getrennte
Reparaturprobleme. Keiner von beiden stoppt eine funktionierende Modbus-Abfrage.

### Nur ein Modbus-Client zur gleichen Zeit

Der Modbus-TCP-Server des Navigators bedient genau eine aktive Verbindung.
Solange Home Assistant (oder ein anderer Client) verbunden ist, wird eine
zweite Verbindung — ein Probe-Skript, ein Modbus-Debug-Tool, eine weitere
Integration — nicht einfach abgewiesen: Sie kann den Basisblock lesen, aber
optionale Blöcke wie die Wärmesenken-Sensoren antworten ihr mit dem
Nicht-vorhanden-Sentinel (`-1.0`). Die damit gemessenen Werte sehen „kaputt"
aus, während der primäre Client weiterhin Live-Daten erhält. Wer die API
testen oder Register direkt an der eigenen Anlage auslesen will, stoppt dafür
zuerst die Integration (Config-Eintrag deaktivieren oder Home Assistant
stoppen) und verbindet sie danach wieder. Kein zweiter dauerhafter Client
neben dieser Integration betreiben.

### Der reine Web-Betrieb stellt weniger Entitäten bereit als erwartet

Der Funktionsumfang hängt vom Navigator und den bereitgestellten Web-Daten ab.
Navigator 10/Pro bietet Web-Sensoren sowie unterstützte Steuerungen für
Systemmodus, Warmwasser und Heizkreise, einschließlich Störungsquittierung und
Klima-/Warmwasserkarten. Navigator 2.0 über HTTP bleibt rein lesend. Rohe
Registerschreibzugriffe und einmaliger Warmwasser-Boost benötigen Modbus.
Fehlende Werte im letzten erfolgreichen Web-Schnappschuss bleiben unverfügbar.
Siehe [Lokale Weboberfläche](Local-Web-Interface) für die Grenzen je Modell.

## Probleme mit Entitäten

### Fehlende Entitäten

- Stelle sicher, dass die entsprechenden **Heizkreise** und **Zonen** in der Konfiguration aktiviert sind
- Eine Entität, die Home Assistant als *wiederhergestellt* oder „wird nicht mehr bereitgestellt" zeigt, wurde von einer früheren Integrationsversion angelegt und wird nicht mehr bereitgestellt; ihr heutiges Gegenstück hat, falls es eines gibt, eine andere Entitäts-ID. Lösche die wiederhergestellte Entität.
- Viele nicht verfügbare Entitäten sind an einer Anlage ohne optionale Module normal: Ein simulierter Navigator 10 mit einem Heizkreis hat 47 von 261
- Konfiguriere die Integration neu
- Starte Home Assistant neu

### Falsche oder absurde Werte (z. B. -3276.8°C)

- Notiere den Entitäts-/Registernamen, den angezeigten Wert, das Navigator-Modell und den Zeitpunkt der Beobachtung.
- Lade die Diagnose herunter und gib die installierten Integrations-/API-Versionen und erkannten Funktionen an.
- Gib nach Möglichkeit den Wert an, den der Navigator gleichzeitig angezeigt hat. Ein plausibler, aber abweichender Wert ist genauso wichtig wie eine offensichtlich absurde Zahl.
- Geh nicht davon aus, dass jeder Wert `254`, `255` oder `-1` fehlerhaft ist: Es sind nur dort gültige „nicht verfügbar“-Sentinels, wo die Register-Metadaten sie als solche ausweisen.
- Melde den Fall als [Bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md). Maintainer sollten die exakte FC03/FC04-Adresse/-Anzahl und die Rohwörter in Stapel- und Einzellesevorgängen vergleichen, bevor sie Datentyp- oder Adress-Metadaten ändern.

### „returned an invalid value during individual validation“ im Protokoll

Die Bibliothek schreibt diese Warnung, wenn ein Register einen Wert meldet, den ihre Dokumentation nicht beschreibt: keinen der aufgeführten Zustände oder außerhalb des dokumentierten Bereichs. Sie liest das Register allein noch einmal, lässt es bei dieser Aktualisierung weg und setzt seine Entität auf nicht verfügbar; Wiederholungen werden bis zu einem wieder gültigen Wert auf Debug-Ebene protokolliert.

- Vergleiche den Wert mit der Anzeige des Reglers und der [Registerkarte](Modbus-Register). Ein nicht dokumentierter Zustand ist eine [Fehlermeldung](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md) mit Diagnose-Download wert.
- Ein Fall ist geklärt: `smart_grid_status` (Adresse 90) antwortet mit `255`, solange das EVU-Sperrzeitprogramm eingeschaltet ist — das ist die Antwort „kein Wert", kein Fehler. Seit der Integration 0.44.5 mit `idm-heatpump-api` 2.28.2 wird dazu nichts protokolliert, und der Sensor *Smart Grid Status* ist schlicht nicht verfügbar; siehe [Steuerung durch den Netzbetreiber](Grid-Operator-Control#smart-grid-status-bei-eingeschaltetem-evu-sperrzeitprogramm).

### Werte mit dem GLT-Monitor des Navigators vergleichen

Öffne bei schwierigen Register- oder Schreibproblemen den **GLT-Monitor** am Navigator im
Bereich Gebäudeleittechnik/GLT. Menübezeichnungen und Zugriffsebene unterscheiden sich je
nach Regler und Firmware; möglicherweise ist der Fachmann-Zugriff erforderlich. Der Monitor
zeigt die Werte und die Kommunikation, die der Regler selbst sieht, und ist daher der beste
Vergleichspunkt auf dem Gerät für Home-Assistant-Diagnosen.

Erfasse beim Melden einer Abweichung gleichzeitig:

- Navigator-Generation, Firmware und Wärmepumpen-Modell
- Entitätsname und Bibliotheks-Registername, Adresse und Datentyp
- Home-Assistant-Wert und Zeitstempel
- Anzeigewert des Navigators und GLT-Monitor-Wert
- Ob der Wert in einem Stapel oder einzeln gelesen wurde
- Jedes System, das das Register schreiben kann, etwa Home Assistant, ein Wechselrichter,
  E3DC, Smartfox oder ein anderer GLT-Regler

Wechselt ein schreibbarer Wert zwischen zwei Werten hin und her, deaktiviere zuerst alle
anderen Schreiber. Eine sich wiederholende Änderung bedeutet oft, dass zwei Automations oder
Energy-Manager dasselbe GLT-Register beanspruchen; sie ist kein Beweis für einen falschen
Datentyp.

### PV nicht verbunden: Meldung 20300 bei Nullleistung

Ein gültiger **0-W-Wert** und eine **nicht verfügbare** Quelle sind verschiedene Fälle:

| Beobachtung | Bedeutung und nächster Schritt |
|---|---|
| Quelle liefert gültige 0 W; wiederholte Schreibvorgänge gelingen, aber 20300 kommt wieder | Der Regler könnte (nahezu) Nullleistung als fehlende Verbindung bewerten. Prüfe den standardmäßig ausgeschalteten [PV-Nullleistungs-Workaround](Configuration#optionaler-workaround-fur-pv-meldung-20300-bei-nullleistung). |
| Quelle ist nicht verfügbar, unbekannt oder ungültig | Die Weiterleitung überspringt sie. Stelle die Verbindung zur Quelle wieder her; der Workaround erfindet keinen Messwert. Prüfe nach einem HA-Neustart auch die Quellen schlafender Wechselrichter. |
| Eine Number-Entität zeigt den angeforderten Wert | Das kann eine optimistische HA-Aktualisierung sein und beweist allein weder Zustellung noch dauerhafte Speicherung im Regler. |
| Im Debug-Protokoll steht wiederholt `Forwarded external power pv_production = 0.0` | Jede Zeile folgt einem erfolgreich abgeschlossenen Schreibaufruf des Koordinators. Notiere die Zeitpunkte; ein unveränderter Quellzeitstempel beweist keinen Stillstand der Auffrischung. |
| Das Debug-Protokoll meldet eine aktive Schreibsperrzeit | Ein zusätzlicher Versuch wurde übersprungen. Prüfe, ob nachfolgende Vorgänge gelingen; das ist für sich keine Ablehnung des Reglers. |
| Ein Proxy/Cache oder ein weiterer Schreiber ist beteiligt | Notiere Route, Cache-Einstellungen und alle Schreiber. Ein Cache-Lesewert oder erfolgreicher Proxy-Austausch beweist keine dauerhafte Verarbeitung oder Anzeige im Regler. |

Aktiviere für eine begrenzte Beobachtung **Debug-Protokollierung aktivieren**
bei der Integration, warte mehrere Weiterleitungszyklen ab und deaktiviere sie
danach wieder. Vergleiche Quellwerte, erfolgreiche Schreibzeitpunkte und
Reglermeldungen gleichzeitig. Die nominelle Auffrischung beträgt drei Sekunden,
die registerbezogene Schreibsperrzeit zwei Sekunden. Buslast, Wiederholungen und
Quellereignisse beeinflussen die gemessenen Abstände. Daraus folgt keine
allgemeine Watchdog- oder Gültigkeitsdauer des Reglers.

Am 07.11.2026 blieb bei einem Navigator 10 mit Firmware
`T_NAV10_20.24-1580-g02a20b66f` Meldung 20300 trotz wiederholt erfolgreicher
Nullwert-Schreibvorgänge bestehen. Eine Minute lang gesendete **0,01 kW = 10 W**
ließen sie nach etwa 20 Sekunden ohne Quittierung verschwinden. Einen einzelnen
manuellen Schreibwert überschrieb die automatische Nullwert-Weiterleitung nach
etwa drei Sekunden; das war daher kein Dauertest. Nach dem kontrollierten Test
wurde die echte Quelle wiederhergestellt. Die normale Weiterleitung rundet kW
auf zwei Nachkommastellen; kleinere Wattwerte eignen sich hier nicht als
zuverlässig von null verschiedener Ersatzwert.

**Eine kontrollierte Versuchsreihe vom 10.11.2026 (gleiche Anlage, gleiche
Firmware)** klärte den tatsächlichen Mechanismus — es ist ein
**Eingefroren-Erkennung, kein Watt-Schwellwert**:

- **Ein statisches Register latched die Meldung nach rund zehn Minuten,
  egal welcher Pegel.** Statisch 0,01 kW latched um 15:18 nach 10:28;
  statisch 0,02 kW um 20:15:03 nach 10:27; statisch 0,05 kW um 20:02:51 nach
  9:39; das vor-workaround-statische 0,00 kW jede Nacht durchgehend. 10 W
  oder 50 W machen keinen Unterschied — nur die *Änderung* zählt.
- **Jede Registeränderung löscht die Meldung in Sekunden.** Ein Anstieg
  0,01 → 0,05 kW löschte sie nach 37 s (19:52:35 → 19:53:12); ein
  **Abfall** 0,05 → 0,01 kW nach 38 s (20:03:14 → 20:03:52); ein Abfall
  0,02 → 0,01 kW nach 19 s (20:15:15 → 20:15:34). Hoch oder runter, 10 W
  oder 50 W — Richtung und Pegel sind irrelevant. Die beobachtete Verzögerung
  ist im Wesentlichen das 30-Sekunden-Web-Poll-Intervall.
- Das erklärt die Beobachtung vom 07.11.: Dass „10 W sie nach 20 Sekunden
  löschten", war die **Änderung** von 0 auf 0,01 kW — und ihr späteres
  Wiederkommen das Wiedereinfrieren der Konstante. Eine konstante
  Ersatzleistung beliebiger Größe hält die Meldung nicht fern.
- **Das Register kann Werte unter 5 W nicht darstellen.** Es quantisiert auf
  die 10-W-Auflösung; eine 1-W-Quelle wird also exakt wie 0 W oder 2 W als
  0,00 kW geschrieben — live verifiziert: 1-W- und 2-W-Quellen ließen das
  Register jeweils exakt bei 0,00 kW, und ein 1↔2-W-Wechsel erzeugt
  *keine* für den Regler sichtbare Registeränderung. In der Dämmerung
  durchlief die gemappte Quelle 0,7–7,2 W; die Werte unter 5 W wurden als
  echte 0 W geschrieben, obwohl der Workaround aktiv war (er griff damals nur
  bei exakt null). Seit 0.27.0 wird jede gültige Produktion ersetzt, die zu
  null rundet.
- **Statische Null verhält sich anders als ein eingefrorener positiver
  Wert.** In der Versuchsreihe blieb ein statisches 0,00-kW-Register zwölf
  Minuten lang ohne Meldung, während jeder statische positive Wert innerhalb
  von rund zehn Minuten latchte — aber Nächte ganz ohne Workaround zeigen,
  dass ein dauerhaftes 0,00 kW die Meldung 20300 irgendwann doch auslöst.
  Der Herzschlag meidet beide Regime.
- **Ein alternierender Wert hält die Meldung fern.** Ein Wechsel von 10 ↔ 20 W
  mit einer Änderung mindestens alle ~80–127 Sekunden hielt die Meldung über
  die gesamte verifizierte Spanne von 11½ Minuten fern — deutlich über dem
  ~zehnminütigen Latch-Timer. Die längste ohne Latch verifizierte eingefrorene
  Spanne beträgt 127 Sekunden; die Minuten-Alternierung des Workarounds hat
  damit bequeme Reserve.
- Separat erschien an beiden Morgen um den Sonnenaufgang **20303:
  N2_SMARTMETER_NOTCONNECTED** und verschwand mit echter Produktion; das ist
  eine reglerseitige Zählererkennung, die das GLT-Register nicht adressiert.
  Die [Menüstruktur des Navigator 10](Local-Web-Interface#menustruktur-des-navigator-10)
  zeigt die Pfade zu PV-Quelle, GLT-Monitor und Meldungsdetails.

Der Workaround überträgt daher für gültige Null-Auflösungs-Produktion einen
**alternierenden 10/20-W-Herzschlag** statt einer Konstante. Das klärt weder
den separaten Batterie-/Anzeigebericht #493 noch die genaue Firmwarelogik oder
das Verhalten anderer Firmware-Versionen und Reglergenerationen.
[Feldnachweise](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.6.md).

Der optionale Workaround verändert ausschließlich gültige PV-Produktion, die
auf die Nullauflösung des Registers rundet (unter 5 W, positiv oder negativ),
bei der Übertragung. Fehlende Werte und Quellsensoren werden nicht ersetzt,
kein Überschuss erzeugt und die Hausverbrauchsberechnung bleibt unverändert.
PV-Statistiken des Reglers können den künstlichen Herzschlag trotzdem
enthalten. Ab 5 W aufwärts werden positive Messwerte wieder normal live
übertragen.

### Bedienelemente oder Aktoren scheinen zu fehlen

Schreibbare Funktionen erscheinen nicht alle als klassische „Aktoren“. Öffne das IDM-Gerät
und suche nach `number`-, `select`- und `switch`-Entitäten. Wähle in einer Automation
**Aktion hinzufügen** und wähle die Entitäts-Aktion (`number.set_value`,
`select.select_option`, `switch.turn_on`/`switch.turn_off`) oder eine IDM-spezifische Aktion.
Das erweiterte Schreiben roher Register ist bewusst nur über die risikobestätigte IDM-Aktion
verfügbar, die unter [Aktionen](Services) dokumentiert ist.

### Warum eine Entität nicht verfügbar ist (Home Assistant 2027.1)

Seit Home Assistant 2027.1 sagt der More-Info-Dialog einer nicht verfügbaren
Entität, was los ist und was zu tun ist: Die Entität ist deaktiviert, die
Integration kommt nicht zustande oder sie wird nicht mehr bereitgestellt.
Soweit bekannt, stehen dort auch der Zeitpunkt und der letzte bekannte Zustand.
Öffne den Dialog, bevor du einen Diagnose-Download sammelst. Viele
Diagnose-Entitäten dieser Integration sind auf einer Anlage ohne optionale
Module normal; Kacheln, die du nicht brauchst, lassen sich auf den Seiten
Wartung, Klima, Lichter und Sicherheit über den Stift und das Augen-Symbol
ausblenden.

### Werte aktualisieren sich nicht

- Prüfe das **Abfrageintervall** in den Optionen
- Durchsuche die Home-Assistant-Protokolle nach Fehlermeldungen
- Konfiguriere die Integration neu

### „IDM-Abfrage passt kaum in das Abfrageintervall“

Dieses Reparaturproblem erscheint, wenn das Lesen aller Register über mehrere Abfragen hinweg
mindestens 80 % des konfigurierten Abfrageintervalls beansprucht hat. Der Regler bekommt dann
zwischen den Anfragen fast keine Ruhezeit, was sich meist als Zeitüberschreitungen zeigt —
besonders wenn ein zweiter Modbus-Client die Wärmepumpe mitbenutzt.

Seit 0.27.0-b1 trägt der Hinweis eine **Beheben**-Schaltfläche: Die Integration leitet ein
konkretes vorgeschlagenes Intervall aus den aufgezeichneten Abfragedauern ab (das 95.
Perzentil geteilt durch die Warnschwelle, aufgerundet auf den nächsten 5-s-Schritt), der
Reparaturdialog füllt diesen Wert vor, und die Bestätigung schreibt die Option und lädt den
Eintrag einmal neu. Im selben Dialog lässt sich auch ein eigener Wert zwischen 5 und 300 s
wählen; ohne Bestätigung ändert sich nichts.

Was hilft, nach Wirkung geordnet:

1. **Erhöhe das Abfrageintervall** in den Integrationsoptionen. Die meisten Werte ändern
   sich weit langsamer, als eine 10-Sekunden-Abfrage vermuten lässt.
2. **Deaktiviere Entitäten, die du nicht verwendest.** Die Abfrage ist entitätsbezogen: Das
   Register einer deaktivierten Entität wird aus dem Abfrageplan entfernt, was den Zyklus
   direkt verkürzt.
3. **Prüfe auf einen zweiten Modbus-Client** (Energy Manager, eine weitere
   Home-Assistant-Instanz, ein KNX-Gateway), der gleichzeitig die Wärmepumpe abfragt.

Das Problem verschwindet von selbst, sobald die Abfragen wieder komfortabel im Intervall
bleiben. Um die zugrunde liegenden Zahlen zu sehen, aktiviere die **Kommunikationsdiagnose**
in den Optionen — sie legt die Abfragedauer und die Anzahl aktiv abgefragter Register als
Sensoren offen.

### Kennzahlen pro Anfrage

Seit 0.27.0-b1 stellt dieselbe Option zusätzlich die **Modbus-Anfragedauer (Zeitfenster)**
bereit: den Median der Dauer der letzten 100 physischen Modbus-Anfragen (FC03/FC04-Lesen,
FC16-Schreiben, FC01/FC05-Coils) über alle Funktioncodes hinweg. Die Attribute tragen das
vollständige Messfenster — Anzahl der Anfragen, Fehlerklassen (Timeout, Illegal Address,
Device, Connection, Transport) und Dauerstatistiken je Funktioncode
(Minimum/Median/Durchschnitt/p95/Maximum). Dieselben Werte stehen auch im
Diagnose-Download unter `client_diagnostics → transport → request_metrics`.

Damit lassen sich Fragen beantworten, die eine Abfragedauer des Gesamtpolls nicht kann:
welche Anfrageart den Zyklus dominiert, wie viele zusätzliche Anfragen der robuste
Bisektionspfad auf Anlagen mit nicht unterstützten Registern erzeugt und wie sich die
Anfragedauern verhalten, wenn ein zweiter Modbus-Client die Verbindung teilt. Die Messung
ist passiv — sie sendet selbst keine zusätzliche Anfrage. Gateway-Exceptions zählen als
`transport`, nicht als `device`: Die 0x0A/0x0B eines Proxys sagt aus, dass kein Gerät geantwortet hat.


Seit 0.27.1 ergänzt `network_error_reasons` die Ursachenzähler desselben Anfragefensters in den Sensorattributen und im Diagnose-Export. Die bisherigen `outcomes` bleiben unverändert. Grundlage sind ausschließlich Exception-Typen und Betriebssystem-Fehlercodes aus einer begrenzten Fehlerkette; Fehlermeldungstexte, Zieladressen und Zugangsdaten werden nicht übernommen. Eine leere Zuordnung bedeutet keine eingeordnete Ursache im aktuellen Fenster, nicht den Nachweis eines fehlerfreien bisherigen Betriebs. Die Zähler laufen mit dem 100-Anfragen-Fenster aus und werden nicht mit der Telemetrie übertragen.


Für die kommende Version (#920) zeigen `modbus_connected` und
`transport.connected` nur den momentanen Socket-Zustand, nicht die
Erreichbarkeit des Reglers. Ein geteilter, bedarfsweise geöffneter Socket
kann zwischen erfolgreichen Anfragen geschlossen sein. `connection_suspect`
ist das Wiederverbindungsmerkmal der API. Der historische `last_error` und
`last_error_context` enthalten die letzte API-Fehlerklasse und
Registeradresse/Anzahl/Typ/Versuch, keinen Meldungstext; `IllegalAddressError`
bedeutet eine Ablehnung durch das Gerät, keinen Netzwerkausfall. Die
Zeitpunkte von `request_metrics.last_request`, `last_success_at` und
`last_failure` mit der Abfragestatistik vergleichen. Diese Angaben bleiben
über das 100-Anfragen-Fenster hinaus erhalten, werden beim Neuladen
zurückgesetzt und garantieren keine aktuelle Erreichbarkeit. Der API-Fehler
erhält keinen geratenen Zeitpunkt: Das gemessene Anfrageergebnis ist eine
separate Beobachtung.

| Ursache | Was prüfen? |
| --- | --- |
| `connection_refused` | Ziel und Port prüfen; mit dem Fachbetrieb klären, ob Modbus TCP freigegeben ist. Die Ablehnung allein beweist keine deaktivierte Modbus-Schnittstelle. |
| `timeout` | Erreichbarkeit, Reglerlast, weitere Clients und Zeitlimit prüfen; das Merkmal beweist die Ursache noch nicht. |
| `name_resolution_failed` | Konfigurierten Hostnamen und lokale DNS-/VPN-Auflösung prüfen. |
| `permission_denied` | Lokale Netzwerkberechtigungen und Firewall-/Richtlinienbeschränkungen prüfen. |
| `network_unreachable` | Route, Subnetz, VPN und Firewall prüfen. |
| `connection_lost` | Netzwerkstabilität, Reglerneustarts und konkurrierende Verbindungen prüfen. |

Das sind Beobachtungen fehlgeschlagener physischer Anfragen, keine Historie der Einrichtungsverbindungen und keine Diagnose eines Hardwaredefekts. Unbekannte Ursachen bleiben unbekannt. Diagnose möglichst zeitnah herunterladen, bevor der Fehler das Fenster verlässt; die Funktion sendet keine zusätzliche Anfrage.

## Ein Registerschreibvorgang wird abgelehnt

Symptom: Das Ändern eines Werts (zum Beispiel der Zieltemperatur eines Heizkreises in der
Klima-Karte) schlägt sofort fehl, Home Assistant zeigt einen Schreibfehler, und der Navigator
ändert sich nicht. Das Lesen desselben Registers funktioniert weiterhin.

Die Integration unterscheidet drei Ursachen, und die Meldung sagt,
welche davon zutrifft:

**1. Der Schreibvorgang wurde vor dem Senden blockiert.** Es hat keine Modbus-Anfrage Home
Assistant verlassen. Typische Ursachen und ihre Meldungen:

| Meldung | Ursache | Was du tun solltest |
| --- | --- | --- |
| „Der Anlagenschreibschutz ist eingeschaltet; diese Integration schreibt nicht in die Wärmepumpe.“ | Die Option [Anlagenschreibschutz](Configuration#anlagenschreibschutz) — jeder Schreibzugriff wird abgelehnt, absichtlich | Schalte die Option in den Integrationsoptionen aus, wenn du wieder schreiben willst |
| „wurde zu kurz zuvor geschrieben“ | EEPROM-Schreibschutz | Warte das EEPROM-Schreibintervall ab (standardmäßig 60 s) |
| „Das Temperaturprofil wechselt“ | Moduswechsel steht aus oder das gewählte Profil passt nicht mehr | Warte auf den bestätigten Modus und wähle die Temperatur erneut |
| „Heizkreis {circuit} ist ausgeschaltet. Wähle zuerst den Heizmodus, bevor du eine Voreinstellung wählst.“ (Zonenraum: „Zone {zone} Raum {room} ist ausgeschaltet. …“) | Eine Voreinstellung (*Normal*, *Eco*; bei Zonenräumen auch *Komfort*) ist eine Komfortstufe und wird angewendet, indem die Kreis- bzw. Raum-Betriebsart geschrieben wird; bei einem ausgeschalteten Kreis würde dieser Schreibvorgang ihn starten | Schalte zuerst den Heizkreis oder Zonenraum in den Heizmodus, dann wähle die Voreinstellung |
| „Heizkreis {circuit} folgt seinem Zeitprogramm. Wähle zuerst den Heizmodus, bevor du eine Voreinstellung wählst.“ (Zonenraum: „… folgt dem automatischen Programm. …“) | Der Kreis läuft sein Zeitprogramm; der Voreinstellungs-Schreibvorgang würde ihn aus dem Programm nehmen | Wechsle zuerst in eine manuelle Heiz-Betriebsart oder ändere das Zeitprogramm am Regler |
| „Heizkreis {circuit} befindet sich aktuell im Kühlmodus; der Voreinstellungsmodus gilt nur beim Heizen. Wechsle zuerst in den Heizmodus.“ | Es gibt keine Eco-Voreinstellung auf der Kühlseite; der Schreibvorgang würde den Kreis vom Kühlen aufs Heizen umschalten | Schalte das Thermostat zuerst in den Heizmodus |
| „Entity  is neither a valid entity ID nor a valid UUID“ auf einem Feld einer externen Leistungsquelle beim Speichern des Bereichs **Energie, PV & Tarife** | Ein Fehler der Versionen 0.44.0 bis 0.44.3, der eine nicht gesetzte Leistungsquelle als leeren Vorschlag anbot | Aktualisiere auf 0.44.4 oder neuer. Bis dahin lässt sich eine leere Auswahlliste nicht einfach leeren – sie zeigt keine Löschen-Schaltfläche. Wähle in jeder leeren Auswahlliste einer Leistungsquelle eine beliebige Entität und leere sie sofort wieder; das geleerte Feld bleibt beim Senden weg, und der Bereich lässt sich speichern. Oder speichere einen anderen Bereich |
| „läuft bereits ein Schreibvorgang“ | EEPROM-Schreibschutz: ein zweiter Schreibvorgang auf dasselbe Register, während der vorherige noch läuft (idm-heatpump-api 2.17.0) | Versuche es einen Moment später erneut; der erste Schreibvorgang endet von selbst |
| „kann noch nicht geschrieben werden“ | Die Option **Schreib-Cooldown** | Warte die angegebene Zeit ab oder verringere den Cooldown |
| „außerhalb des zulässigen Bereichs“ | Der Wert liegt außerhalb des dokumentierten Registerbereichs | Wähle einen Wert innerhalb der Entitätsgrenzen |
| „von diesem Wärmepumpenmodell nicht unterstützt“ | Das Register ist nicht in der Registerliste des erkannten Modells enthalten oder ist dort mit anderem Datentyp oder Registertyp definiert; die Bibliothek lehnt beides ab, bevor etwas gesendet wird | Prüfe das erkannte Navigator-Modell in der Diagnose |

**2. Die Wärmepumpe antwortete mit einem Fehler.** Die Anfrage erreichte den Regler und wurde
von ihm abgelehnt. Die Meldung nennt den Modbus-Exception-Code, und dieselbe Information wird
als `last_write_error` ins Protokoll und in den Diagnose-Download geschrieben.

Ein nur lesbarer Wert, der dennoch als schreibbar dokumentiert ist, geht fast immer auf die
eigenen Zugriffsregeln des Reglers zurück, nicht auf die Integration:

- **Prüfe die GLT-Zugriffseinstellung am Navigator.** Im Bereich Gebäudeleittechnik (GLT)
  pflegt der Regler eine Registerliste mit einer Zugriffsspalte pro Register. Ein dort nicht
  zum Schreiben freigegebenes Register wird abgelehnt, selbst wenn Adresse, Datentyp und Wert
  korrekt sind. Das ist die häufigste Ursache, wenn einige Schreibvorgänge funktionieren
  (Betriebsart, externe Raumtemperatur), andere am selben Gerät aber nicht.
- **Prüfe, ob die Funktion für diesen Heizkreis oder dieses Bauteil aktiviert ist.** Ein
  nicht konfigurierter Heizkreis oder eine vom Installateur nicht freigeschaltete Funktion
  lehnt Schreibvorgänge auf ihre Register ab.
- **Prüfe auf einen zweiten Schreiber.** Eine andere Gebäudeleittechnik, ein Energy Manager
  oder ein Wechselrichter, der dasselbe Register schreibt, kann einen Schreibvorgang wie
  abgelehnt oder sofort zurückgesetzt aussehen lassen.
- **Vergleiche mit dem GLT-Monitor**, wie oben beschrieben. Er zeigt den Wert und die
  Zugriffsrechte, die der Regler selbst sieht.

Füge beim Melden die exakte Protokollzeile bei — sie enthält jetzt den Registernamen, die
Adresse, den Wert und den technischen Grund, zum Beispiel:

```text
The IDM controller refused the write of 24.0 to hc_c_room_setpoint_heat_normal
(address 1405): Modbus exception code 4 (Server Device Failure): IdmDeviceError: ...
```

**3. Der Schreibvorgang konnte nicht zugestellt werden.** Ein Modbus-Verbindungsfehler
oder eine Gateway-Antwort, nach der kein Gerät erreicht wurde (Exception 0x0A/0x0B, siehe
[Verbindungsprobleme](#verbindungsprobleme)), führt zu *IDM-Verbindung beim
Registerschreiben fehlgeschlagen* und zur Protokollzeile `could not be delivered to the
IDM controller`. Nichts wurde abgelehnt: Prüfe die Verbindung und den Proxy statt der
Zugriffseinstellung des Registers.

## EEPROM-Warnungen

Wenn du beim Schreiben von Werten eine EEPROM-Warnung erhältst:

- Diese Register haben eine begrenzte Anzahl von Schreibzyklen
- Änderungen an diesen Werten sollten **sparsam** erfolgen
- Die Integration warnt automatisch vor der EEPROM-Empfindlichkeit

## Debug-Protokollierung

Aktiviere die erweiterte Protokollierung:

```yaml
logger:
  default: info
  logs:
    custom_components.idm_heatpump: debug
```

Suche im Protokoll nach:
- `idm_heatpump` - integrationsspezifische Meldungen
- `Modbus read error` - Modbus-Lesefehler
- `Modbus write error` - Modbus-Schreibfehler
- `Decode failed` - Register-Dekodierungsfehler

Der Web-PIN kann bedenkenlos mitprotokolliert werden: Die WebSocket-URL des
Reglers trägt ihn als `auth_code`, und die Integration ersetzt diesen Wert in
jeder Meldung und jeder Ausnahme-Kette, die sie protokolliert — ihre eigenen
und die ihrer Bibliothek — durch `**REDACTED**`. Host und Port bleiben
sichtbar, damit sich ein falscher Port von einem abgelehnten Handshake
unterscheiden lässt. Eine Protokolldatei darf daher ohne den PIN geteilt
werden; die Adresse des Reglers und der Hostname stehen weiterhin darin.

## Diagnosedaten exportieren

1. Öffne **Einstellungen → Geräte & Dienste**
2. Klicke auf **IDM Heatpump**
3. Klicke auf **Diagnose herunterladen**
4. Hänge die Datei an deinen [Bug-Report](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md) an

Mit Home Assistant 2027.1 ändern sich zwei Dinge, keines davon betrifft die Daten
dieser Integration:

- **Daten von Reparatur-Hinweisen werden maskiert**, wenn Diagnosen
  heruntergeladen werden. Die Reparatur-Hinweise dieser Integration speichern
  nur die Entry-ID, ein empfohlenes Scan-Intervall und Firmware-Kennungen;
  Adressen, Web-PIN und Schlüssel gelangen nie in einen Hinweis, es geht also
  nichts verloren, was ein Support-Fall braucht.
- **Konfigurationseinträge mit derselben eindeutigen ID werden automatisch
  entfernt.** Diese Integration lehnt einen zweiten Eintrag für denselben
  Endpunkt (Host, Port und Einheiten-ID) bereits beim Einrichten ab; ein solcher
  Dublette kann gar nicht entstehen. Eine zweite Einheit hinter einem Gateway
  hat einen eigenen Port oder eine eigene Einheiten-ID und ist ein eigener,
  berechtigter Eintrag.

Der Export enthält die installierten Versionen der Integration, von Home Assistant Core, Python,
`idm-heatpump-api`, `modbus-connection` und `tmodbus`. Sie sind auch am Diagnose-Sensor
**IDM Heatpump API version** sichtbar. Der Client-Diagnoseblock meldet zusätzlich einen
geschwärzten Endpunkt, die Transport-Quelle, den Socket-Besitz, den aktuellen
Verbindungszustand und ob zentrales Sharing unterstützt wird.

## Bug-Report-Checkliste

Bitte füge bei:

- Wärmepumpen-Modell und Navigator-/Regler-Modell.
- Firmware-Version aus dem Diagnose-Export.
- Home-Assistant-Version plus die Versionen der Integration, von `idm-heatpump-api`,
  `modbus-connection` und `tmodbus`.
- Aktive Heizkreise, Zonenmodule sowie PV-, Solar-, ISC- und Kaskade-Flags.
- Den geschwärzten Diagnose-Export.
- Die Vorgangsnummer eines [IDM Web Capture](https://idmtools.xerolux.de/)-Uploads. Das Tool liest die Weboberfläche und alle bekannten lesbaren Modbus-Register des Navigators, ohne etwas zu ändern, und zeigt nach dem Upload (nur mit deiner Zustimmung) die 32-stellige Nummer — der schnellste Weg von einer Meldung zu den Rohwerten.
- Relevante Protokollzeilen rund um den ersten Fehler.
- Ob das Problem nur das Lesen betrifft, ein fehlgeschlagener Schreibvorgang, ein unverfügbares Register oder ein unerwarteter Wert ist.

Gib keine privaten IP-Adressen, Hostnamen, Seriennummern, Installateur-/Kundendaten oder
ungeschwärzte Netzwerkdetails an — und nie einen Capture oder dessen Upload-Beleg: Captures erreichen den Maintainer über den Upload.

## 👩‍💻 Für Entwickler (Mock-Tests)

Führe beim Testen von Codeänderungen an der Basislogik **niemals** Schreiboperationen über
Modbus (`write_register`) live gegen eine echte Wärmepumpe aus. Nutze die Test-Suite des
Repository und Fake-Transports für Dekodier-, Enkodier-, Wiederholungs-, Wiederverbindungs-
und Schreibsicherheitstests. Der tmodbus-Adapter ist implementiert und wird automatisch
getestet, aber die schreibgeschützte Validierung an echter Hardware für Setup, FC03, FC04 und
die Wiederverbindungspfade steht noch aus. Hardware-Validierung muss schreibgeschützt bleiben,
sofern der Besitzer nicht ausdrücklich einen bestimmten Schreibvorgang autorisiert.

## Häufige Fehler und Lösungen

| Problem | Lösung |
|---------|--------|
| Hostname nicht gefunden | DNS/Namen korrigieren oder die Wärmepumpen-IP verwenden |
| Verbindung abgelehnt | Modbus TCP aktivieren und Port 502 prüfen |
| Verbindungs-Timeout | IP, Stromversorgung, Firewall, VLAN und Routing prüfen |
| Keine gültige Registerantwort | Slave-ID, Proxy-Ziel und Modbus-Berechtigung prüfen |
| Web-PIN abgelehnt | Aktuellen lokalen PIN unter *Beheben* in Einstellungen → Reparaturen oder unter „Neu konfigurieren“ eingeben oder leeren |
| Integration startet nicht | Die kategorisierte Protokollmeldung lesen und Diagnose herunterladen |
| Falsche Temperaturen | Register-Zuordnung prüfen, Bug melden |
| Schreibvorgang fehlgeschlagen | Register schreibbar? EEPROM-Warnung beachten |
| Alle Entitäten „nicht verfügbar“ | Navigator erreichbar? Modbus TCP aktiviert? |

## Selbstheilung nach einem Modbus-Ausfall

Ein vorübergehender Modbus-Ausfall (Proxy-Neustart, Regler-Neustart) heilt
sich von selbst — es ist nichts zu tun:

- **Kurze Aussetzer bleiben komplett still.** Ein Verbindungsfehler, der
  sich innerhalb von fünf Minuten erholt, erreicht die Reparatur-Seite und
  das Fehler-Log gar nicht mehr: Der Coordinator bedient weiterhin den
  letzten Datenstand (Webdaten laufen in ihrem eigenen Takt weiter),
  anstehende Schreibzugriffe pausieren still und setzen sich im eigenen
  Wiederholungstakt fort, und das Log erhält eine graue Info-Zeile beim
  Abbrechen und eine beim Wiederkehren der Verbindung. Erst ein
  Verbindungsfehler, der länger als fünf Minuten anhält, eskaliert zur
  sichtbaren Reparatur-Meldung und Fehlerzeile — Fehler, die der Regler
  selbst beantwortet (falsche Slave-ID, Firmware), eskalieren weiterhin
  sofort, weil sie ein stilles Fenster nicht heilen kann.
- **Nach Ablauf des stillen Fensters bleibt die Weboberfläche beim ruhigen
  Ton, solange sie liefert** (Web-PIN konfiguriert, Web-Pfad antwortet):
  Ein fehlgeschlagener Modbus-Poll erzeugt die ruhige
  Hinweismeldung *IDM-Modbus-Verbindung gestört — Webdaten aktiv* statt
  eines Verbindungsfehlers: Sie besagt, dass die Daten über die lokale
  Weboberfläche weiterlaufen, und verschwindet beim ersten erfolgreichen
  Poll automatisch. Das Log bleibt nach der ersten Fehlerzeile pro Ausfall
  still — eine Zeile informiert, eine pro Abfrageintervall würde nur
  Beunruhigung stiften.
- **Während ein Eintrag Home Assistants Setup-Wiederholungs-Backoff
  abwartet** (bis zu ~30 Minuten nach einem fehlgeschlagenen Reload), prüft
  ein Hintergrund-Wachhund den konfigurierten Modbus-Endpunkt einmal pro
  Minute und lädt den Eintrag automatisch neu, sobald dieser wieder
  antwortet. Der Wachhund läuft nur, während ein Eintrag tatsächlich wartet,
  und besitzt auf einer gesunden Installation keinen Task.

Der Diagnose-Button *Verbindung neu laden* auf dem Geräte-Panel der
Integration bleibt der manuelle Shortcut — gleiche Wirkung, sofort.

## PV-Meldung 20300 trotz gültiger Nullproduktion

Bei manchen Reglern trat „Photovoltaik nicht verbunden“ trotz erfolgreich
wiederholter Nullwertübertragung auf. Prüfe zuerst Quelle, GLT-Freigabe und
Weiterleitung. Ein erfolgreich abgeschlossener Schreibaufruf belegt noch
nicht, wie die Firmware den PV-Verbindungszustand bewertet. Der optionale
[PV-Nullleistungs-Workaround](Configuration#optionaler-workaround-fur-pv-meldung-20300-bei-nullleistung)
ist standardmäßig aus; er beeinflusst die Regleranzeige und gegebenenfalls
Statistiken. Er ersetzt keine Reparatur einer unterbrochenen Verbindung.

### GLT-Verfügbarkeit untersuchen (#493)

Wenn eine Batterie genutzt wird, verlangt der IDM-Support, dass Register 84
(`battery_discharge`) zusammen mit dem Batterie-SOC (Register 86) geschrieben
wird. Beide Quellen unter der externen Leistungsweiterleitung zuordnen; nur
den SOC zu setzen kann dem Regler den erforderlichen Batterieleistungs-Eingang
fehlen lassen und die Batterieanzeige oder den GLT-Rücklesewert flackern oder
unbekannt machen. Siehe
[Einrichtung der externen Leistungsweiterleitung](Installation-and-Setup#automatische-externe-leistungsweiterleitung-von-home-assistant)
und [#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493).

Bei einem unterstützten externen Leistungseingang vier Diagnosefälle trennen:
`unused_sentinel` bedeutet einen nicht gesetzten Reglerwert; `not_polled`
bedeutet ein vom Abfrageplan ausgeschlossenes Register; `unsupported` eine
abgelehnte Adresse; `no_data` einen geplanten Lesezugriff ohne nutzbaren Wert.
Diese Ursachen sind keine einheitliche Störung der Weiterleitung.

Den betreffenden Lesesensor und für manuelle Bedienung die Number mit dem
Zusatz `(Vorgabe)` aktivieren. Deren `_set`-ID hält den Rücklesewert auch ohne
Weiterleitung im Abfrageplan. Integrations-/API-Version, Weiterleitungsoption,
Registerstatus und Entitätsverfügbarkeit vor/nach einem Neuladen festhalten.
Ein unterstützter Sensor bleibt nun auch bei nicht gesetztem Startwert angelegt
und erholt sich bei späterem gültigem Rücklesewert. Bei nicht gesetzten Werten
bleibt er nicht verfügbar; die Number bleibt mit unbekanntem Zustand bedienbar.

Bei flackernder Regleranzeige Debug-Zeitpunkte der Weiterleitung mit echten
Rücklesewerten und der zeitgleichen Anzeige vergleichen. Erfolgreiche
Schreibzugriffe und optimistische HA-Zustände beweisen keine Aufbewahrungsdauer.
Keine Eingänge zu Diagnosezwecken auf null oder Sentinel setzen und das
Aktualisierungsintervall nicht ohne Nachweis ändern.

### Offene rein lesende Feldprüfungen

Diagnosen enthalten bereits `last_poll_duration_seconds`, Abfrage-/Fehlerzähler,
aktive/bekannte Register und Registerergebnisse. Diese über ein benanntes
Zeitfenster erfassen, bevor ein kürzeres Intervall vorgeschlagen wird. Das sind
Abfragemetriken, keine Zahlen physischer Modbus-Anfragen. Beim gemeinsamen
Transport tatsächlichen Verbindungsbesitz und weitere Teilnehmer festhalten;
geplante Unterbrechungen mit dem Besitzer abstimmen. Für Warmwasser-/Abtau-COP
gleichzeitige elektrische und thermische Quellen, Betriebsart, Datenlücken und
Firmware dokumentieren. Zum Sammeln normaler Betriebsdaten muss kein Zyklus
und keine Anlageneinstellung erzwungen werden.

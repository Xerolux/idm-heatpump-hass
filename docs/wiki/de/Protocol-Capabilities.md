# Protokoll-Fähigkeiten

Diese Seite beantwortet eine Frage auf einen Blick: **Was kann jeder
Verbindungspfad lesen und schreiben, auf welcher Navigator-Familie?** Die
Integration unterstützt drei Pfade — Modbus TCP, die lokale
Navigator-2.0-Weboberfläche (HTTP/CSRF) und den Navigator-10/Pro-WebSocket —
und sie ergänzen einander. Tiefenwissen steht auf
[Navigator-Protokollanalyse](Navigator-Protocol-Analysis), Register auf
[Modbus-Register](Modbus-Register), Hardware auf
[Kompatibilitätsmatrix](Compatibility-Matrix).

## Die drei Pfade

| Pfad | Port | Anmeldung | Familien | Rolle |
|---|---|---|---|---|
| **Modbus TCP** | 502 (Unit 1) | keine | 1.0/1.7 · 2.0 · 10/Pro | Das Rückgrat: volle Register-Telemetrie, *alle* validierten Schreibvorgänge |
| **Web, alte Generation** (PHP, ohne CSRF) | 80 | Netzwerk-Code, einfache Login-Sitzung | 2.0 (ältere Firmware) | Messwerte und separate Uhrzeitaktion |
| **Web, neuere Generation** (PHP + CSRF) | 80 | Netzwerk-Code + CSRF-Token | 2.0 (neuere Firmware) | Messwerte und separate Uhrzeitaktion |
| **WebSocket** | 61220 | lokale PIN (`SYSLPIN`) | 10 / Pro | Vollwertiger zweiter Pfad: Werte, die Modbus fehlen + validierte Schreibvorgänge |

Der Navigator-2.0-Web-Client der Integration deckt beide Web-Generationen
transparent ab: Er meldet sich mit dem CSRF-Token an, wenn das
Anmeldeformular eines liefert, und fällt sonst auf die einfache
Cookie-Sitzung älterer Firmware zurück; danach werden die PHP-Datenseiten
(`/data/settings.php`, `/data/heatpump.php`, `/data/info.php`, …) geprüft.
Die Endpunktmenge und die Statistikseiten wurden gegen die
Community-Integration
the community integrations
abgegleichen.

Der Verbindungsmodus entscheidet, welche Pfade ein Eintrag nutzt:
`Automatisch` (empfohlen — Modbus + Web-Ergänzung), `Modbus + Web-Ergänzung`
(beide fest, kein Web-only-Fallback), `Nur Web` (gar kein Modbus), `Nur
Modbus` (die Weboberfläche wird nie kontaktiert). Siehe
[Konfiguration](Configuration).

## Steuerungen und Schnittstellen: unterstützt oder nicht, und warum

| Steuerung / Schnittstelle | Status | Begründung |
|---|---|---|
| Navigator 2.0 · 10 · Pro | ✅ Implementiert; Hardware-Nachweise variieren | Registerkarte über Modbus TCP plus die Web-Pfade dieser Seite — die Kombination deckt die gesamte Fähigkeiten-Matrix unten ab. |
| Navigator 1.0 · 1.7 | ✅ Implementiert *(nur Modbus; Modell-/Firmware-Nachweise variieren)* | Offizielle Coil-Karte und RW-Holding-Block über Modbus TCP. Diese Steuerungen haben keine eigene Weboberfläche; die Web-Ergänzung bleibt für sie aus. |
| Navigator 1.7 mit nachgerüstetem 2.0-Webmodul | ⚠️ Verbindet sich; Werte hängen vom Modul ab | Ein Webmodul der 2.0-Generation beantwortet den nav20-Client auch an einer 1.7 (#577): Login gelingt, aber die Datenseiten können Labels tragen, die der Parser nicht abbildet — die meisten `_web`-Entitäten bleiben dann nicht verfügbar, während Modbus unbeeinflusst läuft. |
| Multitalent / Multitalent.002 (ältere Terra- und EVR-Baureihen) | ❌ Nicht unterstützt | Diese Steuerungen stellen kein Modbus TCP bereit. Sie sprechen ein proprietäres serielles Protokoll auf RS422, erreichbar nur über einen Ethernet→RS422-Konverter, der an den 4-Pin-Anschluss des Steuerungsdisplays verdrahtet wird. Eine Unterstützung hieße, einen kompletten zweiten Protokollstapel gegen Feld-Hardware zu implementieren und zu validieren — nichts der unten validierten Modbus- und Web-Pipelines würde übertragbar sein. Funktionierende Referenz: der ioBroker-Adapter [`zloe/ioBroker.idm-multitalent_002`](https://github.com/zloe/ioBroker.idm-multitalent_002), mit Zustimmung von IDM veröffentlicht; er läuft neben Home Assistant. |
| myIDM-Cloud-Portal | ❌ Bewusst nicht genutzt | Die Integration ist per Design 100 % lokal; die Cloud ist IDMs eigener Kanal und eine Abhängigkeit, die dieses Projekt nicht eingeht. Verifizierte Referenzbefunde für künftige Forschung: [Navigator-Protokollanalyse](Navigator-Protocol-Analysis). |
| BACnet IP (UDP 47808) | ❌ Nicht unterstützt | Der Navigator bietet BACnet IP als alternativen Gebäudeleittechnik-Pfad für PV-/GLT-Werte. Diese Integration spricht für alles Modbus TCP auf Port 502 und liefert keinen BACnet-Stapel; eine BACnet-Installation sollte eine dedizierte BACnet-Integration oder ein Gateway nutzen. |
| KNX | ↗ Überbrückt, hier nie implementiert | Die 654 IDM-Kommunikationsobjekte werden über die `knx`-Integration von Home Assistant bedient (`knx.send` / `knx.event_register`). Tunneling, Routing und KNX Secure gehören zu dieser Integration — ein eigener KNX-Stapel hier ist ausdrücklich außer Scope. |

Nichts mit ❌ steht auf einer Roadmap: Jedes würde einen eigenen
Protokollstapel (RS422 seriell, Cloud-Authentifizierung) erfordern, der
nichts von dem wiederverwenden könnte, was diese Integration validiert hat.
Wo es einen lokalen Pfad gibt, er aber undokumentiert ist, gilt die Regel aus
der [Navigator-Protokollanalyse](Navigator-Protocol-Analysis): keine
geratenen Schreibvorgänge.

## Fähigkeiten-Matrix

Legende: **R** lesbar · **W** schreibbar · **R/W** beides · **—** auf diesem
Pfad nicht vorhanden. Firmware-abhängige Zellen sagen das.

| Fähigkeit | 1.0/1.7 Modbus | 2.0 Modbus | 2.0 Web (alt / CSRF) | 10/Pro Modbus | 10/Pro WebSocket |
|---|---|---|---|---|---|
| Modell- und Firmware-Erkennung | R | R | R (Ergänzungs-Hinweis) | R | R |
| Kern-Telemetrie (Temperaturen, Status, Pumpen, Ventile) | R (1.x-Map) | R | R | R | R (64 Werte, Setting-Seiten) |
| Elektrische / thermische Leistung (COP-Eingänge) | — | teils *(nicht bestätigt)* | — | **R** | **—** *(die Firmware liefert beides nicht)* |
| Energiezähler (Lebens-kWh) | — | R *(wo vorhanden)* | — | R | R (Wärmemengen, gesamt + heute) |
| Statistik-Seiten (Laufzeit, Wärme, elektrisch) | — | — | R *(statistics.php; Gesamtwerte als Sensoren)* | — | R (Statistik-Blöcke) |
| Regler-Uhr stellen (`set_controller_clock`-Dienst) | — | — | W | — | W |
| Anforderungsgrund inkl. PV (Display-Wortlaut) | — | — | — | — | **R** (`home/detail`) |
| Meldungstexte (Infosystem) | nur Fehlercodes | nur Fehlercodes | — | nur Fehlercodes | **R** (`notification`, mit Texten) |
| Heißgas, Durchfluss, Platine, Drücke | — | teils | teils | teils | **R** |
| Warmwasser-Zirkulation / StatusInfo | — | — | — | — | **R** (`system.freshwater`) |
| Regler-Uhr / jsonVersion / Benutzerebene | — | — | — | — | **R** (`status/overview`) |
| Betriebsart (System) | R/W (Holding-Block) | R/W | — | R/W | **R/W** (`home/save`) |
| Warmwasser-Sollwert | R/W (2152) | R/W | R | R/W | **R/W** (FW030, gegen Gerätegrenzen validiert, über den Namen gefunden) |
| Heizkreis-Betriebsart | R/W (Holding-Block) | R/W | — | R/W | **R/W** (HK\<x\>01) |
| Raumsollwert (normal) | R/W (Holding-Block) | R/W | R (A) | R/W | **R/W** (HK\<x\>04, gegen Gerätegrenzen validiert) |
| Heizkurve / Grenzen / Verschiebung | R/W (Holding-Block) | R/W | — | R/W | W möglich *(Parameter-IDs bekannt, noch nicht gemappt)* |
| Störungen quittieren | W (Coil c3000, FC05) | W (Register 1999) | — | W (Register 1999) | **W** (`notification/save`) |
| Einmaliger Warmwasser-Boost | W (Anforderungs-Coil c3003) | W (Einmal-Anforderung 1713 + Sollwert) | — | W (Einmal-Anforderung 1713 + Sollwert) | **—** *(nur Wochen-Zeitplan, kein Einmal-Befehl)* |
| GLT-Eingänge (ext. Raumtemperatur, Feuchte, PV-Überschuss) | W (PV-Block 74/76/78/82) | W | — | W | **—** *(GLT-Container antwortet auf Ebene 0 leer)* |
| Zonenmodul-Räume | — (eigene Familie) | R/W *(Register)* | — | R/W | R/W *(room-Controller; noch nicht gemappt)* |
| KNX-Bridge | Serve *(nur gemeinsame Namen)* | Serve + Kommandos | — | Serve + Kommandos | Serve + Kommandos *(Alltagssteuerung per WS)* |
| COP / Energie-Statistiken | — | teils | — | **ja** | **nein** *(braucht die Leistungs-Eingänge)* |

## Was das in der Praxis bedeutet

- **Vollbetrieb (empfohlen `Automatisch`):** Modbus liefert alles — auch die
  Leistungswerte hinter COP und Energie-Statistiken; die Web-Ergänzung
  bringt die Werte, die Modbus nie hatte (Anforderungsgrund, Meldungstexte,
  Heißgas, Zirkulation, geräteseitige Statistiken).
- **`Nur Web` (Navigator 10/Pro):** ein echter Betriebsmodus — 10-Sekunden-
  Abfrage, Climate-/Water-Heater-Karten, KNX-Serving und die validierten
  Schreibvorgänge der Matrix oben. Nicht ersetzbar: COP/Energie-Statistiken
  (Leistungswerte), GLT-Weiterleitung und der einmalige Warmwasser-Boost —
  die brauchen Modbus.
- **Navigator 2.0:** Über HTTP kann Navigator 2.0 Vorlauf-Sollwerte, den Warmwasser-Sollwert sowie die Heizsollwerte Normal und Eco für Heizkreis A liefern. Die Integration liest diese Werte aus. Die separate Aktion `set_controller_clock` kann die Regleruhr stellen.
- **Pro:** Pro-Zonenregelung ist mit HTTP (`nav20`) und WebSocket (`nav10`) möglich. Das erkannte Protokoll steht in der Diagnose.
- **Navigator 1.0/1.7:** Modbus für Holding-Register und kurzzeitige Coil-Befehle verwenden. EEPROM-Grenzen beachten. Ein nachgerüstetes Webmodul kann einzelne Messwerte liefern.

## Schreibsicherheit auf jedem Pfad

| Schutz | Modbus | WebSocket |
|---|---|---|
| Bereich-/Enum-Validierung vor dem Senden | API-Register-Metadaten | vom Gerät selbst deklarierte min/max (lesen vor dem Schreiben) |
| EEPROM-Schutz | EEPROM-Liste + 60 s Intervall je Register | *(EEPROM-Last für Web-Schreibvorgänge nicht dokumentiert; Taktung greift)* |
| Bestätigung | Rücklesen über den Register-Poll | `<Controller>Save`-Erfolgsnotiz zwingend; Ablehnung wirft Fehler |
| Transient-Zero-Schutz | Lebens-Zähler | Lebens-Zähler (derselbe Snapshot) |

Schreibvorgänge verwenden definierte, validierte Operationen. **W** bezeichnet
einen implementierten Schreibpfad, nicht die vollständige Hardwarebestätigung
aller Modelle und Firmwarestände. Automatische Tests, Protokollmitschnitte,
Modbus-Bestätigungen und physische Ergebnisse sind unterschiedliche Nachweise.
Der jeweilige Stand steht in der [Kompatibilitätsmatrix](Compatibility-Matrix).
Zellen mit *(noch nicht gemappt)* sind keine unterstützten Entitätsfunktionen.

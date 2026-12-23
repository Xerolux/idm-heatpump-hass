# Navigator-Protokollanalyse

Diese Seite dokumentiert bestätigte Erkenntnisse aus der statischen Analyse des
Navigator-Clients und aus der rein lesenden Validierung einer Navigator-10-Installation.
Sie ist keine vollständige Protokollspezifikation.

## Bestätigte lokale Kommunikation

- Modbus TCP: Port `502`, Unit-/Slave-ID `1`.
- Lokale HTTP-Schnittstelle: Port `80`.
- Navigator-10-WebSocket: Port `61220`.
- WebSocket-Authentifizierung über die lokale PIN als `auth_code`.
- Navigator-2.0-Webzugriff: lokales HTTP auf Port `80`, Formular-Login mit
  CSRF-Token und dem lokalen Netzwerkcode.
- Für den implementierten Webzugriff nutzt der Navigator Pro die WebSocket-Variante
  des Navigator 10.
- Webdaten werden als typisierte Werte mit Einheiten oder als übersetzter Status
  geliefert.
- Parallele WebSocket-Sitzungen funktionieren: Am 2026-09-28 lief ein Live-Home-Assistant-Integrationpoll (eine Sitzung) und mehrere zusätzliche parallele Sitzungen (Sonde, Verifikation, Capture-Proxy) auf demselben Navigator 10 ohne Störung authentifiziert und antworteten. Das ist eine Einzelbeobachtung unter normaler Last, kein Stresstest.
- Funktionscodes: Lesend auf einem Navigator 10 (2026-12-23) antwortete das
  erste Wort jedes der 168 lesbaren Register der erkannten Karte auf Read Input
  Registers (FC04) und Read Holding Registers (FC03) mit denselben Wörtern, und
  ein zweiter Durchlauf über jedes Wort in an Registergrenzen ausgerichteten
  Blöcken (255 Wörter in 61 Blöcken) fand keinen Unterschied; nur 4120–4121
  wurde auf beiden abgelehnt. Der Registertyp ist auf diesem Regler keine
  Lese-Einschränkung.
- Startadresse: Ein Lesezugriff muss am ersten Wort eines Registers beginnen.
  Ein Ein-Wort-Zugriff, der am zweiten Wort eines Zwei-Wörter-Registers beginnt,
  wird auf allen 17 geprüften Registern mit Exception 2 abgelehnt, obwohl das
  Wort in einem Block antwortet, der am ersten Wort des Registers beginnt; die
  Anzahl darf überall enden.

Die Integration behält daher Modbus als Basispfad bei und nutzt die lokale
Weboberfläche nur als optionales Web-Supplement oder als Fallback. Cloud-Logins
sind nicht erforderlich.

## Erkennung und Wiederverbindung

Bei Einrichtung, Rekonfiguration und Reparatur wird zuerst die Modbus-Variante
versucht, die am wahrscheinlichsten ist, und im Fehlerfall zusätzlich die andere
lokale Variante. Gespeichert wird nur der Client, der tatsächlich erfolgreich war.
Im normalen Betrieb wird diese Sitzung wiederverwendet. Nach Sitzungs- oder
Transportfehlern wird derselbe Protokoll-Client neu aufgebaut; die andere
Navigator-Generation wird bewusst nicht probehalber aktiviert. Eine erneute
Erkennung beider Varianten erfolgt über die Rekonfiguration oder solange noch
keine zuverlässige Variante gespeichert ist.

Details: [Lokale Navigator-Weboberfläche](Local-Web-Interface).

## Validierung der Installation

Die validierte Installation wurde als **Navigator 10** erkannt. Der korrigierte
API-Detektor findet dort nur den Heizkreis **A**. Die Register der nicht
konfigurierten Heizkreise antworten zwar, liefern aber den Sentinel-Wert `-1.0`.

Auf dieser Installation antwortet die Kaskaden-Abfrage an Adresse `1147` mit dem
Rohwort `FFFF`, also UCHAR `255`. Dieser Wert bedeutet „nicht verfügbar“ und darf
die optionale Kaskaden-Registergruppe nicht aktivieren. Dadurch schrumpfte die
ermittelte Registerkarte auf dieser Installation von 170 auf 153 Definitionen.

Bei 309 rein lesenden Batch-/Einzelvergleichen über 170 Definitionen und 45 Gruppen
hinweg gab es keine Abweichung bei den Rohwerten. Die gemeldeten Werte `254`, `255`
und `-1.0` waren registerspezifische „nicht verfügbar“-Sentinels. Raum-Betriebsmodi
werden weiterhin einzeln gesichert, weil andere Navigator-2.0-Berichte plausible,
aber abweichende Batch-Werte gezeigt haben.

Der lokale Web-Client lieferte 60 normalisierte Werte zurück, darunter Temperaturen,
Drücke, Laufzeiten, Energiemengen, Statuswerte und die Softwareversion. Keine PINs,
Tokens, IP-Adressen, Seriennummern, Konto-IDs oder Rohantworten werden im Repository
gespeichert.

## Erkenntnisse aus der EXE-Analyse

Identifiziert wurden mehrere Navigator-Generationen, UDP-Discovery für ältere
Varianten, weitere TCP/TLS-Kommunikationswege, Live-Events wie `NC_CHANNELDATA`,
typisierte Kanalwerte sowie dynamische Kanäle, Parameter, Räume, Fehler,
Übersetzungen und virtuelle Kanäle.

Eine Capture-Session am 2026-09-27 hat zusätzlich die Konfigurationsdatenbank
des Windows-Service-Tools („IDM Smart Navigator" 2.3.118) dekodiert. Die Dateien
unter `%APPDATA%\NAVudpClient` sind mit einem 3-Byte-XOR-Key obfuskiert; die
dekodierten Tabellen enthalten:

| Tabelle | Einträge | Inhalt |
|---|---:|---|
| Kanäle | 306 | Messkanäle: Alias, deutsche Beschreibung, Einheit, Bitmasken-/Zustandslisten, Firmware-Signalnamen |
| Parameter | 2329 | Regler-Parameter (`hparam`/`iparam`/`vparam`) mit Defaults, maschinenabhängigen Defaults und Auswahlwerten |
| Fehler | 2005 | Fehlercodes mit Komponenten- und Fehlerart-Enums sowie Benutzer-/Service-Beschreibungen (nächster Abschnitt) |
| Themen | 46 | Ansichtsgruppierung der Kanäle |
| Übersetzungen | 16392 | Enum-Texte; Deutsch ist vollständig, Englisch wird für die Geräte-Enums nicht ausgeliefert |

Das UDP-Live-Protokoll der älteren Module (im Binary genannte Ports 20001, 20999
und 54551) wird von einem Navigator-10-Webmodul nicht beantwortet; diese Ports
gehören zum historischen UDP-Live-Streaming älterer NAV-Generationen. Die
Gerätesuche der aktuellen Apps läuft über die myiDM-Cloud, nicht über lokale
UDP-Broadcasts.

Das konkrete UDP-Wire-Format (Skalierungen, Byte-Reihenfolgen, Spezialtypen wie
`UDP_FUNCFLOAT`) bleibt unbestimmt; kein Integrationscode hängt davon ab.

## Fehlercode-Datenbank (Service-Tool-Capture, 2026-09)

Die dekodierte Service-Tool-Konfiguration enthält die vollständige
Hersteller-Fehlercode-Datenbank. Die Nummerierung:

- `0` — Platzhalter „kein Fehler";
- `20..999` — Regler-Meldungen und -Fehler. Das ist der Bereich, den das
  Modbus-Register `internal_message` meldet (020–999); dort existieren 366
  Codes, 343 davon mit deutschem Komponententext;
- `10000+` — geräteseitige Fehlerblöcke: 20000 Display, 30000+ Außengerät,
  Inverter, Lüfter, EVD, Carel-Peripherie und Kaskadengeräte (1637 Codes).

Jeder Eintrag trägt die betroffene Komponente (`text`, zum Beispiel
`Wärmepumpenvorlauf`) und, wo vorhanden, die Fehlerart (`info`, zum Beispiel
`Maximaltemperatur`). `"{text} {info}"` reproduziert die Anzeige-Formulierung
des Reglers. 1160 Einträge tragen deutsche Benutzerbeschreibungen und 1346
deutsche Service-/Behebungstexte; Englisch existiert für diese Enums nicht.

**Validierung gegen die Integration:** jeder der 90 exakten Codes der
handgesammelten Tabelle `internal_messages.py` existiert in der Datenbank mit
inhaltlich identischem Text, und die zusammengesetzte Formulierung passt
(Code 20 `Wärmepumpenvorlauf Maximaltemperatur`, Code 100 `Außentemperatur` +
`Kurzschluss`). Die Nummerierung ist damit bestätigt derselbe Namensraum, den
das Modbus-Register meldet.

Seit `idm-heatpump-api` 2.6.0 ist die Datenbank als nur-lesende Metadaten
gepackt (`get_error_code_info()`), regenerierbar über
`scripts/generate_error_codes.py` im API-Repository. Das Capture selbst — das
auch PINs, Seriennummern und Netzwerkdaten enthält — wird nie committet. Sechs
Einträge mit Sub-Fehler-Bit-Aufschlüsselungen (`extras`) existieren in der
Quelle und fallen in der gepackten Form weg.

## Bewusst nicht implementiert

- myIDM-Cloud-Login, Cloud-Abfrage und Anlagenverwaltung
- Firmware-, Konfigurations- und SD-Karten-Schreibzugriffe
- feste UDP-Ports oder geratene Binärpakete
- geratene Kanalbedeutungen, Einheiten oder Skalierungsfaktoren
- undokumentierte Modbus-Schreibzugriffe

Weitere Protokollarbeit benötigt anonymisierte lokale Antworten oder Aufzeichnungen
mit Kanal-ID, Name, Einheit, Skalierung, Datentyp, Raumzuordnung und Live-Event.
Vor dem Commit müssen PINs, Tokens, Netzwerkdaten, Seriennummern und Besitzerdaten
entfernt werden.

## Hinweis zur KNX-Beispielprojektdatei (.knxproj)

Gelegentlich ist eine IDM-spezifische ETS-Projektdatei verfügbar (mit einem Namen
wie `KNX_NAVIGATOR_2_0_Beispielprojekt.knxproj`). Diese Datei beschreibt das
**KNX-Gateway** (typischerweise ein Weinzierl `KNX IP BAOS 774`) und die darauf
aktivierten Kommunikationsobjekte. Sie ist **keine** zuverlässige Quelle für die
Erkennung von IDM-Modell oder Firmware.

### Was die `.knxproj`-Datei NICHT liefert

- kein IDM-Wärmepumpenmodell
- keine IDM-Navigator-Generation (Navigator 2.0 / 10 / Pro)
- keine IDM-Firmware- oder Softwareversion
- keine IDM-Seriennummer

Die darin enthaltenen Metadaten wie `ApplicationVersion="16"`,
`VersionNumber="256"`, `MaskVersion="MV-07B0"`,
`SerialNumber="KNX IP BAOS 774"`, der Projektname (`"KNX Navigator 2.0"`) und
Gerätenamen (`"IDM NAV2.0 KNX IP Gateway"`) identifizieren ausschließlich das
KNX-Gateway und das ETS-Projekt. Sie dürfen **niemals** als IDM-Firmware oder
IDM-Modell übernommen werden. Freitext-Bezeichnungen wie „Navigator 2.0“ im
Projektnamen sind kein Ersatz für eine Modbus- oder Web-Erkennung.

### Was die `.knxproj`-Datei liefert

Die aktivierten Kommunikationsobjekte sind eine wertvolle **Vollständigkeits- und
Namensreferenz**. Eine korrigierte vollständige Auswertung dieser
Beispielprojektdatei (Stand 2026-07-27, 726 aktive Objekte) wurde am selben Tag
durch einen strikt lesenden Live-Check auf einer Navigator-10-Installation
gegeneprüft. Alle hypothetischen Zuordnungen wurden bestätigt:

| KNX-Objekt | ETS-Name (teilweise mit Tippfehlern) | API-Register | Adresse | Typ | Live-Wert |
|---:|---|---|---:|---|---:|
| 995 | Photovotaik Surplus | `pv_surplus` | 74 | FLOAT kW | plausibel |
| 996 | Photovotaik current | `pv_production` | 78 | FLOAT kW | plausibel |
| 992 | Home Consumption | `house_consumption` | 82 | FLOAT kW | plausibel |
| 993 | Battery Discharge | `battery_discharge` | 84 | FLOAT kW | plausibel |
| 994 | Battery state of charge | `battery_soc` | 86 | **INT16 %** | `−1` = Sentinel |
| 997 | Total electric output | `power_consumption_hp` | 4122 | FLOAT kW | plausibel |
| 998 | Current thermal output | `thermal_power_flow_sensor` | 4126 | FLOAT kW | plausibel |
| 999 | Total thermal energy | `total_heat_energy` | 4128 | FLOAT kWh | plausibel |

Zusätzlich bestätigt: `electric_heater_power` (Adresse 76) und
`pv_target_value` (Adresse 88) sind in der API enthalten, im Beispielprojekt aber
nicht aktiv.

### Wichtige Auslegungsregeln

- **KNX-Objektnummer ≠ Modbus-Adresse** (die Nummern 992–999 sind keine Adressen).
- **KNX-DPT ≠ Modbus-Datentyp** (beispielsweise ist `battery_soc` ein einzelnes
  vorzeichenbehaftetes INT16-Register, kein Float über zwei Register).
- **KNX-Schreibflag ≠ Modbus-Schreibberechtigung.** Ein aktiviertes Schreibflag
  bedeutet nur, dass das Objekt Telegramme vom Bus annimmt; es ist kein Beleg für
  einen sicheren Modbus-Schreibzugriff.
- **`battery_soc`-Sentinel**: Der Rohwert `65535` (unsigned 16 Bit) muss als
  vorzeichenbehaftetes `−1` dekodiert werden und bedeutet „nicht verfügbar“. Eine
  UINT16-Dekodierung würde fälschlich `65535 %` anzeigen.

### Konsequenz für diese Integration

Modell- und Firmware-Erkennung bleibt ausschließlich Modbus (`detect_model()`) und
dem optionalen lokalen Web-Supplement vorbehalten. Es gibt keinen Codepfad, der
ETS- oder BAOS-Metadaten auswertet. Die zugehörigen Regressionstests liegen in
`tests/test_knx_evidence.py`. Neue Register oder Schreib-Aktionen allein aus dieser
Datei abzuleiten ist nicht gerechtfertigt; siehe den Abschnitt „Bewusst nicht
implementiert“.

## ID-Räume des IDM-Reglers

Auf einem IDM-Navigator-Regler wird eine physikalische Größe über bis zu **drei
unabhängige ID-Räume** adressiert. Diese Räume überlappen sich semantisch, sind
aber **nicht** 1:1, und die Nummern sind bewusst unterschiedlich. Sie dürfen
niemals als austauschbare Adressen verwendet werden.

| ID-Raum | Verwendet von | Beispiel Heizung | Beispiel PV-Überschuss |
|---|---|---:|---:|
| **Modbus-Register** | externes Protokoll, über `idm-heatpump-api` | 1748 | 74 |
| **Interne Stats-ID** | Statistik-Engine, SD-Karte (`stats/amount/<id>_v1.csv`, `last_values.json`) | 477 | 495 (kumulativ: 100495) |
| **KNX-Kommunikationsobjekt** | ETS-Beispielprojekt (Weinzierl BAOS 774) | 400 | 995 |

### Was das in der Praxis bedeutet

- **KNX-Objektnummer ≠ Modbus-Adresse** (bereits im KNX-Abschnitt erwähnt).
- **Interne Stats-ID ≠ Modbus-Adresse.** Beispiel: Heizenergie hat die interne
  Stats-ID `477`, aber die Modbus-Adresse `1748`. Eine Fehlermeldung der Form
  „Stat 477“ auf dem Regler-Display entspricht daher dem Modbus-Wert an Adresse
  `1748` und keiner Lücke im Modbus-Adressraum.
- **Interne Stats-ID ≠ KNX-Objektnummer.** Beispiel: PV-Überschuss hat die interne
  ID `495`, im KNX-Beispielprojekt aber die Objektnummer `995`.
- **Kumulative Stat-IDs** im Bereich 100000 (zum Beispiel `100495`) sind die
  Tagesummen der zugrunde liegenden Reihe (`495`), keine eigene physikalische
  Größe.

### Syscount-Querverweis (Energiesregister)

Die Datei `syscount.ini` auf der SD-Karte enthält die semantischen Namen der
kumulativen Zähler. Diese Integration pflegt eine gegengeprüfte Zuordnungstabelle
in [`custom_components/idm_heatpump/controller_stats_reference.py`](https://github.com/Xerolux/idm-heatpump-hass/blob/main/custom_components/idm_heatpump/controller_stats_reference.py).
Sie ist bewusst unvollständig dokumentiert: enthalten sind nur Register, die über
mindestens zwei der drei ID-Räume gegengeprüft wurden.

| Syscount-Schlüssel | Stats-ID | Bibliotheks-Register | Modbus | KNX-Objekt | Bedeutung |
|---|---:|---|---:|---:|---|
| `ZQHPH` | 477 | `energy_heating` | 1748 | 400 | Wärmemenge Heizen (Wärmepumpe) |
| `ZQHPP` | 471 | `energy_dhw` | 1754 | 402 | Wärmemenge Warmwasser / Priorität |
| `ZQHPD` | 472 | `energy_defrost` | 1756 | 403 | Wärmemenge Abtauen |
| `ZQHPC` | — | `energy_cooling` | 1752 | 401 | Wärmemenge Kühlen |
| `ZQELH` | — | `energy_electric_heater` | 1762 | 406 | Wärmemenge elektrisches Heizelement |
| `ZQHPO` | — | `total_heat_energy` | 4128 | 999 | Wärmemenge gesamt (Nav 10) |
| — | 495 | `pv_surplus` | 74 | 995 | Photovoltaik-Überschuss |
| — | 496 | `pv_production` | 78 | 996 | Photovoltaik-Leistung |
| — | — | `house_consumption` | 82 | 992 | Hausverbrauch |
| — | — | `battery_discharge` | 84 | 993 | Batterie-Entladung |
| — | — | `battery_soc` | 86 | 994 | Batterie-Ladezustand (INT16, `-1` = n. v.) |
| — | — | `power_consumption_hp` | 4122 | 997 | Elektrische Gesamtleistung |
| — | — | `thermal_power_flow_sensor` | 4126 | 998 | Thermische Leistung |

### Verwendung im Diagnose-Export

Der Diagnose-Export der Integration (``Diagnose herunterladen`` auf der
Integrationsseite) enthält für jedes bekannte Energiesregister den gegengeprüften
`syscount`-Schlüssel. Das erlaubt einen Plausibilitätsvergleich zwischen dem
Home-Assistant-Wert und dem eigenen Zähler des Reglers, ohne die SD-Karte zu
entnehmen.

### Grenzen des Befunds

Diese Tabelle wurde auf einer bestätigten Navigator-10-Installation erhoben
(Firmware `NAV10_20.24-880-g265e09c4a`). Navigator 2.0 und Pro können andere
Stats-IDs verwenden; die Syscount-Schlüsselnamen sollten dagegen generisch sein.
Neue Einträge erfordern immer eine Gegenprüfung über mindestens zwei der drei
ID-Räume (Modbus + Syscount oder Modbus + KNX).

## SD-Karten-Struktur (Navigator 10)

Eine SD-Karte aus einem Navigator 10 enthält typischerweise die folgenden
nutzbaren Strukturen:

```
/
├── log/raw/<controller_id>/<YYMMDD>.mal   # binäre Tageslogs, decodiert (siehe unten)
├── recovery/
│   ├── Backup/config/<YYYY-MM-DD_HHMM>/   # daily 02:00 snapshots
│   └── autosaveconfig_<controller_id>--<id>/config/<YYYY-MM-DD_HHMM>/
└── update/backup/backup<YYYYMMDDHHMMSS>.iup   # firmware backup packages
```

Der Snapshot eines Konfigurations-Backups enthält unter anderem:

| Datei | Inhalt | Nutzbar für |
|---|---|---|
| `syscount.ini` | kumulative Zähler (`ZQHPH`, `ZQHPP` usw.) | semantischer Querverweis |
| `stats/amount/<id>_v1.csv` | tägliche Zeitreihen je Stats-ID | Plausibilitätsvergleich |
| `stats/amount/last_values.json` | letzter kumulativer Wert je Stats-ID | Plausibilitätsvergleich |
| `stats/amount/heating.csv`, `priority.csv` | benannte tägliche Zeitreihen | Plausibilitätsvergleich |
| `stats/energy/ba_energy_hp`, `ba_energy_eh` | binäre Energie- und Heizelement-Blöcke | Strukturreferenz |
| `stats/pv/ba_pv` | binäre PV-Tageszeitreihen (9 Spalten) | Strukturreferenz |
| `stats/runtimes/ba_runtimes`, `bivalence_runtimes` | binäre Laufzeitstatistiken | Strukturreferenz |
| `zone.ini` | konfigurierte Zonen (`size=0` = keine) | Erkennungskonsistenz |
| `heatpump.ini` | Fehlerpuffer-Position (keine Seriennummer!) | _geringer Wert_ |
| `frwaparam.ini` | Firmware-Parameter (FRW*/FRWA*) | geringer Wert |
| `hparam.ini`, `iparam.ini` | Heiz-/Installationsparameter | **nicht committen** (installationsspezifisch) |
| `errorLogBuffer.ini`, `paramLogBuffer.ini` | Fehler- und Parameter-Logs | **nicht committen** |

Diese Integration liest die SD-Karte nicht. Die obige Struktur ist nur zu
Support-Zwecken dokumentiert; wenn du Werte vergleichen möchtest, kannst du die
entsprechenden CSV-Dateien manuell mit deinen HA-Sensoren abgleichen.

Einen Export ohne Entnehmen der Karte dokumentiert iDM nur für den Navigator
2.0: *Daten kopieren auf USB* erscheint im Einstellungsmenü, sobald ein
USB-Stick eingesteckt ist, und schreibt sämtliche Logdateien sowie ein Archiv
der Konfigurations-, Fehler- und Parameter-Logs auf den Stick
(iDM-Bedienungsanleitung `ba_de_812650` Rev 0, Vorab-Fassung, S. 28). Ob ein
Navigator 10 dieselbe Funktion bietet, ist ungetestet.

### Rohlogformat (`.mal`)

Die Tagesdateien unter `log/raw/<controller_id>/` stammen vom eigenen Logger
des Reglers, der alle 16 Sekunden abtastet. Das Folgende wurde aus einer
Karte zurückentwickelt (327 aufeinanderfolgende Tage, Firmware
`NAV10_20.24-880`); iDM dokumentiert das Format nicht. Es ist **keine**
offizielle Spezifikation.

- **Segmente.** Eine Datei ist eine Kette aus 8-KiB-Segmenten. Jedes beginnt
  mit dem Header `01 0A 00`, danach folgen Blöcke. Unbenutzter Platz ist
  `0xFF`; die letzten 512 Bytes enthalten eine `u16`-Tabelle, die sich
  nicht als Blockverzeichnis nutzen lässt.
- **Blöcke.** Ein Block ist ein `u32`-Zeitstempel little-endian (Sekunden
  seit 2000-01-01, *Regleruhr*), gefolgt von Datensätzen. Der erste Block
  eines Segments ist ein Volldump aller Kanäle (rund 260 Datensätze, nach
  ID sortiert mit einem kurzen unsortierten Schwanz). Jeder weitere Block
  enthält nur die Kanäle, die sich seit dem vorherigen geändert haben.
- **Datensätze.** `[Kanal-ID u16 LE][Wert]`. Der Wert ist 1, 2 oder 4 Bytes
  lang, fest je ID, ohne Längenfeld: Die Breite muss aus den Volldumps
  gelernt werden.
- **Kanal-ID** = `Kanalnummer << 5 | Formatcode`. Mit 4-Byte-Floats
  beobachtete Codes: 1, 3, 5, 7, 9, 17, 19, 24; mit einem Byte: 2, 4, 6, 18;
  mit vorzeichenbehafteter 16-Bit-Ganzzahl: 11. Eine Ausnahme existiert
  (Kanal 11, Code 7, zwei Bytes), der Code ist also ein Hinweis und keine
  garantierte Breite. Viele `int16`-Kanäle sind skaliert: Temperaturen etwa
  in Hundertstel Kelvin, 4540 = 45,4 °C.
- **Namen.** Kanalnummern und Aliase stammen aus der `channels.json` des
  Reglers (ausgeliefert von der lokalen Weboberfläche), zum Beispiel Kanal 1
  = `T_A` (Außentemperatur), 2 = `T_HP_FLOW`, 112 = `Qdot_ACT` (thermische
  Leistung, dieselbe ID wie die Graph-Vorlage *Leistung*). Diese Datei
  benennt nur einen Teil der geloggten Kanäle und ist anlagenspezifisch;
  unbenannte IDs bleiben `CH<nummer>`. Einen arithmetischen Zusammenhang
  zwischen Log-Kanalnummern und den `B…`-Codes der Web-Sensoren gibt es
  nicht.
- **Kanalsatz.** Die Menge der geloggten Kanäle kann sich innerhalb eines
  Tages ändern: Sieben IDs traten in genau drei Segmenten einer Datei auf,
  zwischen zwei gewöhnlichen Segmenten. Ein Dekoder muss Breiten je Datei
  lernen, statt eine feste Tabelle mitzuliefern. Auf der Karte treten 292
  Kanal-IDs auf, die meisten ohne Namen in der `channels.json`.
- **Dekoder.** Derselbe Lernalgorithmus ist dreimal implementiert und liefert
  auf der Referenzkarte je Tag gleiche Ergebnisse: `idm-heatpump-api`
  (`python -m idm_heatpump.sdlog <log/raw/<controller_id>>`, optional
  `--channels channels.json` und `--csv <dir>`), der IDM Heatpump Client
  (Ansicht *SD-Karte*) und das Heatpump Service Tool (Android, Einstellungen
  → *SD-Karten-Rohlog*). Alle lesen nur.

Offene Punkte:

- **Uhr.** Die Zeitstempel folgen der Regleruhr, die nach Neustarts in
  Sprüngen korrigiert wird, auch rückwärts um bis zu Stunden. Die
  Tagesdateien wechseln gegen 23:50 Reglerzeit. Der absolute Offset zur
  Echtzeit ist ungeklärt; vor einem Vergleich mit der Home-Assistant-
  Historie an einem bekannten Ereignis kalibrieren.
- **Abdeckung.** Nur an einem Regler und einer Firmware validiert: 67,2
  Millionen Datensätze in 1,80 Millionen Blöcken über 292 Kanal-IDs, jede
  Datei bis zum Ende gelesen. Andere Firmware-Versionen können andere Kanäle oder Codes loggen.
- **`.iup`-Pakete.** Die Dateien unter `update/backup/` sind verschlüsselt,
  haben keinen Header und sind ein Vielfaches von 16 Bytes lang. Der Schlüssel
  liegt im Regler: Der Windows-*IDM Smart Navigator* lädt die Datei nur
  hoch, und die lokale Weboberfläche hat keine Update- oder Backup-Funktion.
  Von der Karte allein sind sie nicht lesbar.

Diese Integration liest oder importiert diese Logs nicht; nutze die oben
genannten Dekoder.

## Navigator-10-WebSocket – Controller-Katalog

Die Weboberfläche des Navigator 10 spricht ein WebSocket-Protokoll auf Port
`61220`. Jeder Frame hat die Form `{"controller": "<name>", "command": "<verb>", "data": {...}}`.
Die Authentifizierung erfolgt beim Verbindungsaufbau über den Query-Parameter
`?auth_code=<PIN>`.

Die folgende Tabelle ist das Ergebnis einer strikt lesenden Live-Exploration
(nur `overview`/`detail`) auf einer bestätigten Navigator-10-Installation
(Firmware `NAV10_20.24-880-g265e09c4a`, Juli 2026). Sie ersetzt das frühere,
unvollständige Bild aus der statischen EXE-Analyse.

### Unterstützte Controller

| Controller | Befehle | Bedeutung |
|---|---|---|
| `status` | `overview` | Autorisierungsstatus (`{"authorized":true}`) |
| `home` | `overview`, `detail` | Status des Startbildschirms (Frostschutz-Info, Authentifizierung aktiv, Demomodus, Kopfzeile) und Detaildaten einschließlich Energiefluss (PV, Hausverbrauch, Netz) |
| `system` | `overview` | System-Detailblock (Energiemengen heute, Typenverzeichnis) |
| `system.freshwater` | `overview` | Warmwasser-Detail (Zirkulation, StatusInfo, SystemMode, temperatures) |
| `setting` | `overview`, `detail`, `save`, `execute` | Eine Einstellungsseite auflisten (`overview`), Einstellungen lesen (`detail`), schreiben (`save`), Aktionen auslösen (`execute`) |
| `statistic` | `overview`, `detail` | Statistikblöcke |
| `graph` | `overview`, `detail`, `traverse`, `save` | geloggte Historie als ausgedünnter Graph-Auszug (lesen: `detail`, `traverse`; siehe unten), gespeicherte Graph-Vorlagen (`save`) |
| `cascade` | `overview` | Kaskaden-Information (leere Antwort auf einer Einzelgeräte-Anlage) |
| `notification` | `overview`, `save` | Nachrichtenübersicht, Nachrichtenänderung |
| `authentication` | `overview`, `save` | Systeminformationen (buffer.systemMode, temperatures, energyflow); Ebenen-Login über `save` mit `userlevel` und Code |
| `showcase` | `overview` | Demo- und Info-Sequenzen |
| `frostprotection` | `overview` | Frostschutz-Assistent (nur in einer Frostsituation aktiv) |
| `relaytest` | `overview` | Relaistest-Assistent (nur in einer Servicesituation aktiv) |

### `statistic/detail`-Selektoren (live verifiziert, September 2026)

Ein strikt read-only Rahmen-für-Rahmen-Sweep auf einer realen Navigator 10
(jsonVersion 11, Firmware `NAV10_20.24`) hat die Anfragewerte bestätigt:

| `statisticType` | Block | Wertschlüssel |
|---|---|---|
| `0` | Wärmepumpen-Laufzeiten (`N2_RUNTIMEHEATPUMP`) | `heating`, `priority` (WW), `defrost` |
| `2` | Bivalenz-/zweite-Stufe-Laufzeit (`N2_RUNTIMEBIVALENCE`) | `bivalence1` |
| `3` | Energiemanagement Wärmepumpe (`N2_EMHP`) | — |
| `4` | Energiemanagement Heizelement (`N2_EMEH`) | — |
| `5` | Energiefluss (`RD_ENERGY_FLOW`) | PV-Ursprungs-/Nutzungsgruppen |
| `6` | Wärmemengen (`N2_HEATQUANTITIES`) | `heating`, `priority` (WW) |
| `1` | — | antwortet `"specified statistic type [1] is not avaiable!"` |

`periodType` wählt die Aggregation: `0` Tagesverlaufszeilen (`data.daily` mit
`date`/`idx` je Zeile), `1` heute (`data.today` plus `data.typeDict`), `7`
Gesamtwerte (`data.total`), `3` Wochenverlaufszeilen (`data.weekly`).
`statisticSubType` bleibt `null`. Die Antwort von
`statistic/overview` zählt den gesamten Katalog mit den heutigen Werten und
Wochendurchschnitten je Block auf — einschließlich einer Kategorie
`N2_WEATHER` mit vier Prognosetagen.

### Verlauf und Statistik ohne SD-Karte (live verifiziert, Dezember 2026)

Die Dateien der SD-Karte selbst sind über die Weboberfläche nicht
erreichbar — das ausgelieferte Frontend-Bundle kennt keinen Datei-,
Ordner- oder Download-Befehl. Die geloggte Historie und die
Statistikhistorie gibt der Regler aber über Lesebefehle heraus, die auf
Stufe 0 nur mit der Web-PIN antworten. Strikt lesend an einem Navigator 10
geprüft (jsonVersion 11, Firmware `T_NAV10_20.24-1580`).

**`graph/detail {id, fromSecs, stepSecs}`** liefert die Historie der
Graphenseite als `graphDetail.channels[]` mit `id`, `info` und einer nach
Zeit geschlüsselten `data`-Map:

- Das Fenster endet immer am *Jetzt* des Reglers; `fromSecs` ist seine
  Länge, einen absoluten Endzeitpunkt gibt es nicht. Das Frontend fragt
  40 Minuten, 2 Stunden, 30 Stunden, 4 Tage und 8 Tage an.
- Die Tiefe ist auf genau **1.000.000 Sekunden (rund 11,6 Tage)**
  begrenzt: Fenster über 30, 120 und 300 Tage liefern denselben ältesten
  Punkt.
- Die Antwort ist **auf rund 100–120 Punkte je Kanal ausgedünnt** (Lücken
  von bis zu 8,5 Stunden in den langen Fenstern), also ein Auszug des
  16-Sekunden-Logs und nicht das Log selbst. `stepSecs` `0`, `15` und
  `60` machten keinen sichtbaren Unterschied; wie der Regler die Punkte
  auswählt, ist unbekannt.
- Die Punktzeiten sind Rohlog-Sekunden seit 2000-01-01 (Regleruhr),
  dieselbe Epoche wie die `.mal`-Tagesdateien. `graph/overview` liefert
  dieselbe Form unter dem Schlüssel `graph` für den Standardgraph und
  listet die gespeicherten Graph-Vorlagen (`graphs`: 1 „System", 100 und
  101 „Leistung" auf der Referenzanlage).

**`graph/traverse`** liefert `graphTraverse.group[]`, den Katalog der 39
Graph-Kanäle in 9 Gruppen: `id`, `name`, `type` (`line`, `step`,
`binary`), `unit` und — wo es ihn gibt — `bm`, den `B…`/`M…`-Code des
Websensors. Beispiele: 1 = `T25x_AIN_TAUS` = `B32`, 2 =
`T25x_AIN_THP_FLOW` = `B33`, 112 = `T20x_QACT`, 53 = Verdichter = `M1`.
Die `id` ist die Kanalnummer des Rohlogs; IDs ab 10000 (`N2_STAGES`,
`N2_HEATING`, `N2_HOTWATER`, `N2_DEFROSTING`) sind virtuelle
Graph-Kanäle. Das liefert Namen und Einheiten für einen Teil der
Rohlog-Kanäle und für diese den Zusammenhang zu den Websensor-Codes; für
den Rest der 292 Kanäle der Karte liefert er nichts.

**`statistic/detail`** liefert mit `periodType` `0` 31 Tageszeilen und
mit `3` Wochenzeilen bis zur ersten aufgezeichneten Woche (Februar 2025
auf der Referenzanlage), jeweils `{date, idx, …Werte}`. Laufzeiten,
Wärmemengen und Energiemanagement antworten; der Energiefluss-Block
schachtelt seine Werte nach Herkunfts- und Nutzungsgruppe. Die
Wochenwerte reichen weiter zurück als das Backup der Referenzkarte
(September 2025); wo der Regler die älteren Wochen vorhält, wurde nicht
untersucht.

`idm-heatpump-api` (ab 2.19.0) kapselt die Leseseite: `read_graph()`,
`read_graph_catalog()` und `read_statistic_series()`. Diese Integration
nutzt sie noch nicht.

### `status/overview` und `system.freshwater/overview` (live verifiziert)

`status/overview` antwortet mit `jsonVersion`, `userlevel`, `language`,
`notificationCount`, der Regler-Uhr `timestamp` (Epoch-Millisekunden),
`frostProtectionInfo {active, display}`, `network`, `authenticationEnabled`,
`demoModeActive` und `myidmInfo` (Kontodaten — werden nie weitergegeben).
`system.freshwater/overview` antwortet mit `circulation {active}`,
`statusInfo {status}` (numerisch), `systemMode` und `temperatures {top,
bottom}` als Dezimalzeichenketten. Beide Formen parst `idm-heatpump-api`
2.7.0 defensiv (`IdmWebStatus` / `IdmWebFreshwater`).

**Sub-Controller-Muster**: Die `system.*`-Sub-Controller (zum Beispiel
`system.freshwater`) verwenden im `data`-Block `parameterId` statt `settingId`.
Die Bibliothek nutzt derzeit nur `setting/detail`, `home/detail`,
`statistic/detail` und `notification/overview`.

**Einstellungs-Aktionstypen** (über `setting/execute`): Der SPA-Code ordnet
Einstellungen anhand ihres `type`-Felds bestimmten UI-Komponenten zu. Bekannte
Aktionstypen sind `restart`, `actioncode`, `execute`, `relaytest`, `tt1`, `ttw`,
`ttboost`. `execute` ist der generische Typ „Aktion auslösen“, der serverseitig
die im Setting hinterlegte Funktion startet. Die Schaltfläche „Display neu
starten“ ist beispielsweise als Einstellung vom Typ `restart` implementiert und
wird über `setting/save` mit der entsprechenden Setting-ID ausgelöst.

### Nicht unterstützte Controller

Die folgenden Controllernamen wurden ausprobiert und vom Navigator 10
**ausdrücklich als nicht unterstützt zurückgewiesen** (`provided controller [...]
is not supported!`):

```
controller        firmware         update          upgrade
software          usb              upload          maintenance
system.update     system.firmware  system.software system.usb
does.not.exist    (negative control)
```

### Konsequenz: Firmware-Update

Die WebSocket-Schnittstelle des Navigator 10 **bietet keinen Update-Endpunkt**.
Dasselbe gilt für die HTTP-Schnittstelle (Port 80, eine reine SPA ohne
serverseitige Update-Routen) und für Modbus TCP (Port 502). Die drei lokalen
Schnittstellen des Reglers decken den normalen Lese-/Schreibbetrieb ab, aber
keine Firmware-Operationen.

Firmware-Updates auf dem Navigator 10 erfolgen dementsprechend über:

1. **das myIDM-Cloud-Portal** (`app.myidm.at`) — die kanonische Weboberfläche,
   die das Framework als „IDM-Weboberfläche“ bezeichnet. Push-Updates kommen in
   der Regel automatisch über diesen Kanal.
2. **einen USB-Stick** über das Service-Menü des Regler-Displays
   (Fachmann-Ebene), bedient durch den Heizungsinstallateur oder iDM-Service.
   Die Integration berechnet oder zeigt keine Fachmann-Zugangscodes an.
   Menübezeichnungen und Update-Verfahren sind firmwareabhängig.

### Explorationsnotizen für den Support

Wenn Nutzer nach Firmware-Updates fragen, ist die Antwort eindeutig:

- Lokal über die Weboberfläche oder den WebSocket: **nicht möglich**, das Gerät
  lehnt alle Update-Controller ab.
- Cloud (myIDM): der primäre Update-Kanal.
- USB plus Display: der sekundäre Service-Kanal.

Die Integration um eigene Update-Funktionen zu erweitern ist nicht geplant und
würde bedeuten, Cloud-Funktionen bewusst einzubeziehen (siehe den Abschnitt
„Bewusst nicht implementiert”).

### Level-0-settingId-Katalog (Leseseite, live enumeriert September 2026)

Eine strikt read-only-Enumeration — nur `setting/detail`-Rahmen, dieselbe
Leseanfrage, die die Integration sendet — hat 2016 Kandidaten-IDs über die
Bereiche 700–15100 auf einer realen Navigator 10 (jsonVersion 11, Userlevel
0) abgefragt. Genau acht settingIds antworten für Endnutzer:

| settingId | Name | `type` | Redirect | Inhalt |
|---|---|---|---|---|
| `4740` | `N2_SYSTEM_REBOOT` | **action** | 4488 | Neustart-Aktion (Schreibseite, Material für Phase 4) |
| `4754` | `N2_SYSTEM_INFO` | info | 4747 | Laufzeiten, Schaltzyklen, Softwareversion, myIDM-ID, Regler online |
| `4768` | `N2_SENSORS` | info | 4761 | 26 Sensorwerte (B-Codes); bis Firmware 20.24-880 endete die Tabelle zusätzlich mit einer `Modell`-Zeile (Wärmepumpenmodell) — 20.24-1580 hat sie entfernt (live verifiziert 2026-09-30) |
| `4775` | `N2_DIGITAL_INPUTS` | info | 4761 | 8 digitale Eingänge |
| `4782` | `N2_ANALOGUE_OUTPUTS` | info | 4761 | 4 analoge Ausgänge |
| `4789` | `N2_DIGITAL_OUTPUTS` | info | 4761 | 14 digitale Ausgänge |
| `4824` | `N2_NETWORK_INFORMATIONS` | info | 4747 | Netzwerkstatus + myIDM-Konto (private Daten — werden nie weitergegeben) |
| `13259` | `N2_HWS_INFO` | info | 4747 | Wärmemengen der Warmwasserstation |

Der Regler unterscheidet drei Fehlerantworten, was den Katalog
vertrauenswürdig macht: `no setting item found for setting id [X]!` (die ID
existiert nicht), `setting item [X] is not a setting detail item!` (ein
Container-/Menüeintrag — 4488, 4747 und 4761 sind von dieser Art) und
`setting item [X] is not accessible!` (existiert, ist aber level-beschränkt).
Die sechs Lese-IDs, die die Integration heute nutzt, sind exakt die sechs
Info-Seiten mit parsbaren Tabellen; `4824` trägt nur private Netzwerkdaten
und wird bewusst nicht zu Entitäten gemacht.

Was diese Enumeration nicht liefern kann: die **Schreib**hälfte
(`setting/save`-Payload-Formen editierbarer Seiten). Dafür braucht es
weiterhin die Capture-Sitzung unten — der Level-0-Lesekatalog legt nahe, dass
die beschreibbare Endnutzer-Menge klein ist, denn jede zugängliche Seite
dieser Firmware ist vom Typ `info` oder eine einzelne `action`.

### Auflistung des Einstellungsbaums (`setting/overview`, live verifiziert Dezember 2026)

Die mitgelieferte Oberfläche navigiert den Einstellungsbaum mit einem
weiteren Lesebefehl. `setting/overview {settingId}` antwortet mit dem `name`
der Seite und ihren `items`, je mit `id`, `idx`, `name` und `type` (`sub`,
`cparam_sub`, `rparam_sub`, `kparam_sub` für Seiten; `iparam`, `hparam`,
`info`, `action` und `execute` für Blätter). Die Oberfläche startet an der
Wurzel `-1` und steigt in jeden Eintrag eines Seitentyps ab. Streng lesend,
verifiziert an einem Navigator 10 mit jsonVersion 11 auf userlevel 0: 21
Seiten, auf dieser Stufe keine level-beschränkt. Die numerischen IDs sind
Baumknoten-IDs genau dieser Firmware und Anlage; der `name` identifiziert
einen Parameter.

Wo die Warmwasser-Parameter auf diesem Regler lagen:

| Pfad von der Wurzel | Eintrag | Parameter | Deklarierter Bereich |
|---|---|---|---|
| `N2_DHW_HEATING` → `N2_HWS_3` | `N2_HOT_WATER_DESIRED_TEMP` (13256) | `FW030` | 30–60 °C, Schritt 0,5 |
| `N2_BUFFER_MANAGEMENT` → `N2_DHW_BUFFER` → `N2_HOTWATER_CHARGE` | `N2_HOTWATER_MIN_TEMP` (9955) | `FW027` | 30–50 °C, Schritt 1 |
| dieselbe Seite | `N2_HOTWATER_MAX_TEMP` (9948) | `FW028` | 46–67 °C, Schritt 1 |

`FW030` ist die Zapftemperatur der Frischwasserstation, die die Integration
schreibt. `FW027`/`FW028` sind die Ladegrenzen des Speichers; ihre Bereiche
entsprechen den Modbus-Registern 1033 und 1034 — ein Schluss aus den Bereichen,
keine Aussage eines iDM-Dokuments. `idm-heatpump-api` 2.21.0 kapselt die
Auflistung (`read_setting_overview()`, `find_setting_item()`) und liest den
Warmwasser-Sollwert über den Namen, wenn eine Anlage die ID 13256 nicht
bereitstellt
([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).

Ein Blatt antwortet auf `setting/overview` mit `no children found for setting
id [X]!` und einem `redirect` zu der Seite, auf der es liegt; eine Anfrage ohne
`settingId` antwortet mit `data is empty!`. Seit 2.21.0 lösen die drei
Fehlermeldungen oben `IdmWebSettingUnavailableError` mit Grund aus, nicht mehr
den allgemeinen Antwortfehler — ein Konsument kann also aufhören zu fragen.

Der Regler liefert zusätzlich das Wörterbuch seiner eigenen Oberfläche als
`assets/translations/de.json` und `en.json` (je rund 11.000 Schlüssel). Im
Dezember 2026 von einem live Navigator 10 gelesen, benennt es, was der Baum
listet: `N2_HWS_3` ist „Warmwasserstation 3.0", `N2D_HOT_WATER_DESIRED_TEMP`
definiert `N2_HOT_WATER_DESIRED_TEMP` als Zapf-Solltemperatur „bei Anlagen mit
iDM Warmwasserstation", `N2D_HOTWATER_MAX_TEMP` ist die Ausschalttemperatur im
Trinkwarmwasserspeicher, und `N2D_HOT_WATER_STATION` beschreibt den
Installer-Parameter, der „Ja" (Station 2.0), „WW-Station 3.0" oder „Kaskade"
wählt und für Anwendungen ohne Station auf „Nein" bleibt. Dieser Parameter ist
mit der Web-PIN nicht lesbar. Die E/A-Seiten listet die Zeilen für
Stationsdurchfluss (B108), Strömungsschalter (B1) und Pumpe (M22) in beiden
Fällen, daher trennt der Baum — kein Wert — eine Anlage mit Station von einer
Speicheranlage (#809).

Dasselbe Wörterbuch führt die PV- und Heizstab-Begriffe der Firmware (gelesen
am 2026-12-23; die Webdateien auf dem Regler waren zuletzt am 2026-12-10
geändert): `N2_POWER_EH` „Leistung E-Heizstab" — Modbus-Register 76 — steht in
einer Familie mit `N2_POWER_HEAT`, `N2_POWER_COOL` und `N2_POWER_PRIORITY`; die
Namen des PV-Blocks lauten `N2_PV_EXCESS`, `N2_PV_YIELD`, `N2_PV_HOUSE`,
`N2_PV_BAT_DISCHARGE`, `N2_PV_BAT_SOC` und `N2_PV_TARGET`; der eigene Heizstab
erscheint als Stufen `N2_EHEATER1KW`, `N2_EHEATER2KW` und `N2_EHEATER3KW`, dazu
`PV025` (`N2_BIVALENCE_WW`), `PV026` (`N2_ELEC_HEATING_SWITCHTEMP`) und die
Statistik `N2_EMEH`. Die `N2D_`-Zwillinge tragen die Parameter-Hilfetexte des
Reglers, die neuer sind als die gedruckten Handbücher. Keiner dieser Schlüssel
wird im Skript-Paket der Weboberfläche referenziert: Der Regler liefert sie mit
seinen Seitendefinitionen, welche davon eine Anlage wirklich zeigt, lässt sich
also nur mit der Web-PIN lesen. Das Live-Widget des Energieflusses bindet zehn
Kanäle — `pv`, `gridTake`, `gridFeed`, `batTake`, `batFeed`, `batSoc`, `house`,
`heatpump`, `chargePointTake`, `chargePointFeed` — und keinen Heizstab. Siehe
[Smart Energy & Comfort](Smart-Energy-and-Comfort#leistung-des-e-heizstabs-register-76).

Eine Auflistung trägt ein Geheimnis: `N2_NETWORK_SETTINGS` zeigt den lokalen
Netzwerk-Code — die Web-PIN — als `displayValue` von `N2_NETWORK_LOCAL_CODE`.
Die geparste Auflistung der API enthält daher gar keine Werte. Eine rohe
Auflistung dieser Seite (`include_raw=True`) schon und gehört in dieselben
Hände wie die PIN.

## Schreibsemantik (statische Analyse, capture-bestätigt September 2026)

Der Regler liefert seine Weboberfläche (`lighttpd`, Angular-SPA) über einfaches
HTTP aus. Das Auslesen des mitgelieferten JavaScript rekonstruiert die komplette
Schreibfläche, die die offizielle Oberfläche senden könnte, und eine
Betreiber-Capture-Sitzung (2026-09-28, durch den `ws_capture`-Proxy, nur
harmlose reversible Aktionen) hat seitdem **die Payloads und die
Antwortrahmen live bestätigt** — für die Betriebsart, einen
Warmwasser-Sollwert, die Datum-/Uhrzeit-Einstellung und beide Varianten der
Meldungsquittierung.

| Fassadenmethode | Rahmen | Hinweise |
|---|---|---|
| `saveSetting` | `setting/save {settingId, value}` | Sub-Controller-Variante `setting.<x>/save`; die Einstellungsseite ergänzt `source:"Display"` |
| `executeSetting` | `setting/execute {settingId, value}` | Aktions-Einstellungen (z. B. die Seite `N2_SYSTEM_REBOOT` 4740) |
| `saveSystemMode` | `home/save {systemMode: {value: N}}` | **Betriebsart-Schalter**; Urlaub ergänzt `vacationDays`, `freshwaterActive` |
| `saveSystemFreshwater` | `system.freshwater/save {parameterId, value}` | z. B. schreibt der Zapftemperatur-Dialog eine °C-Zahl; `FW027`/`FW028` sendet die SPA nach 500 ms erneut (Firmware-Quirk) |
| `saveSystemHeatingcircuit` | `system.heatingcircuit/save {parameterId, value}` | Temperaturen/Zeitpläne je Heizkreis; eine Kopierfunktion sendet das ganze Objekt |
| `saveSystemVentilation` | `system.ventilation/save {parameterId, value}` / ganzes Objekt | |
| `saveChargePoint` | `system.chargePoint/save t` | Controller nicht im Live-Katalog |
| `saveRoom` | `room/save {roomId, value}` | Raummodule-Einstellungen |
| `saveIon` | `ion/save {parameterId, value}` | |
| `saveStatus` | `status/save {parameterId, value}` | die Statusseite selbst ist beschreibbar |
| `saveAfw` | `frostprotection/save {itemId, value}` | nur Frostschutz-Assistent |
| `saveRelayTestItem` | `relaytest/save {settingId oder type, relayId, value}` | nur Servicesituation |
| `sendQuitAll` | `notification/save {quitAll: true}` | alle Meldungen quittieren |
| `sendQuit` | `notification/save {code, remindMeLater}` | eine Meldung quittieren |
| `saveAuthentication` | `authentication/save {userlevel: 4, code}` | **Techniker-Login, Userlevel hart auf 4 — niemals automatisieren** |
| `sendLocalPin` | `authorization/auth {pin}` | der lokale PIN-Handshake |
| Graph-Speicherungen | `graph/save {id?, name?, channels?, periodType?, remove?}` | nutzerseitige Statistik-Charts |

**Betriebsart-Werte — live bestätigt.** Der Rahmen `home/overview` führt den
Moduszustand und die eigene Optionsliste des Reglers mit: `options:
[-1, 0, 1, 2, 3, 5, 4]` — exakt die Numerierung der Modbus-`system_mode`
(Register 1005; 0 Standby, 1 Automatik, 2 Abwesend, 3 Urlaub, 4 Nur
Warmwasser, 5 Nur Heizen/Kühlen; −1 unbekannt). Die Betriebsart über das Web
zu schalten sendet also `home/save {"systemMode":{"value":4}}` und so weiter.
Die SPA arbeitet mit **Read-after-Write** (sie fragt nach jedem Speichern das
Overview erneut an) statt optimistischem Zustand.

**Save-Antworten — capture-bestätigt (2026-09-28).** Jedes Save beantwortet
der Regler mit genau einem Rahmen unter dem Schlüssel `<Controller>Save` mit
einem `note`-Objekt; `setting/save` trägt zusätzlich einen `redirect`-Block,
dem die SPA folgt:

| Anfrage | Antwortrahmen (live beobachtet) |
|---|---|
| `home/save {"systemMode":{"value":4}}` | `{"homeSave":{"note":{"text":"value has been saved successfully!","type":"success"}}}` |
| `system.freshwater/save {"parameterId":"FW030","value":49}` | `{"freshwaterSave":{"note":{"text":"value has been saved successfully!","type":"success"}}}` |
| `setting/save` (Datum/Uhrzeit, ISO-8601-mit-`Z`-Wert) | `{"settingSave":{"note":{"text":"value has been saved successfully!","type":"success"},"redirect":{"command":"overview","controller":"setting","data":{"settingId":"4488"},"reloadDelay":300}}}` |
| `setting/save` auf einer Aktions-Einstellung | gleiches Envelope, Notiztext `"action has been executed successfully!"` |
| `notification/save {"quitAll":true}` | `{"notificationSave":{"note":{"text":"cancellation has been executed successfully!","type":"success"}}}` |
| `notification/save {"code":"20005","remindMeLater":true}` | gleiches `notificationSave`-Envelope |

Beobachtete Wertformate: `systemMode` als schlichte Zahl,
Warmwasser-Sollwerte als schlichte Zahlen (`FW030` ist die Zapftemperatur in
°C), Datum/Uhrzeit als ISO-8601 mit `Z`, Meldungs-`code` als Zeichenkette.
Das `note.type` folgt der Lesekonvention (`success`/`danger`) — ein
abgelehnter Schreibvorgang kann also nicht mit einem bestätigten verwechselt
werden. Zwei Sitzungsbeobachtungen zum Mitnehmen: Der Statusrahmen meldet
`userlevel: 1`, sobald eine Endnutzer-Sitzung angemeldet ist (eine reine
`auth_code`-Verbindung meldet `0`), und ein einzelner Fehlversuch an der
Fachmann-Code-Aktion (`12503`, `N2_CODE_ENTRY_EXPERT`) hat die Eingabe
**nicht** gesperrt — er erzeugte eine informierende Meldung `20005
N2_USERLEVELACTIVE` — während wiederholte Versuche sperren (dokumentiertes
Firmware-Verhalten; nicht automatisieren).

Konsequenzen für Phase 4: Der `web_only`-Modus kann gegen diese bestätigten
Formen gebaut werden — Betriebsart-Schalter und Warmwasser-Quittierung zuerst
— mit je einzeln validiertem und freigegebenem Schreib-Feature.

## Frames selbst mitschneiden (ws_capture)

Das `idm-heatpump-api`-Repository enthält einen kleinen protokollierenden
WebSocket-Proxy für Capture-Sitzungen: `scripts/ws_capture.py` (reine
Standardbibliothek, keine Abhängigkeiten).

```
python scripts/ws_capture.py --host <navigator-ip> --pin <SYSLPIN> [--listen-port 61221] [--out ws-capture.jsonl]
```

Der Proxy lauscht lokal und leitet jeden Rahmen zwischen Browser und Regler
in eine JSONL-Datei weiter (`dir` = `c2s`/`s2c`, geparste JSON-Payloads). Die
PIN erscheint nie im Log — sie steht nur in der Handshake-URL, die
redigiert wird. Der Proxy erzeugt selbst niemals Rahmen: Gespeichert wird
genau das, was die offizielle Weboberfläche sendet.

**Ablauf einer Capture-Sitzung (vom Betreiber durchgeführt):**

1. Proxy auf dem Rechner starten, der Browserzugriff auf den Navigator hat.
2. Weboberfläche des Navigators öffnen und ihr WebSocket auf den Proxy
   statt auf den Regler richten (Browser-DevTools → Local Overrides oder ein
   Port-Forward von 61220 auf den Proxy-Port). Alternativ mit dem
   Netzwerk-Tab der DevTools mitschneiden (Filter `WS`) — beide Wege liefern
   gleichwertiges Material.
3. Jede Endnutzer-Einstellungsseite durchklicken, einen harmlosen Sollwert
   einmal ändern, eine Meldung quittieren. Das ist der legitime Weg, die
   Schreibsemantik von `setting/save` / `notification/save` zu erfassen —
   die Integration selbst schreibt niemals.
4. Proxy stoppen, dann **vor jedem Weitergeben desinfizieren**: Seriennummern,
   myIDM-Daten, Adressen und verbleibende Kennzeichen entfernen. Rohe
   Mitschnitte bleiben auf dem Rechner des Betreibers; nur bereinigtes
   Wissen wandert in dieses Wiki oder die Repositories.

## Benutzerebenen, Codes und Zugangsparameter

Verifiziert am 2026-09-27 an einer zweiten, unabhängigen Navigator-10-Anlage
(Webmodul-Firmware von Juni 2026, `jsonVersion` 11), strikt lesend abgesehen von
abgewiesenen Login-Versuchen:

- Der WebSocket kennt genau zwei Ebenen: **userlevel 0** (Endbenutzer, über die
  lokale Netzwerk-PIN freigeschaltet) und **userlevel 4** (Fachmann/Expert). Das
  Gerät weist die Ebenen 1–3 ausdrücklich zurück („specified userlevel [n] is
  not supported!”).
- Der Ebenen-Login ist `authentication/save` mit `{“userlevel”: 4, “code”: …}`;
  ein falscher Code antwortet mit `{“authorized”: false}`, ohne die Verbindung
  zu trennen. Wiederholte Fehlversuche sperren die Code-Eingabe am Regler für
  eine Weile (Parameter `N2_USERLEVELINPUTBLOCKED`).
- Die zeitabhängigen Installateur-Codes L1/L2, die diese Integration berechnet,
  gelten **nur im Service-Menü des Regler-Displays**. Am WebSocket getestet:
  Weder die Endbenutzer-PIN noch korrekt berechnete L1/L2-Codes werden für
  userlevel 4 akzeptiert. Der Fachmann-Code für den WebSocket ist ein eigener,
  anlagenspezifischer Code (Display-Menü `CODE_ENTRY_EXPERT`), den IDM nur über
  seine Servicepartner verteilt.

Welche Display-Menüs iDM hinter den Fachmann-Code legt, listet die
Navigator-10-Bedienungsanleitung von iDM (`ba_de_812650` Rev 0, Vorab-Fassung):
*Wärmepumpe*, *Gebäudeleittechnik*, *Energiemonitoring*,
*Differenztemperaturregelung* und *Relaistest*, die Seiten zu Busverbindung und
Log-Historie unter *Informationen* sowie einzelne Parameter wie die
Zeitkonstante der PV-Mittelung und die S0-Einstellungen. Das beschreibt das
Display, nicht das WebSocket.

Zugangsrelevante Regler-Parameter (aus der dekodierten Parameter-Tabelle):

| Parameter | Bedeutung |
|---|---|
| `SYSLPIN` | Code lokales Netzwerk (WebSocket-/HTTP-PIN); `0` sperrt den lokalen Zugriff |
| `CODE_ENTRY_EXPERT` | Fachmann-Codeeingabe (Display-Menü, anlagenspezifisch) |
| `SYSSSC` | Einfacher Service Code (Display/ältere Module) |
| `SYSDPTO` | Display-PIN-Timeout |
| `T13_CODE_VOREINST_1` / `T21_CODE_VOREINST_2` | Werksvoreinstellungen des Fachmann-Codes |

**Regler-Uhr:** Auf der Capture-Anlage ging die Regler-Uhr etwa zwei Stunden
vor (vermutlich doppelt angewendete Sommerzeit). Die L1/L2-Codes sind aus der
Zeit **auf dem Regler-Display** abzuleiten, nicht aus der Uhr des abfragenden
Rechners — immer zuerst die Display-Zeit prüfen.

In derselben Session außerdem bestätigt: `setting/detail` ohne `settingId`
antwortet mit `”data is empty!”`, die Assistenten `frostprotection` und
`relaytest` antworten außerhalb ihrer Situation mit `”wizard is not
available!”`, und `status/overview` meldet `userlevel`, `myidmInfo`, die
Meldeanzahl, `jsonVersion` und die Regler-Uhr (`timestamp`).

## myIDM-Cloud-API (Referenz)

Die myIDM-Cloud (`app.myidm.at`, `www.myidm.at`, `a.myidm.at`) ist IDMs
kanonischer Telemetrie- und Steuerkanal. Die Integration nutzt sie **nicht**
(siehe „Bewusst nicht implementiert“), aber die folgenden Erkenntnisse wurden im
Juli 2026 über einen strikt lesenden Live-Login verifiziert (nur `/api/user/login`
+ `/api/installation/values`, kein `/api/installation/command`) und werden hier
als Referenz dokumentiert, um künftige Recherchen zu erleichtern.

### ⚠️ Legacy-API (verifiziert für 2022–2026)

Die hier dokumentierte API ist die **alte v0-API**, die seit mindestens 2018 in
Verwendung ist (Tom Beyer, [beyer.app](https://beyer.app/posts/2018-10-home-assistant-integration-heatpump-idm-terra-ml-complete/))
und 2022 vom ioBroker-Adapter
[`lonestar2001/ioBroker.idm`](https://github.com/lonestar2001/ioBroker.idm)
vollständig reverse-engineered wurde. Sie **funktioniert Stand Juli 2026 noch**,
aber es ist davon auszugehen, dass IDM sie mittelfristig zugunsten der neuen
OAuth2-API abschaltet (siehe unten).

### Endpunkte (alle unter `https://www.myidm.at`)

| Endpunkt | Methode | Zweck | Body (form-urlencoded) |
|---|---|---|---|
| `/api/user/login` | POST | Login, Sitzungs-Token + Anlagenliste | `username=<email>&password=<sha1(password)>` |
| `/api/installation/values` | POST | die aktuellen Werte einer Anlage lesen | `token=<token>&installation=<id>` |
| `/api/installation/command` | POST | den Modus ändern (System/Heizkreis) | `token`, `installation`, `command`, `value`, optional `circuit` |

**Wichtig**:

- `User-Agent: IDM App (iOS)` (oder `Android`) muss gesetzt sein, sonst antwortet
  der Server manchmal nicht.
- Das Passwort wird als **SHA1-Hex-Hash** gesendet (ein veraltetes Schema, kein
  Salt, kein TLS-Pinning).
- Das SSL-Zertifikat der Domain hatte historisch Kettenprobleme; manche Clients
  (zum Beispiel ioBroker) schalten die Verifikation deshalb ab.

### `/api/user/login` – Antwortstruktur

```json
{
  "token": "<64-character hex string>",
  "installations": [
    {
      "id": "64618",
      "name": "<installation name>",
      "config": { ... },
      "nav20": "<bool>",
      "nav20_online": 1,
      "navpro": "<bool>",
      "navpro_online": 0,
      "online": 0
    }
  ]
}
```

Die Felder `nav20_online` / `navpro_online` sind Konnektivitätsmarker der Cloud
und **keine** wörtliche Navigator-Generation — auf einer bestätigten
Navigator-10-Installation ist `nav20_online: 1` gesetzt, offenbar weil die
Cloud-Anbindung generisch über diesen Kanal läuft.

### `/api/installation/values` – Antwortstruktur

Top-Level-Schlüssel der JSON-Antwort:

| Schlüssel | Typ | Bedeutung |
|---|---|---|
| `mode` | string | Systemmodus (zum Beispiel `icon_12`, `icon_auto`) |
| `state` | string | Systemstatus |
| `sum_heat` | string | gesamte Wärmemenge, zum Beispiel `"31549.6 kWh"` (mit Einheit!) |
| `temp_outside` | string | Außentemperatur mit Einheit |
| `temp_heat` | string | Vor-/Rücklauf mit Einheit |
| `temp_hygienic` | string | hygienische Warmwasser-Temperatur mit Einheit |
| `temp_water` | string | Warmwasser-Temperatur mit Einheit |
| `temp_water_params` | dict | `{default, max, min, value}` für den Warmwasser-Sollwert |
| `error` | string/int | Fehleranzahl |
| `errors` | list[...] | Fehlerdetails |
| `circuits` | list[dict] | Heizkreise (siehe unten) |
| `system_mode_params` | list | verfügbare Systemmodi |
| `circuit_mode_params` | list | verfügbare Heizkreis-Modi |
| `solar_mode_params` | list | Solar-Modi (wo unterstützt) |
| `online`, `nav20_online`, `navpro_online` | int | Konnektivitätsstatus |

Je Heizkreis (`circuits[i]`):

```
info, mode, sensor_hum, state, temp_forerun, temp_forerun_actual,
temp_params_eco, temp_params_normal, temp_room, temp_room_actual,
temp_room_value
```

Werte kommen typischerweise als Strings **mit Einheiten-Suffix** an (zum
Beispiel `"52.7 °C"`), die der Client abtrennen muss.

### Icon-Zuordnungen für Modus und Status

IDM kodiert Modi und Zustände als Icon-Klassennamen (HTML/CSS-Strings), nicht
als numerische Werte. Die folgende Tabelle ist die dekodierte Zuordnung aus
ioBroker.idm und Beyer 2018:

**Systemmodus (`mode`)**

| Icon-String | Bedeutung |
|---|---|
| `icon_12` | aus |
| `icon_auto` | automatisch |
| `icon_3` | Warmwasser / einmalige Warmwasserladung |

**Systemstatus (`state`)**

| Icon-String | Bedeutung |
|---|---|
| `icon_12` | aus |
| `icon_3` | Heizen für Warmwasser |
| `icon_5` | Heizen |

**Heizkreis-Modus (`circuits[i].mode`)**

| Icon-String | Bedeutung | numerisch (für `/command`) |
|---|---|---|
| `icon_12` | aus | 0 |
| `icon_24` | Zeitprogramm | 1 |
| `icon_21` | normal | 2 |
| `icon_11` | Eco | 3 |
| `icon_10` | manuelles Heizen | 4 |
| `icon_1` | manuelles Kühlen | 5 |

**Systemmodus-Werte für `/api/installation/command` (`command=system_mode`)**

| Wert | Bedeutung |
|---|---|
| 0 | aus |
| 1 | automatisch |
| 2 | Warmwasser |
| 3 | einmaliges Warmwasser (Tasten-Charakter; springt zurück auf automatisch) |

### Datenfrische und Konsistenz

Die Cloud-Daten sind **30–60 Minuten alt**, weil die Wärmepumpe nur in diesem
Intervall in die Cloud hochlädt. Ein Plausibilitätsvergleich gegen lokale
Modbus-Lesungen (Juli 2026, Navigator-10-Installation) bestätigt die semantische
Konsistenz:

| Cloud-Wert | Modbus-Quelle | Differenz |
|---|---|---|
| `sum_heat: 31549.6 kWh` | `total_heat_energy` (Register 4128) | ~1 kWh (Cloud ist älter) |
| `temp_outside: 21.6 °C` | `outdoor_temp` (Register 1000) | typischer Tagesgang |
| `temp_hygienic: 59 °C` | `dhw_temp_top` (Register 1014) | ±1 K |

### Was die Legacy-API **nicht** bietet

- ❌ **einen Firmware-Update-Endpunkt** — weder einen Auslöser noch eine
  Statusabfrage
- ❌ das Schreiben von Temperatur-Sollwerten (nur Modus-Befehle)
- ❌ Solar-, ISC-, Booster-, Kaskaden- oder Zonendaten (nur der Basis-Heizkreis)
- ❌ Live-Daten (30–60 Minuten älter als lokal)
- ❌ Authentifizierung auf modernem Niveau (SHA1 ohne Salt, möglicherweise
  TLS-Kettenprobleme)

### Neue OAuth2-API (Stand Juli 2026: **nicht dokumentiert**)

Das aktuelle myIDM-Web-Frontend (`app.myidm.at`) verwendet eine **moderne
OAuth2+PKCE-API** unter `a.myidm.at/api/v1/`. Die alte SHA1-API und die neue
OAuth2-API existieren parallel, aber die OAuth2-API wurde **noch nicht
reverse-engineered**.

Bekannte Pfade der v1-API (nur das Verzeichnis, verifiziert durch ein lesendes
GET auf `/api/v1/` nach einem Django-Sitzungs-Login):

```
/api/v1/heatpumps/
/api/v1/heatpumps/errors-log/
/api/v1/users/
/api/v1/translations/
/api/v1/texts/
/api/v1/errors/
/api/v1/bookmarks_new/
/api/v1/bookmarks/
/api/v1/channels/
/api/v1/data-act-channels/
/api/v1/virtual-channels/
... (list incomplete)
```

Die Endpunktliste deutet auf einen größeren Funktionsumfang als die Legacy-API
hin (`virtual-channels`, `data-act-channels`), aber die API verlangt einen
OAuth2-Bearer-Token, dessen PKCE-Flow in dieser Sitzung nicht vollständig
nachvollzogen werden konnte (die Django-Sitzung wurde akzeptiert, aber der
Endpunkt `/api/v1/oauth2/authorize` verweigert die Wiederverwendung für den
SPA-Redirect).

**Offen für künftige Recherchen**:

- der vollständige PKCE-Flow mit korrekter `code_verifier`-Behandlung
- die Auflistung aller `/api/v1/...`-Endpunkte einschließlich Schreib- und
  Update-Optionen
- Reverse-Engineering der SPA `app.myidm.at` nach API-Aufrufmustern

Sollte die OAuth2-API in einer künftigen Sitzung dekodiert werden, sollte die
Dokumentation hier erweitert werden.

### Bezug zur Integration

Diese Integration ist bewusst **100 % lokal** (Modbus + Nav 10 WS) und nutzt
keine der beiden Cloud-APIs. Siehe den Abschnitt „Bewusst nicht implementiert“.
Die Cloud-API-Dokumentation hier dient nur der Vollständigkeit und dem Support
sowie möglichen künftigen Funktionen (zum Beispiel ein optionaler Cloud-Fallback,
wenn die Modbus-Erkennung fehlschlägt).

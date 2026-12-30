# Lokale Navigator-Weboberfläche

## Zusätzliche Messwerte und Einstellungen

Der Navigator 10 liefert je nach Freigabe die Ein- und Ausschalttemperatur für Warmwasser sowie Normal- und Eco-Sollwert und Betriebsart-Code für Heizkreis C. Aktive Modbus-Entitäten behalten Vorrang. Die Diagnose zeigt Ausstattungscodes und die Differenz zwischen aktueller Wärmeleistung und Wärmemengenzähler in kW. COP und Energie bleiben unverändert.

Die Abfrage verwendet die aktuelle Berechtigung. Fehlende Werte bleiben leer. Eine Abweichung allein belegt keinen Messfehler.

## Navigator 2.0 ab 0.37.0

Navigator 2.0 liefert über die lokale Webverbindung bis zu 17 zusätzliche Lesewerte für Wärmequelle, Pumpen, Solarthermie und Warmwasser. API 2.25.0 ist fest eingebunden. Bestehende Modbus-Entitäten haben Vorrang.

Der Navigator 2.0 kann den Durchflussmesser B2 über die Weboberfläche liefern, obwohl das passende Modbus-Register fehlt. Im Mischbetrieb steht dann der Sensor *Durchflussmesser (Web)* in L/min zur Verfügung, sofern der Regler den Wert liefert. Eine entsprechende Modbus-Entität hat Vorrang, falls vorhanden. Andere hydraulische Messwerte oder Energieberechnungen werden nicht verändert (#909).

Bei fehlenden Werten die Integration mit erreichbarem Regler neu laden.

- B43 / B36 zeigen Eintritt und Austritt der Wärmequelle. Nur die beschrifteten Eingänge zählen, da srcout und srcin in der geprüften Aufnahme in umgekehrter Reihenfolge vorliegen.
- M15 / M16 zeigen die digitalen Ausgänge für Grundwasser- und Wärmequellenpumpe. Der Ausgang belegt keinen mechanischen Betrieb.
- FW027 / FW028 zeigen Ein- und Ausschalttemperatur der Warmwasserladung, unabhängig vom Zapfsollwert.
- B73 / B75 / B74 intern zeigen Kollektor, Rücklauf und Solarladung. B127 / B128 liefern die Solartemperaturen R2 für Warmwasser und Puffer.
- SC006 / SC007 zeigen die solaren Maximaltemperaturen für Warmwasser und Puffer. SC002 nennt die Betriebsart (0 Automatik, 1 Warmwasser, 2 Heizung, 3 beide), SC020 den Kollektorfühler (0 PT1000, 1 KTY). SC133 / SC134 zeigen Rückkühl- oder Abtauzeit in Minuten und Freigabe (0 nein, 1 ja).

Antworten auf 4122 und 4126 allein belegen keinen Navigator 10. Die verbundene Navigator-2.0-Webschnittstelle kann eine solche Modbus-Erkennung korrigieren. Ohne Webverbindung bleibt die Zuordnung unter Umständen mehrdeutig.

## Zweck und Grenzen

Die optionale lokale Web-Verbindung liefert Navigator-Metadaten und Diagnose
ohne myIDM-Cloud. In den Verbindungseinstellungen stehen `auto`, `modbus_web`,
`modbus_only` und `web_only` zur Wahl. Bei funktionierender Web-PIN kann `auto`
auf die Web-Verbindung ausweichen, wenn Modbus nicht verfügbar ist.

| Betriebsmodus | Modbus | Lokales Web | Verfügbare Funktionen |
|---------------|--------|-------------|-----------------------|
| Nur Modbus | ja | nein | Alle unterstützten Modbus-Entitäten, Steuerelemente und Aktionen |
| Modbus + Web-Supplement | ja | ja | Modbus-Funktionen plus zusätzliche Web-Daten |
| Nur Web, Navigator 10/Pro | nein | ja | Web-Daten, Systemmodus, Warmwasser-Sollwert, Störungsquittierung, Heizkreismodus/-Sollwert und Klima-/Warmwasserkarten, soweit vom Regler bereitgestellt |
| Nur Web, Navigator 2.0 | nein | ja | HTTP-Messwerte und separate Uhrzeitaktion, keine Sollwertsteuerung |

Über HTTP kann Navigator 2.0 Vorlauf-Sollwerte, den Warmwasser-Sollwert sowie die Heizsollwerte Normal und Eco für Heizkreis A liefern. Die Integration liest diese Werte aus. Die separate Aktion `set_controller_clock` kann die Regleruhr stellen. Pro-Zonenregelung ist mit HTTP (`nav20`) und WebSocket (`nav10`) möglich. Das erkannte Protokoll steht in der Diagnose.

Navigator 2.0 kann die Warmwasser-Boost-Solltemperatur und die Kühl-Sollwerte
Normal und Eco von Heizkreis A als Sensoren anzeigen. Die Entitäten lesen die
vom Regler gemeldeten Werte. Vorhandene Modbus-Kühlregler haben Vorrang.

Web-Steuerungen für Navigator 10/Pro prüfen Schreibwerte gegen die vom Regler
angegebenen Grenzen. Auf den Heizkreis-Karten folgt der bearbeitete Sollwert
der Heizkreis-Betriebsart
([#890](https://github.com/Xerolux/idm-heatpump-hass/issues/890)): In Eco wird
der Eco-Raumsollwert bearbeitet und der normale unverändert gelassen, in jeder
anderen Heiz-Betriebsart der normale Sollwert. Der Web-Detailabruf liefert nur
Heizparameter, darum hat ein Heizkreis, der manuell kühlt oder dessen
Betriebsart die Integration nicht kennt, keinen anzeigbaren Raumsollwert: Die
Sollwertkarte ist dann nicht verfügbar, und die Climate-Karte teilt sich diese
Entscheidung, damit beide nicht auseinanderlaufen. Die Betriebsart-Auswahl des
Heizkreises bietet den Wert *nicht konfiguriert* des Reglers nicht mehr an.
Differenztemperaturgeregelte Kreise erhalten keine
Raumsteuerungen. Rohe Modbus-Registerschreibzugriffe und der einmalige
Warmwasser-Boost sind unter `web_only` nicht verfügbar. Die Weboberfläche bildet
den Boost als Wochenzeitplan ab; dessen Änderung gehört nicht zu den
unterstützten Steuerungen dieser Integration.

Die angebotene Betriebsart-Auswahlliste aus dem Nur-Lese-Heizkreisdetail des Navigator 10 liefert im Modbus/Web-Mischbetrieb die Verfügbarkeit des manuellen Kühlens für Thermostat und Betriebsart-Auswahl. Eine leere oder nicht passende Liste bleibt unbekannt; es gibt keine zusätzliche Abfrage und keine Ableitung aus Kühlsollwerten. Siehe [Entitäten](Entities#klima-entitaten).

### Vor- und Rücklauf bei hydraulisch getrennten Kreisen

Im Modbus/Web-Mischbetrieb haben gültige native Wärmepumpenregister Vorrang.
Nur die einfachen Web-Werte B33/B34 dürfen jeweils ein nicht vorhandenes
Modbus-Register ergänzen. Die separat bereitgestellten Zwischenkreiswerte
B33/B113 und B34/B114 ersetzen diese Register nicht (#887).
Nur die [Vorlauf-Abweichung](Entities) kann B33/B113 separat als gekennzeichnete Ersatzmessung nutzen. Die Spreizung bleibt davon unberührt.

Im reinen Webbetrieb gibt es keine native Modbus-Messung. Die explizite
Brücke bevorzugt das einfache Vor-/Rücklaufpaar; nur wenn keiner der beiden
einfachen Werte nutzbar ist, verwendet sie das Zwischenkreispaar als
Ersatzmessung (#598). Ein unvollständiges einfaches Paar wird nicht mit einer
Messung aus dem anderen Kreis ergänzt. Die Quelle weist der
[Vorlauf-Diagnosesensor](Entities) aus. Das beweist keine physikalische
Gleichheit mit Register 1050 oder der Wärmesenkenmessung.

## Menüstruktur des Navigator 10

Dieser Menübaum wurde in der über myIDM geöffneten Navigator-10-Oberfläche
einer AERO ALM beobachtet. Die folgenden Einträge waren in der Service-Ansicht
sichtbar. Je nach Firmware, Berechtigung und Anlagenausstattung können Menüs
abweichen. Welche Daten und Bedienelemente die Integration in Home Assistant
bereitstellt, steht unter [Entitäten](Entities).

```text
Navigator
├── Home
│   ├── Wärmemenge und Leistungszahl
│   ├── Anforderungsgrund
│   └── Betriebsart System und aktueller Wärmepumpenbetrieb
├── Anlagenübersicht (zweites Symbol)
├── Statistik (Diagrammsymbol)
├── Einstellungen (Zahnrad)
│   ├── Allgemeine Einstellungen
│   ├── Informationen
│   ├── Konfiguration
│   ├── Wärmepumpe
│   ├── Heizkreis
│   ├── Speichermanagement
│   ├── Trinkwarmwasserbereitung
│   ├── Photovoltaik
│   ├── Smart Grid
│   ├── Energiemonitoring
│   ├── Gebäudeleittechnik
│   ├── Bivalenz
│   ├── Relaistest
│   ├── Fühlerabgleich
│   ├── Resetdaten
│   └── Fachmann Codeeingabe
└── Infosystem (Warndreieck)
    ├── Meldungen
    └── Meldungsverlauf
```

### Fachmannebene lokal prüfen und verlassen

Am 25.12.2026 zeigte ein Navigator 10 (AERO ALM 6–15) lokal unter **Einstellungen → Fachmann Codeeingabe** einen Zugang, der im Smart Navigator desselben myiDM-Kontos fehlte. Das ist eine Beobachtung an einer Anlage. Berechtigungen und Firmware können abweichen.

1. Für autorisiertes Fachpersonal gilt der aktuelle Code im lokalen Navigator. Die normale Integration verwendet ausschließlich den lokalen Netzwerkcode. Keinen Fachmanncode in Home Assistant, Automationen oder Supportdateien hinterlegen.
2. Nach der Anmeldung erschienen SERVICE, zusätzliche Menüs und die aktive Meldung **20005 Fachmanncode aktiv**. Unter Wärmepumpe → Allgemeine Einstellungen stehen Mindestlaufzeit und Mindeststehzeit. Unter Modulation stehen die Leistungsgrenzen. Bivalenz → Zweiter Wärmeerzeuger enthält die eigenen Zeitgrenzen und die EVU-Option.
3. Zum Abmelden das **Infosystem** (Warndreieck) öffnen. Nur den Papierkorb neben der aktiven Meldung **20005** wählen, die Nummer im Dialog prüfen und **Quittieren** bestätigen. **Alle quittieren** würde auch andere Meldungen betreffen. Prüfen, dass SERVICE, die aktive Meldung und die zusätzlichen Menüs verschwinden. Der Verlauf darf erhalten bleiben. Neu laden allein beendete die Sitzung im Test nicht.

**Konsolentest am selben Regler.** Der Netzwerkcode öffnete Ebene 0 mit neun Hauptmenüpunkten. Die direkte Anfrage für Ebene 4 wurde abgelehnt. Die reguläre Fachmann-Codeeingabe im lokalen Menü funktionierte auch über WebSocket und öffnete Ebene 2 mit 16 Einträgen. Auch eine andere Verbindung sah die Freischaltung. Die Einzelquittierung per API entfernte die Meldung, ließ aber Ebene 2 aktiv. Erst nach erneuter Codeeingabe und dem oben beschriebenen Abmelden im Navigator bestätigte eine neue Verbindung wieder Ebene 0 und neun Einträge. Keine automatischen Anmeldeversuche oder Sammelquittierungen. Die Integration bietet keine Fachmann-Freischaltung. Siehe [Hardwaretest](Findings-and-Documentation).

Bei einer getrennten, einmaligen Bestandsaufnahme über die lokale API wurden 41 Seiten geprüft. Von 238 ausgewählten Einträgen lieferten 219 Zahlen oder Auswahlindizes, sieben Schalter, sechs Zeitprogramme und einer die Sprache. Uhrzeit, Verlauf, Lizenz und zwei Heizkreisnamen blieben ohne exportierten Einzelwert. Zugangsdaten, Kennungen und Aktionen waren ausgeschlossen. Lesbarkeit belegt keine Schreibberechtigung.

Die separate [Python-API für die einmalige Abfrage](https://github.com/Xerolux/idm-heatpump-api/wiki/API-Contract#one-shot-local-inspection) ist keine HA-Aktion. Für den beaufsichtigten Test werden Netzwerkcode und aktueller Fachmanncode verdeckt abgefragt. Die Freischaltung kann weitere Verbindungen betreffen. Auch bei einem Abbruch lokal abmelden und den Zugriff prüfen. Keine Zeitsteuerung verwenden.

**[Fachmannebene im Navigator 10](Navigator-Technician-Reference)** erklärt alle 282 ausgelesenen Felder mit ihren Bereichen und API-Schlüsseln.

Im API-Test mit `python -m idm_heatpump.inspect_session <IPv4> --technician` lieferte die Funktion `read_technician_snapshot` 233 freigegebene Werte in 27 Gruppen. Der einzige speichernde Aufruf dient der Anmeldung. Die Funktion ändert keine Anlagenparameter und quittiert keine Meldungen. Die Abmeldung im lokalen Navigator bleibt erforderlich.

### Wo stehen PV-, Zähler- und GLT-Werte?

| Pfad im Navigator | Was dort zu sehen ist |
| --- | --- |
| Einstellungen → Photovoltaik → **PV Leistung** | Überschuss, PV-Erzeugung, Hausverbrauch, tatsächliche Stromaufnahme der Wärmepumpe, momentane bzw. prognostizierte Wärmeleistung nach Betriebsart, Batterieentladung und Akkustand. |
| Einstellungen → Photovoltaik oder Konfiguration → **PV Signal** | Ausgewählte PV-Quelle. **Gebäudeleittechnik / Smartfox** bezeichnet die GLT-Quelle für die Weiterleitung aus Home Assistant. |
| Einstellungen → Photovoltaik | PV-Optionen für Warmwasser und Speicherladung, Maximaltemperaturen, Hysterese, Mindest-Akkustand und Verbrauchsoffset. |
| Einstellungen → Gebäudeleittechnik → **GLT Monitor** | Registernummer, Zugriff, Reglerwert und empfangener GLT-Wert. Dazu gehören 74 (Überschuss), 78 (PV-Erzeugung), 82 (Hausverbrauch), 84 (Batterieentladung) und 86 (Akkustand). |
| Einstellungen → Gebäudeleittechnik | Modbus TCP, KNX, BACnet IP, konfigurierte GLT-Fühlereingänge und GLT-Log. |
| Einstellungen → Energiemonitoring → **S0-Zähler** | Konfiguration des S0-Impulszählers. |
| Home → **Energiefluss** | Das Live-Widget des Energieflusses. Seine Kanäle sind PV, Netzbezug und Einspeisung, Batteriebezug, -abgabe und Akkustand, Haus, Wärmepumpe und Ladestation — kein Heizstab. |
| Statistik → **Energiemanagement** | Energieherkunft (PV, Netz, Batterieentladung) und Energieverwendung (Hausverbrauch, Wärmepumpe, Netzeinspeisung, Batterieladung) je Zeitraum (iDM-Bedienungsanleitung `ba_de_812650`, S. 26). Die Oberfläche definiert für diese Diagramme außerdem eine Heizstab-Reihe und die Statistik *Elektrische Energie E-Heizstab* (`N2_EMEH`). |
| Einstellungen → Konfiguration → **Stromzähler** | Laut Hilfetext aktiviert dieser Schalter die Anzeige der elektrischen Leistungsaufnahme der Wärmepumpe in der Statistik. |
| Infosystem → Meldungen → Meldung aufklappen | Zeitpunkt und Beschreibung des Reglers. **20303** bezieht sich auf den Smart Meter der PV-Anlage. Ein sichtbarer GLT-Wert bestätigt den Empfang dieses Werts. Die Meldung nennt die genaue Auslösebedingung für 20303 nicht. |

Register 76 (*Leistung E-Heizstab*) gehört zum PV-Block von iDM, steht aber in keiner der oben dokumentierten oder beobachteten Wertelisten, und keine Live-Seite ist bekannt, die ihn zeigt; was über das Register bekannt ist, steht unter
[Smart Energy & Comfort](Smart-Energy-and-Comfort#leistung-des-e-heizstabs-register-76).

Relaistest, Fühlerabgleich und Reset sind Servicefunktionen. Für die Anbindung
an Home Assistant und die Einordnung der GLT-Werte siehe
[Installation und Einrichtung](Installation-and-Setup) und [Fehlersuche](Troubleshooting).

## Unterstützte lokale Anmeldevarianten

Die Navigator-Generationen verwenden unterschiedliche lokale Protokolle. Die
internen Variantennamen bezeichnen den Protokoll-Client und sind keine vom
Benutzer wählbaren Einstellungen.

| Navigator-Familie | Interne Variante | Lokaler Transport | Authentifizierung |
|-------------------|------------------|-------------------|-------------------|
| Navigator 2.0 | `nav20` | HTTP, normalerweise Port 80 | Anmeldeformular mit CSRF-Token und Code für das lokale Netzwerk |
| Navigator 10 | `nav10` | WebSocket, Port 61220 | Autorisierungsframe mit dem Code für das lokale Netzwerk als `auth_code` |
| Navigator Pro mit Zonenregelung | `nav20` oder `nav10` | Abhängig vom Regler | Protokoll der verbundenen Schnittstelle |

Das Diagnosefeld `navigator_pro_zones_observed` zeigt erkannte Pro-Raumeinträge der HTTP-Schnittstelle. Bei `false` fehlt dieser Nachweis. Weder der Seitentitel noch die Zonenregelung bestimmen die Reglerfirmware. Liefert der Regler den Vorlauf-Sollwert über HTTP, ordnet ihn die Integration unabhängig vom Istwert nach dem Heizkreisbuchstaben zu. Fehlende Kreise werden übersprungen. Bei vorhandenen Daten liest die Integration auch den Warmwasser-Sollwert (FW030) sowie die Heizsollwerte Normal und Eco für Kreis A (HKA04 und HKA05) über HTTP. Die Schreibrechte bleiben unverändert.

Diese Transports sind lokale Regler-Schnittstellen. Weder ein Cloud-Passwort,
ein myIDM-Kontologin noch ein Zwei-Faktor-Code wird akzeptiert.

## Code lokales Netzwerk

Der in Home Assistant eingegebene Wert ist der **Code für das lokale Netzwerk**
des Navigators. Auf einem deutschen Navigator-2.0-Display findest du ihn
normalerweise unter:

**Einstellungen → Allgemeine Einstellungen → Netzwerkeinstellungen → Code
lokales Netzwerk**

Menünamen können je nach Generation und Firmware abweichen. Führende und
abschließende Leerzeichen werden entfernt. Ein leerer Wert oder genau `0`
bedeutet, dass der lokale Web-Zugriff deaktiviert ist; die Integration bleibt
dann im Nur-Modbus-Betrieb.

Der Code wird über ein maskiertes Home-Assistant-Passwortfeld eingegeben. Er wird
niemals protokolliert und zusammen mit dem Modbus-Host, Web-Host, Port und der
Slave-ID aus der Diagnose geschwärzt. Web-Fehlerdiagnosen geben nur eine
Fehlerkategorie preis, keine URL, keinen Query-String und keinen
Autorisierungswert.

## Erkennung und Lebenszyklus zur Laufzeit

Die Integration trennt die anfängliche Protokoll-Erkennung von der normalen
Laufzeit-Wiederherstellung:

1. **Einrichtung, Neukonfiguration oder Reparatur:** Das per Modbus erkannte
   Modell dient als Hinweis, sodass das wahrscheinlichste Web-Protokoll zuerst
   versucht wird. Schlägt es fehl, wird auch das andere unterstützte Protokoll
   versucht, bevor der PIN oder die Verbindung abgelehnt wird.
2. **Erste erfolgreiche Anmeldung:** Das tatsächliche `nav20`- oder
   `nav10`-Ergebnis wird im Konfigurationseintrag gespeichert. Das Ergebnis
   stammt vom erfolgreichen Client, nicht bloß vom Modell-Hinweis.
3. **Normale Abfrage:** Der erfolgreiche Client und die authentifizierte Sitzung
   werden über die Web-Abfragezyklen hinweg wiederverwendet.
4. **Abgelaufene Sitzung oder Transportfehler:** Die fehlgeschlagene Sitzung wird
   geschlossen und dasselbe bekannte Protokoll sofort neu aufgebaut. Die normale
   Laufzeit-Wiederherstellung testet nicht die andere Navigator-Generation.
5. **Neue Erkennung:** Neukonfiguration oder Reparatur validiert die Verbindung
   erneut und kann beide Protokolle testen. Das ist angebracht, nachdem der
   Navigator ausgetauscht wurde, der Web-Host geändert wurde oder eine
   Regler-/Firmware-Änderung die lokale Schnittstelle betrifft.

Das verhindert wiederholte Zeitüberschreitungen am falschen Port und vermeidet,
dass ein vorübergehender Fehler unbemerkt eine zuvor funktionierende
Navigator-Generation wechselt.

## Modell- und Wert-Rangfolge

Modbus bleibt für registergestützte Betriebswerte maßgeblich. Web-Daten sind
additiv: Sie liefern Metadaten und zusätzliche Diagnosen, für die es keine
äquivalente Modbus-Entität gibt. Ein bereits registergestützter Wert wird kein
zweites Mal bereitgestellt.

Web-Modell- und Firmware-Metadaten können ein unbekanntes Modbus-Ergebnis
vervollständigen. Widerspricht eine vom Web gemeldete Navigator-Familie einer
eindeutigen Modbus-Erkennung, werden das widersprechende Web-Modell und die
Firmware ignoriert. Optionale Navigator-10-Infosystem-Meldungen werden separat
gelesen; schlägt diese optionale Abfrage fehl, verwirft sie den Rest eines
gültigen Web-Schnappschusses nicht.

Auf einem Navigator 10 führt das Web-Supplement zusätzlich eine kleine Reihe
von Hydraulik-Visualisierungswerten, die die Modbus-Map nicht kennt — die
Differenztemperaturregelung (B84-Fühler, Referenz, Pumpenzustand und
M88-Signal), das HGL-Mischer-Steuersignal (M71) und das Ventil Heizen/Kühlen
(M61). Sie reiten auf den Abrufen, die jeder Web-Poll ohnehin ausführt; siehe
[Entitäten](Entities#hydraulik-visualisierung-nur-navigator-10).

## Abfrage- und Wiederherstellungsverhalten

- Die Web-Abfrage hat ihr eigenes Intervall, standardmäßig 30 Sekunden.
- Sie beginnt kurz nach der Modbus-Abfrage, um gleichzeitige Anfragen zu vermeiden.
- Ein Web-Authentifizierungs- oder Verbindungsproblem erzeugt ein eigenes
  Home-Assistant-Reparaturproblem und stoppt die Modbus-Updates nicht.
- Fehlende Werte aus einem erfolgreichen Web-Schnappschuss bleiben unverfügbar;
  alte Werte werden nicht erfunden.
- Web-Zähler für Betriebsstunden, Schaltzyklen und Energie benötigen einen
  endlichen, nichtnegativen Messwert. Meldet die Heizlaufzeit `-1 h`, bleibt
  dieser Sensor bis zum nächsten gültigen Wert unverfügbar. Null ist gültig.
  Temperaturen dürfen negativ sein. Die [Wärmemengensensoren](Entities) des
  Navigator 10 prüfen den Tageswechsel anhand der Regleruhr. Fehlt die Uhrzeit,
  verwenden sie die in Home Assistant eingestellte Ortszeit.
- Der zwischengespeicherte Client wird geschlossen, wenn der
  Konfigurationseintrag entladen wird oder seine Sitzung neu aufgebaut werden muss.
- Eine Einstellung, die der Regler nachweislich nicht bereitstellt — zum
  Beispiel den Warmwasser-Sollwert auf einer Anlage ohne ihn —, wird pro
  Verbindung einmal angefragt und danach ausgelassen, bis der Client neu
  aufgebaut wird. Das Protokoll meldet es einmal
  ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- Die drei Entitäten der Warmwasserstation werden nur angelegt, wenn der
  Einstellungsbaum des Reglers eine Station zeigt ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)). Auf Anlagen, die
  den Sollwert bereitstellen, entscheidet dessen Lesevorgang; überall sonst
  antwortet der bereits gelaufene Baum-Durchlauf, einmal pro Verbindung und
  ohne zusätzliche Abfrage.

## Checkliste zur Fehlerbehebung

1. Bestätige, dass der Code der Code für das lokale Netzwerk ist, keine Cloud-Zugangsdaten.
2. Bestätige, dass der Code weder leer noch `0` ist.
3. Verwende bei direktem Modbus-Zugriff die Navigator-Adresse als Web-Host. Bei einem
   Modbus-Proxy konfiguriere die ursprüngliche Navigator-Adresse separat.
4. Führe **Einstellungen → Geräte & Dienste → IDM Heatpump → Neu konfigurieren →
   Aktuelle Verbindung testen** aus.
5. Hat sich der Navigator oder sein lokales Web-Protokoll geändert, verwende
   **Verbindungseinstellungen ändern**, damit die Protokoll-Erkennung erneut läuft.
6. Lade die geschwärzte Diagnose herunter und füge beim Melden eines Problems die
   Versionen der Integration, von `modbus-connection`, `tmodbus` und der API
   sowie Navigator-Modell und Firmware bei.

Siehe [Fehlerbehebung](Troubleshooting) für kategorisierte Fehler und
[Konfiguration](Configuration) für alle Web-Optionen.

## Verlauf und Statistikverlauf

Ein Navigator 10 liefert über denselben WebSocket auch seine eigene
geloggte Historie und seine Statistikhistorie — eine SD-Karte wird nicht
benötigt. Zwei nur lesende Dienste geben sie auf Abruf als Antwort zurück;
die Integration fragt sie nicht zyklisch ab und legt keine Entität dafür an,
weil der Regler nur einen Auszug liefert: ein Fenster von höchstens
1.000.000 Sekunden (rund 11,6 Tage), ausgedünnt auf rund 100–120 Punkte je
Kanal.

- **`get_logged_history`** liest die Kanäle einer Graph-Vorlage für ein
  Fenster, das am Jetzt des Reglers endet: `40 min`, `2 h`, `30 h`, `4 d`,
  `8 d` oder `max`.
- **`get_statistic_history`** liest 31 Tageszeilen oder die Wochenzeilen
  bis zur ersten aufgezeichneten Woche eines Statistikblocks.

Beide nutzen die Sitzung der letzten erfolgreichen Web-Abfrage, brauchen
also die Web-PIN und eine laufende Web-Verbindung, und antworten nur bei
einem Navigator 10. Die Punktzeiten folgen der Regleruhr — Ortszeit der Anlage,
stempelt mit der Zeitzone von Home Assistant. Felder, Antworten
und Beispiele stehen in [Dienste](Services#get-logged-history); die Frames
in der [Navigator-Protokollanalyse](Navigator-Protocol-Analysis#verlauf-und-statistik-ohne-sd-karte-live-verifiziert-dezember-2026).
Die volle 16-Sekunden-Auflösung steht nur auf der SD-Karte.

## Versionpaarung

Die dauerhaft gespeicherte Protokollauswahl wurde in der Integrationsversion
`0.8.1-beta.29` eingeführt. Der aktuelle Quellbaum verwendet die getesteten
Web-Clients `idm-heatpump-api[web]==2.29.0`, die zusätzlich
Navigator-10-Heizkreisdaten für die Kreise B–G bereitstellen.

Für den unabhängigen Modbus-Pfad lautet die getestete Manifest-Reihenfolge
`modbus-connection>=4.12.7`, `tmodbus[async-serial]>=1.1.0`
und `idm-heatpump-api[web]==2.29.0`. Die ersten beiden besitzen den direkten
Modbus-Socket; seit API 2.0.0 ist pymodbus gar nicht mehr installiert. Das ändert
weder das Web-Protokoll noch macht es die Version `4.12.2` zu einem
IDM-Integrations-Release.

## Capture-Updates und fehlgeschlagene Webanmeldung

Für neue Diagnosen das aktuelle [IDM-Web-Capture-Paket](https://idmtools.xerolux.de/) verwenden. Ab Tool 1.19.4 installiert und startet die App neuere signierte Programmversionen automatisch vor Aufnahme oder Upload, unter Windows und Linux/Quellcode. Linux benötigt das Paket `openssl`; System-Python wird nicht ersetzt. Quellcode-Clients bis 1.19.3 einmal manuell aktualisieren. Ein bekanntes Update oder eine ungültige Signatur sperrt die Aufnahme. Ist der Update-Dienst nicht erreichbar, bleibt lokales Auslesen möglich; `manifest.json` enthält `update_check`.

Aktuelle Aufnahmen sind bevorzugt, der Server akzeptiert aber auch ältere Tool-Versionen. Der Versionsstand allein führt nicht zur Ablehnung. Vorhandene ZIPs bleiben nach einem App-Update hochladbar; Format-, Größen-, Bereinigungs- und Prüfsummenprüfung gelten weiterhin. Die ursprüngliche Aufnahmeversion bleibt dokumentiert. Vorhandene Einsendungen und bereits ausgestellte Upload-Tickets bleiben gültig. Nach bestätigtem Neustart bleiben die aktive und eine geprüfte Rückfallversion erhalten; Diagnose-ZIPs werden nicht gelöscht.

Wenn eingegebene Webzugangsdaten weder nutzbare HTTP- noch WebSocket-Daten liefern, pausiert das Tool: Eingaben korrigieren, bewusst ohne Webdaten fortfahren oder abbrechen. Bereinigte `web_diagnostics.json` und begrenzte Login-Antwortdateien dokumentieren Fehlerkategorie, bekannte Anmeldepfade, Statuscodes und Laufzeiten ohne PIN oder Formularwerte. Unbekannte Anmeldeantworten beweisen keine falsche PIN. Beim Fortfahren ohne Web bleiben diese Belege erhalten; anschließend läuft der gewählte Modbus-Pfad. Neue Anmeldewege und NAVIGATOR-Pro-Authentifizierung bleiben bis zur Bestätigung offen; keine PIN oder rohe Anmeldeantwort öffentlich posten.

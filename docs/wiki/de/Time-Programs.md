# Zeitprogramme des Reglers

Der Navigator-10-Regler führt eigene wöchentliche Zeitprogramme — je Heizkreis,
für die Warmwasserladung, für die Zirkulationspumpe und für die EVU-Sperre.
Modbus sieht sie nicht: Der Regler liefert sie nur über seinen lokalen
Einstellungsbaum. Mit der Option **Zeitprogramme des Reglers** liest die
Integration sie über den lokalen WebSocket und zeigt jedes Programm zweifach,
schreibgeschützt:

- eine **Kalender**-Entität mit den Halbstundenblöcken des Programms als
  Terminen und
- einen **Stufen-Sensor**, der die gerade aktive Programmstufe anzeigt.

In den Regler wird niemals etwas geschrieben. Die Funktion sendet nur die
zwei Lese-Frames der lokalen Navigator-10-Webschnittstelle (`setting/overview`
für den Baum und `setting/detail` für die Werte); einen Schreibpfad gibt es
nicht.

Beim Entladen verwirft die Integration ausstehende Leseergebnisse. Sie aktualisieren weder Kalender noch Sensoren des alten Eintrags.

## Voraussetzungen

- Ein Regler der **Navigator-10-Familie** (Navigator 10 / Pro). Die Familie
  Navigator 2.0 hat keinen Einstellungsbaum und wird nicht abgedeckt.
- **Web-Zugriff aktiviert** mit einer gültigen lokalen **Web-PIN** in den
  Verbindungsdaten (siehe [Konfiguration](Configuration#web-supplement-daten)).

## Einschalten

**Zeitprogramme des Reglers** in den Integrationsoptionen aktivieren
(Optionsfluss, Feature-Abschnitt „Web“; oder das Web-Feature des geführten
Flusses), zusammen mit **Web-Zugriff** und einer hinterlegten Web-PIN. Die
Option ist standardmäßig aus. Der erste Leseversuch läuft beim ersten
Minuten-Takt nach dem Setup — also nach etwa einer Minute —; aus diesem einen
Leselauf wird der Stufen-Sensor jedes gefundenen Programms erzeugt. Bis dahin
existieren die Entitäten nicht; beim Abschalten werden sie wieder entfernt
(nach dem nächsten Neuladen).

**Die Kalender sind ein eigener Schalter.** *Zeitprogramm-Kalender* — direkt
unter der Zeitprogramm-Option — bestimmt, ob die Programme zusätzlich als
Kalender im Home-Assistant-Kalender erscheinen. Er ist standardmäßig aus,
damit das Kalenderpanel unberührt bleibt, solange die Kalender nicht ausdrücklich
gewünscht sind: Nur mit *Zeitprogramme des Reglers* bekommst du die
Stufen-Sensoren ohne jeden Kalender. Beim Abschalten des Kalender-Schalters
verschwinden die Kalender wieder (nach dem nächsten Neuladen); die
Stufen-Sensoren laufen in beiden Fällen weiter. In keiner dieser
Kombinationen wird in den Regler geschrieben.

## Entitäten

| Programm | Kalender-Entität | Stufen-Sensor | Stufen-Optionen |
|----------|------------------|---------------|-----------------|
| Heizkreis A–G | Zeitprogramm Heizkreis {circuit} (Web) | Zeitprogramm-Stufe Heizkreis {circuit} (Web) | reduziert, normal, Komfort, sonstige |
| Warmwasser | Zeitprogramm Warmwasser (Web) | Zeitprogramm-Stufe Warmwasser (Web) | aus, Laden, Boost, sonstige |
| Zirkulationspumpe | Zeitprogramm Zirkulation (Web) | Zeitprogramm-Stufe Zirkulation (Web) | aus, ein, sonstige |
| EVU-Sperre | Zeitprogramm EVU-Sperre (Web) | Zeitprogramm-Stufe EVU-Sperre (Web) | aus, ein, sonstige |

Die Stufenbedeutungen folgen dem Wörterbuch des Reglers:

- **Heizkreis**: 0 = reduziert, 1 = normal, 2 = Komfort. Eine Stufe 3 ist in
  keiner Firmware bestätigt und wird als *sonstige* angezeigt.
- **Warmwasser**: 0 = aus, 1 = Laden, 2 = Boost.
- **Zirkulation und EVU-Sperre**: 0 = aus, 1 = ein.

Jeder Programmwert ist ein Zeichen pro Halbstunde: Ein Tag hat 48 Slots, eine
Woche 336. Der Kalender rendert jede Folge gleicher Halbstunden-Slots als
einen Termin; der Sensor zeigt die Stufe des Slots, in dem die aktuelle Zeit
liegt, und stellt `level`, `next_level`, `next_change`, `program`, `param`,
`weekly`, `slot_minutes`, `stale`, `source` (`controller`) und `write_actions`
(`False`) als Attribute bereit.

## Aktualisierungsverhalten

- Der Einstellungsbaum wird höchstens einmal pro Stunde neu gelesen (der
  Client zwischenspeichert einen vollständigen Durchlauf).
- Die Programmwerte werden alle zehn Minuten über die gemeinsame
  Web-Sitzung neu gelesen.
- Wenn es seit zwei Stunden keinen erfolgreichen Leselauf gab, markieren sich
  die Sensoren selbst als `stale`, zeigen aber weiterhin die letzten bekannten
  Stufen. Ein fehlgeschlagener Leselauf löscht nie die vorherigen Programme;
  der Fehler wird erfasst — als Klassenname oder als übersetzter Schlüssel,
  wenn der Regler den Grund benennt (noch keine Web-Sitzung, kein Navigator 10)
  — und beim nächsten Minuten-Takt erneut versucht. Aus einem Web-Fehler werden
  niemals Meldungen oder Ausnahme-Ketten protokolliert, nur Klassennamen: Die
  WebSocket-URL des Reglers trägt die PIN (siehe
  [Fehlerbehebung](Troubleshooting#debug-protokollierung)).
- Ein Programm, das der Regler nicht bedienen will, wird für die Lebensdauer
  des Beobachters gemerkt und nicht erneut angefragt.

## Grenzen

- **Strikt schreibgeschützt.** Um ein Programm zu ändern, das Navigator-Display
  oder die Web-Oberfläche verwenden; die Integration sendet nie einen
  Schreib-Frame.
- Die Familie **Navigator 2.0** wird nicht abgedeckt (kein Einstellungsbaum).
- Programme werden über ihre Regler-Namen gefunden
  (`N2_HC_A_PROGRAM`, `N2_HOTWATER_PROGRAM`, `N2_CIRCULATION_PROGRAM`,
  `N2_EVU_PROGRAM`). IDs gehören zu einer Firmware, darum wird nichts über die
  ID zugeordnet; nach einem Firmware-Wechsel kann ein Name abweichen, und die
  Entität dieses Programms meldet dann *nicht verfügbar*, bis der Regler den
  Namen wieder bedient.
- Programme werden in der Zeitzone von Home Assistant dargestellt, nach
  Wanduhr und Halbstunden-Slots; das setzt voraus, dass die Uhr des Reglers
  damit übereinstimmt.
- Angezeigt wird genau das, was der Regler meldet — die Integration prüft die
  Programme nicht gegen eigene Pläne, und Stufe 3 bleibt *sonstige*, bis eine
  Firmware sie dokumentiert.

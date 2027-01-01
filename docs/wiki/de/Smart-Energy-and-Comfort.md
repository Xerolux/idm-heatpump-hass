# iDM Smart Energy & Comfort

Die Integration kann als schlanke **Vanilla**-Integration oder mit dem
optionalen Funktionsprofil **iDM Smart Energy & Comfort** betrieben werden.

<p align="center">
  <img src="../images/smart-energy-comfort-overview.svg" alt="Smart-Energy-&-Comfort-Übersicht: Energie und Kosten, Health Monitor und Empfehlungen, Komfort-Zeitpläne und PV-Boost, externe Leistungsweiterleitung" width="860">
</p>

Der Wärmemengenvergleich in der Diagnose ist ab **0.45.2** verfügbar.

| Funktion | Standard | Wirkung auf die Wärmepumpe |
|---------|---------|-------------------------|
| Smart-Profil | Ein | Ergänzt Analysen und Boost-Steuerung; die Analyse allein schreibt nicht |
| Health Monitor | Aus | Nur lesende Prüfungen und Bericht |
| Heizkurven-/Wetterberatung | Aus | Nur lesende Empfehlungen |
| Externe Leistungsweiterleitung | Aus | Schreibt ausgewählte HA-Werte in IDM-GLT-Eingänge |
| Automatisches PV-Überschuss-Warmwasser-Laden | Aus | Startet den Warmwasser-Boost, wenn aktiviert und zulässig |
| Komfort-Zeitplan | Aus | Schreibt Raum-Sollwerte der Heizkreise und stellt sie bedingt wieder her |

Weiterleitung, automatisches Warmwasser-Laden und Zeitplanung sind separate
Optionen. Das Smart-Profil aktiviert diese Schreibfunktionen nicht.

## Heizenergie vergleichen

Aktiviere die Energiestatistik und den lokalen Navigator-10-Webzugang zusätzlich zu Modbus. Lade nach mehreren erfolgreichen Web-Aktualisierungen die Integrationsdiagnose in Home Assistant herunter. Suche unter `energy_statistics` nach `heat_comparison`. Ein leerer Abschnitt bedeutet, dass passende Messungen fehlen.

- `counters` vergleicht absolute Heizenergie in kWh. Ein Versatz allein erklärt keine Abweichung im Verbrauch.
- `interval` zeigt Zuwächse zwischen `start` und `end` (UTC). Jede frische Webantwort wird beim nächsten Modbus-Lauf berücksichtigt. `web_age_s` zeigt das Alter der letzten Webantwort in Sekunden. Die Regler können ihre Zähler zeitversetzt aktualisieren.
- Prozentwerte beziehen sich auf die Modbus-Heizenergie. Bei null entfällt die Prozentangabe. `defrost_kwh` steht separat. `analytics` umfasst alle Betriebsarten, `heating` nur eindeutige Heizintervalle. Der jeweilige COP nutzt den Stromverbrauch derselben Kategorie und fehlt bei null kWh.
- Bei Neustart, Messlücken oder sinkenden Zählern beginnt der Vergleich neu. Prüfe längere Zeiträume. Die Diagnose korrigiert keine Messwerte.


## Vanilla

Vanilla stellt die IDM-Kern-Entitäten aus Modbus und Web bereit. Es hält die
Integration schlank und legt keine zusätzlichen berechneten Analyse-Entitäten
an.

## iDM Smart Energy & Comfort

Dieses Profil ergänzt lokale berechnete Sensoren, Verdichterlaufzeit- und
Zyklusanalyse, Kurzzyklus-Diagnose, persistente elektrische und thermische
Energie-Statistiken, COP-Statistiken sowie abgesicherte Warmwasser-Boost-
Steuerungen. Die Analyse ist nur lesend. Sie stoppt den Verdichter nicht und
ändert die Heizkurve nicht.

## Aktivierung

Öffne **Konfigurieren → Anlage & Sicherheit → Ausstattung, Zonen & Heizkreise** und wähle das Funktionsprofil.

- **iDM Smart Energy & Comfort** für die optionalen Funktionen
- **Vanilla** für nur die IDM-Kern-Entitäten

Weitere Einstellungen findest du im jeweiligen Bereich unter **Konfigurieren**.

Beim Speichern wird die Integration neu geladen. Kern-Entitäts-IDs bleiben
unverändert. Wenn du Smart, Health oder einen Berater deaktivierst, werden
seine optionalen Entitätsregistrierungen entfernt; beim erneuten Aktivieren
werden seine Entitäten mit denselben IDs neu angelegt. Die Gerätshierarchie
ist optional: Analyse, Health Monitor, Komfort und Diagnose bekommen eigene
Gruppen, wenn sie aktiviert ist.

Der [Anlagenschreibschutz](Configuration#anlagenschreibschutz) hält jeden Teil
dieses Profils an, der schreibt: Solange er eingeschaltet ist, werden die
Weitergabe von Raumtemperaturen, Luftfeuchte und externer Leistung, die
Komfort-Zeitpläne und die PV-Überschuss-Automation nicht gestartet. Die
Energie-Statistiken, die Taktfiguren, die Berater und der Health Monitor
laufen weiter, weil sie nur lesen. Ein Raumsollwert, den ein Komfortfenster
vor dem Einschalten angehoben hat, wird beim nächsten Setup zurückgegeben; ein
neues Komfortfenster startet nicht.

## Persistente Energie-Statistiken

Sind die erforderlichen IDM-Leistungsregister verfügbar, ergänzt Smart
Gesamt-, Tages- und Monatssensoren für elektrische und thermische Energie
sowie Gesamt-, Tages- und Monatssensoren für den COP. Werte werden nur aus
endlichen, nicht-negativen Leistungsmesswerten integriert und über
Home-Assistant-Neustarts hinweg gespeichert. Lange Abfrage-Lücken und
ungültige Messwerte werden ausgeschlossen, statt geschätzt zu werden.

Sowohl die elektrischen als auch die thermischen Leistungsregister müssen
gültige Messwerte liefern. Zähler setzen nach einer Lücke mit neuen gültigen
Intervallen fort; sie rekonstruieren keine Energie, die verbraucht wurde,
während Home Assistant offline war. Ein gespeicherter Tageseintrag, dessen
Zeitstempel oder Zähler zu groß für eine Gleitkommazahl ist, gilt nach einem
Neustart als unbrauchbar; er bringt weder das Energie-Buch noch die Takt-,
Abtau- und Betriebsanteil-Figuren mehr zum Scheitern. Tages- und
Monatszeiträume folgen der Home-Assistant-Zeitzone und werden beim nächsten
beobachteten Snapshot zurückgesetzt. In Beta 6 wird die tägliche PV-Schätzung zusammen mit den
anderen Tageswerten zurückgesetzt, und die Leistungsregister bleiben im
Abfrageplan, auch wenn ihre rohen Entitäten deaktiviert sind. Lebenslange
Gesamtwerte bleiben über Zeitraumwechsel hinweg erhalten.

Dieselben Statistiken liefern optionale geschätzte Stromkosten, CO₂-Emissionen
und den PV-Eigenverbrauch der Wärmepumpe. Strompreis und Emissionsfaktor sind
lokale Werte des Konfigurationsflusses. Ein optionaler Home-Assistant-Sensor
mit einem Preis in EUR/kWh, €/kWh oder ct/kWh kann einen wechselnden Tarif
liefern. Jedes beobachtete Intervall wird zum aktuellen Wert bepreist;
Intervalle mit ungültigem oder nicht verfügbarem Preis bleiben unbepreist,
ihre Energie wird aber weiterhin gezählt. Die alte Schätzung mit Festpreis
bleibt erhalten, wenn eine bestehende Installation auf den Sensor umstellt.
Der PV-Eigenverbrauch wird nur berechnet, wenn in der externen
Leistungszuordnung eine PV-Produktionsquelle ausgewählt ist. Er ist eine
Schätzung, begrenzt durch die elektrische Energie der Wärmepumpe und die
ausgewählte PV-Produktion — keine gemessene Aufteilung der Solarenergie:
Haushaltslasten und Batterieflüsse werden nicht abgezogen. Der Standardwert
der Kosten liegt bei EUR 0,30/kWh, der des Emissionsfaktors bei 350 g
CO₂/kWh; konfiguriere Werte, die zu deiner Installation passen. Negative
Tarife und Preise über EUR 5/kWh behandelt die aktuelle Implementierung als
ungültig.

Analyse-Entitäten landen in einer separaten Gerätegruppe **iDM Analytics**,
wenn die Gerätshierarchie aktiviert ist. Das hält das Hauptgerät der
Wärmepumpe auf die Reglerwerte fokussiert und ändert keine Entitäts-IDs.

### Zeiträume, Standby und Heizstab

Hinter den Gesamtsummen führt die Statistik ein tageweises Energie-Buch über
jedes integrierte Abfrageintervall (bis zu 740 Tage — zwei Heizsaisons, lokal
gespeichert). Daraus werden weitere nur lesende Kennzahlen abgeleitet:

- **Saisonwerte.** Eine Heizsaison umfasst zwölf Monate ab einem
  konfigurierbaren Startmonat (`season_start_month`, standardmäßig Oktober,
  denn dann beginnt üblicherweise die Heizperiode). Die COP-Saison-Sensoren
  melden die Arbeitszahl der gesamten Anlage, des Heizbetriebs und des
  Warmwassers vom Saisonbeginn bis heute, mit den aufgezeichneten Energien,
  der Anzahl der erfassten Tage, dem ersten Saisontag und dem passenden
  Vorjahreswert als Attributen. Für gestern gibt es eigene drei
  COP-Sensoren.
- **Mindestenergie pro Zeitraum.** Eine Arbeitszahl aus einem kurzen Zeitraum
  ist Zufall: Die Option `energy_min_period_kwh` (Standard 0,5 kWh) verbirgt
  jede Heute-, Monats-, Gestern- und Saison-Arbeitszahl, bis der Zeitraum
  mindestens so viel Strom integriert hat. Die lebenslangen Gesamtsummen
  zeigen ihre Arbeitszahl weiterhin ab der ersten Kilowattstunde. 0 schaltet
  die Prüfung ab.
- **Standby-Strom.** Intervalle, deren roher Betriebsmodus an beiden Enden
  Aus ist, zählen auf einen lebenslangen Standby-Zähler und auf die
  Wochenwerte: Standby-Energie, Standby-Stunden und die mittlere
  Standby-Leistung der letzten sieben vollen Tage (erst sichtbar, nachdem ein
  ganzer Standby-Tag beobachtet wurde).
- **Heizstab-Anteil.** Anlagen, deren Daten den Zähler `energy_electric_heater`
  führen, erhalten zwei Sensoren, die den Anteil des Heizstabs an der
  Elektrizität des Zeitraums zeigen — für den Kalendermonat und für die
  Saison. Zählersprünge und -rücksetzungen werden ignoriert; angelegt werden
  die Sensoren, sobald das Register in den Daten der Anlage auftaucht,
  verfügbar werden sie mit der ersten verwertbaren Zählerdifferenz.
- **Wärmekosten pro kWh.** Mit konfiguriertem Tarif zeigen Saison und Monat,
  was eine Kilowattstunde gelieferter Wärme an Strom gekostet hat: die
  Stromkosten des Zeitraums, geteilt durch die gelieferte Wärme. Die Zahl
  bleibt verborgen, solange mehr als ein Zehntel der Elektrizität des
  Zeitraums unbepreist blieb, und der Saison-Kostensensor bleibt unter
  derselben Bedingung nicht verfügbar.
  Tarif-Sensoren mit der Einheit **MWh** (EUR/MWh oder €/MWh) werden neben
  €/kWh, EUR/kWh und ct/kWh akzeptiert.
- **Stromverbrauchsänderung zur Vorwoche (unveröffentlicht).**
  `energy_bridge_week` stellt den Strom der letzten sieben vollen Tage den
  sieben davor gegenüber und zerlegt die Differenz in vier Teile:
  `weather_kwh` (die Heizgradtage der jüngsten Woche zum mittleren
  Heizstrom je Gradtag der Vorwoche), `hot_water_kwh` (die
  Warmwasserwärme der jüngsten Woche zur Warmwasser-Arbeitszahl der
  Vorwoche), `efficiency_kwh` (was die Anlage über oder unter diesen beiden
  Erwartungen verbraucht hat) und `other_kwh` (der Rest: Standby, Abtauung,
  Kühlung, Lücken). Die vier ergeben immer zusammen den Zustandswert. Ein
  Teil liest sich als `unknown`, wenn seine Grundlage fehlt — der
  Wetteranteil in einer Woche ohne Heizgradtage oder Heizwärme oder bei
  lückenhafter Außen- oder Beobachtungsabdeckung in einer der Wochen; auch
  der Warmwasseranteil braucht sieben ausreichend beobachtete Tage in beiden
  Wochen —, und der
  Strom, den er erklärt hätte, bleibt dann im Rest. Der Sensor braucht sechs
  vollständige Tage (je zwanzig beobachtete Stunden) in beiden Wochen und ist
  als Auswertung der Tagebücher des Energie-Buchs gekennzeichnet, nicht als
  Messwert eines einzelnen Verbrauchers.

Alles auf dieser Seite bleibt lokal: Das Buch liegt in Home Assistants
eigenem Speicher, und kein Wert wird in die Wärmepumpe geschrieben.

### Saisonwerte

Zwei weitere Saisonwerte werden aus dem Buch abgeleitet, und beide stellen
die Saison der abgeschlossenen davor gegenüber:

- **Carnot-Wirkungsgrad (Saison).** Jedes integrierte, Nicht-Standby-Intervall
  trägt eine ideale Carnot-COP, berechnet aus Vorlauf- und
  Quellentemperatur. Der Saisonfaktor stellt die reale Elektrizität der
  Saison diesem idealen Bedarf gegenüber — ein wärmegewichtetes gemessenes
  COP über dem idealen Carnot-COP, nur aus Betriebsintervallen. Er wird in
  Prozent angezeigt, sobald die Saison die konfigurierte Mindestmenge
  Strom enthält, mit dem Vorjahresfaktor, den Saisonenergien und dem
  Saisonbeginn als Attributen. Ein Faktor über 100 % ist physikalisch
  unmöglich und bleibt verborgen.
- **Heizgradtage (Saison).** Die Heizgradtage folgen VDI 3807 mit
  Innenreferenz 20 °C und Heizgrenze 15 °C: unter 13 °C Mittel zählt das
  volle 20 °C minus Tagesmittel, von 13 °C bis unter 15 °C die Hälfte,
  wärmer nichts. Ein Tag zählt nur, wenn die Außentemperatur mindestens
  18 Stunden beobachtet wurde; ein Tag mit Energie aber zu wenig Abdeckung
  wird als ausgeschlossen gezählt. **Wärme pro Heizgradtag** teilt die
  Heizwärme genau dieser gezählten Tage mit echtem Bedarf (je mindestens
  1 kWh) durch ihre Heizgradtagsumme — der spezifische Wärmebedarf des
  Gebäudes, über Saisons und Sanierungen vergleichbar.
- **Gradtage um die eigene Heizgrenze (seit 0.47.0).** Die
  Standardwerte oben bleiben unverändert. Sobald der Predictive Advisor die
  Heizgrenze des Gebäudes gelernt hat (siehe *Heizgrenze* auf der Seite
  [Predictive Advisor](Predictive-Advisor)), tragen beide Gradtag-Sensoren
  zusätzliche Attribute, die mit dieser Heizgrenze in derselben VDI-Form
  gerechnet sind: `plant_degree_days` und `plant_heat_per_degree_day` sowie
  `heating_limit_c` und `heating_limit_source` (`building_model` oder
  `standard_vdi_3807`). Ein milder Tag, den der 15-°C-Standard ignoriert,
  zählt dort mit, wenn Ihr Gebäude tatsächlich geheizt hat — Wärme pro
  Gradtag folgt damit der Anlage, nicht dem Standard. Ohne gelernte Heizgrenze
  lesen die Attribute `unknown`.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/season-figures-de.png"><img src="../../images/season-figures-de.png" alt="Dashboard der Saisonwerte mit COP-Werten, Carnot-Faktor, Gradtagen, Wärme je Gradtag, Kosten und Anteil des Heizstabs" width="900" loading="lazy"></a><figcaption><strong>Saisonwerte auf einem Dashboard</strong> Die Beispielansicht zeigt die COP-Saisonwerte, den Carnot-Wirkungsgrad, Heizgradtage, Wärme je Gradtag, die Saisonkosten und den Anteil des Heizstabs — Beispielwerte von einer Demo-Anlage.</figcaption></figure>

### Referenz-Heizungsschätzung

Brennstoff, Preis und Wirkungsgrad stehen zusammen unter **Energie → Erweitert**. Bei nicht endlichen Messwerten oder Preisen entfällt die Schätzung.

Mit konfigurierter Referenz-Heizung (`reference_heater_fuel`: Gas oder Öl,
dazu `reference_heater_price` und `reference_heater_efficiency`) wird die
gelieferte Wärme der Saison in den Bedarf dieser Heizung umgerechnet:
Brennstoffeinsatz = Wärme ÷ Wirkungsgrad, Kosten = Einsatz × Preis (Gas je
kWh, Öl je Liter mit 10,6 kWh/l) und CO₂ aus veröffentlichten
**ungefähren** deutschen Faktoren (0,202 kg/kWh für Erdgas, 0,266 kg/kWh
für Heizöl). Zwei Sensoren zeigen die geschätzten Kosten und die
geschätzte Ersparnis gegen die reale Stromkosten der Saison — die
Ersparnis erscheint erst, wenn die Saisonkosten verlässlich sind — mit
Konfiguration, Brennstoffeinsatz und Referenz-CO₂ als Attributen, alle
mit `estimate: True` markiert. Dieser Vergleich ist eine **Schätzung** aus
dem konfigurierten Preis und Wirkungsgrad, nie eine Messung; die
CO₂-Ersparnis stellt ihn dem Strommix-Faktor der Energieeinstellungen
gegenüber.

## Taktfiguren und auffälliges Takten

Die Taktanalyse zählt einen Verdichterstart, sobald der zusammengefasste
Verdichterzustand **außerhalb** eines Abtauvorgangs von aus auf ein beobachtet
wird; ein Lauf, der während einer Abtauung startet, gehört zu den
Abtauvorgängen (#757). Neben
den bisherigen Figuren für heute, 2 und 4 Stunden hält der Rekorder jetzt
abgeschlossene Laufzeiten (Endzeit und Dauer, bis zu 2 000 Läufe über 35
Tage), je einen Startzähler pro lokalem Monat (25 Monate) und die
Abtausekunden jedes lokalen Tags (35 Tage). Die Aufzeichnung beginnt, wenn
das Smart-Profil die Analyse aktiviert, und setzt nach einem Neustart aus
Home Assistants Speicher fort; ein Neustart selbst erfindet nie einen Start.

Aus diesen Aufzeichnungen entstehen weitere nur lesende Figuren (alle auf
dem **iDM Analytics**-Gerät):

- **Kürzeste Verdichterpause heute** — die kürzeste beobachtete
  Stillstandszeit des Verdichters an diesem Tag, von einem Stopp bis zum
  nächsten Start, in Minuten. Auch das Ende eines Laufs zählt, der während
  einer Abtauung startet, sodass eine Abtauung die echte Pause nicht
  verdeckt. Standardmäßig deaktiviert.
- **Kurze Verdichtertakte heute** — heute beendete Läufe unterhalb der Grenze
  `short_cycle_minutes`. Standardmäßig deaktiviert.
- **Kritische Verdichtertakte 24 h** — Läufe der letzten 24 Stunden, kürzer
  als `cycling_critical_run_minutes`.
- **Verdichterminuten pro Takt, Woche und Monat** — die mittlere Laufdauer
  der in den letzten sieben Tagen bzw. im laufenden lokalen Monat beendeten
  Läufe; unter drei Läufen ohne Wert. Die Monatsfigur ist standardmäßig
  deaktiviert.
- **Abtau-Minuten heute** und **Abtauungen gestern** (die Abtau-Minuten des
  Vortags liegen dem Sensor als Attribut bei). Standardmäßig deaktiviert.
- **Wärmepumpentakte gestern** und **Wärmepumpentakte Saison** — Starts des
  vorherigen lokalen Tags und seit dem Saisonbeginn; der Saisonsensor nennt
  seinen ersten Tag und den konfigurierten Startmonat in den Attributen.

Der **Auffälliges Takten**-Problembinärsensor springt an, sobald eine von
drei konfigurierbaren Grenzen überschritten wird:

| Grenze | Option | Standard | Auslösung |
|--------|--------|----------|-----------|
| Starts pro Stunde | `cycling_starts_per_hour` | 3 | mehr Starts innerhalb einer beliebigen laufenden Stunde der letzten 24 Stunden |
| Kritische Taktminuten | `cycling_critical_run_minutes` | 6 | mindestens ein Lauf der letzten 24 Stunden, kürzer als dieser Wert |
| Starts pro Tag | `cycling_starts_per_day` | 0 (aus) | mehr Starts innerhalb von 24 Stunden als dieser Wert |

Seine Attribute zeigen, welche Grenzen ausgelöst haben (`triggers`), die
Starts der letzten Stunde, die höchste Startzahl innerhalb einer einzelnen
Stunde der letzten 24 Stunden sowie die Startzahl dieser 24 Stunden, die Zahl
kritischer Läufe und die konfigurierten
Grenzen. Der Sensor bleibt unverfügbar, bis der Verdichterzustand mindestens
einmal beobachtet wurde. Er ist für Automatisierungen gedacht; geschrieben
wird nie etwas an die Wärmepumpe.

## Carnot-Wirkungsgrad, Kurvenvorschau und externe Stromquelle

Seit 0.33.0 ergänzt Smart drei nur lesende Analyse-Erweiterungen:

- **Carnot-Wirkungsgrad** (`%`, Gütegrad): den aktuellen COP als Anteil am
  idealen Carnot-COP aus der Live-Vorlauftemperatur und der besten verfügbaren
  Wärmequellentemperatur (Sole-Eintritt, falls vorhanden, sonst Außentemperatur).
  Die Attribute zeigen Carnot-COP, tatsächlichen COP, beide Temperaturen und das
  verwendete Quellregister. Unbrauchbare Messwerte (Delta zu klein, Gütegrad
  außerhalb 0–100 %) liefern keinen Wert statt eines falschen.
- **Heizkurven-Vorschau** je Heizkreis: Der Live-Vorlauf-Sollwert des Reglers
  und seine Kurvensteigung beschreiben eine Linie; die Vorschau meldet, was
  diese Linie bei −15 °C bis +20 °C Außentemperatur in 5-K-Schritten verlangen
  würde, verankert am aktuellen Außendurchschnitt. Der Entitätsname hebt den
  Auslegungspunkt −10 °C hervor; alle acht Punkte stehen in den Attributen.
- **Externe Stromquelle**: Die Eintragsoption `energy_electric_power_source`
  nimmt die Entitäts-ID eines Home-Assistant-Leistungssensors an, deren
  Live-Wert (W oder kW) das elektrische Leistungsregister des Reglers als
  Quelle der Strom-Zähler ersetzt. Nützlich, wenn ein Zählergerät den Bezug
  der Wärmepumpe genauer misst als das IDM-Register.

## Optionale PV-Überschuss-Warmwasser-Automation

Blockiert eine lokale Zeitsperre schon den ersten Boost-Befehl, gibt es nichts
zurückzustellen. Der Energiemanager prüft im nächsten Zyklus erneut den aktuellen
Überschuss. Die normale Pause nach einem Boost beginnt in diesem Fall nicht.
Bei einem teilweise ausgeführten Start prüft die Integration vor einer verzögerten
Rückstellung, ob der betreffende Wert noch dem Boost entspricht.

Die Option **Automatisches PV-Überschuss-Warmwasser-Laden** ist
standardmäßig deaktiviert. Sie nutzt die ausgewählten externen
Leistungssensoren und startet nur den bestehenden transaktionalen
Warmwasser-Boost mit einem vorübergehend erhöhten Warmwasser-Sollwert. Der
automatische Boost lässt die Betriebsart unverändert, sodass die Raumheizung
verfügbar bleibt. Am Navigator 2.0/10/Pro lösen sowohl der manuelle als auch
der automatische Boost die Ladung über das Register für die einmalige
WW-Anforderung (1713) aus und lassen die Betriebsart unberührt. Beim Navigator 1.x löst der separate Taster für Vorrangladung eine einmalige Ladung aus. Heizkurve und Einstellungen der Zusatzheizung
werden nicht verändert.

Voraussetzungen:

- Das Smart-Profil ist aktiv.
- Die Zuordnung der externen Leistungsquellen enthält entweder einen
  PV-Überschuss-Sensor oder PV-Produktions- und Hausverbrauchssensoren.
- Ein Batterie-SOC-Sensor kann optional einen Mindest-Batteriestand erzwingen.
- Die Bestätigung, dass Home Assistant der einzige Warmwasser-Regler ist, ist
  aktiviert.

Ohne die Eigentumsbestätigung startet die Automation nie. Aktiviere sie
nicht, solange Smartfox, openWB oder ein anderes System das Warmwasser
steuert. Ungültige oder nicht verfügbare Quellwerte führen dazu, dass sicher
nichts gestartet wird (fail closed). Minimaler Überschuss, minimaler SOC,
Warmwasser-Ziel, maximale Dauer und Cooldown sind konfigurierbar.

Auch eine unbrauchbare aktuelle Warmwassertemperatur führt dazu, dass sicher
nichts gestartet wird. Der dokumentierte Sentinel −1 und das Band
uninitialisierter Werte eines nicht verdrahteten Fühlers (≤ −300 °C, siehe
[Erkenntnisregister](Findings-and-Documentation#erkenntnisregister)) gelten
beide als „kein Fühler", auch für die manuelle Aktion `start_dhw_boost`. Bis
0.28.3 galt nur der Sentinel; ein solcher Wert galt als „kälter als das Ziel",
und die Automation konnte darauf eine Ladung starten.

| Einstellung | Standard | Abschnitt |
|---------|---------|-------------|
| Minimaler Überschuss | 1.0 kW | Warmwasser mit PV-Überschuss |
| Minimaler Batterie-SOC, wenn ein Sensor ausgewählt ist | 20 % | Warmwasser mit PV-Überschuss |
| Warmwasser-Ziel | 55 °C | Warmwasser mit PV-Überschuss |
| Maximale Boost-Dauer | 90 Minuten | Warmwasser mit PV-Überschuss |
| Sperrzeit nach Ende des automatischen Boosts | 60 Minuten | Warmwasser mit PV-Überschuss |

Wähle die Sensoren in der externen Leistungszuordnung aus; die Zuordnung ist
gemeinsam, aber das Schreiben dieser Werte in GLT-Register wird separat
aktiviert. Leistungsquellen müssen W, kW oder MW angeben. Die SOC-Quelle
akzeptiert einen Prozentsatz von 0 bis 100. Ein ausdrücklich ausgewählter
Überschuss-Sensor hat Vorrang. Wird er ungültig, ersetzt der Manager ihn
nicht durch die PV-Bruttoproduktion minus Hausverbrauch. Ohne
Überschussquelle kann er diese Differenz aus zwei gültigen, nicht-negativen
Leistungsmesswerten ableiten.

Leistungsquellen lassen sich beim Rekonfigurieren wieder leeren. Vorhandene
Werte sind Vorschläge. Das Entfernen der Batterie-SOC-Auswahl entfernt nach
dem Reload diese Zuordnung und die optionale HA-Bedingung für den Boost-Start.
Andere ausgewählte Quellen bleiben erhalten. Leeren stoppt die Weiterleitung,
überschreibt aber keinen Reglerwert mit einem Ersatzwert. Der Regler kann den
letzten Wert bis zu seinem eigenen Timeout oder einer Aktualisierung durch eine
andere Quelle behalten. SOC-Quellen mit Nachkommastellen werden akzeptiert und
für das GLT-Register gerundet (97,5 % wird 98 %). Die HA-Boost-Bedingung verwendet
den ursprünglichen Wert mit Nachkommastellen.

Die Weiterleitung ist ereignisgetrieben: Eine Sensor-Aktualisierung wird
innerhalb von etwa einer Sekunde geschrieben. Weitere Aktualisierungen werden
gebündelt, ohne einen laufenden Übertragungsdurchgang abzubrechen. Änderungen
während der Übertragung lösen einen weiteren Durchgang mit den aktuellen
Quellwerten aus. Periodische und ereignisgesteuerte Durchgänge überlappen nicht.
Bei aktivierter Weiterleitung werden gültige zugeordnete GLT-Eingänge alle drei
Sekunden erneut geschrieben, auch bei unveränderten Quellen. Diese
RAM-Auffrischung ist ein fester Takt und keine Option: Intervalle ab 30
Sekunden können einen Eingang auf Firmwares, die ihn nach rund zehn Sekunden
verwerfen, nie präsent halten. Das bis 0.28.3 angebotene *Weiterleitungsintervall
für externe Leistungswerte* wurde nie gelesen und ist entfernt. Der
Schreib-Cooldown dieser Eingänge
ist auf zwei Sekunden begrenzt; schnellere Sensorereignisse können still
übersprungen werden.

Deaktivieren oder Entladen der Integration beendet diese Schreibzugriffe ohne
Nullwert, Ungültig-Markierung oder Rücksetzbefehl. Beim erneuten Aktivieren
werden die aktuellen gültigen Quellwerte verwendet, keine gespeicherten alten
Werte. Einen allgemeinen Regler-Timeout garantiert die Integration nicht:
Gespeicherte Werte und vorübergehend nicht verfügbare Regleranzeigen benötigen
jeweils einen Nachweis für die konkrete Firmware. Wenn eine Batterie genutzt
wird, verlangt der IDM-Support, dass Register 84 (`battery_discharge`)
zusammen mit dem Batterie-SOC geschrieben wird; nur den SOC zuzuordnen kann
die Batterieanzeige flackern lassen
([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)). Ein erfolgreicher Schreibzugriff oder ein
optimistischer HA-Zustand beweist weiterhin keine durchgehend gültige Navigator-Anzeige.
Ein pauschales Zurücksetzen beim Beenden könnte einen anderen GLT-Schreiber
überschreiben.

Der aktuelle Assistent öffnet die Seite der Quellzuordnung über die
aktivierte externe Leistungsweiterleitung. Bestehende Zuordnungen bleiben
mit deaktivierter Weiterleitung nutzbar; ein eigenständiger, nur lesender
Quellen-Wähler wird derzeit nicht angeboten. Siehe
[Konfiguration](Configuration#zuordnung-und-weiterleitung-externer-leistung),
bevor du ein Setup änderst, das bereits einen externen Energieregler hat.

Der Manager wertet etwa alle 30 Sekunden aus. Seine Überschuss- und
SOC-Prüfungen steuern den **Start** eines Boosts. Ein späterer Abfall von
Überschuss oder SOC bricht einen bereits laufenden Boost nicht automatisch
ab; Ziel, Timeout und Wiederherstellungsregeln des Boosts gelten weiterhin.
Ein automatischer Boost startet nur im Automatik- oder Nur-Warmwasser-Modus,
nach erfolgreicher Reglerabfrage und mit gültiger Warmwassertemperatur mindestens
5 °C unter seinem Ziel. Diese feste Nachladehysterese verhindert Nachladen bei
kleinen Temperaturabfällen. Die volle Sperrzeit beginnt, wenn der Manager das
Ende, den Abbruch oder das Zeitlimit erkennt, auch ohne Sonne. Die Reservierung
wird vor dem ersten Schreibzugriff gespeichert. Reloads und Neustarts erhalten
den Schutz; nach Wiederherstellung eines unterbrochenen Boosts beginnt bei der
ersten Auswertung eine volle Sperrzeit. Auch fehlgeschlagene Starts und Starts
ohne tatsächlich aktivierten Boost behalten diesen vorsichtigen Schutz.
Benötigte Warmwasser- und Betriebsartregister bleiben auch bei deaktivierten
Rohentitäten in der Abfrage. Die
Checkbox zur exklusiven Steuerung erklärt die Eigentümerschaft; sie kann
einen anderen Regler weder finden noch stoppen. Ein vorübergehender
Auswertungsfehler wird geloggt und die nächste Auswertung erneut versucht.

### PV-Ladung des Reglers und Heizpufferzyklen

Die externe Leistungsweiterleitung ist unabhängig vom Warmwasserautomaten.
Sie übergibt ausgewählte Messwerte einschließlich des vorzeichenbehafteten
`pv_surplus` an den Navigator. Damit kann dessen **eigene PV-Ladung von
Warmwasser und Heizpuffer** entsprechend seinen PV-Schwellen, Speichergrenzen
und seiner Hysterese aktiv werden. Die Sperrzeit des Warmwasserautomaten
blockiert diese Reglerlogik nicht. Die Weiterleitung schreibt keine Betriebsart,
Heizpufferziele, Heizkurven oder SG-Ready-Werte.

Der Nettoüberschuss muss **bei Einspeisung positiv** und bei Netzbezug negativ
sein; prüfe die Vorzeichenkonvention des Wechselrichtersensors. Die Weiterleitung
erhält das Vorzeichen einer direkt gewählten Überschussquelle — ein
bidirektionaler Netzleistungszähler gehört stattdessen in das weiter unten
beschriebene eigene Feld. Wähle möglichst einen Verantwortlichen für die PV-Ladung:
den Navigator mit weitergeleiteten Messwerten oder den HA-Warmwasserautomaten
mit vorhandener Quellzuordnung und deaktivierter Weiterleitung. Beide zusammen
bilden keinen gemeinsamen Taktschutz. Lädt der Heizpuffer wiederholt nahe seiner
Obergrenze, prüfe die PV-Heizpuffereinstellungen im Navigator. Die Integration
kann keinen gemeinsamen Verdichterzyklus für Warmwasser und Puffer garantieren;
der Navigator bestimmt Reihenfolge und normalen Heizbedarf.

Der Navigator nimmt auf diesem Weg fünf weitergeleitete Messwerte entgegen,
jeden davon per Modbus schreib- und zurücklesbar: PV-Überschuss (Register 74),
PV-Produktion (78), Hausverbrauch (82), Batterieentladung (84) und
Batteriefüllstand (86 — eine ganzzahlige Prozentangabe, deshalb rundet die
Weiterleitung), dazu optional die Leistung des E-Heizstabs (76). Nur der
Überschuss ist unverzichtbar. Die Regelung vergleicht ihn mit ihrer eigenen
aktuellen Leistungsaufnahme, die sie unter Register 4122 nur-lesbar
bereitstellt — eine nützliche Referenz beim Einstellen der PV-Schwellen, denn
das Laden beginnt, sobald der Überschuss den Eigenverbrauch der Wärmepumpe
übersteigt.

Die Hilfetexte der Firmware selbst sagen, wie das ohne Zähler läuft: Der Regler
berechnet den Überschuss am Netzübergang aus dem PV-Ertrag und dem
Hausverbrauch, den er erhält, und zählt die Leistung der Wärmepumpe selbst
hinzu; ohne Smart Meter nutzt er einen statischen Hausverbrauch (`SYSPV030`,
dauerhaft oder nur als Ersatz nach fünf Stunden ohne Zählerdaten —
`SYSPV031`). Ob das weitergeleitete Register 82 an die Stelle der Live-Werte
des Zählers tritt, legt sein Platz im PV-Block nahe und ist ungetestet. Das
Wörterbuch der Oberfläche nennt außerdem eine Leistungsaufnahme „plus PV-Offset"
neben der schlichten Summe; die Register 4122 und 4124 lieferten auf einem
Navigator 10 (2026-12-23) in jeder Probe denselben Wert, wo dieser Offset
vermutlich null ist.

Der Regler hat eine eigene PV-Logik für Warmwasser. Für den Navigator 10
beschreibt die iDM-Bedienungsanleitung `ba_de_812650` Rev 0 (Vorab-Fassung,
S. 50–51) unter Photovoltaik einen Schalter (*Trinkwarmwasserbereitung*), der
das PV-gesteuerte Anheben der Temperatur des Trinkwarmwassererwärmers freigibt:
Bei ausreichender PV-Leistung arbeitet der Regler dann bis
*Trinkwarmwassererwärmer Maximaltemperatur* (25–67 °C, Standard 50 °C) und
beachtet die Ausschalttemperatur des Ladens nicht. iDM empfiehlt für dieses
Maximum 52 °C, weil Werte nahe dem Maximum Maximaltemperatur- oder
Hochdruckstörungen auslösen können. Ist diese Logik aktiv, beeinflussen der
Regler und diese Automation beide die Warmwassertemperatur; wie sie
zusammenspielen, ist nicht getestet.

### EEBUS und Leistungsbegrenzung im Labor

Die [EEBUS Heat Pump Bridge 0.0.1](https://github.com/Xerolux/eebus-heatpump-bridge/releases/tag/v0.0.1) ist eine eigenständige Linux-Vorabversion. Die [Anleitung](https://xerolux.github.io/eebus-heatpump-bridge/) startet mit einer simulierten Messung von 1500 W. Für die Beobachtung einer realen Anlage kann die Bridge einen HA-Leistungssensor in W oder kW per REST lesen. Ein Fachmanncode ist dafür nicht erforderlich.

- ITPCM handelt Verbrauchspläne mit einem Test-HEMS aus. LPC prüft Testlimits und das Verhalten bei fehlendem Heartbeat. Nur in einem isolierten Testnetz koppeln.
- Im [HA-Labor](https://github.com/Xerolux/eebus-heatpump-bridge/tree/v0.0.1/lab) erhält der Testserver eine Vorgabe von 3200 W. Bei 4090 W Messwert meldet die Bridge 890 W Überschreitung. Nur der Testaufbau schreibt an einen simulierten Modbus-Server. Er verwendet eine experimentelle iDM-Schnittstelle aus einem separaten Entwicklungszweig.
- Beim [direkten Hardwaretest an Register 4108](Findings-and-Documentation) stoppte der Verdichter bei 1 kW. Das war kein LPC-Befehl der Bridge. Die Einbeziehung der Zusatzheizung, unabhängige Gegenstellen und die Eignung für eine produktive §14a-Steuerung sind offen.

### Leistung des E-Heizstabs (Register 76)

iDM führt Register 76 als *Leistung E-Heizstab* (Leistung des elektrischen
Heizelements, kW) im Block Photovoltaik seiner Modbus-TCP-Dokumentation für den
Navigator 2.0 (`812170` Rev. 10, S. 31) und den Navigator 10, ohne eine
Funktion zu beschreiben. Jede iDM-Unterlage, die die PV-Steuerung erklärt,
nennt Register 74 als den Wert, den die Wärmepumpe auswertet — gegen ihre
momentane oder prognostizierte Leistungsaufnahme (`812170` Rev. 10,
Abschnitt 4.3.9; `812184` Rev. 7, Abschnitte 2.2.5 und 2.5). Auf dem
Navigator 2.0 zeigt die Seite *PV Leistung* bei der Signalart
*Gebäudeleittechnik/Smartfox* zwei Werte — aktuellen PV-Überschuss und
Leistungsaufnahme der Wärmepumpe — und bei *Solar-Log* eine längere Liste
(PV-Produktion, Hausverbrauch, Überschuss und die Leistungswerte der
Wärmepumpe); keine Liste enthält den Heizstab. Das Statistikmenü dieses Reglers
enthält Laufzeiten, Grafiken und Wärmemengen, und *Wärmemenge
Elektroheizeinsatz* (Register 1762) ist sein Zähler für den
Elektroheizeinsatz. Keine Unterlage sagt, ob eine über Register 76 eintreffende
Leistung in diesen Zähler einfließt.

Ein Heizstab, den ein anderer Energiemanager steuert — ein von evcc gesteuerter
AC THOR, ein Fronius Ohmpilot —, ist deshalb nicht als Eintrag in einer
Energieübersicht von Navigator oder myiDM zu erwarten, nur weil Register 76
gespeist wird. Die Regelung nimmt den Wert an und liefert ihn zurück; ihr
*GLT Monitor* zeigt den zuletzt geschriebenen Wert. Was die Firmware darüber
hinaus damit tut, ist nicht dokumentiert. iDMs einzige Aussage zu einem
externen Heizstab-Regler betrifft den nativen Fronius-Weg, auf dem *Priorität
bei Überschuss* die Wärmepumpe die vom Ohmpilot genutzte PV-Leistung als
Überschuss werten lässt, wenn die Wärmepumpe Vorrang hat (`812184`, Parameter
`PVPRIO`). Gemeldet in
[#839](https://github.com/Xerolux/idm-heatpump-hass/issues/839).

Das Weiterleiten von Register 76 ist optional. Für die PV-Entscheidung der
Regelung braucht es ein Register 74, das den Überschuss enthält, der übrig
bleibt, nachdem ein solcher Heizstab seinen Anteil genommen hat — damit
Wärmepumpe und Heizstab nicht dasselbe Kilowatt beanspruchen. evccs eigenes
`idm`-Template schreibt diese zugeteilte Leistung in Register 74 und verwendet
Register 76 nicht. Halte pro Register einen Schreiber.

**Auf einer Anlage gelesen (2026-12-23, nur lesend).** Auf einem Navigator 10
(AERO ALM 6-15) existieren die Register 74, 76, 78, 82, 84, 86 und 88 und
antworten auf beiden Funktionscodes. Register 76 hielt in zwölf Proben über
etwa eine Minute 0,000 kW, während 78 und 82 weitergeleitete Werte trugen; in
diesem Schritt wurde nichts in 76 geschrieben, und `energy_electric_heater`
(1762) liest dort −1,0. Das Register ist implementiert; der Lesezugriff sagt nichts darüber, was
der Regler mit einem Wert darin tut.

**Was die Firmware selbst sagt.** Der Regler liefert das Wörterbuch seiner
Weboberfläche ohne PIN (`assets/translations`). Es enthält den Eintrag
`N2_POWER_EH` „Leistung E-Heizstab" in einer Familie mit *Leistung heizen*,
*Leistung kühlen* und *Leistung vorrang*, und es benennt den eigenen Heizstab
als Stufen zu 1, 2 und 3 kW (`N2_EHEATER1KW`, `2KW`, `3KW`). Seine Hilfetexte
beschreiben:

- `PV025` *Trinkwarmwasser mit E-Heizstab*: Bei ausreichendem PV-Überschuss
  kann der Heizstab den Trinkwarmwassererwärmer bis 70 °C überhöhen, je nach
  Wärmepumpentyp stufenweise mit 1 bis 6 kW oder direkt mit 6 kW; oberhalb der
  Umschalttemperatur `PV026` nur, solange der Überschuss die momentane oder
  prognostizierte Leistungsaufnahme der Wärmepumpe übersteigt und der
  Warmwasserfühler mindestens 4 K unter `PV005` liegt.
- `PV026`: die Temperatur am Fühler B41, bis zu der die Wärmepumpe läuft und
  ab der der Heizstab bis `PV005` übernimmt.
- `SYSPV030`: der durchschnittliche Hausverbrauch ohne Wärmepumpe — „die
  Wärmepumpenleistung wird automatisch dazugerechnet" —, mit dem der Überschuss
  am Netzübergang berechnet wird, wenn kein Smart Meter eingebaut ist;
  `SYSPV031` legt fest, ob dieser statische Wert dauerhaft oder nur nach fünf
  Stunden ohne Zählerdaten verwendet wird.

Der Regler berechnet den Überschuss am Netzübergang also aus den Werten, die
er erhält, und die Leistung eines Heizstabs ist ein Glied dieser Bilanz. Der
native Fronius-Weg oben ist der eine Fall, den iDM dokumentiert, in dem dieses
Glied gezählt wird, und er nennt die Bedingung: Die Wärmepumpe startet den
PV-Betrieb, sobald der gezählte Wert ihre berechnete Leistungsaufnahme
übersteigt (`812184` Rev. 7, Abschnitt 2.2.6.1; `PVPRIO` erscheint beim
PV-Signaltyp „Fronius"). Damit ist Register 76 höchstwahrscheinlich der Eingang
für einen Heizstab, den der Regler nicht selbst schaltet — ein Schluss aus dem
Platz des Registers, diesen Texten und jenem Abschnitt, keine Beobachtung. Das
Live-Widget des Energieflusses der Weboberfläche hat keinen Heizstab-Kanal; die
Statistiken des Energiemanagements haben eine Heizstab-Reihe, die vom eigenen
Zähler des Reglers gespeist wird.

**Auf eine Anlage geschrieben (2026-12-23, vom Besitzer der Anlage freigegeben).**
Derselbe Navigator 10 erhielt 0,10 kW und danach 0,20 kW in Register 76 über
FC16, nachts im Heizbetrieb ohne PV-Überschuss, zweimal: zuerst 105 s lang,
dann noch einmal 84 s, wobei jedes Wort jedes Registers in sechs Schnappschüssen
festgehalten wurde (zwei davor, zwei währenddessen, zwei danach).

- Der Regler nahm beide Schreibzugriffe ohne Exception an und gab die Werte
  exakt zurück.
- Niemand sonst schrieb das Register: Der Wert blieb 105 s ohne Auffrischung
  stehen, die Integration auf dieser Anlage leitet also keine Heizstab-Quelle
  weiter, und der Regler löschte den Eingang in dieser Zeit nicht.
- Nichts in der Modbus-Karte reagierte. Von 256 Wörtern waren 216 in allen
  sechs Schnappschüssen identisch. Die 16, die sich nur während der Haltephase
  änderten, waren Register 76 selbst, der PV-Ersatzwert und der Hausverbrauch,
  die Home Assistant laufend weiterschreibt (78 und 82), sowie Temperaturen und
  die Leistungsaufnahme, die sich so bewegten wie davor und danach —
  durchgehend 1,84 bis 1,87 kW, es lief also keine Heizstabstufe. `pv_surplus`
  (74) stand in jedem Schnappschuss auf 0,0, `pv_target_value` (88) auf 0,0,
  `smart_grid_status` auf 1, `internal_message` auf 0, `hp_operating_mode` auf
  1 und `energy_electric_heater` (1762) auf −1,0; die Energiezähler liefen wie
  üblich weiter.
- Register 76 wurde auf 0,000 kW zurückgesetzt und als seine ursprünglichen
  Wörter `0000 0000` zurückgelesen; in den beiden späteren Schnappschüssen und
  erneut zweieinhalb Minuten später las es ebenso, auf beiden Funktionscodes.

Damit ist die erste der offenen Fragen für genau einen Zustand beantwortet: Ohne
Überschuss und mit Werten weit unter der kleinsten Heizstabstufe nimmt diese
Firmware den Wert an und tut über Modbus nichts Sichtbares damit. Drei Dinge
blieben unbeobachtet: was die Seite *PV Leistung* des Reglers dafür zeigt, was
bei echtem Überschuss passiert — wo die Ohmpilot-Logik oben einen großen Wert
als Überschuss zählen würde — und ob zwischen 0,2 kW und der 1-kW-Stufe eine
Schwelle liegt, unter der der Eingang ignoriert wird. Ein größerer Wert wurde
bewusst nicht geschrieben: Er könnte eine PV-Ladung starten. Siehe
[Erkenntnisse und Dokumentation](Findings-and-Documentation).

### Bidirektionaler Netzzähler als Überschussquelle

Statt eines dedizierten Überschusssensors kann ein einzelner bidirektionaler
Netzleistungszähler am Netzverknüpfungspunkt die Zuordnung direkt speisen,
ohne Template-Helfer (#519). Wähle ihn als **Bidirektionaler
Netzleistungssensor** und lege seine Vorzeichenkonvention fest:

- **Positiv = Netzbezug** (negativ = Einspeisung) — der übliche Standard.
- **Positiv = Einspeisung** (negativ = Netzbezug).

Die Integration normalisiert das Vorzeichen und leitet `pv_surplus` (Register
74–75) in der IDM-Konvention ab: positiv = Überschuss/Einspeisung, negativ =
Netzbezug. Ist zusätzlich ein PV-Produktionssensor gewählt, wird
`house_consumption` (Register 82–83) aus der Anlagenbilanz abgeleitet —
PV-Produktion plus Netzbezug, plus die gemappte Batterieleistung (Laden zählt
negativ). Ein explizit gewählter Überschuss- oder Verbrauchssensor hat Vorrang
vor seiner Ableitung; der Netzleistungszähler allein wird nie als
Hausverbrauch geschrieben, denn Netzbezug ist nicht der Gesamtverbrauch, solange
PV erzeugt. Ohne gültige PV-Produktionsquelle wird kein Hausverbrauch abgeleitet,
ein negativ abgeleiteter Wert wird auf null begrenzt, und W- oder kW-Quellen
werden automatisch umgerechnet. Der Konfigurationsdialog lehnt einen
Netzleistungssensor ab, für den keine Ableitung übrig bleibt (expliziter
Überschusssensor zusammen mit explizitem Verbrauchssensor oder fehlende
PV-Produktionsquelle).

Wird eine zugeordnete Batterieleistungsquelle ungültig oder nicht verfügbar,
entfällt der berechnete Hausverbrauch bis zu ihrer Rückkehr. Eine unvollständige
Leistungsbilanz wird nicht verwendet; unabhängige Überschuss- und PV-Werte
werden weitergeleitet.

Der Manager steuert weder die Heizkurve noch die elektrische Zusatzheizung.
Der optionale Tarifsensor beeinflusst nur die Kostenrechnung;
tarifgesteuerte Schreibzugriffe auf die Wärmepumpe sind nicht aktiviert.

## SolarEdge mit Batterie und mehreren Wechselrichtern über GLT

Meldet der Navigator bei gültiger Nullleistung **20300: Photovoltaik nicht verbunden**,
siehe den optionalen [PV-Nullleistungs-Workaround](Configuration#optionaler-workaround-fur-pv-meldung-20300-bei-nullleistung).
Er ist standardmäßig aus und ersetzt keine nicht verfügbaren Quellen.

Diese Anleitung gilt, wenn HA mehrere SolarEdge-Wechselrichter und die Batterie
liest und der Navigator die Energiedaten der Anlage über GLT erhalten soll.
Die [aktuell von IDM verlinkte SolarEdge-Anleitung](https://www.idm-energie.at/wp-content/uploads/2021/04/SolarEdge-DE.pdf)
schließt Batteriespeicher und mehrere Wechselrichter bei der nativen Verbindung
aus. Die Anleitung ist älter; prüfe die Unterstützung deiner konkreten
Regler-Firmware, bevor du stattdessen die native Verbindung auswählst.

### Zuständigkeit und Quellenauswahl

1. Das PV-Signal **Gebäudeleittechnik / Smartfox** wird im Navigator auf der
   Installateur-Ebene von deinem Heizungsinstallateur gewählt — sobald es
   gesetzt ist, übernimmt diese Integration die Werte. Beende die
   native SolarEdge-Abfrage und weitere Schreiber auf dieselben GLT-Eingänge.
2. Wähle alle Wechselrichter derselben Anlage und desselben Netz-Zählers.
   Vermische keine anderen Anlagen und addiere keinen Summensensor zusätzlich
   zu seinen einzelnen Quellen.
3. Bestimme den Wechselrichter mit Batterieanschluss. Prüfe Batteriestatus und
   SOC-Verlauf, um das Leistungsvorzeichen zu bestätigen; der Sensorname reicht nicht.
4. Prüfe das Netz-Zähler-Vorzeichen bei beobachtetem Bezug oder Einspeisung.
   Der Generator verlangt für Batterie und Netz eine ausdrückliche Auswahl.
5. Verwende momentane Leistung in **W**, keine Energiezähler in kWh. Wandle
   kW-Quellen zuerst mit eigenen Helfern in W um. Der Batterie-SOC muss Prozent liefern.

### HA-Templates erzeugen

Lade [generate_solaredge_glt_templates.py](https://github.com/Xerolux/idm-heatpump-hass/blob/main/scripts/generate_solaredge_glt_templates.py)
herunter oder führe es im Repository aus. Das Skript verwendet die
Python-Standardbibliothek und erzeugt Dateien, ohne auf HA zuzugreifen oder
Hardware zu beschreiben. Ersetze die Beispiel-IDs durch deine Quellen:

```bash
python scripts/generate_solaredge_glt_templates.py --inverter sensor.pv_hybrid_power --inverter sensor.pv_second_power --inverter sensor.pv_third_power --inverter sensor.pv_fourth_power --hybrid-inverter sensor.pv_hybrid_power --battery-power sensor.battery_power --battery-soc sensor.battery_soc --grid-power sensor.grid_power --battery-positive charging --grid-positive export --output solaredge-glt.yaml --mapping-output solaredge-glt-mapping.json
```

Im Beispiel bedeutet positive Batterieleistung Laden und positive Netzleistung
Einspeisung. Passe beide Vorzeichenargumente an bestätigte Messungen an.
Die Liste kann beliebig viele Wechselrichter mit einem batteriegekoppelten
Hybrid-Wechselrichter enthalten. Doppelte oder überlappende Quell-IDs werden
abgelehnt. Mehrere Batterien oder Hybrid-Wechselrichter benötigen eine separat
geprüfte Aggregation; der Generator errät deren Aufbau nicht.

Prüfe das YAML und füge dessen Sensorblock in deine vorhandene `template:`-
Konfiguration ein; erzeuge keine doppelten Hauptschlüssel. Prüfe die HA-
Konfiguration, lade Template-Entitäten neu oder starte HA neu und kontrolliere
die erzeugten Sensoren. Bestehende Namen können andere Entitäts-IDs verursachen:
Prüfe die tatsächlichen IDs vor der Zuordnung. Das JSON ist eine Referenz für
den IDM-Optionsassistenten, **keine** Datei zum Einfügen in HA `.storage`.
Vorhandene Ausgabedateien werden nicht überschrieben. Die Dateien enthalten
deine ausgewählten Entitäts-IDs; prüfe sie vor einer Weitergabe.

### Berechnung und Verhalten bei Ausfällen

| Erzeugte Messung | Berechnung / Verhalten |
|---|---|
| Wechselrichterleistung | Summe der aktuell gültigen AC-Wechselrichterquellen in W |
| PV-Produktion | Gültige Erzeugung der übrigen Wechselrichter plus Hybrid-AC-Leistung minus normalisierte Batterieentladung; jeder Beitrag mindestens null |
| Hausverbrauch | Verfügbare AC-Wechselrichtersumme minus normalisierte Netzeinspeisung, mindestens null |
| PV-Überschuss | Netzeinspeisung minus Batterieentladung, mindestens null; fehlende Netz-/Batteriedaten oder alle Wechselrichter offline ergeben null |
| Batterieentladung | Positiv beim Entladen, negativ beim Laden |
| Verfügbare Wechselrichter | Anzahl gültiger Wechselrichterquellen in W |

Ein nicht verfügbarer Wechselrichter wird ausgelassen und bei gültigen Werten
automatisch wieder berücksichtigt. Fehlt der Hybrid-Wechselrichter oder dessen
Batterieleistung, entfällt sein PV-Beitrag; die anderen liefern weiter ihre
Beiträge. Ohne gültigen Wechselrichter sind Wechselrichter-/PV-/Hauswerte nicht
verfügbar. Ohne Netz-Zähler ist auch der Hausverbrauch nicht verfügbar.
Ungültige Batterieleistung oder eine falsche Einheit macht den Batteriewert
nicht verfügbar. Der ausdrückliche Null-Überschuss-Helfer verhindert neue PV-
Ladung, solange HA läuft. Er verändert nicht die allgemeine Integrationsregel,
ungültige Quellen zu überspringen.

Teilsummen sind unvollständige Schätzungen, keine vollständige Anlagenmessung.
Die Kombination von AC-Wechselrichter- und DC-Batterieleistung enthält zusätzlich
Umwandlungsverluste und zeitlichen Messversatz. Bevorzuge unabhängig gemessene
und geprüfte PV-/Verbrauchssummen, wenn vorhanden. Diese Anleitung stellt keinen
reglerseitigen Wächter bei einem HA- oder Netzwerkausfall bereit: Der Navigator
kann letzte Werte behalten. Sein Timeout-Verhalten muss separat geprüft werden;
allein mit diesen Templates ist keine vollständig ausfallsichere Anlage belegt.

### Weiterleitung konfigurieren und prüfen

Aktiviere in den IDM-Optionen **Externe Leistungsweiterleitung** und verwende die
erzeugte Zuordnung als Referenz. Die Weiterleitung erneuert die GLT-RAM-Werte von
sich aus in einer firmware-sicheren Kadenz: Manche Navigator-Firmwares löschen
nicht erneuerte Werte etwa zehn Sekunden nach dem letzten Schreibvorgang
(#493) — das Fallback-Intervall steuert die Anwesenheit daher nicht mehr,
lasse die Schreib-Abklingzeit auf dem Standard.
Wähle beim Batterievorzeichen **Unverändert**, weil der erzeugte Batteriehelfer
bereits normalisiert. SOC nutzt den ursprünglichen Prozentsensor und wird von
der Integration gerundet. Ordne keine E-Heizstab-Leistung zu, wenn sie nicht
unabhängig gemessen wird. Die Weiterleitung versorgt die PV-Regelung des
Navigators; lasse den separaten automatischen HA-Warmwasser-Manager für diese
Einrichtung deaktiviert. Die Zuordnungsreferenz hält diese Zuständigkeit
ausdrücklich fest.

Vergleiche alle fünf weitergeleiteten Messungen mit dem Navigator, einschließlich
Batterie-SOC und Entladung. Rücklesen vom Gerät ist aussagekräftiger als ein
optimistischer HA-Entitätswert unmittelbar nach dem Schreiben. Prüfe Laden und
Entladen, Wechselrichterausfall und Rückkehr sowie fehlende Netz-/Batteriedaten.
Die Verfügbarkeitszahl zeigt Teilsummen an. Ein kurzer erfolgreicher Test belegt
keine langfristige Zuverlässigkeit. Das Batterieanzeige-Problem in #493
war ein fehlender Schreibzugriff auf Register 84 bei Batteriebetrieb und
ist vom behobenen Abbruch laufender Übertragungen zu unterscheiden.
Batterie Laden/Entladen zusammen mit dem SOC zuordnen.

## Komfort-Zeitplan und schreibgeschützte Berater

Der optionale Komfort-Zeitplan kann ausgewählte Raumtemperatur-Ziele auf
konfigurierten Heizkreisen in bis zu 16 sich nicht überlappenden täglichen
Zeitfenstern schreiben. Die Mehrzeilen-Option akzeptiert
`circuit,HH:MM,HH:MM,target` pro Zeile, zum Beispiel
`a,06:00,09:00,21.0`; leer gelassen bleibt das ursprüngliche einzelne Fenster
erhalten.

Zum Beispiel mit aktivierten Heizkreisen A und D:

```text
a,06:00,09:00,21.0
a,17:00,22:00,22.0
d,22:00,05:00,20.0
```

Dies sind tägliche Fenster in der **konfigurierten Zeitzone von Home
Assistant**, nicht in der Betriebssystem-Zeitzone des Servers. Jede Endzeit
ist exklusiv; Fenster über Mitternacht werden unterstützt. Verwende schlichtes
`HH:MM` ohne Zeitzonen-Suffix und ein endliches Ziel von 15 bis 30 °C. Fenster
dürfen sich auf demselben Heizkreis nicht überlappen; verschiedene Heizkreise
dürfen parallel laufen. Wochentags- und Feiertagsregeln sind nicht Teil
dieses Zeitplaners. Das einzelne Standardfenster ist Heizkreis A,
06:00–22:00, 21 °C; es greift erst, nachdem du den Zeitplan aktivierst und
bestätigst.

Er ist standardmäßig deaktiviert und erfordert die ausdrückliche
Bestätigung, dass Home Assistant der einzige Regler für diesen Heizkreis ist.
Er stellt den vorherigen Zielwert nach dem Fenster wieder her und
überschreibt keine manuelle Änderung, die während des aktiven Zeitplans
gemacht wurde. Der vorherige Zielwert wird vor dem ersten Schreiben
gespeichert, sodass er nach einem Home-Assistant-Neustart wiederhergestellt
werden kann, wenn der geplante Wert noch vorhanden ist.

Die Auswertung läuft etwa einmal pro Minute, eine Grenze ist also kein auf
die Sekunde genauer Auslöser. In Beta 6 können ungültige aktuelle Sollwerte
keinen neuen Zeitplan scharfschalten, und ein aktiver Zeitplaner hält seinen
Sollwert im Abfrageplan, auch wenn die rohe Sollwert-Entität deaktiviert ist.
Manuelle Übersteuerungen werden respektiert, indem der beobachtete Zielwert
mit dem zuletzt geplanten Wert verglichen wird; sie sind kein
Eigentums-Schloss gegen eine andere Automation.

Der Heizkurven-Assistent und der Wetter-Vorheiz-Berater sind nur lesend. Sie
erzeugen nur Empfehlungen; sie schreiben nie einen Sollwert. Der
Heizkurven-Berater vergleicht die aktuelle Vorlauftemperatur mit dem
Heizkreis-Sollwert. Der Wetterberater fragt die Stundenvorhersage der
ausgewählten Home-Assistant-Wetter-Entität ab und meldet, wenn eine gültige
Vorhersage innerhalb von sechs Stunden unter die konfigurierte Schwelle
fällt. Ohne nutzbare Vorhersage ist er nicht verfügbar.

Diese Entitäten werden bei aktivierter Gerätshierarchie separat unter
**iDM Comfort** gruppiert.

## Optionaler iDM Health Monitor

Der **iDM Health Monitor** ist standardmäßig deaktiviert und ergänzt nur
lesende Diagnose-Entitäten. Er prüft Kommunikationsfehler, ungewöhnliche
Verdichter-Startfrequenz, ungewöhnlich niedrigen aktuellen COP, klar
verfehlte Warmwasser-Ziele, unplausible Temperaturwerte und einen
Abtauzyklus länger als 45 Minuten. Der Sensor für den Gesundheitsbericht
zeigt `ok` oder `problem` und listet aktive Prüfungen in seinen Attributen
auf; `finding_classes` ordnet jede Prüfung als `plant_issue`, `sensor_issue`,
`communication_issue`, `ok` oder `sensor_or_data_unknown` ein (v0.46.0). Der
**Anlagen-Gesundheitswert** (`health_score`) bündelt sie zu einer
einzigen Zahl 0–100 (100 minus der summierten Schwere jedes aktiven Befunds)
mit `top_issues` als Attributen. Beides sind Heuristiken für den schnellen
Blick — sie ändern keine Wärmepumpen-Einstellung und ersetzen keine
Techniker-Diagnose.

Die dreizehn Prüfungen sind: Kommunikationsfehler, häufige Verdichterstarts,
niedriger momentaner COP, Warmwasser unter dem Zielwert, unplausible
Temperaturen, langer Abtauzyklus, kürzer werdende Verdichterzyklen,
wiederholte Alarmübergänge, vier Saisonalvergleiche über das Energie-Buch
(Standby-Leistung, Heizstab an milden Tagen, Effizienz gegen die Vorsaison,
Warmwasser-Effizienz gegen das Vorjahr) und die Prüfung auf wiederkehrende
Störmerkmale weiter unten. Die Beobachtung des oberen Speicherfühlers
ist rein informativ. Ein Niedrig-COP-Flag kann beim Verdichterstart
kurz erscheinen. Diese Prüfungen belegen für sich allein noch keinen Fehler.
Der Bericht listet, welche Prüfungen aktiv sind; bei der Interpretation des
Ergebnisses müssen auch nicht verfügbare Eingangsdaten berücksichtigt werden.

**Zwei Beobachtungen über eine Tages-Historie (unveröffentlicht).** Mit
eingeschaltetem Monitor führt die Integration eine fünf Wochen lange lokale
Historie darüber, wie viele Minuten der Speicher oben in jedem Ein-Kelvin-Band
stand, und wie oft und wie lange jedes einzelne Störmerkmal aktiv war (die
Sammelstörung behält ihre eigene Prüfung):

- *Speicher oben: Temperaturschwelle nicht erreicht* (`health_legionella_hold`):
  Zeigt, ob an einem der letzten sieben Tage die eingestellte
  Temperaturschwelle (`legionella_temperature`, Standard 60 °C, 45–75)
  insgesamt für die eingestellte Mindestdauer (`legionella_hold_minutes`,
  Standard 10, 1–120 Minuten) erreicht wurde. Für die Auswertung sind fünf
  Tage mit je zwanzig Stunden Speicherwerten nötig. Getrennte Zeitabschnitte
  desselben Tages werden addiert; dies ist keine durchgehende Haltezeit.
  Der Fühler kann Heizungswasser statt Trinkwasser messen (z. B. Hygienik
  mit Frischwasserstation). Die lokale Beobachtung trifft keine Aussage
  über Trinkwasserhygiene, empfiehlt keine Temperatureinstellung und fließt
  nicht in Zustandsbewertung, Wintercheck oder KI-Gesundheitsberichte ein.
- *Störmerkmal wiederholt sich* (`health_recurrent_fault_flags`): ein
  einzelnes Merkmal (Wärmequellenkreis oder Druckschalter,
  Ladepumpen-Verriegelung, Booster sowie die Web-Merkmale Hochdruck,
  Durchflussschalter, E-Heizstab und Taupunkt), das innerhalb von dreißig
  Tagen dreimal oder öfter anlief; dafür sind zehn Tage mit zwölf Stunden
  Abfragen nötig. Für eine Entwarnung sind zusätzlich zehn Tage mit je
  zwölf Stunden gültiger Messwerte pro beobachtetem Merkmal erforderlich.
  Fehlende oder lückenhafte Merkmalswerte bleiben `unknown`. Die Attribute
  enthalten `flag_observed_days`, Starts und aktive Minuten sowie die Starts je Außenbereich (unter 0 °C, 0–10 °C, ab
  10 °C), damit ein Merkmal, das nur bei Frost erscheint, von einem
  dauerhaften unterschieden wird.

Beide beginnen zu sammeln, sobald der Monitor eingeschaltet ist; die ersten
Urteile folgen nach fünf bzw. zehn Tagen, sofern die nötigen Messwerte
vorliegen. Die lokale Historie wird auch bei kurzen Abfrageintervallen
regelmäßig gespeichert, beim Neuladen gesichert und beim Löschen des
Integrationseintrags entfernt. **Wintercheck**
(`health_winter_readiness`, unveröffentlicht) fasst die Prüfungen zusammen,
vor der Heizsaison in Ordnung sein sollten — Kommunikation, plausible
Sensoren, Warmwasser-Zielwert, Heizstab an milden Tagen, wiederholte Alarme,
sich wiederholende Störmerkmale — als `ok`,
`problem` oder `unknown`, mit jedem Urteil im Attribut `checks`.

Die Warmwasser-Prüfung folgt dem Ladezyklus des Reglers selbst
([#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713)):
Navigator 10/2.0/Pro laden mit einer Hysterese — die Ladung beginnt bei der
*Warmwasserladung Einschalttemperatur* (`dhw_charge_on_temp`) und eine
abgeschlossene Ladung muss die *Warmwasserladung Ausschalttemperatur*
(`dhw_charge_off_temp`) erreichen, nicht den Warmwasser-Sollwert. Ein
Speicher, der zwischen zwei Ladungen normal abkühlt, ist kein Befund und
löst nie aus. Die Prüfung schaltet nur ein, wenn eine laufende Ladung über
90 Minuten stecken bleibt, ohne dass der Speicher über die
Einschalttemperatur steigt, oder wenn die letzten zwei abgeschlossenen
Ladungen die Ausschalttemperatur beide um mehr als 1 K verfehlt haben und
der Speicher noch unter der Einschalttemperatur liegt. Ohne das
Anforderungsregister meldet die Prüfung unbekannt, statt zu raten; Anlagen
ohne die Hysterese-Register behalten den älteren Sollwert-Vergleich. Eine
Ladung mit einer langen Abfragelücke fließt mit unbekanntem Ergebnis nicht
in die Fehlerfolge ein. Ist die Anforderung weiterhin aktiv, beginnt
die Laufzeitmessung mit dem ersten gültigen Messwert nach der Lücke erneut.

Die Betriebsanalyse sichert ihre Historie auch bei kontinuierlicher Abfrage.
Beobachtete Warmwasserlaufzeit über die lokale Mitternacht hinweg wird auf
beide Kalendertage aufgeteilt.

Temperatur-Eingänge ohne verdrahteten Fühler antworten mit uninitialisiertem
Controllerspeicher (etwa −327 °C auf einem Navigator-2.0-Raumtemperatur-Register,
siehe [Erkenntnisse](Findings-and-Documentation)). Diese Werte gelten als
*Fühler nicht vorhanden*: die Prüfung auf unplausible Werte ignoriert sie, die
Sensor-Entität meldet „nicht verfügbar“, und die Klima-Karte zeigt keine
Raumtemperatur statt eines Müllwerts. Unplausible Werte, die kein Speicher-Müll
sind — etwa ein echter Fühlerfehler — lösen die Prüfung weiterhin aus.

Health-Entitäten liegen bei aktivierter Gerätshierarchie in einer eigenen
Gerätegruppe **iDM Health Monitor**. Das ist nur eine diagnostische
Gruppierung und bedeutet nicht, dass die Integration die Inspektion durch
den Installateur ersetzen kann.

Die Berichtszusammenfassung kann aus den Entitäts-Attributen kopiert oder
durch Home Assistants Standard-Aktion **Diagnose herunterladen** ergänzt
werden. Dieser Export enthält ein strukturiertes `installer_report` mit
Betriebsanzahlen und -dauern, ausgewählten Temperaturen,
Fehleregister-Werten, Energie-Gesamtwerten, Health-Prüfungen und geladenen
Versionen. Er enthält bewusst keinen Host, keine PIN, keine Seriennummer und
kein anderes Verbindungsgeheimnis. Er ist ein strukturierter Schnappschuss
für den Installateur, kein Ersatz für einen Servicebericht. Er sagt
zukünftige Ausfälle nicht voraus. Eine konservative Trendprüfung vergleicht
die letzten fünf abgeschlossenen Verdichterzyklen mit fünfzehn früheren
Zyklen derselben Installation; ungewöhnlich kurze aktuelle Zyklen meldet sie
erst nach zwanzig beobachteten Zyklen. Abtauläufe sind keine Zyklen
([#757](https://github.com/Xerolux/idm-heatpump-hass/issues/757)), siehe
[Betriebsanalyse](Entities#betriebsanalyse-smart-profil). Vor 0.28.10
erfasste Laufzeiten werden beim Laden einmal verworfen; nach diesem Update
meldet die Prüfung daher bis zu zwanzig neuen Zyklen keinen Wert, und der
Installateurbericht zeigt bis zum ersten abgeschlossenen Zyklus keine
Zykluswerte. Das ist ein lokaler Anomalie-Hinweis, keine
Ausfallwahrscheinlichkeit. Die heruntergeladene Diagnose enthält die
Versionen der installierten Integration, von `idm-heatpump-api`,
`modbus-connection`, `tmodbus`, von Home Assistant und Python. Siehe
[Fehlerbehebung](Troubleshooting#smart-funktionen-und-beta-upgrades), falls
Entitäten oder Quellmesswerte fehlen.

## Experimenteller KI-Anlagenberater

Der optionale, nur lesende Berater erstellt tägliche und wöchentliche Berichte
sowie Anlagen- und Effizienzprüfungen. Standardmäßig entstehen lokale
Messdatenberichte ohne Modellaufruf. KI-Schwerpunkte und passende Prüfschritte über Ollama,
eine HA-AI-Task-Entität oder einen separat bestätigten Cloud-Anbieter sind
zusätzlich aktivierbar. Kein Bericht steuert die Anlage.
Siehe [Einrichtung, Aktionen, Datenabdeckung und Grenzen](Experimental-AI-Adviser).

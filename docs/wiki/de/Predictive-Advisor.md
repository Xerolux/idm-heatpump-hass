# Predictive Advisor

## Advisor 2.0 im lokalen Adminbereich

Unter **Geräte & Dienste → IDM Heatpump → Konfigurieren → Berater & KI →
Smart Energy Optimizer · Beobachtung** lassen sich die Quellen zuordnen.
Die Quellenliste im Panel zeigt Alter und Fehlergrund. Vorschläge beruhen
auf Entitätsnamen und Einheiten. Prüfen Sie Zählrichtung und Messpunkt
und bestätigen Sie die Auswahl in den Optionen. Die Hauslast enthält
die Wallbox und schließt Wärmepumpe und Akku aus. Ein seit mehr als
15 Minuten unbestätigter Nullwert gilt für den Boost als unsicher.

Die erste Karte nennt den nächsten Schritt auch bei stehendem Verdichter.
Der Live-Hinweis zum Warmwasser gilt nur für zusätzliches Aufheizen.
Bei abweichenden Heizkreisen zuerst Referenzfühler und Wärmeverteilung
prüfen. Die Untergrenze ergibt sich aus aktivem Heizsoll minus Toleranz.
100 % Abdeckung bedeutet vollständige Messzeit. Die Stunden unter der
Grenze stehen separat dabei. Messpaare pro Kreis beginnen ab Version 2.0
und überbrücken höchstens 20 Minuten.

Die Ansicht fragt lokale HA-Tagesstatistiken für 1, 7, 30 oder 365
abgeschlossene Kalendertage ab. Fehlende Tage bleiben offen. Die Arbeitszahl
verwendet nur Tage mit beiden Energiezählern. Die Erfolgskontrolle vergleicht
bis zu sieben Tage beiderseits des Beobachtungsbeginns ohne den Wechseltag.
Auch die erste Erfassung startet eine Beobachtung. Wetter und Nutzung
beeinflussen den Vergleich. Er belegt keine Einsparung. Ohne Recorder
bleiben die aktuellen Hinweise und das lokale 14-Tage-Protokoll verfügbar.
Die Auswertung sendet keine Daten an eine Flotte oder einen Cloud-Dienst.

Der Predictive Advisor ist eine strikt **lesende** Analyse- und
Empfehlungsebene für Ihre Wärmepumpe. Er beobachtet die Messdaten, lernt,
wie sich Ihre Anlage verhält, und wandelt das in nachvollziehbare
Empfehlungen — er verändert niemals selbst etwas an der Wärmepumpe.

Im ausdrücklich eingestellten Eco-Modus vergleicht der Berater die Raumtemperatur
mit dem Eco-Sollwert. Fehlt dieser Wert, entfällt die Abweichung. Bereits
gespeicherte Messpunkte bleiben unverändert.

Raumtemperaturen vergleicht der Berater mit ihren Sollwerten — in den
Abweichungsbeobachtungen, der Komfortablesung und den Erklärungen — nur für
Heizkreise, die gerade heizen. Ein Heizkreis, der aus ist, manuell kühlt, eine
unbekannte Betriebsart hat oder gerade auf seinem Zeitprogramm kühlt, bleibt
außen vor.

> Die NAV10-Regelung bleibt jederzeit die führende Regelung. Der Advisor
> berät; jede Änderung an der Anlage ist Ihre bewusste Aktion über die
> regulären Steuer-Entitäten.

Der Advisor ist Teil des Profils [Smart Energy and Comfort](../Smart-Energy-and-Comfort).
Er arbeitet vollständig lokal; keine Daten verlassen Ihr Home Assistant.

## Screenshots

Öffnen Sie nach dem Aktivieren von [Beobachten oder Simulieren](Configuration#idm-predictive-advisor) den **iDM Predictive Advisor** in der Seitenleiste von Home Assistant. Beide Betriebsarten bleiben rein lesend. Die Aufnahmen zeigen **Beispieldaten** in der Oberfläche von 0.42.0. Ein Klick öffnet das Bild in voller Größe.

<div class="advisor-shots advisor-lead">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-overview.png"><img src="../../images/advisor-de-overview.png" alt="Predictive Advisor · Simulieren am Desktop" width="900" loading="lazy"></a><figcaption><strong>Simulieren am Desktop</strong> Eine zusätzliche Last von 1,6 kW würde in 15 Minuten 0,4 kWh verbrauchen. Der Advisor sendet keinen Befehl.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-mobile.png"><img src="../../images/advisor-de-mobile.png" alt="Predictive Advisor · Beobachten am Handy" width="320" loading="lazy"></a><figcaption><strong>Beobachten am Handy</strong> Das Handy zeigt Messwerte und den Grund für die Empfehlung.</figcaption></figure>
</div>

<details>
<summary>Tagesplan, PV-Strom und Komfort</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-plan.png"><img src="../../images/advisor-de-plan.png" alt="Predictive Advisor · 24-Stunden-Plan und aktuelle Messwerte" width="900" loading="lazy"></a><figcaption><strong>24-Stunden-Plan und aktuelle Messwerte</strong> Das vorgeschlagene Warmwasserfenster beginnt um 11:15 Uhr. Dem Wasser fehlen 4 °C zum Soll. Es wird kein Start programmiert.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-energy.png"><img src="../../images/advisor-de-energy.png" alt="Predictive Advisor · Akku und Raumkomfort" width="900" loading="lazy"></a><figcaption><strong>Akku und Raumkomfort</strong> Vergleichen Sie Überschuss und Nachtbedarf. Die geschätzten 4,5 Stunden bis zur Komfortgrenze hängen von der beobachteten Abkühlung ab.</figcaption></figure>
</div>

</details>

<details>
<summary>Sieben-Tage-Ausblick und Prognosecheck</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-forecast.png"><img src="../../images/advisor-de-forecast.png" alt="Predictive Advisor · Ausblick für einen, drei oder sieben Tage" width="900" loading="lazy"></a><figcaption><strong>Ausblick für einen, drei oder sieben Tage</strong> Die Balken zeigen den Wärmebedarf. Der separat geschätzte Heizstrom enthält weder Warmwasser noch Heizstab.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-accuracy.png"><img src="../../images/advisor-de-accuracy.png" alt="Predictive Advisor · Prognose und Messwert" width="900" loading="lazy"></a><figcaption><strong>Prognose und Messwert</strong> Lesen Sie jede Zeile von links nach rechts. Am 15. März lag die Prognose bei 11 kWh Heizstrom, der Messwert bei 11,3 kWh und die Abweichung bei +0,3 kWh.</figcaption></figure>
</div>

</details>

<details>
<summary>Netzsignale und Wochenbericht</summary>

<div class="advisor-shots">
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-grid.png"><img src="../../images/advisor-de-grid.png" alt="Predictive Advisor · SG Ready und EEBUS im Verlauf" width="900" loading="lazy"></a><figcaption><strong>SG Ready und EEBUS im Verlauf</strong> Zwei SG-Ready-Wechsel stehen getrennt von der 4.200-W-Begrenzung der Bridge und ihrer Freigabe. Der Advisor protokolliert diese Ereignisse nur.</figcaption></figure>
<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/advisor-de-week.png"><img src="../../images/advisor-de-week.png" alt="Predictive Advisor · Wochenbericht" width="900" loading="lazy"></a><figcaption><strong>Wochenbericht</strong> Im Beispiel gab es 35 Starts und 14 virtuelle Zeitfenster. Der Eurobetrag ist eine Schätzung. Er belegt keine Ersparnis.</figcaption></figure>
</div>

</details>

## Aktivieren, deaktivieren und Voraussetzungen

- **Wo** unter **Konfigurieren → Berater & KI**. Im Smart-Profil standardmäßig aktiv.
- **Beim Deaktivieren** werden nach einem Neuladen alle `advisor_*`-Entitäten
  entfernt; die gesammelten Statistiken bleiben erhalten und kommen zurück,
  wenn du ihn wieder aktivierst.
- **Keine KI nötig.** Alles ist deterministische Statistik — Baselines,
  Regressionen und Fenstersuche — lokal auf deinem Home Assistant berechnet.
  Es wird keine Cloud und kein LLM genutzt, benötigt oder angeboten. Der
  *Experimentelle KI-Anlagenberater* ist ein völlig separates Feature; der
  Predictive Advisor funktioniert ohne ihn.
- **Optionale Eingaben**: eine Wetter-Entität (bereits für den
  Wetter-Hinweis vorhanden), ein PV-Prognose-Sensor und ein dynamischer
  Strompreis-Sensor. Alle sind optional — fehlende Eingaben deaktivieren nur
  die betroffene Empfehlung, nichts wird erfunden.

Nach dem Einspielen eines Updates findest du einen einmaligen Hinweis unter
**Einstellungen → Reparaturen** („Neu seit 0.20.1"), der zusammenfasst, was
dazugekommen ist — dort einmal wegklicken, wenn du ihn gesehen hast. Er
erscheint **genau einmal pro installiertem Update**: nie bei einer
Neuinstallation, nie erneut nach Neustarts oder Reloads — erst wieder, wenn
das nächste Update eingespielt wird.


### Raumtemperatur ohne Raumfühler

Heizkreise ohne am Navigator angeschlossenen Raumfühler melden auf dem
`hc_x_room_temp`-Register uninitialisierten Speicher (beobachtet als
-327,33 auf einem Navigator 2.0, [#504](https://github.com/Xerolux/idm-heatpump-hass/issues/504)). Der Advisor
ignoriert solche Werte. Wenn der Predictive Advisor in den Optionen
aktiviert ist, bietet der Optionsdialog pro Heizkreis einen **nur
lesenden** Home-Assistant-Temperatursensor als Raumtemperaturquelle des
Beraters an. Es wird nichts an die Wärmepumpe geschrieben; der Sensorwert
speist Modelle, Datenqualität und Fähigkeitserkennung unter demselben
Plausibilitätsbereich (0-50 °C) wie das Register. Eine konfigurierte,
nicht verfügbare Quelle zählt als nicht verfügbares Sample - ein
Zurückfallen auf den Müllwert des Registers gibt es nicht.

## Entitäten

### Gemeinsame Auswertung und Optimierungsbewertung

Predictive Advisor, Messdatenberichte und lokaler Assist nutzen dieselbe
numerische Historie und dieselben Zeitraumvergleiche. Sie sammelt Daten, solange
Predictive Advisor oder experimenteller KI-Berater aktiviert ist; ein Modell oder
Cloud-Anbieter ist nicht nötig. Sie hält bis zu 28 Tage vor, begrenzt durch einen
separaten Speicherrahmen von 4 MiB. Älteste Details werden zuerst entfernt.
Deaktivieren/Neuladen beendet die Sammlung; gespeicherte Daten bleiben erhalten.
Es gibt keinen Recorder-Nachimport; bestehende KI-Berichte bleiben separat.

- **Advisor-Veränderungen** (`advisor_changes`) zählt geänderte Vergleichswerte.
  Attribute erläutern Energie, COP, Verdichterstarts, Warmwasser-Zeitanteil,
  Raumabweichung, Wetter und fehlende Daten. Unbekannt bedeutet: kein geeigneter
  Vergleich. Null bedeutet: keine deutliche Änderung bei vergleichbaren Fenstern.
  Verdichterstarts, Warmwasser-Zeitanteil und Raumabweichung haben eine eigene
  Zeitabdeckung und benötigen keine Energiezähler. Jeder Vergleich braucht
  mindestens 90 % Abdeckung in beiden Fenstern und höchstens zwei Prozentpunkte
  Unterschied für den jeweiligen Messwert.
- **Advisor-Optimierungsbewertung** (`advisor_optimization_review`) protokolliert
  gelesene Heizkurvenänderungen und bewertet die letzte stabile Änderung. Wer
  die Änderung vorgenommen hat und ob sie manuell war, lässt sich daraus nicht
  feststellen. Es wird nichts geschrieben.
- Empfehlungen enthalten übersetzte Beobachtungen, Gründe, aktuelle/vorgeschlagene
  Werte, die Bedeutung der Konfidenz, fehlende Daten und eine erste Prüfung.
  Die Konfidenz ist keine Wahrscheinlichkeit für einen Defekt.
- Seit 0.27.0-b1 sind auch die **Titel der Empfehlungen übersetzt**: Sensor-Attribute
  und das lokale Assist geben sie deutsch oder englisch passend zur
  Home-Assistant-Sprache aus, mit deutschen Dezimalkommas. Das Feld `title` selbst
  bleibt der dokumentierte englische Datenbestandteil — Events, gespeicherte
  Einträge und Diagnosen bleiben sprachunabhängig; vor dem Update gespeicherte
  Empfehlungen funktionieren weiter und zeigen ihren gespeicherten Titel.
- Ein neu generiertes Anlagen-Dashboard ergänzt die vorhandenen Advisor-Entitäten
  und Erklärungskarten. Bestehende Dashboards werden nicht automatisch geändert.

Für die Bewertung sind 72 Stunden davor und 72 Stunden nach sechs Stunden
Beruhigungszeit nötig. Beide Fenster benötigen mindestens 80 % erfasste
Energie-Zählerintervalle. Verglichen werden ausschließlich Heizintervalle in
Außentemperaturbereichen von zwei Grad. Mindestens sechs gemeinsame Heizstunden
und 60 % Übereinstimmung bezogen auf die größere Heizhistorie sind nötig.
Geänderte Raumsollwerte, fehlende Komfortdaten oder überlagerte Änderungen
lassen die Wirkung offen. Ab 5 % COP-Unterschied wird eine beobachtete Änderung
ausgewiesen. Eine um mehr als 0,3 K schlechtere absolute Raumabweichung oder mehr
Starts um sowohl 0,2 pro Stunde als auch 20 % verhindern ein einfaches positives
Urteil. Das sind beschreibende Schwellen, keine statistische Signifikanz oder
Ursachenbeweise. Einflüsse wie Nutzung und Sonneneinstrahlung bleiben unbekannt.

Assist-Beispiele: **Was hat sich verändert?**, **Warum ist der Verbrauch heute
höher?**, **Wie entwickelt sich die Taktung?**, **Welche Daten fehlen noch?**,
**Hat die Änderung geholfen?**. Die letzte Frage bewertet die zuletzt erfasste
Heizkurvenänderung; sie ändert keine Einstellung und bestätigt keine Empfehlung
als umgesetzt.

Seit 0.33.0 beantwortet der Agent auch zwei lokale Fragen auf Deutsch und
Englisch: **PV**-Fragen (Stichwörter wie *pv*, *solar*, *Überschuss*) fassen
zusammen, was die Anlage über Photovoltaik-Überschuss weiß, und
**Lernstand**-Fragen (*Lernstatus*, *gelernt*, *Baseline*) berichten den Fortschritt
des lokalen statistischen Lernens — Tage, Stunden, Bins und gelernte
Betriebsarten — ganz ohne Modellaufruf.

Zugeordnete Raumsensoren werden vor Qualitätsprüfung und Modellberechnung von
Fahrenheit oder Kelvin in Celsius umgerechnet. Ohne Einheit bleibt die Annahme
Celsius bestehen. Nicht verfügbare oder falsch zugeordnete Quellen werden nicht
durch Registerwerte ersetzt. Fehlgeschlagene Aktualisierungen unterbrechen
Lernintervalle. Nur eindeutiger Heiz- oder Warmwasserbetrieb zählt für den
jeweiligen COP-Bereich.

Bei Laufgründen hat eine ausdrückliche Anforderung der Regelung Vorrang vor
Temperaturvermutungen. Ein kühler Warmwasserspeicher überschreibt keinen
gemeldeten Heizbetrieb; ein Speicher oberhalb des Sollwerts wird so beschrieben.

Der Wärmebedarf für 24 Stunden benötigt 24 unterschiedliche, aufeinanderfolgende
Prognosestunden. Kurze oder lückenhafte Prognosen liefern keinen Tageswert.
Warme Stunden heben den Heizbedarf kalter Stunden nicht auf. PV-Periodenenergie
wird an Stundengrenzen aufgeteilt; doppelte Zeitpunkte zählen einmal.
PV-Empfehlungen beschreiben erwartete Erzeugung, keinen bestätigten Überschuss
nach Abzug des Hausverbrauchs.
Warmwasser- und Hochtariffenster benötigen aufeinanderfolgende volle
Prognosestunden, die zum Auswertungszeitpunkt noch nicht begonnen haben.
Tarifintervalle berücksichtigen Beginn und Ende; Preise werden nach Dauer
gewichtet. Lückenhafte oder überlappende Stunden entfallen auch im Optimizer
und in der Bridge. Ältere Quellen ohne Endzeit nutzen das aus den Startzeiten
abgeleitete Minutenraster (reine volle Stunden bleiben Stundenwerte). Gemischte
oder unregelmäßige Raster benötigen explizite Endzeiten. Nutze den tatsächlichen
Endkunden-Bezugspreis in EUR/kWh oder ct/kWh, nicht nur das Netzentgelt oder
einen Großhandelspreis in EUR/MWh.

Der lokale Assist verwendet die korrigierten Laufgründe. Er berücksichtigt
negative Außentemperaturen, benennt den momentanen COP ausdrücklich und
bestätigt ohne lesbare Störungswerte keine Fehlerfreiheit. Nach fehlgeschlagenen
Aktualisierungen erklärt er die fehlende Beurteilbarkeit statt alte Werte als
aktuell auszugeben.

Alle Entitäten erscheinen mit dem Smart-Profil und werden bedeutsam, sobald
der Advisor Daten gesammelt hat. Sensoren, deren Modelle noch nicht gelernt
sind, bleiben stattdessen nicht verfügbar — sie raten nie.

| Entität | Bedeutung |
|---|---|
| `sensor.<Gerät>_advisor_status` | Beobachtungsstufe: **Sammelt Daten** (Tag 1), **Erste Hinweise** (Tag 1–7), **Empfehlungen aktiv** (ab Tag 7), **Basis etabliert** (ab Tag 30). Die Attribute zeigen erkannte Anlagenfähigkeiten, Datenqualität und die aktuelle Konfidenz |
| `sensor.<Gerät>_advisor_recommendations` | Anzahl aktiver Empfehlungen; jede wird mit vollständiger Erklärung (Gründe, Werte, Konfidenz) als Attribut veröffentlicht |
| `sensor.<Gerät>_advisor_confidence` | Konfidenz des Advisors in Prozent mit Stufe |
| `sensor.<Gerät>_advisor_operation_reason` | Warum die Wärmepumpe gerade läuft (PV-Überschuss, Warmwasser, anfordernder Heizkreis, Anforderungsgrund der Regelung) — mit den Zahlen dahinter |
| `binary_sensor.<Gerät>_advisor_anomaly_detected` | An, solange eine Anomalie-Empfehlung aktiv ist |
| `sensor.<Gerät>_advisor_health_score` | Anlagenzustand 0–100 aus dokumentierten Komponenten (Hydraulik, Verdichter, Warmwasser, Effizienz); jede Komponente existiert nur mit Baseline-Daten |
| `sensor.<Gerät>_advisor_expected_cop` / `advisor_efficiency_score` | COP, den die gelernte Außentemperatur/Vorlauf-Karte am aktuellen Betriebspunkt erwartet, und wie der beobachtete 7-Tage-**Heiz**-COP dagegensteht (der beobachtete Warmwasser-COP desselben Fensters ist als Attribut veröffentlicht; gemischte oder Abtau-Intervalle fließen in keinen der Modus-Werte) |
| `sensor.<Gerät>_advisor_building_heat_loss` | Gebäude-Wärmeverlust in W/K aus der Wärmeleistungs-Regression |
| `sensor.<Gerät>_advisor_building_thermal_inertia` | Effektive Wärmekapazität (kWh/K) aus beobachteten Abkühl-Episoden |
| `sensor.<Gerät>_advisor_optimal_flow_temp` | Vorlauftemperatur, die die gelernte Kurve bei der aktuellen Außentemperatur erzeugt hat, während die Räume im Soll lagen |
| `sensor.<Gerät>_advisor_hc_X_curve_recommendation` | Heizkurven-Empfehlung je Heizkreis — höchstens ein dokumentierter 0,02-Schritt pro Empfehlung, erst nach 7 Baseline-Tagen Raumtemperatur-Abweichung |
| `sensor.<Gerät>_advisor_dhw_recommendation` | Bestes Warmwasser-Ladefenster aus der PV-Prognose (bevorzugt) oder den günstigsten Wärmekosten (Preis ÷ erwarteter COP — den beobachteten 7-Tage-Warmwasser-COP, sobald vorhanden). Die Fensterzeiten erscheinen in deiner Home-Assistant-Zeitzone; die gespeicherten Zeitstempel bleiben UTC |
| `sensor.<Gerät>_advisor_predicted_heat_demand` | Prognostizierter Wärmebedarf der nächsten 24 Stunden (Wärmeverlust × prognostizierte Temperaturdifferenz) |
| `sensor.<Gerät>_advisor_next_24h` | Der kombinierte Plan: erwartete PV, teure Stunden und eine Konfliktwarnung, wenn das Warmwasser-Fenster darin liegt |
| `binary_sensor.<Gerät>_advisor_optimization_available` | An, solange mindestens eine unbearbeitete Empfehlung aktiv ist |

### Beobachtungsphase der Heizkurve

Beim ersten Einlesen und nach jeder erkannten Änderung beginnt für den betreffenden
Heizkreis eine neue Beobachtungsphase. Der alte Hinweis verschwindet sofort.
Der Advisor wartet mindestens 168 Stunden und braucht für sieben vergangene
Kalendertage Messwerte von Raumtemperatur und normalem Heizsollwert unter
der aktuellen Einstellung. Der laufende Tag zählt erst ab Mitternacht.
Messlücken können die Wartezeit verlängern. Ein Neustart setzt sie nicht zurück.

Im 24-Stunden-Plan stehen die beobachtete Einstellung, der Beginn, die Zahl der
Messtage und der früheste Bewertungstermin. Beim ersten Update auf diese Logik
beginnt die Zählung einmal neu, da sich alte Raumabweichungen keiner Heizkurve
sicher zuordnen lassen. Andere Lernwerte bleiben erhalten. Eine neue Empfehlung
gibt es nur bei entsprechender Abweichung.

### Woher die externen Eingaben kommen

- **Wetter**: die bestehende Option *Wetter-Entität* (stündliche Prognose
  über `weather.get_forecasts`; ihre aktuelle Außentemperatur speist auch
  die Beobachtung zur Außensensor-Abweichung). Version 0.48.0-b3 rechnet Prognosen aus der angegebenen Einheit
  Celsius oder Fahrenheit einmal für beide Zeithorizonte um. Fehlende,
  unbekannte oder während der Abfrage wechselnde Einheiten lassen die
  Wetterprognose aus; Preis- und PV-Beratung können weiter arbeiten.
- **PV-Prognose**: optionaler Sensor in den Optionen
  (*PV-Prognose-Sensor für den Predictive Advisor (optional)*). Das Feld
  darf leer gelassen werden — der Advisor funktioniert auch ohne; der
  Sensor ist nur die Grundlage für die PV-basierten
  Warmwasser-Zeitfenster-Empfehlungen. PVForecast-Attribute
  (`detailed_forecast`) und Solcast-Listen (`forecast`) werden verstanden,
  und ein Sensor der Core-Integration **Forecast.Solar** wird über deren
  `get_forecast`-Service gelesen (stündliches `wh_period`) — ihre eigenen
  Sensoren tragen keine stündlichen Attribute.
- **Strompreis**: die bestehende Option *Dynamischer Strompreis-Sensor*;
  zukünftige Stundenpreise werden aus üblichen Attribut-Formen
  (`today`/`tomorrow`/`data`/`prices`-Listen) gelesen.

Fehlende oder nicht auswertbare Eingaben lassen die betroffene Empfehlung
weg — der Advisor fällt nie auf erfundene Zahlen zurück.

### Ereignisse

Eine **verworfene** Empfehlung stellt ihr Thema für 30 Tage stumm (v0.46.0):
Der Advisor stellt sie in diesem Zeitraum nicht erneut als neu aus, auch wenn
der Erzeuger täglich läuft. Eine bestätigte Empfehlung wird nicht stumm
geschaltet. Nichts davon schreibt auf die Wärmepumpe.

Jede neue, geänderte oder bestätigte Empfehlung feuert ein
`idm_advisor_recommendation`-Ereignis, das Sie in Automationen nutzen
können:

```yaml
event_type: idm_advisor_recommendation
data:
  action: new          # new | updated | status
  id: heating_curve_a_20261007
  category: heating_curve
  severity: info
  confidence: 0.91
  confidence_level: very_high
  current_value: 0.35
  recommended_value: 0.32
  reasons:
    - room_temperature_above_target
    - flow_temperature_above_estimated_requirement
```

Drei weitere Ereignisse (seit v0.47.0) erlauben
einer Automation, auf Auffälligkeiten und Score-Abfälle zu reagieren, ohne
das Empfehlungs-Ereignis zu filtern:

| Ereignis | Feuert, wenn | Nutzdaten |
|----------|--------------|-----------|
| `idm_advisor_anomaly` | Eine Auffälligkeits-Empfehlung ausgegeben oder geändert wird | die Felder des Empfehlungs-Ereignisses (`action: new` oder `updated`, `id`, `severity`, `confidence_level`, `reasons`) |
| `idm_advisor_health_warning` | Der Health-Score unter 60 fällt (`active: true`), und erneut, sobald er wieder 70 oder mehr erreicht (`active: false`) | `score`, `threshold`, `rearm_at`, `components` |
| `idm_advisor_efficiency_warning` | Der Effizienz-Score unter 60 fällt, und erneut, sobald er wieder 70 oder mehr erreicht | `score`, `expected_cop`, `observed_cop`, `deviation_percent` |

Die drei gibt es zusätzlich als **Geräte-Trigger** des Hauptgeräts des Eintrags (Typen
`advisor_anomaly`, `advisor_health`, `advisor_efficiency`); jede Nutzdaten-Struktur trägt
die `device_id` des Hauptgeräts. Ein Score, der zwischen 60 und 70 schwankt, feuert nicht erneut: Die Warnung
beginnt einmalig unter 60 und endet erst ab 70. Ein Score ohne Daten feuert
nichts. Jede Nutzdaten-Struktur trägt `write_actions: false`.

```yaml
trigger:
  - platform: event
    event_type: idm_advisor_anomaly
action:
  - service: notify.persistent_notification
    data:
      message: "{{ trigger.event.data.id }} — {{ trigger.event.data.reasons | join(', ') }}"
```

### Schwitzwasserrisiko beim Kühlen (0.47.0)

Der Advisor berechnet den Taupunkt aus Temperatur und relativer Luftfeuchte
**desselben Zonenmodul-Raums** (Magnus-Formel). Der höchste gültig beobachtete
Raumtaupunkt wird mit der gemessenen Kühlwasser-Vorlauftemperatur eines
kühlenden Heizkreises und separat mit dessen Kühlvorlauf-Sollwert verglichen.
Liegt einer weniger als 1 K über dem Taupunkt, kann die Auffälligkeit
`anomaly_condensation_risk_<Heizkreis>_<Datum>` mit dem unveränderten
Grundcode `cooling_surface_below_dew_point` erscheinen und stummgeschaltet werden.
Bei ausschließlich zu kaltem Sollwert ist es ein voraussichtliches Risiko;
der Istwert wird als unter, am oder innerhalb des Puffers über dem Taupunkt
erkannt. Da keine Zuordnung von Raum zu Heizkreis vorausgesetzt wird, ist es
eine konservative anlagenweite Abschätzung, keine Raumdiagnose. Ungepaarte,
ungültige oder fehlende Raumwerte (auch die globale externe Feuchte allein)
ergeben keine belastbare Abschätzung. Keine Meldung ist kein Nachweis sicherer
Kühlung. Die Meldung wird bei Ende der Bedingung auch über Tagesgrenzen hinweg
zurückgezogen. Weder Kühlwasser noch Sollwert messen die Oberfläche oder
Schwitzwasser; es ist nur ein Hinweis, kein automatischer Schutz und kein
Reglerschreibzugriff. An einer realen Kühlanlage noch nicht bestätigt.

### Außensensor-Plausibilität und Kalttag-Heizgrenze

Die nachfolgenden Korrekturen zu Abdeckung und Einheiten sind ab `0.48.0-b2` enthalten.

Zwei weitere rein beobachtende Auffälligkeiten laufen im selben
Produzentenzyklus wie das Schwitzwasserrisiko und nutzen dieselben
`idm_advisor_recommendation`-/`idm_advisor_anomaly`-Ereignisse mit stabilen
Stummschalt-Grundcodes und Tages-IDs. Beide legen ihre Tagesaggregate in der
persistenten Analytik des Beraters ab (35 Tage, überlebt Neustarts) und
werten nur abgeschlossene Lokaltage aus. Ungepaarte Außenwertsummen einer
frühen Beta können die Stundenabdeckung nicht belegen und werden neu gelernt;
die übrige Berater-Historie bleibt erhalten. Version 0.48.0-b3 bindet die Wertepaar-Historie an die Wetter-Entität. Beta-2-Paare
ohne Quellenangabe werden einmal neu gelernt. Ein Anbieterwechsel leert nur
diesen Vergleich, nicht die Kalttag- oder Modellhistorie.

**Außensensor-Abweichung** (`outdoor_sensor_offset_vs_weather`). Ist eine
Wetter-Entität konfiguriert, vergleicht jeder Abruf die eigene Außentemperatur
des Reglers mit der aktuellen Temperatur der Entität. Celsius und Fahrenheit
werden in Celsius umgerechnet. Fehlende Einheiten, nicht verfügbare oder
unplausible Werte sowie Wetterzustände mit einer Meldung älter als zwei Stunden
werden übersprungen. Nur gepaarte Werte aus demselben Datenstand zählen,
höchstens ein Paar pro UTC-Stunde. Je abgeschlossenem Lokaltag vergleicht der
Advisor die gepaarten Mittelwerte (Regler − Wetter); die Auffälligkeit nutzt
den **Median** der Tagesdifferenzen der letzten 30 abgeschlossenen Kalendertage.
Ein Tag zählt ab 12 unterschiedlichen Stunden mit Wertepaaren; nötig sind
mindestens **14 gültige Tage** und ein Median von **3,0 K** oder mehr —
positiv bedeutet, dass der Regler-Fühler wärmer liest. Die Konfidenz ist auf
0,5 begrenzt: Die Wetter-Entität ist kein Referenzfühler, und ihre eigene
Aufstellungs- und Übertragungsverzerrung ist unbekannt — der Beleg nennt die
Wetter-Entität und sagt das explizit. Ohne konfigurierte Wetter-Entität
erscheint die Auffälligkeit nie.

**Kalttag-Heizgrenze** (`room_setpoint_unmet_on_cold_days`). Pro Heizkreis
und nur solange dieser auf seinen Sollwert heizt (Aus, Standby und Kühlung
tragen nichts bei), zählt der Advisor, wie oft der Raum mindestens 1 K
unter diesem Sollwert liegt. Ein **Kalttag** ist ein abgeschlossener
Lokaltag mit einer mittleren Außentemperatur von höchstens 0,0 °C. Mindestens
12 unterschiedliche Stunden mit plausiblen Außenwerten sind nötig, sonst
bleibt der Tagesmittelwert unbekannt. Ein Kalttag gilt als **unversorgt**, wenn mindestens 60 % seiner Messwerte —
der Tag zählt erst ab 24 Messwerten — unter dem Sollwert lagen. Nötig sind
mindestens **3 Kalttage** in den letzten **14 abgeschlossenen lokalen Kalendertagen** und mindestens
min(2, die Hälfte der Kalttage) unversorgte — die Hälfte rundet auf, also
zwei — für denselben Heizkreis. Der Beleg nennt die Kalttage, die
unversorgten Tage, die mittlere Unterversorgung und den Mittelwert des
kältesten Tages. Die Konfidenz ist auf 0,7 begrenzt.

Beide Auffälligkeiten benennen ihre Grenzen ausdrücklich: Diese Regler
bieten kein Maximaldurchfluss- oder Leistungsregister zum Auslesen, und die
Wetterquelle kann selbst danebenliegen (Sonneneinstrahlung, Standort,
Anbietermodell). Die Ursache kann genauso Hydraulik, Dämmung, Wetter oder
ein hoher Sollwert sein. Es sind Beobachtungen, keine Diagnosen, und nichts
wird an die Wärmepumpe geschrieben.

### Wie die Konfidenz entsteht

Jede Empfehlung trägt einen Konfidenzwert mit vier Stufen — niedrig, mittel,
hoch, sehr hoch — statt pseudo-genauer Prozente. Der Wert ist eine
dokumentierte Formel: 60 % Beobachtungsabdeckung (vollständig nach 14 Tagen)
plus 40 % Anteil nutzbarer Messwerte. Schlechte Daten (nicht verfügbare,
unplausible oder eingefrorene Sensoren) senken die Konfidenz, statt
Empfehlungen zu erzeugen.

### Datenqualität

Bevor irgendetwas analysiert wird, wird jede Eingabe Probe für Probe
klassifiziert: nicht verfügbar, unplausibel (außerhalb des dokumentierten
Bereichs), eingefroren (ein von Null verschiedener Leistungs- oder
Durchflusswert, der sich drei Stunden nicht bewegt hat) oder nutzbar.
Empfehlungen werden nie aus schlechten Daten gebaut.

### Lernen des Gebäudemodells

Wärmeverlust und optimale Vorlauftemperatur lernen nur im reinen Heizbetrieb
(`hp_operating_mode == 1`) mit einem aktiv heizenden Heizkreis. Eine vorhandene
aktive Heizkreisbetriebsart muss Heizen melden; fehlt sie, ist ein positiver
Vorlaufsollwert erforderlich. Warmwasser, Kühlen, Abtauen, gemischte oder
unbekannte Betriebsarten und inaktive Heizkreise liefern keine Regressionsdaten.
Die Wärmeverlustberechnung nutzt die Raumtemperatur eines aktiven Heizkreises.
Allgemeine Betriebswerte und COP-Lernen laufen unabhängig davon weiter.

Beim Update von der bisherigen Lernlogik beginnen Wärmeverlust, Vorlaufkurve
und die daraus abgeleitete Wärmekapazität einmal neu: Alte Summendaten lassen
sich nicht nach Heizen und Warmwasser trennen. Diese Sensoren bleiben bis zu
ausreichend neuen Heizproben nicht verfügbar. Andere Analysen einschließlich
Tagesreferenzen, COP-Daten und Abkühlbeobachtungen bleiben erhalten.

### Heizgrenze, Norm-Heizlast, Überdimensionierung und die COP-Kurve

Drei weitere rein lesende Auswertungen kommen aus denselben gelernten
Modellen, und die gelernte COP-Karte selbst wird lesbar:

- **Advisor-Heizgrenze** — aus dem Wärme-Fit
  `Heizleistung = a + b · (innen − außen)`: die Außentemperatur, bei der der
  gefittete Bedarf bei 20 °C Innenreferenz null erreicht. Ein Fit, der in
  seinem gelernten Bereich nie durch null geht oder eine Heizgrenze außerhalb
  von −10..30 °C extrapoliert, bleibt verborgen.
- **Advisor-Norm-Heizlast** — der gefittete Wärmebedarf an der konfigurierten
  Norm-Außentemperatur (`advisor_design_outdoor_temp`, Standard −12 °C nach
  der örtlichen Heizlast-Norm; Innenreferenz 20 °C). Die Attribute nennen den
  Auslegungspunkt, die Innenreferenz und den gelernten Wärmeverlust.
- **Advisor-Überdimensionierung** — nur mit konfigurierter Nenn-Heizleistung
  (`advisor_rated_power_kw`, in kW Heizleistung, nicht elektrische Aufnahme;
  0 schaltet ihn ab): die Nennleistung geteilt durch die Norm-Heizlast. Die
  Nennleistung steht im Zähler, der Faktor liest sich also als „Vielfaches des
  Norm-Heizbedarfs“: deutlich über 1 ist eine Anlage mit mehr Leistung, als
  der Auslegungspunkt verlangt (überdimensioniert); unter 1 könnte die
  Wärmepumpe den Auslegungspunkt allein nicht abdecken.
  Er stellt ein gelerntes Modell einer Typenschildangabe gegenüber und ist
  eine Auswertung, keine Auslegungsempfehlung.
- Die Attribute des **Erwartungs-COP** tragen jetzt die vollständige gelernte
  `cop_curve`: ein wärmegewichtetes COP je 2-K-Außenbin mit den beobachteten
  Stunden dahinter. Bins mit zu wenig Evidenz fehlen, und das Attribut ist
  vom Rekorder ausgenommen, damit sein Wechseln keine Zustandshistorie baut.

### Warum die vier Gebäudesensoren nicht verfügbar sein können

Advisor-Status und Konfidenz beschreiben den allgemeinen Beobachtungsstand
und die Datenqualität. Jeder Gebäudesensor hat eigene Voraussetzungen.

| Sensor | Voraussetzungen |
| --- | --- |
| Gebäudewärmeverlust | Ein aktiver Heizkreis mit gültiger Raumtemperatur, gültiger Außentemperatur und gemessener Wärmeleistung über 0,5 kW im Heizbetrieb. Die berechnete Wärmeleistung muss mit größerem Temperaturunterschied zwischen innen und außen steigen. |
| Optimale Vorlauftemperatur | Ein aktiver Heizkreis mit gemessener Vorlauftemperatur, Außentemperatur und Raumtemperatur innerhalb von 0,6 °C um den normalen Raum-Heizsollwert im Heizbetrieb. Die gelernte Vorlauftemperatur muss bei steigender Außentemperatur sinken. Für den angezeigten Wert ist außerdem eine aktuelle Außentemperatur nötig. |
| Thermische Trägheit | Mindestens drei geeignete Abkühlbeobachtungen sowie eine plausible Wärmekapazität auf Basis des erlernten Wärmeverlusts. Eine Beobachtung braucht mindestens drei Stunden nach Verdichterbetrieb, mindestens 0,2 °C Abfall der Raumtemperatur und mindestens 1 °C Temperaturunterschied zwischen innen und außen. |
| Wärmebedarf 24 h | Ein erlernter Wärmeverlust und 24 aufeinanderfolgende stündliche Temperaturprognosen ab der aktuellen oder nächsten Stunde. In den Advisor-Optionen eine Home-Assistant-Wetterentität mit Stundenprognose auswählen. Die Berechnung nutzt die gemessene Raumtemperatur, falls vorhanden, sonst 21 °C. |

Beide Regressionsmodelle brauchen jeweils mindestens 60 geeignete Messproben,
12 gewichtete Beobachtungsstunden und unterschiedliche Eingangstemperaturen.
Für die gewichteten Stunden zählen geeignete Beobachtungen. Deshalb kann das
Lernen deutlich länger als 12 Stunden dauern. Fehlt einem Heizkreis eine
brauchbare Raumtemperatur, lässt sich ein externer Sensor zuordnen. Siehe
[Raumtemperatur ohne Raumfühler](#raumtemperatur-ohne-raumfuhler).

Unter **Entwicklerwerkzeuge → Zustände** zeigen die Attribute von
**Gebäudewärmeverlust** oder **Thermische Trägheit** die Zähler
`heat_fit_samples`, `flow_curve_samples` und `cooldown_episodes`, sobald
der jeweilige Sensor einen Wert hat. Bei fehlenden oder verworfenen Eingaben
hilft der Diagnose-Download des IDM-Eintrags unter **Einstellungen → Geräte &
Dienste → IDM Heatpump**. Dort steht die Datenqualität unter
`predictive_advisor.data_quality`. Steigende Zähler zeigen, dass das Modell
Beobachtungen sammelt. Bei einem engen Temperaturbereich oder einer
unplausiblen Modellkurve kann der Sensor länger nicht verfügbar bleiben.

## Was der Advisor niemals tun wird

- Sollwerte, Heizkurven, Betriebsarten, Zeitprogramme oder Leistungsgrenzen verändern
- PV-Boost oder Vorrangladung selbst aktivieren
- Register, Coils oder Web-Einstellungen schreiben
- Eine Empfehlung ohne Ihre explizite Bestätigung „anwenden“

Das Annehmen einer Empfehlung in einer künftigen Oberfläche hält nur fest,
dass Sie sie für sinnvoll halten. Das Anwenden eines Wertes bleibt eine
separate, bestätigte Benutzeraktion, bei der der vorherige Wert
protokolliert wird, damit er wiederhergestellt werden kann.

## Lokale Stundenprognose

Das Panel lernt je Heizkreis aus mindestens 24 getrennten Stundenfenstern mit gleichem Soll, gleicher Heizkurve, gleichem Startzustand des Verdichters und ähnlicher Außentemperatur (±3 °C). Es prüft die mittlere Temperaturänderung am neuesten Drittel und zeigt die Prognose nur bei geringerem mittlerem absoluten Fehler als eine unveränderte Temperatur. Importierte Werte, Lücken über 20 Minuten, unbekannte Heizkurven und unbekannte oder kühlende Betriebsarten zählen nicht. Es gibt keine Schaltbefehle.

Nach einem beobachteten Kurvenwechsel vergleicht das Panel den Zeitanteil unter der Komfortgrenze in den 24 Stunden davor und danach. Es benötigt je 20 erfasste Stunden mit stabiler Heizkurve, gleichem Soll und gleicher Grenze. Ein weiterer Kurvenwechsel macht den Vergleich ungültig. Wetter und Nutzung können die Veränderung mitverursachen.

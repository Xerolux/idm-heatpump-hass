# Steuerung durch den Netzbetreiber

Ein Netzbetreiber kann die Leistungsaufnahme einer Wärmepumpe reduzieren oder
unterbrechen. Der IDM-Navigator-Regler bietet dafür drei Mechanismen, und alle
liegen am Regler — nicht in Home Assistant. Diese Seite erklärt, was der
Regler bietet, wie man es aus Home Assistant ohne Schreibzugriff beobachtet,
was diese Integration bewusst nicht anbietet und wie sich garantieren lässt,
dass Home Assistant nie in die Anlage schreibt.

Nichts auf dieser Seite ist gegen § 14a EnWG oder eine andere vertragliche
Laststeuerverpflichtung geprüft. Ob die Mechanismen des Reglers dafür geeignet
sind, ist unbelegt; frag den Netzbetreiber und den ausführenden Fachbetrieb.
Diese Dokumentation beschreibt nur lokale Fakten.

---

## Die drei Mechanismen des Reglers

| Mechanismus | Reglerseite | Integrationsseite |
|-------------|-------------|-------------------|
| EVU-Sperrzeitprogramm | Wochenprogramm `N2_EVU_PROGRAM`: Zeiträume, in denen die geplante EVU-Sperre gilt | Keine eigene Entität für das Programm |
| EVU-Sperreingang | Externer Sperrkontakt, den der Regler selbst auswertet | Leseregister `evu_lock` (1098) und der Navigator-10-Kontakt `web_ew_evu_lock_contact` |
| Leistungsbegrenzung | Register 4108 (`power_limit_hp`, kW), Navigator 10 | Für den experimentellen, verleasten Bridge-Pfad reserviert; manuelle Schreibzugriffe werden abgelehnt |

### EVU-Sperrzeitprogramm

Die Fachmannebene des Navigators führt **Programm EVU-Sperre**
(`N2_EVU_PROGRAM`) unter Smart Grid als Zeitplanfeld: die Zeiträume, in denen
die geplante EVU-Sperre des Reglers gilt — die Sperre ist aktiv, solange das
Programm an ist. Siehe die
[Techniker-Referenz](Navigator-Technician-Reference#smart-grid).
Diese Integration erzeugt derzeit keine Entität für das Programm selbst; ob
die Sperre gerade greift, ist am Regler-Display oder über die
Beobachtungs-Entitäten unten zu erkennen.

### EVU-Sperreingang

Ein Netzbetreiber oder Installateur kann einen externen Sperrkontakt an den
Regler legen. Der Regler wertet den Kontakt selbst aus; Home Assistant liest
nur das Ergebnis:

- `evu_lock` — Navigator-Register 1098, lesend: `0` = gesperrt, `1` = nicht
  gesperrt. Siehe die [Registerkarte](Modbus-Register).
- `web_ew_evu_lock_contact` — der EVU-Sperre-Kontakt, wie ihn das
  Navigator-10-Web-Supplement meldet, als Binärsensor **EVU-Sperrkontakt (Web)**.

### Leistungsbegrenzung an Register 4108

Die Navigator-10-Registerkarte definiert `power_limit_hp` (4108–4109, FLOAT,
kW): eine elektrische Leistungsbegrenzung der Wärmepumpe. Diese Integration
reserviert das Register für ihren eigenen experimentellen, verleasten
Bridge-Pfad:

- Manuelle Schreibzugriffe auf 4108 und sein Nachbarwort werden mit einer
  übersetzten Fehlermeldung abgelehnt (*Netzsignale und die Grenze 4108 sind
  reserviert.*), auch über den Dienst `write_register`. Eine
  `power_limit_hp`-Zahl-Entität lässt sich von Hand nicht setzen.
- Der einzige erlaubte Weg, die Grenze befristet zu senken, ist die
  [experimentelle verleaste Bridge-Steuerung](#die-experimentelle-verleaste-bridge-steuerung)
  unten.
- Bei eingeschaltetem Anlagenschreibschutz kann der Bridge-Pfad keine neue
  Grenze mehr leasen; eine früher verleaste Grenze gibt er noch frei.

---

## Beobachten ohne Schreiben

Jedes Signal, das der Regler über den Netzbetrieb veröffentlicht, ist lesbar:

| Entität | Was sie zeigt |
|---------|---------------|
| `smart_grid_status` | Die SG-Ready-Stufe: `0` = Rot, `1` = Gelb, `2` = Grün, `4` = Supergreen |
| `evu_lock` | Der EVU-Sperreingang: gesperrt / nicht gesperrt |
| `web_ew_evu_lock_contact` | Derselbe Kontakt über das Navigator-10-Web-Supplement |
| `web_demand_reason` | Warum der Regler läuft, in seinen eigenen Worten (Navigator 10 Web) |
| `web_demand_reason_pv` | Ob der Anforderungsgrund eine PV-Anforderung ist (Navigator 10 Web) |
| `calculated_pv_surplus_operation` | Abgeleitet: Überschuss signalisiert und die Wärmepumpe nimmt Leistung auf |

Alle genannten Entitäten sind lesend. Eine Automation kann festhalten, wann
die EVU-Sperre greift oder wie oft der Regler einen netzseitigen
Anforderungsgrund meldet — es erreicht kein Schreibzugriff die Anlage.

### Smart-Grid-Status bei eingeschaltetem EVU-Sperrzeitprogramm

Ein Navigator 10 (Firmware `T_NAV10_20.24-2612-g4a01f6db0`) antwortet auf
Register 90 mit **255**, solange das EVU-Sperrzeitprogramm (das Programm
`EVU002` des Reglers) eingeschaltet ist — mit und ohne Sperrzeiten
([Feldmeldung #894](https://github.com/Xerolux/idm-heatpump-hass/issues/894),
festgehalten im [Erkenntnisregister](Findings-and-Documentation)). 255 ist die
Antwort „kein Wert" des Reglers für ein Ein-Byte-Register, keine fünfte Stufe:
Die offizielle Tabelle dokumentiert nur die vier Ampelzustände, und die
technische Anleitung (iDM 812184, Abschnitt 3.1) leitet die Ampel aus zwei
digitalen Eingängen ab, eine aktive EVU-Sperre eingeschlossen — eine greifende
Sperre liest sich also als *Rot* (`0`).

Solange das Register 255 antwortet:

- Der Sensor **Smart Grid Status** ist nicht verfügbar — oder zeigt den
  Rohwert, wenn **Unbenutzte Sensoren ausblenden** aus ist. Seit der
  Integration 0.44.5 mit `idm-heatpump-api` 2.28.2 wird dazu nichts
  protokolliert; vorher verwarf die Bibliothek den Wert bei jedem Poll und
  schrieb eine [Warnung](Troubleshooting), bei ebenso nicht verfügbarem Sensor.
- Ob die Sperre greift, ist an `evu_lock` („EVU Sperre") und
  `web_ew_evu_lock_contact` zu lesen, nicht am `smart_grid_status`.
- Die abgeleiteten Verbraucher behandeln den Wert als fehlenden Messwert:
  *PV-Überschussbetrieb* stützt sich dann allein auf `pv_surplus`, der Smart
  Energy Optimizer und der Predictive Advisor verzeichnen keinen Netzstatus,
  und die KNX-Bridge sendet für das Objekt nichts. Bei ausgeschaltetem
  **Unbenutzte Sensoren ausblenden** sendet die Brücke den Rohwert wie bei
  jedem anderen Register.
- Jede andere nicht verfügbare Entität hat eine andere Ursache; dieses Register
  betrifft allein den Smart-Grid-Status-Sensor. Viele nicht verfügbare
  Entities sind normal: Ein simulierter Navigator 10 mit einem Heizkreis hat
  47 von 261, für die optionalen Module, die er nicht hat.

Ob andere Regler oder Firmware-Versionen unter dem Sperrzeitprogramm mit 255
antworten, ist eine offene Frage; melde es mit einem Diagnose-Download.

---

## Was die Integration bietet — und was sie bewusst nicht bietet

- **Kein Dienst schaltet die Netzsignale.** Die
  [Aktionsliste](Services) enthält keine Möglichkeit, `smart_grid_status`,
  `evu_lock` oder das EVU-Sperrprogramm zu beschreiben; der Koordinator lehnt
  Schreibzugriffe auf diese Register als reserviert ab.
- **`power_limit_hp` lässt sich von Hand nicht setzen.** Die Schreibzugriffe
  der Zahl-Entität werden wie jeder andere manuelle Weg nach 4108 abgelehnt.
- **Der erlaubte befristete Weg ist die experimentelle verleaste
  Bridge-Steuerung.** Sie ist Opt-in, standardmäßig aus, schlüsselgeschützt
  und verleast: ein Client darf für fünf Minuten einen exakten Wattwert
  zwischen konfigurierter Untergrenze und Deckel anfordern, verlängert, solange
  er lebt, und die Freigabe stellt −1 kW wieder her. Einrichtung, Protokoll,
  Wiederherstellung und Grenzen stehen unter
  [Konfiguration → Experimentelle lokale Bridge-API](Configuration#eine-leistungsgrenze-steuern);
  der interaktive Client liegt als `scripts/idm_bridge_limit.py` im
  Repository (`status`, ein exakter Wattwert oder `release`).
- **Der Schreibschutz nimmt die Freigabe nicht weg.** Bei eingeschaltetem
  Anlagenschreibschutz wird der Listener der Bridge-Steuerung nicht gestartet
  und keine neue Grenze verleast; eine früher verleaste Grenze gibt die
  Wiederherstellung weiterhin frei, denn das Beenden einer eigenen Änderung
  ist eine Wiederherstellung.

---

## Die experimentelle verleaste Bridge-Steuerung

Die Bridge-Steuerung ist der einzige Schreibpfad, den diese Integration
gegenüber einem Netzmechanismus anbietet — und bewusst eng:

1. **Experimentell · EEBUS-Leistungsbegrenzung (4108)** in den
   Integrationsoptionen aktivieren und den Steuerschlüssel dokumentieren. Siehe
   die [Bridge-Einrichtung](Configuration#eine-leistungsgrenze-steuern).
2. Ein vertrauenswürdiger Client fordert eine Einmal-Challenge an
   (`GET /limit`) und setzt mit dem Steuerschlüssel einen exakten Wattwert oder
   gibt frei (`POST /limit`). Nach jedem Schreiben liest die Integration das
   Register zurück; eine externe Änderung beendet den Besitz.
3. Nach fünf Minuten ohne Verlängerung gibt Home Assistant die Grenze
   automatisch frei. **Über diese API hat das Gerät keine garantierte
   Timeout-Zeit** — fällt Home Assistant oder Modbus aus, prüfe Register 4108
   von Hand am Regler.

Diese Schnittstelle bietet keine Garantie für Netzkonformität oder physische
Durchsetzung. Wer den Steuerschlüssel auf dem erlaubten Host hat, kann durch
die Begrenzung den Verdichter zum Stillstand bringen — schütze den Schlüssel
entsprechend.

---

## Grenzen und offene Fragen

- **Vertragliche Eignung ist unbelegt.** Ob der EVU-Sperreingang, das
  EVU-Sperrzeitprogramm oder Register 4108 eine vertragliche
  Laststeuerverpflichtung (etwa § 14a EnWG) erfüllen, ist für jede
  Navigator-Familie unbelegt. Die [Entitäten-Seite](Entities#leistungsgrenzen)
  sagt dasselbe für die Leistungsbegrenzungsregister: nicht für rechtliche
  oder vertragliche Laststeuerung einsetzen, solange das Verhalten nicht für
  die exakte Hardware und Firmware verifiziert ist.
- **Eine niedrige Grenze stoppt den Verdichter.** Der
  [Feldtest zu Register 4108 und Fachmannzugriff](Findings-and-Documentation)
  (Navigator 10, vom Besitzer autorisiert, 25.12.2026) schrieb während des
  Heizbetriebs eine Grenze von 1,0 kW: Der Verdichter stoppte innerhalb von
  Sekunden trotz Heizbedarf, ein separates Messgerät fiel von 1366 W auf 71 W,
  und nach dem Zurücksetzen auf das ursprüngliche −1 kW startete der
  Verdichter nach etwa elf Minuten automatisch wieder. Mindestlauf- und
  Mindeststillstandzeiten lagen in dem Test bei je 10 Minuten. Ein verzögerter
  Neustart nach einer niedrigen Grenze ist Verhaltensweise des Reglers, keine
  Störung.
- **Die Abdeckung ist schmal.** Der Feldtest konnte kein elektrisches Minimum
  des Verdichters belegen; der zweite Wärmeerzeuger war aus, seine
  EVU-Sperroption deaktiviert, und Dauerbetrieb bei 1 kW sowie die
  Ende-zu-Ende-EEBUS-LPC-Steuerung bleiben unbelegt. Ein unabhängig
  geregelter externer Heizstab liegt vollständig außerhalb der Grenze.
- **Nichts davon ersetzt Vorgaben.** Die technischen Anschlussbedingungen des
  Netzbetreibers und die Konfiguration des Fachbetriebs entscheiden, was die
  Anlage tun muss; diese Integration dokumentiert, was Regler und Integration
  beobachten und (experimentell) schreiben können.

---

## Garantieren, dass Home Assistant nie schreibt

Die Option **Anlagenschreibschutz** macht den reinen Beobachtungsmodus
ausdrücklich: Ist sie eingeschaltet, lehnt diese Integration jeden
Schreibzugriff auf die Wärmepumpe ab — Steuer-Entitäten, Dienste, die
Regler-Uhrzeit und alle automatischen Weitergaben. Messwerte, berechnete
Sensoren, der Advisor und der KNX-Bus-Dienst bleiben unverändert. Änderungen,
die die Integration früher gestartet hat (eine laufende Warmwasser-Aufladung,
eine verleaste Leistungsgrenze, ein von einem Komfortzeitfenster angehobener
Raum-Sollwert), können weiterhin beendet werden, denn ihr
Beenden stellt den früheren Zustand wieder her. Der Diagnose-Binärsensor
[`write_protection_active`](Entities#verbindungsstatus) zeigt den Zustand.

Das genaue Verhalten und den zum Anwenden nötigen Neustart des Eintrags
beschreibt [Konfiguration → Anlagenschreibschutz](Configuration#anlagenschreibschutz).

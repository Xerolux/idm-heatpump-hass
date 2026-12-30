<p align="center"><a href="README.md">English</a> · <strong>Deutsch</strong> · <a href="README_es.md">Español</a> · <a href="README_it.md">Italiano</a> · <a href="README_ro.md">Română</a> · <a href="README_cs.md">Čeština</a> · <a href="README_pl.md">Polski</a></p>

<div align="center">
  <a href="https://xerolux.github.io/idm-heatpump-hass/">
    <img src="https://raw.githubusercontent.com/Xerolux/idm-heatpump-hass/main/docs/images/idm-home-assistant-hero.png" alt="IDM Heatpump Integration: lokales Modbus TCP, lokale Navigator-Daten und optionales KNX" width="700">
  </a>
  <h1>IDM Heatpump für Home Assistant</h1>
  <p><strong>Deine IDM Navigator Wärmepumpe lokal über Modbus TCP überwachen und steuern — ganz ohne Cloud-Abhängigkeit.</strong></p>
  <p>
    <a href="https://xerolux.github.io/idm-heatpump-hass/"><strong>Website</strong></a> ·
    <a href="https://xerolux.github.io/idm-heatpump-hass/docs/de/"><strong>Dokumentation</strong></a> ·
    <a href="https://github.com/Xerolux/idm-heatpump-hass/releases/latest"><strong>Download</strong></a> ·
    <a href="https://github.com/Xerolux/idm-heatpump-hass/discussions"><strong>Community</strong></a>
  </p>
</div>

<p align="center">
  <a href="https://github.com/Xerolux/idm-heatpump-hass/releases"><img src="https://img.shields.io/github/release/Xerolux/idm-heatpump-hass.svg?style=for-the-badge" alt="Aktuelles Release"></a>
  <a href="https://github.com/Xerolux/idm-heatpump-hass/releases"><img src="https://img.shields.io/github/downloads/Xerolux/idm-heatpump-hass/latest/total.svg?style=for-the-badge" alt="Downloads"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=idm_heatpump"><img src="https://img.shields.io/badge/Home%20Assistant-Installieren-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white" alt="In Home Assistant hinzufügen"></a>
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Default-blue.svg?style=for-the-badge" alt="Benutzerdefinierte HACS-Integration"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Xerolux/idm-heatpump-hass.svg?style=for-the-badge" alt="MIT-Lizenz"></a>
</p>

<p align="center">
  <a href="https://github.com/Xerolux/idm-heatpump-hass/stargazers"><img src="https://img.shields.io/github/stars/Xerolux/idm-heatpump-hass?style=for-the-badge&logo=github&logoColor=white&label=Leave%20a%20star&color=f7b52c" alt="Leave a star"></a>
  <a href="https://github.com/sponsors/xerolux"><img src="https://img.shields.io/badge/Sponsor%20on%20GitHub-ea4aaa?logo=githubsponsors&logoColor=white&style=for-the-badge" alt="Sponsor on GitHub"></a>
  <a href="https://www.patreon.com/c/Xerolux"><img src="https://img.shields.io/badge/Join%20on-Patreon-141518?logo=patreon&logoColor=white&style=for-the-badge" alt="Join on Patreon"></a>
  <a href="https://ko-fi.com/xerolux"><img src="https://img.shields.io/badge/Tip%20on-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white&style=for-the-badge" alt="Tip on Ko-fi"></a>
  <a href="https://www.buymeacoffee.com/xerolux"><img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-ffdd00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge" alt="Buy Me A Coffee"></a>
  <a href="https://paypal.me/xerolux"><img src="https://img.shields.io/badge/PayPal-xerolux-0070ba?logo=paypal&logoColor=white&style=for-the-badge" alt="PayPal"></a>
  <a href="https://ts.la/sebastian564489"><img src="https://img.shields.io/badge/Tesla-Referral-cc0000?logo=tesla&logoColor=white&style=for-the-badge" alt="Tesla referral"></a>
</p>

> [!IMPORTANT]
> **Erfordert Home Assistant 2026.11 oder neuer.** Seit v0.25.0 baut die Integration auf den 2026.11-Plattform-APIs auf, und die Mindestversion wird bei der Installation erzwungen. Du nutzt noch Home Assistant 2026.8–2026.10? Die letzte kompatible Vorabversion ist [`v0.24.0-b2`](https://github.com/Xerolux/idm-heatpump-hass/releases/tag/v0.24.0-b2), das die Linie 2026.8–2026.10 unterstützt.

> [!TIP]
> Neu hier? Beginne mit der **[Installationsanleitung][wiki-install]** oder öffne die **[durchsuchbare Dokumentation][wiki]**.

## Welche Verbindung passt zu meinem Navigator?

| Regler | Verbindung und Funktionen |
| --- | --- |
| Navigator 1.0 / 1.7 | Modbus TCP mit eigener Registerbelegung und kurzzeitigen Schaltbefehlen über Coils. Die verfügbaren Einstellungen hängen von der Firmware ab. |
| Navigator 2.0 | Steuerung über Modbus TCP. Mit lokaler PIN lassen sich über HTTP zusätzlich Vorlauf- und Warmwassersollwerte sowie die Normal- und Eco-Sollwerte für Heizkreis A auslesen, sofern der Regler sie bereitstellt. |
| Navigator 10 | Modbus TCP für den vollen Funktionsumfang. Der lokale WebSocket ergänzt Verlauf und Diagnose. Im reinen Webbetrieb lassen sich je nach Anlage unter anderem Betriebsart, Warmwassertemperatur und Heizkreise einstellen. |
| Pro-Zonenregelung | Das erkannte Webprotokoll steht in der Diagnose. Die Zonenmodule allein geben keinen eindeutigen Aufschluss über die Reglergeneration. |

Zur Auswahl stehen `modbus_only`, `modbus_web`, `web_only` und `auto`. Mit gültiger lokaler PIN kann `auto` bei einem Modbus-Ausfall auf den Webzugriff wechseln. Im reinen Webbetrieb entfallen direkte Registerzugriffe und der einmalige Warmwasser-Boost.

**Versionshinweis.** [0.44.1](https://github.com/Xerolux/idm-heatpump-hass/releases/tag/v0.44.1) korrigiert die Modellauswahl, den KNX-Link und den Hinweis zum reinen Webbetrieb. Um bestehende Kalender wieder einzublenden, aktiviere unter **Konfigurieren → Anlage & Sicherheit** sowohl die Zeitprogramme des Reglers als auch die Zeitprogramm-Kalender. Die Stufensensoren funktionieren auch bei ausgeschalteten Kalendern.

**[Video und bebilderte Anleitung](https://xerolux.github.io/idm-heatpump-hass/docs/de/configuration-walkthrough/)** · 1:48 Minuten mit deutschem Kommentar und 44 Screenshots zu Einrichtung, Optionen und Diagnose.

**[iDM Predictive Advisor · Beobachten und Simulieren](docs/wiki/de/Configuration.md#idm-predictive-advisor)** · Seit 0.41.0 ein **frühes Experiment zur Beobachtung**. Standardmäßig aus. Updates behalten die bisherige Auswahl bei. Die Prognose kann falsch liegen. Es gibt keinen automatischen Wechsel zur Steuerung. Sollwerte, Register 4108 und Heizpläne bleiben unberührt. Andere Automationen laufen unabhängig weiter. Beobachten bleibt beim Update aktiv, falls bereits gewählt. Simulieren ergänzt rein virtuelle Entscheidungen, Tages- und Wochenberichte sowie einen Prognosevergleich. Automatik ist gesperrt.

Die Desktopansicht zeigt **Beispieldaten**. Der Advisor berechnet, wie sich PV-Überschuss für Warmwasser nutzen ließe. Er schaltet die Wärmepumpe nicht ein.

[![iDM Predictive Advisor · Simulieren am Desktop](docs/images/advisor-de-overview.png)](https://xerolux.github.io/idm-heatpump-hass/docs/de/predictive-advisor/#screenshots)

[Alle acht Screenshots](https://xerolux.github.io/idm-heatpump-hass/docs/de/predictive-advisor/#screenshots) · [Beobachten am Handy](docs/images/advisor-de-mobile.png) · [Ausblick für einen, drei oder sieben Tage](docs/images/advisor-de-forecast.png) · [SG Ready und EEBUS im Verlauf](docs/images/advisor-de-grid.png)

**0.41.1 · Bridge 0.0.6** – [Experimentelle EEBUS-Schnittstelle](docs/wiki/de/Configuration.md#experimentelle-lokale-bridge-schnittstelle) · Lesen und Leistungsgrenze 4108 sind getrennt und standardmäßig aus. Der Steuerschlüssel kann den Verdichter stoppen.

[Lokaler Fachmannzugang und Abmeldung](docs/wiki/de/Local-Web-Interface.md) · [Fachmannebene im Navigator 10](docs/wiki/de/Navigator-Technician-Reference.md) · [Leistungslimit 4108 im Hardwaretest](docs/wiki/de/Findings-and-Documentation.md). Ein niedriges Limit kann den Verdichter stoppen. Die Integration benötigt keinen Fachmanncode.

[EEBUS 0.0.1 im Labor](docs/wiki/de/Smart-Energy-and-Comfort.md) · Eigenständige Linux-Vorabversion für ITPCM und simulierte LPC-Limits. Die Bridge kann Messwerte lesen und schaltet keine reale Wärmepumpe.

## ⚡ Schnellstart

**1. Installation – Marketplace oder HACS (erfordert Home Assistant 2026.11+)**

Die Integration steht im HACS-Standardkatalog. Suche direkt nach **IDM Heatpump**.

<a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration" target="_blank" rel="noopener noreferrer"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open your Home Assistant instance and open this repository in the Marketplace (HA 2026.11+)." /></a>
<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration" target="_blank" rel="noopener noreferrer"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store (HACS alternative)." /></a>

```
Marketplace:  Einstellungen → Marketplace → „IDM Heatpump" suchen → Herunterladen
HACS:         HACS → Integrationen → „IDM Heatpump" suchen → Herunterladen
→ HA neu starten
```

**2. Modbus TCP an der IDM-Wärmepumpe aktivieren – für den vollen Betrieb zwingend erforderlich**

Öffne an der IDM-Navigatorregelung:

```text
Gebäudeleittechnik
→ Modbus TCP
→ Ein / Aktiv
```

Verbinde den Navigator anschließend mit dem lokalen Netzwerk, notiere seine
IP-Adresse und verwende normalerweise **Port 502** sowie **Slave-/Unit-ID 1**.
Je nach Navigator-Generation, Softwarestand und Berechtigungsstufe kann die
Bezeichnung abweichen oder der Menüpunkt nur in der Fachmann-/Serviceebene
sichtbar sein. Fehlt der Punkt oder ist er gesperrt, muss dein Heizungsbauer
oder der iDM-Service Modbus TCP freischalten.

Gemeint ist die Modbus-TCP-Einstellung der **Wärmepumpe/Navigatorregelung**,
nicht eine ähnlich benannte Einstellung am PV-Wechselrichter. Siehe die
[ausführliche Aktivierungsanleitung][wiki-install-modbus] und die
[offizielle technische iDM-Unterlage][idm-modbus-source].

**3. Integration einrichten**
```
Einstellungen → Geräte & Dienste → Integration hinzufügen → "IDM Heatpump"
Wärmepumpen-IP, Port 502 und Slave-ID 1 eingeben → Heizkreise & Zonen konfigurieren → Fertig!
```

Falls die Einrichtung fehlschlägt, erklärt der Flow, ob der Hostname ungültig
ist, die TCP-Verbindung abgelehnt wurde (häufig ist Modbus TCP deaktiviert),
ein Timeout auftrat oder die Steuerung unter der gewählten Slave-ID nicht
antwortet. Mit lokaler PIN ist ein Ausweichen auf den Webzugriff möglich. Welche Bedienelemente verfügbar sind, hängt vom erkannten Protokoll ab.

Später kannst du unter **Einstellungen → Geräte & Dienste → IDM Heatpump →
Neu konfigurieren → Aktuelle Verbindung testen** jederzeit einen sicheren
Modbus- und optionalen Webtest wiederholen.

Schreibbare Bedienelemente stehen als `number`-, `select`- und `switch`-Entitäten
bereit und lassen sich auch unter **Automatisierungen → Aktion hinzufügen**
auswählen. Für die Diagnose auf Registerebene lässt sich der **GLT-Monitor** des
Navigators mit den Diagnosedaten der Integration vergleichen, ohne Testwerte zu
schreiben.

**4. Messwerte prüfen.** Vergleiche Außentemperatur und Betriebsart mit dem Navigator, bevor du Automationen aktivierst.

> Detaillierte Anleitung → **[Installation & Setup][wiki-install]**

---

## Experimenteller KI-Anlagenberater (nur lesend)

Optional und separat zu aktivieren – dein lokaler Anlagen-Analyst. Tages-, Wochen-, Zustands- und Effizienzberichte entstehen standardmäßig direkt aus Messwerten: **ohne Modellaufruf, API-Schlüssel oder Inferenzkosten**. Jeder erzeugte Bericht trägt außerdem eine einzeilige Zusammenfassung, die Änderungen gegenüber dem vorherigen Bericht und sechs deterministische Anlagen-Einblicke am Berichts-Sensor. Fehlende Daten, beobachtete Energiemengen und Abdeckung, einzelne Zustandsprüfungen, Vorfenster-Vergleiche und gelernte Vergleichswerte werden ausdrücklich unterschieden, und der Lernstatus zeigt seinen eigenen Fortschritt an. Eigenes KI-Untergerät (`iDM KI-Anlagenberater`), neustartsicherer Zeitplan, vier gespeicherte Berichte, Dashboard-Export und Speichergrenze von 5–200 MiB (Standard 20 MiB) bleiben verfügbar. Modell, Recorder und Backups zählen separat.

<p align="center">
  <img src="docs/images/ai-adviser-overview.svg" alt="KI-Anlagenberater im Überblick: lokale Historie, Lernen, Messwertberichte als Standard, optionale Modellerklärungen nach ausdrücklicher Freigabe" width="860">
</p>

KI-Schwerpunkte benötigen eine zusätzliche ausdrückliche Freigabe. Das Modell priorisiert feste Themen; die Integration schreibt den Bericht aus Messwerten. Dafür kann eine bestehende **Home-Assistant-KI-Task** verwendet werden. Lokales Ollama sowie direkte OpenAI-/Z.ai-Anbindungen bleiben wählbar. Cloud-/Task-Datenübertragung benötigt eine weitere Freigabe und ist pro UTC-Tag begrenzt (Standard 2, einstellbar 1–24). Lernen bleibt lokal. Kein Modus erhält Anlagensteuerung oder Sprachfreigaben.

<p align="center">
  <img src="docs/images/ai-adviser-report-example.svg" alt="Beispiel eines deutschen Messwertberichts: Fenster, Abdeckung, beobachtete Energie, COP, Zustandsprüfungen, Lernfortschritt" width="560">
</p>

[Einrichtung, Berichtsmodi, Datenschutz, Dashboard und Grenzen](docs/wiki/Experimental-AI-Adviser.md).

## Hilfe zur Einrichtung

Dieses Projekt verbindet **IDM Navigator 1.0/1.7, Navigator 2.0, Navigator 10 und Navigator Pro Wärmepumpen** lokal mit **Home Assistant** über **Modbus TCP**. Du kannst Temperaturen, Heizkreise, Warmwasser, PV-Überschuss, Energie, Diagnosen und optionale KNX-Funktionen überwachen und steuern – ohne IDM-Cloud.

Zur Installation geht es direkt zur [Installationsanleitung][wiki-install]. Für eigene Python-Anwendungen und den Registerzugriff steht die [IDM Heatpump API](https://github.com/Xerolux/idm-heatpump-api) zur Verfügung.

**Häufige Fragen:** [Modbus TCP aktivieren][wiki-install-modbus] · [Unterstützte Navigator-Modelle][wiki-config] · [Verbindungsprobleme beheben][wiki-trouble]

### Optionales Funktionsprofil

Im Config Flow stehen **iDM Smart Energy & Comfort** und **Vanilla** zur
Auswahl. Smart ergänzt lokale COP-, Taktungs- und Kurzzyklusanalysen sowie die
sichere Warmwasser-Boost-Steuerung. Vanilla stellt nur die grundlegenden IDM-
Entitäten bereit. Die Weitergabe von PV, Batterie und externen Raumsensoren
bleibt separat konfigurierbar. Details stehen im [Leitfaden zu Smart Energy &
Comfort][wiki-smart].


---

## 🚌 Experimentell · KNX ohne das IDM-Gateway-Modul

IDM verkauft die KNX-Anbindung des Navigators als **Weinzierl KNX IP BAOS 774**
Modul. Die optionale **[KNX-Bridge][wiki-knx]** macht dieses Modul überflüssig:
Sie bildet die Wärmepumpe mit **denselben Kommunikationsobjekten, Objektnummern
und Datenpunkttypen** auf dem Bus ab wie IDMs eigenes ETS-Beispielprojekt und
schreibt Befehle vom Bus zurück in den Regler.

Sie bringt keinen eigenen KNX-Stack mit, sondern nutzt die vorhandene
**[KNX-Integration von Home Assistant](https://www.home-assistant.io/integrations/knx/)** —
Tunneling, Routing und **KNX Secure** kommen von dort.

| | |
|---|---|
| **Objekte** | 654 IDM-Kommunikationsobjekte, abgebildet auf die Modbus-Register des Navigators |
| **Richtung** | Lesende Objekte werden gesendet; die von IDM als schreibbar geführten nehmen zusätzlich Befehle an |
| **Gruppenadressen** | Eine Basisadresse, je Objekt `Basis + Objektnummer` — der gesamte Katalog passt in eine Hauptgruppe |
| **ETS** | `idm_heatpump.export_knx_group_addresses` liefert die vollständige Tabelle für den eigenen Regler |
| **Voraussetzung** | Die KNX-Integration von Home Assistant, eingerichtet und verbunden |

> [!WARNING]
> **Experimentell.** Das automatisierte Verhalten ist durch Tests abgesichert;
> Einrichtung und Neuladen wurden mit einer aktiven KNX-Integration in Home
> Assistant im reinen Empfangsmodus geprüft. Echte Gruppenadress-Telegramme und
> die Buslast benötigen weiterhin eine Anlage mit ETS-Zugang.

Aktivierung unter **Einstellungen → Geräte & Dienste → IDM Heatpump →
Konfigurieren → KNX-Bridge**. Alle Details: **[KNX-Bridge-Dokumentation][wiki-knx]** · [English](https://xerolux.github.io/idm-heatpump-hass/docs/knx-bridge/).

---

## 🌟 Features

| Kategorie | Was ist enthalten |
|-----------|-------------------|
| **🌡️ System-Überwachung** | Vorlauf, Rücklauf, Warmwasser, Außentemperatur, Druck, Durchfluss |
| **🔧 Heizkreise A–G** | Bis zu 7 Heizkreise mit individueller Sollwert- und Modussteuerung |
| **🌡️ Differenzregelung** | Manuelle Auswahl je Kreis: Speicher- und Referenztemperatur, vorzeichenbehaftete Temperaturdifferenz und Betriebsstatus; normale Heizungsregler werden ausgeblendet. [Einrichtung und Grenzen](docs/wiki/de/Configuration.md#differenztemperaturgeregelte-heizkreise) |
| **🏠 Zonen-Module** | Bis zu 10 Zonen mit bis zu 8 konfigurierbaren Räumen je Zone (Raumthermostat-Funktion); beim aktuellen Navigator 10 sind 6 Räume der Standard. |
| **🌡️ Raumtemperatur-Weitergabe** | Optionale Weitergabe von Home-Assistant-Temperatursensoren an die externen IDM-Raumtemperaturregister pro Heizkreis |
| **💧 Warmwasser** | Warmwasser-Sollwert und Prioritätssteuerung |
| **☀️ Solar & PV** | Solare Warmwasserbereitung, PV-Überschussnutzung |
| **⚡ Energiemonitoring** | Wärmemenge, Laufzeiten, Energiezähler |
| **📊 Smart Energy & Comfort** *(Opt-in)* | Persistente Strom-/Wärmemengen, Tages- & Monatsstatistik, COP, geschätzte Kosten, CO₂, PV-Eigenverbrauch; lesender Health Monitor mit 8 Diagnoseprüfungen; Heizkurven- und Wetter-Vorheizempfehlung; optionale Komfort-Zeitpläne (16 Fenster) und fail-closed PV-Überschuss-Warmwasserboost – beide schreibenden Funktionen erfordern ausdrückliche Bestätigung. [Details][wiki-smart] |
| **🧭 Predictive Advisor** *(nur lesend, mit Smart aktiv)* | Erklärt, warum die Wärmepumpe läuft, erkennt Anomalien gegen die eigenen Baselines deiner Anlage, bewertet Zustand und Effizienz, lernt eine COP-Karte und ein Gebäudemodell, empfiehlt Heizkurven-Schritte und Warmwasser-Fenster aus PV-/Preisprognosen und verbindet alles zu einem 24-Stunden-Plan. Funktioniert vollständig lokal und deterministisch – ohne KI, Cloud oder LLM. Verändert niemals Einstellungen. [Details][wiki-advisor] |
| **🤖 KI-Anlagenberater** *(Opt-in, nur lesend)* | Tages-/Wochen-/Zustands-/Effizienzberichte aus Messwerten mit visuellem Abdeckungsbalken & Status-Badges; eigenes KI-Gerät, vier Berichts-Buttons, Dashboard-Export, neustartsicherer Zeitplan; optionale KI-Schwerpunkte über 8 faktenvalidierte Themen (lokales Ollama, HA AI Task, OpenAI oder Z.ai); lokales statistisches Lernen mit COP-Z-Score-Einordnung & Ready-Bin-Übersicht. [Details][wiki-ai] |
| **❄️ Kaskade & Bivalenz** | Mehrfach-Wärmepumpen-Steuerung, Heizstab-Integration |
| **📡 GLT Fernwartung** | GLT-Temperaturanforderungen (zyklisches Schreiben) |
| **🛡️ Fehlermanagement** | Fehlererkennung, lesbare interne Meldungen, Fehlerquittierung, Diagnosedaten-Export |
| **🧭 Geführte Einrichtungsdiagnose** | Unterscheidet unbekannte Hosts, abgelehntes/deaktiviertes Modbus TCP, Timeouts, Netzwerkfehler, falsche Slave-ID, falsche Web-PIN und nicht erreichbare Weboberfläche |
| **🌱 Live-Anlagenerkennung** | Nach dem Verbindungstest liest der Einrichtungsassistent die Anlagenkonfiguration nur-lesend vom Regler (Modell, aktive Heizkreise, Zonenmodule, Kaskade) und befüllt damit jedes Einrichtungsprofil |
| **🔍 Netzwerkscan & DHCP-Discovery** | Automatische DHCP-Erkennung (`idm*`, `navigator*`) plus manueller LAN-Subnetzscan (Port 502, keine Modbus-Daten) — erkannte Hosts füllen das Verbindungsformular vor |
| **Automationen** | [Blueprints ansehen](blueprints/automation/idm_heatpump/). Zehn Vorlagen, unter anderem COP-Warnung, Abtaumeldung und Wartungserinnerung. |
| **Sprachen** | Deutsch, Englisch, Französisch, Niederländisch, Italienisch, Polnisch, Tschechisch, Spanisch und Rumänisch. |
| **Assist und Dashboard** | Lokale Fragen in neun Sprachen. `generate_dashboard` erstellt ein Dashboard. Siehe auch [Heatpump Flow Card](https://github.com/Xerolux/heatpump-flow-card). |
| **Anlagenbericht** | `idm_heatpump.generate_plant_report` fasst erfasste Energie- und Betriebsdaten zusammen. Der Zustandswert (0–100) zeigt die wichtigsten Auffälligkeiten in seinen Attributen. |
| **Modbus TCP** | Nutzt nach Möglichkeit die gemeinsame Verbindung von Home Assistant und weicht bei Bedarf auf eine eigene Verbindung aus. |
| **🧪 Schreibgeschützter Verbindungstest** | Das Rekonfigurationsmenü testet die gespeicherte Modbus- und optionale Webverbindung, ohne Einstellungen zu ändern oder Register zu schreiben |
| **📦 Laufzeitversionen** | Diagnose-Sensor und Export zeigen Integration, `idm-heatpump-api`, `modbus-connection` und `tmodbus` |
| **🚌 KNX-Bridge** *(experimentell)* | Optional: stellt die IDM-KNX-Kommunikationsobjekte über die KNX-Integration von Home Assistant bereit (inkl. KNX Secure), mit Laufzeit-Diagnostik, Diagnose-Button und Service `idm_heatpump.resend_knx_values` — ersetzt das Weinzierl-BAOS-Gateway-Modul. [Details][wiki-knx] |
| **🔒 Sicherheit** | 100% lokal, Modbus TCP, EEPROM-Schutz, EEPROM-sensitive Register |

---

## 📖 Dokumentation

Die vollständige, durchsuchbare Dokumentation findest du auf der **[Projektwebsite][wiki]**:

| Bereich | Seiten |
|---------|--------|
| 🚀 **Erste Schritte** | [Installation & Setup][wiki-install] · [Konfiguration][wiki-config] |
| 📊 **Entities** | [Alle Entities][wiki-entities] · [Sensoren][wiki-sensors] · [Schalter][wiki-switches] · [Selects][wiki-selects] · [Numbers][wiki-numbers] |
| ⚙️ **Automatisierung** | [Services Referenz][wiki-services] |
| 🔧 **Betrieb** | [Troubleshooting][wiki-trouble] · [Modbus-Register][wiki-registers] · [Stabilität & Release-Reife][wiki-stability] |
| 👩‍💻 **Entwicklung** | [Contributing][wiki-contributing] · [Changelog][wiki-changelog] |

Maintainer sollten vor einem stabilen Release den
**[Release-Smoke-Test](docs/RELEASE_SMOKE_TEST.md)** ausführen.

---

## 🔑 Voraussetzungen

- Home Assistant **2026.11.0+** (mit eingebautem Marketplace; [HACS](https://hacs.xyz/docs/setup/download) funktioniert als Alternative)
- Unterstützter Navigator im lokalen Netzwerk. Für den vollen Funktionsumfang Modbus TCP aktivieren (Standardport 502).
- Lokale Netzwerk-PIN für Webdaten, Web-Fallback und unterstützte WebSocket-Steuerungen
- Python 3.14+ (wird von Home Assistant bereitgestellt)
- `modbus-connection>=4.12.7` · `tmodbus[async-serial]>=1.1.0` (direkter Modbus-Socket)
- `idm-heatpump-api[web]==2.29.1` (Gerätelogik: Registermetadaten, Batching, Decoding, Modellerkennung, Schreibschutz)

---

## 📋 Unterstützte Plattformen

| Plattform | Entities | Beschreibung |
|-----------|----------|--------------|
| **Sensor** | modellabhängig | Temperaturen, Drücke, Durchflüsse, Energie, PV, Solar, Kaskade, Booster, Laufzeitversionen und Diagnose |
| **Binary Sensor** | modellabhängig | Störungsmeldungen, Verdichterstatus, Heiz-/Kühl-/Warmwasseranforderung, Web-Status |
| **Number** | modellabhängig | Sollwerte, Temperaturen, Grenzwerte, GLT-Parameter, Leistungsgrenzen (schreibbar) |
| **Select** | modellabhängig | Systembetriebsart, Heizkreis-Betriebsarten, Solarmodus, ISC-Modus |
| **Switch** | modellabhängig | Externe Heiz-/Kühl-/Warmwasseranforderung, einmalige Warmwasserladung |
| **Climate** | pro Heizkreis + Zonenraum | Heiz-/Kühlmodus und Zieltemperatur für Heizkreise A–G und Zonenmodule-Räume |
| **Water Heater** | 1 | Warmwasser-Solltemperatur mit aktueller Ist-Temperatur (sofern DHW-Register verfügbar) |
| **Button** | je nach Funktion | Fehlerquittierung, Warmwasser-Boost, KNX-Werte erneut senden und KI-Berichte abrufen |
| **Conversation** | lokal | Assist-Agent für Fragen zur Anlage |

<details>
<summary><strong>🏗️ Architektur & technische Details</strong></summary>

### Architektur

```
Home Assistant
    │
    ├── IdmCoordinator (DataUpdateCoordinator, konfigurierbares Polling)
    │       │
    │       ├── IdmModbusConnectionClient (Gerätelogik aus idm-heatpump-api)
    │       │       │
    │       │       └── modbus-connection + tmodbus
    │       │               │
    │       │               └── IDM Navigator 1.0 / 1.7 / 2.0 / 10 / Pro (Modbus TCP, Port 502, Slave-ID 1)
    │       │                       FC 04: Read Input Registers
    │       │                       FC 03: Read Holding Registers
    │       │                       FC 16: Write Multiple Registers
    │       │                       FC 01 / 05: Navigator 1.x coils
    │       │
    │       ├── Lokale Web-Daten und unterstützte Web-Steuerungen (PIN)
    │       │
    │       ├── Optionaler RoomTempForwarder (HA-Sensoren -> externe Raumtemperaturregister)
    │       │
    │       ├── Optionale KnxBridge (IDM-Kommunikationsobjekte über die KNX-Integration von Home Assistant)
    │       │
    │       └── Entities (sensor, binary_sensor, number, select, switch, climate, water_heater, button, conversation)
    │
    ├── Services (set_system_mode, acknowledge_errors, write_register, set_external_climate,
    │             set_external_power, start_dhw_boost, cancel_dhw_boost,
    │             export_knx_group_addresses)
    │
    └── Diagnostics (JSON-Export über die HA-Oberfläche)
```

### Technische Details

- **Dynamische Entitäten** passend zu erkanntem Modell, aktivierten Heizkreisen, Zonen und optionalen Fähigkeiten
- **Batch-Lesung**: nur exakt benachbarte, nicht überlappende Registerbereiche werden gruppiert, maximal 40 Modbus-Wörter pro Anfrage
- **Werte-Sicherheit**: deklarierte Nicht-verfügbar-Sentinels gelten als unbenutzt; unplausible Batch-Werte werden einzeln geprüft und für die laufende Client-Sitzung aus Batches ausgeschlossen
- **Datentypen**: FLOAT (IEEE 754, zwei Register), UCHAR, INT8, INT16, UINT16, BOOL, BITFLAG
- **EEPROM-Schutz** begrenzt wiederholte Schreibzugriffe auf empfindliche Einstellungen.
- **Direkter lokaler Transport**: FC03-/FC04-Lesezugriffe und FC16-Schreibzugriffe laufen über die HA-kompatiblen Anforderungen `modbus-connection>=4.12.7` und `tmodbus[async-serial]>=1.1.0`; `4.12.7` ist die Version der Verbindungsbibliothek, nicht die IDM-Integrationsversion
- **API-Grenze**: `idm-heatpump-api[web]==2.29.1` liefert Registermetadaten, Batching, Encoding/Decoding, Modellerkennung und Schreibschutz.
- **Auto-Recovery**: Retry-/Backoff-Strategie der API plus bedarfsgesteuerter Reconnect der tmodbus-Verbindung
- **Bibliotheksbasiert**: Alle Registerdefinitionen stammen aus [`idm-heatpump-api`](https://github.com/Xerolux/idm-heatpump-api) und bleiben so über alle Werkzeuge hinweg konsistent
- **Navigator-10-Unterstützung**: Trennwärmetauscher-Sensoren, Durchflussüberwachung (Sieb-Erkennung), Grundwassertemperaturen, Booster-A/B-Diagnose
- **Optionale KNX-Bridge**: stellt die 654 IDM-Kommunikationsobjekte über die KNX-Integration von Home Assistant bereit, Tunneling, Routing und KNX Secure kommen von dort; experimentell und standardmäßig deaktiviert
- **Webprotokoll** wird lokal erkannt. HTTP und WebSocket bieten unterschiedliche Funktionen. Verfügbare Modbus-Werte haben Vorrang.
- **Raumtemperatur-Weitergabe**: standardmäßig deaktiviert; kann ausgewählte Home-Assistant-Temperatursensoren pro Heizkreis an die externen IDM-Raumtemperaturregister weitergeben, mit 300 Sekunden Standardintervall, sofortiger Weitergabe bei Zustandsänderung, 0,2 °C Standardtoleranz und Bereichsprüfung
- **Lesbare Diagnose**: der Sensor `internal_message` zeigt Klartext und liefert zusätzlich die Attribute `message_code` und `message_text` statt nur einer nackten Nummer
- **Verständliche Verbindungsdiagnose**: Setup, Reconfigure, Logs und Reparaturmeldungen unterscheiden DNS-/Hostnamefehler, abgelehnte TCP-Verbindungen, Timeouts, nicht erreichbare Endpunkte, fehlende Modbus-Antworten, falsche Web-PINs und Webfehler
- **Eingebautes Testmenü**: „Neu konfigurieren“ bietet einen zerstörungsfreien Verbindungstest über ein bekanntes IDM-Modbus-Register, gezielte DNS-/TCP-Fehlerklassifizierung und – falls eingerichtet – die lokale Navigator-Webanmeldung
- **Sichtbarer Laufzeit-Stack**: Der Diagnose-Sensor `IDM-Heatpump-API-Version` zeigt die installierte API-Version und führt Integrations-, `modbus-connection`- und `tmodbus`-Version als Attribute; dieselben Angaben stehen im Diagnoseexport und im Startlog
- **Verbindungsdiagnose** zeigt mit `supports_shared_connection`, ob der Transport die gemeinsame Nutzung unterstützt.
- **Tests** prüfen den Start unter Home Assistant und die API-Kompatibilität. Welche Entitäten erscheinen, hängt von Ausstattung und Firmware ab.
- **PV-/GLT-Korrektheit**: Float-Eingaben nutzen die IDM-Wortreihenfolge, der Batterie-SOC ist ein einzelner vorzeichenbehafteter 16-Bit-Prozentwert, und die Dokumentation warnt davor, dasselbe Register von mehreren Energiemanagern schreiben zu lassen
- **Hardware-gestützte Diagnose**: Die Fehlerbehebung erklärt, wie sich Home-Assistant-Werte und Zeitstempel mit dem GLT-Monitor des Navigators vergleichen lassen
- **Private Diagnoseexporte**: Modbus-/Web-Host, Port, Slave-ID und lokale Web-PIN werden redigiert; detaillierte Web-Verbindungsfehler werden auf eine sichere Fehlerkategorie reduziert

</details>

---

## 💝 Unterstützung

Deine Wärmepumpe läuft mit Strom, ich mit Kaffee. ☕ Mit deiner Unterstützung kann ich neue Firmware testen, Fehler beheben und die Anleitungen verbessern.

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor%20on%20GitHub-ea4aaa?logo=githubsponsors&logoColor=white&style=for-the-badge)](https://github.com/sponsors/xerolux)
[![Join on Patreon](https://img.shields.io/badge/Join%20on-Patreon-141518?logo=patreon&logoColor=white&style=for-the-badge)](https://www.patreon.com/c/Xerolux)
[![Tip on Ko-fi](https://img.shields.io/badge/Tip%20on-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-ffdd00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-0070ba?logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-cc0000?logo=tesla&logoColor=white&style=for-the-badge)](https://ts.la/sebastian564489)

- ⭐ Repository auf GitHub sternen
- 🐛 [Bugs melden][issues]
- 📢 Mit anderen Wärmepumpen-Besitzern teilen
- 💬 Fragen stellen und anderen in den [GitHub Discussions][discussions] helfen

---

## 🔥 Über IDM Navigator

Der **IDM Navigator 1.0 / 1.7 / 2.0 / 10 / Pro** von [IDM EnergieSysteme GmbH](https://www.idm-energiesysteme.de/) ist ein modulares Wärmepumpen-Steuerungssystem mit Modbus TCP-Schnittstelle für nahtlose Home Assistant Integration.

- **Offizieller Shop:** [idm-energiesysteme.de](https://www.idm-energiesysteme.de/)
- **Modbus-Dokumentation:** Navigator 2.0 / 10 Modbus TCP Registerbeschreibung

---

## ⚠️ Haftungsausschluss / Disclaimer

Dieses Projekt ist ein **inoffizielles Community-Projekt** und steht in **keiner Verbindung** zu IDM Energiesysteme GmbH.

- Alle Marken, Logos und Produktnamen (z.B. „IDM", „Navigator") sind Eigentum ihrer jeweiligen Inhaber.
- Die verwendeten Logos und Bilder dienen ausschließlich der Identifikation des kompatiblen Geräts und werden nicht kommerziell genutzt.
- Dieses Projekt wird ohne jegliche Garantie bereitgestellt. Die Nutzung erfolgt auf eigene Gefahr — insbesondere beim Schreiben von Modbus-Registern.
- IDM Energiesysteme GmbH hat dieses Projekt weder autorisiert noch unterstützt.

> This project is an **unofficial community integration** and is **not affiliated with, endorsed by, or connected to IDM Energiesysteme GmbH** in any way. All trademarks and product names belong to their respective owners.

---

<div align="center">

**Made with ❤️ for the Home Assistant & Wärmepumpen Community**

[![GitHub][github-shield]][github]

</div>

---

<!-- Documentation Links -->
[paypal]: https://paypal.me/xerolux
[wiki]: https://xerolux.github.io/idm-heatpump-hass/docs/de/
[wiki-install]: https://xerolux.github.io/idm-heatpump-hass/docs/de/installation-and-setup/
[wiki-smart]: https://xerolux.github.io/idm-heatpump-hass/docs/de/smart-energy-and-comfort/
[wiki-advisor]: https://xerolux.github.io/idm-heatpump-hass/docs/de/predictive-advisor/
[wiki-ai]: https://xerolux.github.io/idm-heatpump-hass/docs/de/experimental-ai-adviser/
[wiki-install-modbus]: https://xerolux.github.io/idm-heatpump-hass/docs/de/installation-and-setup/#modbus-tcp-an-der-idm-warmepumpe-aktivieren
[wiki-config]: https://xerolux.github.io/idm-heatpump-hass/docs/de/configuration/
[wiki-entities]: https://xerolux.github.io/idm-heatpump-hass/docs/de/entities/
[wiki-sensors]: https://xerolux.github.io/idm-heatpump-hass/docs/de/entities/#sensoren
[wiki-switches]: https://xerolux.github.io/idm-heatpump-hass/docs/de/entities/#schalter-entitaten
[wiki-selects]: https://xerolux.github.io/idm-heatpump-hass/docs/de/entities/#auswahl-entitaten
[wiki-numbers]: https://xerolux.github.io/idm-heatpump-hass/docs/de/entities/#zahl-entitaten-schreibbar
[wiki-services]: https://xerolux.github.io/idm-heatpump-hass/docs/de/services/
[wiki-knx]: https://xerolux.github.io/idm-heatpump-hass/docs/de/knx-bridge/
[wiki-trouble]: https://xerolux.github.io/idm-heatpump-hass/docs/de/troubleshooting/
[wiki-stability]: https://xerolux.github.io/idm-heatpump-hass/docs/de/stability-and-release-readiness/
[idm-modbus-source]: https://www.idm-energie.at/wp-content/uploads/2021/04/PV_Nutzung_GLT-Smartfox.pdf
[wiki-registers]: https://xerolux.github.io/idm-heatpump-hass/docs/de/modbus-register/
[wiki-contributing]: https://xerolux.github.io/idm-heatpump-hass/docs/de/contributing/
[wiki-changelog]: https://xerolux.github.io/idm-heatpump-hass/docs/de/changelog/
[violet]: https://github.com/Xerolux/violet-hass

<!-- Badge Links -->
[releases-shield]: https://img.shields.io/github/release/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[releases]: https://github.com/Xerolux/idm-heatpump-hass/releases
[downloads-shield]: https://img.shields.io/github/downloads/Xerolux/idm-heatpump-hass/latest/total.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[commits]: https://github.com/Xerolux/idm-heatpump-hass/commits/main
[license-shield]: https://img.shields.io/github/license/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[hainstall]: https://my.home-assistant.io/redirect/config_flow_start/?domain=idm_heatpump
[hainstallbadge]: https://img.shields.io/badge/dynamic/json?style=for-the-badge&logo=home-assistant&logoColor=ccc&label=usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.idm_heatpump.total
[hacs]: https://hacs.xyz
[hacs-badge]: https://img.shields.io/badge/HACS-Default-blue.svg?style=for-the-badge
[github-sponsors]: https://github.com/sponsors/xerolux
[sponsor-badge]: https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue
[kofi]: https://ko-fi.com/xerolux
[kofi-badge]: https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge
[bmac]: https://www.buymeacoffee.com/xerolux
[bmac-badge]: https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge
[discussions]: https://github.com/Xerolux/idm-heatpump-hass/discussions
[github]: https://github.com/Xerolux/idm-heatpump-hass
[github-shield]: https://img.shields.io/badge/GitHub-Xerolux/idm--heatpump--hass-blue?style=for-the-badge&logo=github
[issues]: https://github.com/Xerolux/idm-heatpump-hass/issues

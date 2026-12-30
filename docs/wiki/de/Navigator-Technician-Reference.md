# Fachmannebene im Navigator 10

Die Referenz umfasst **282 Felder in 27 API-Gruppen** mit 221 verschiedenen Kennungen. Vergleiche Schlüssel und Gruppe zusammen. Die verfügbaren Felder hängen von Gerät, Zugriffsrechten und Firmware ab.

## So liest du die Tabellen

- Die Grenzen stammen aus den Menüs dieser Anlage. Sie sind weder Werkseinstellungen noch Empfehlungen. Eine Auswahl kann als Zahlenindex vorliegen. Prüfe die Zuordnung am jeweiligen Regler. Ein Zeitprogramm legt Zeitfenster fest. Eine Freigabe allein belegt keinen laufenden Verbraucher.
- °C bezeichnet eine Temperatur, K eine Temperaturdifferenz. Fehlen zehn Minuten lang 3 K zum Soll, kommen 30 K·min zusammen. Diese Summe beschreibt ein Defizit und ist kein Countdown. Lüfterwerte stehen auf der Reglerskala. Bereiche ohne gesicherte Einheit bleiben ohne Zusatz.
- Ein niedriges [elektrisches Limit in Register 4108](Findings-and-Documentation) kann den Verdichter stoppen. Prüfe bei verzögertem Wiederanlauf Mindeststehzeit und Wärmebedarf. Modulationsprozente lassen sich nicht direkt in elektrische kW umrechnen. EVU-Sperre und Bivalenz haben eigene Einstellungen. Ob das Limit einen Heizstab erfasst, geht daraus nicht hervor. Ein unabhängig geregelter AC•THOR muss separat gemessen werden.
- Die [einmalige API-Abfrage](https://github.com/Xerolux/idm-heatpump-api/wiki/API-Contract#one-shot-local-inspection) liest die [geprüften Felder](https://github.com/Xerolux/idm-heatpump-api/blob/v2.29.0/idm_heatpump/inspection_fields.py) ohne Änderung der Einstellungen. Die Anmeldung kann andere Clients mit freischalten. Folge der [lokalen Abmeldung](Local-Web-Interface) bei Meldung **20005** und prüfe, ob SERVICE verschwindet. Halte Codes, Zeitprogramme und Auszüge privat.

## Allgemeine Einstellungen

`N2_GENERAL_SETTINGS`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Sprache | Sprache | Sprache für Menüs und Meldungen. | `N2_LANGUAGE` |
| Display Abschaltung | 0 … 3600 s | Wartezeit bis zum Abschalten der Anzeige. Die Regelung läuft weiter. | `N2_DISPLAY_TIMEOUT` |
| Urlaubs Modus | Auswahl | Betriebsart während eines eingetragenen Urlaubs. | `N2_HOLIDAY_MODE` |
| Mittelwert Außentemperatur setzen | -25 … 50 °C | Vorgabe zum Überschreiben des Außentemperaturmittels. Vom aktuellen Fühlerwert unterscheiden. | `N2_SET_AVG_OUT_TEMP` |
| Mittelwert Außentemperatur - Zeitintervall | 0,1 … 48 h | Zeitraum für den Mittelwert, den unter anderem die Heizgrenze nutzt. | `N2_AVG_OUT_TEMP_INTERVAL` |
| Außentemperatur über Wettervorhersage | Auswahl | Wählt die aktuelle Temperatur des Wetterdiensts anstelle des Außenfühlers. | `N2_WEATHEROUTTEMP` |
| Log-Frequenz | 1 … 255 | Intervall der Datenaufzeichnung auf SD-Karte und der Übermittlung an myiDM. | `N2_LOGFREQ` |
| Nur Bivalenz | Auswahl | Überlässt Heizung und Warmwasser ausschließlich dem externen Wärmeerzeuger. | `N2_BIVALENTMANUAL` |
| Eingeschränkter Betrieb bei Störung | Auswahl | Bestimmt den reduzierten Betrieb bei einer verriegelnden Störung, etwa mit Eco-Heiztemperatur. | `N2_RESTRICTED_OPERATION` |

## Konfiguration

`N2_CONFIGURATION`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Wärmepumpentype | Auswahl | Gerätevariante, die unter anderem die Einsatzgrenzen vorgibt. | `N2_HEAT_PUMP_TYPE` |
| Kühltype | Auswahl | Art der installierten Kühlung. Ein vorhandenes Kühlmenü allein belegt keine Kühlfunktion. | `N2_COOLING_TYPE` |
| Externe Sollwertvorgabe 0-10V | Auswahl | Kennzeichnet eine externe analoge Sollwertvorgabe über den Spannungseingang. | `N2_EXTERNAL_SETPOINT_0-10V` |
| Invertertype | Auswahl | Typ des Frequenzumrichters für den Verdichter. | `N2_INVERTER_TYPE` |
| Ventilatorhersteller | Auswahl | Ordnet die Ansteuerung dem eingebauten Ventilator zu. | `N2_FAN_MANUFACTURER` |
| Wärmespeicherfühler | Auswahl | Gibt an, ob ein eigener Temperaturfühler für den Heizpuffer vorhanden ist. | `N2_HEATING_BUFFER_SENSOR` |
| Trinkwarmwasserbereitung | Auswahl | Legt fest, mit welchem Speichersystem Trinkwarmwasser bereitet wird. | `N2_DHW_HEATING` |
| Volumen Hygienik | Auswahl | Nennvolumen des Kombispeichers gemäß Geräteauswahl. | `N2_HYGIENIK_VOLUME` |
| Warmwasserfühler oben | Auswahl | Kennzeichnet den zusätzlichen oberen Speicherfühler neben dem unteren. | `N2_HOTWATER_CHARGE_2_SENSORS` |
| Schichttrennplattenfunktion | Auswahl | Berücksichtigt die Trennung von Warmwasser- und Heizbereich im Kombispeicher. | `N2_SEPARATION_PLATE` |
| Warmwasserstation | Auswahl | Typ der angeschlossenen Frischwasserstation. | `N2_HOT_WATER_STATION` |
| Größe Warmwasserstation | Auswahl | Nennzapfleistung der Station. Der aktuelle Durchfluss kann abweichen. | `N2_HWS_SIZE` |
| Warmwasserstation mit Mischventil | Auswahl | Gibt an, ob ein Mischventil das Heizungswasser der Station temperiert. | `N2_HWS_MIXING_VALVE` |
| Zirkulation | Auswahl | Kennzeichnet die vorhandene Trinkwasserzirkulation. | `N2_HW_CIRCULATION` |
| Rücklaufeinschichtung | Auswahl | Berücksichtigt das Zubehör für die temperaturabhängige Rücklaufeinschichtung. | `N2_HWS_R_LAYERING` |
| Kaskadenanlage | Auswahl | Kennzeichnet den Verbund mehrerer Wärmepumpen. | `N2_CASCADE_SYSTEM` |
| Bivalenz 1 | Auswahl | Aufgaben des ersten Zusatzwärmeerzeugers, etwa Heizen und Warmwasser. | `N2_BIVALENCE_1` |
| Ladepumpe M73 für Bivalenz 1 | Auswahl | Ordnet die Ladepumpe M73 auch dem ersten Zusatzwärmeerzeuger zu. | `N2_CHARGE_PUMP_BIVALENCE_1` |
| Bivalenz 2 | Auswahl | Konfiguration einer weiteren Zusatzstufe, falls vorhanden. | `N2_BIVALENCE_2` |
| Trennwärmetauscher | Auswahl | Kennzeichnet die hydraulische Trennung über einen Wärmetauscher. | `N2_FROSTPROTECTION_HEATING_SIDE` |
| Ladepumpenhersteller | Auswahl | Hersteller der eingebauten Ladepumpe für die Pumpenansteuerung. | `N2_CHARGE_PUMP_MANUFACTURER` |
| Ladepumpentyp | Auswahl | Signalart und Kennlinie der Ladepumpenansteuerung, etwa PWM. | `N2_CHARGE_PUMP_TYPE` |
| Wärmemengenzähler | Auswahl | Gibt an, ob die Anlage die abgegebene Wärmemenge erfasst. | `N2_HEAT_METER` |
| Stromzähler | Ja/nein | Schaltet die Stromverbrauchsanzeige in der Statistik frei. Belegt keine funktionierende Zählerverbindung. | `N2_ELECTRIC_METER` |
| Variabler Eingang 1 | Auswahl | Weist dem frei belegbaren Digitaleingang eine Funktion zu, etwa externe Warmwasserladung. | `N2_DIGITAL_INPUT_VARIABLE` |
| Solar Schema | Auswahl | Hydraulisches Schema der Solarthermie. PV-Strom wird separat behandelt. | `N2_SOLAR_SCHEME` |
| Interne Differenztemperaturregelung | Auswahl | Kennzeichnet eine interne Regelung anhand der Temperaturdifferenz zweier Messstellen. | `N2_DTCONTROL` |
| PV Signal | Auswahl | Quelle des PV-Signals, etwa Gebäudeleittechnik oder Smartfox. Die Quelle allein bestätigt keine aktuellen Werte. | `N2_PV_SIGNAL` |
| Kontrollierte Wohnraumlüftung | Auswahl | Typ der eingebundenen Wohnraumlüftung. | `N2_KWL` |
| Wärmepumpe konfiguriert | Auswahl | Kennzeichnet den Konfigurationsstand. Eine Betriebsfreigabe lässt sich daraus allein nicht ableiten. | `N2_HEAT_PUMP_CONFIGURED` |

## Photovoltaik

`N2_PV`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| PV Signal | Auswahl | Quelle des PV-Signals, etwa Gebäudeleittechnik oder Smartfox. Die Quelle allein bestätigt keine aktuellen Werte. | `N2_PV_SIGNAL` |
| Trinkwarmwasserbereitung | Auswahl | Gibt die Warmwasserbereitung mit PV-Überschuss frei. | `N2_DHW_HEATING` |
| Trinkwarmwasser mit E-Heizstab | Auswahl | Erlaubt Zusatzwärme aus dem Heizstab bei PV-Warmwasserbereitung. Kein Nachweis einer aktiven Stufe. | `N2_BIVALENCE_WW` |
| Trinkwarmwassererwärmer Maximaltemperatur | 25 … 67 °C | Obergrenze der Speichererwärmung im PV-Menü. Die Zapftemperatur hat einen eigenen Sollwert. | `N2_DHW_HEATER_MAX_TEMP` |
| Hysterese Trinkwarmwasserbereitung | 2 … 20 K | Abstand zur oberen Temperaturgrenze, ab dem eine erneute PV-Ladung möglich wird. | `N2_PV_HOT_WATER_HYSTERESIS` |
| Wärmespeicher laden | Auswahl | Erlaubt das Laden des Heizpuffers mit PV-Überschuss. | `N2_CHARGE_HEATING_BUFFER` |
| Wärmespeicher Maximaltemperatur | 25 … 64 °C | Temperaturobergrenze für die PV-Ladung des Heizpuffers. | `N2_HEATING_BUFFER_MAX_TEMP` |
| Hysterese Wärmespeicher | 2 … 20 K | Temperaturabfall bis zur erneuten PV-Ladefreigabe des Heizpuffers. | `N2_PV_HEATING_HYSTERESIS` |
| Trinkwarmwasserbereitung Abbruch | 60 … 240 min | Begrenzt die Dauer der PV-Warmwasseranhebung, damit Heizanforderungen wieder zum Zug kommen. | `N2_PV_PRIORITYLOAD_CANCEL` |
| Heizgrenze überspringen | Auswahl | Regelt, ob die PV-Nutzung die normale Heizgrenze übergehen darf. | `N2_HEATLIMIT_SKIP` |
| Überhöhung Fußbodenheizung | 0 … 6 K | Zusätzliche Temperaturanhebung der Fußbodenheizung bei PV-Überschuss. | `N2_PV_FLOOR_HEATING` |
| Mindest-Batterieladestand | 10 … 100 % | Batterieladestand, ab dem PV-Nutzung für die Wärmepumpe freigegeben werden kann. | `N2_BATMIN` |
| PV-Verbrauchsoffset | -5 … 5 kW | Korrigiert den angesetzten Leistungsbedarf für die PV-Einschaltentscheidung. | `N2_PVCONSUMPTIONOFFSET` |
| Leistungsregelung P | 0 … 1000 | Reagiert auf die aktuelle Abweichung im Regelkreis für PV-Leistung. | `N2_MOD_POWER_CONTROL_P` |
| Leistungsregelung I | 0 … 1000 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für PV-Leistung. | `N2_MOD_POWER_CONTROL_I` |
| Leistungsregelung D | 0 … 1000 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für PV-Leistung. | `N2_MOD_POWER_CONTROL_D` |
| Hausverbrauch (Off-Grid) | 0 … 10 kW | Angenommener Hausverbrauch ohne Wärmepumpe. Der Regler addiert deren Bedarf separat. | `N2_PVOffGridHousePower` |
| Statischer Hausverbrauch | Auswahl | Legt fest, ob der feste Hausverbrauch dauerhaft oder als Ersatz bei fehlenden Messwerten dient. | `N2_PVStaticHousepwrActive` |

## Smart Grid

`N2_SMART_GRID`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Programm EVU Sperre | Zeitprogramm | Zeitfenster, in denen das Sperrprogramm den Betrieb unterbindet. Ein bedeutet hier Sperre aktiv. | `N2_EVU_PROGRAM` |
| Variabler Stromtarif | Auswahl | Legt fest, ob variable Stromtarife berücksichtigt werden. | `N2_VARTARIFF` |
| Verhalten bei EVU Schaltsignal über Digitaleingang | Auswahl | Reaktion auf das EVU-Signal am Digitaleingang. Die Bivalenz hat eine eigene Sperroption. | `N2_EVU_SPERRMODUS` |

## Energiemonitoring

`N2_ENERGYMONITORING`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| S0-Zähler | Auswahl | Aktiviert die Suche nach Impulszählern mit S0-Schnittstelle. | `N2_S0COUNTER` |

## Gebäudeleittechnik

`N2_GLT`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Modbus TCP | Ja/nein | Freigabe der Modbus-TCP-Schnittstelle für lokale Kommunikation. | `N2_MODBUSTCP` |
| KNX | Ja/nein | KNX-Funktion des Reglers, getrennt von der KNX-Brücke in Home Assistant. | `N2_KNX` |
| BACnet IP | Ja/nein | Freigabe der BACnet-Kommunikation über IP. | `N2_BACNET` |
| GLT Außentemperatur | Auswahl | Außentemperatur als externer Messwert der Gebäudeleittechnik (GLT). | `N2_BUSOUTTEMP` |
| GLT Feuchtewert | Auswahl | Legt fest, ob die GLT den Feuchtewert liefert. | `N2_BUSHUMIDITY` |
| GLT Wärmespeichertemperatur | Auswahl | Externe Temperaturquelle der GLT für den Heizpuffer. | `N2_BUS_BUFFER_HEAT` |
| GLT Kältespeichertemperatur | Auswahl | Externe Temperaturquelle der GLT für den Kühlpuffer. | `N2_BUS_BUFFER_COOL` |
| GLT TWW-Erwärmertemperatur oben | Auswahl | Externer Messwert der GLT für die obere Warmwasserzone. | `N2_BUS_BUFFER_FRWA_TOP` |
| GLT Log Einschalten | Ja/nein | Schaltet die Protokollierung der GLT-Kommunikation ein oder aus. | `N2_GLTLOG` |

## Wärmepumpe · Allgemeine Einstellungen

`N2_GENERAL_SETTINGS`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Zeitprogramm schallreduzierter Betrieb | Zeitprogramm | Zeitfenster für den leiseren Betrieb mit reduzierter Drehzahl. | `N2_TIME_PROGRAM_NOISE_REDUCTION` |
| Minimale Laufzeit Verdichter | 10 … 25 min | Vorgesehene Mindestlaufzeit nach dem Verdichterstart. Schutzabschaltungen bleiben möglich. | `N2_MIN_RUNTIME_COMPRESSOR` |
| Minimale Stehzeit Verdichter | 10 … 60 min | Wartezeit nach dem Abschalten bis zum nächsten regulären Start. Nach Ablauf muss weiterhin Bedarf bestehen. | `N2_MIN_DWELL_TIME_COMPRESSOR` |
| Ladepumpe Vorlaufzeit | 3 … 600 s | So lange läuft die Ladepumpe vor dem Verdichter an, um Durchfluss aufzubauen. | `N2_CHARGE_PUMP_LEAD_TIME` |
| Ladepumpe Nachlaufzeit | 10 … 600 s | So lange transportiert die Ladepumpe nach dem Abschalten noch Wärme ab. | `N2_CHARGE_PUMP_POST_RUN_TIME` |
| Ventilator Minimaldrehzahl | 2 … 10 | Untere Stellgrenze des Lüfters, auch für den schallreduzierten Betrieb relevant. | `N2_FAN_MIN_SPEED` |
| Ventilator Maximaldrehzahl | 2 … 10 | Begrenzt die höchste Lüfteransteuerung auf der Reglerskala. | `N2_FAN_MAX_SPEED` |
| Kondensatablaufheizung | 10 … 60 min | Nachheizzeit am Kondensatablauf nach einer Abtauung. | `N2_SYPHON_HEATING` |
| Kondensatablaufheizung Steuerungstyp | Auswahl | Legt fest, wie die Regelung die Ablaufheizung schaltet. | `N2_SYPHON_HEATING_CONTROL_TYPE` |
| Ventillaufzeit | 1 … 10 min | Zeit zum vollständigen Umschalten der Ventile vor dem Betriebsartenwechsel. | `N2_VALVE_RUNTIME` |
| Ventil- und Pumpenkick | Auswahl | Wochentag für eine kurze Bewegung gegen das Festsitzen von Pumpen und Ventilen. | `N2_VALVE_AND_PUMP_KICK` |
| Ventil- und Pumpenkick Uhrzeit | 0 … 23 h | Startstunde des Bewegungsprogramms am gewählten Tag. | `N2_VALVE_AND_PUMP_KICK_TIME` |
| Offset Vorlauftemperaturregelung Heizen | 0 … 5 K | Zuschlag zum Vorlaufziel der Wärmepumpe beim Heizen. | `N2_MOD_OFFSET_FLOW_TEMP` |
| Offset Vorlauftemperaturregelung Kühlen | -5 … 0 K | Absenkung des Vorlaufziels der Wärmepumpe beim Kühlen. | `N2_MOD_OFFSET_FLOW_TEMP_COOLING` |

## Überwachungsfunktionen

`N2_MONITORING_FUNCTIONS`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Max. Wärmepumpenvorlauftemp. Heizen | 46 … 72 °C | Obere Überwachungsgrenze am Wärmepumpenaustritt für Raumheizung. | `N2_MAX_HP_FLOW_TEMP` |
| Max. Wärmepumpenvorlauftemp. WW | 55 … 72 °C | Obere Vorlaufgrenze beim Laden des Warmwasserspeichers, getrennt von der Zapftemperatur. | `N2_MAX_HP_FLOW_TEMP_PRIORITY` |
| Minimale Wärmepumpenvorlauftemperatur | 7 … 12 °C | Untere Temperaturgrenze am Wärmepumpenaustritt. | `N2_MIN_HP_FLOW_TEMP` |
| Einsatzgrenzen Offset | 0 … 10 K | Verschiebt die Schwelle für die Überwachung des zulässigen Arbeitsbereichs. | `N2_PARA_LIMIT_OF_USE_OFFSET` |
| Minimale Durchflussmenge Heizungsseite | 0 … 150 l/min | Mindestvolumenstrom auf der Heizwasserseite für die Durchflussüberwachung. | `N2_MIN_FLOW_LIMIT` |
| Minimale Durchflussmenge Abtauung | 15 … 150 l/min | Eigene Durchflussschwelle für den Wärmeentzug beim Abtauen. | `N2_MIN_FLOW_LIMIT_DEFROST` |
| Frostschutz Außentemperatur | -20 … 10 °C | Außentemperaturschwelle für die Frostschutzlogik. | `N2_FROST_PROTECTION_OUTDOOR_TEMP` |
| Frostschutz Vorlauftemperatur | 1 … 50 °C | Vorlauftemperatur, auf die sich der Frostschutz bezieht. | `N2_FROST_PROTECTION_FLOW_TEMP` |
| Frostschutz Außengerät | Auswahl | Bestimmt den Frostschutz für die Außeneinheit. | `N2_FROST_PROTECTION_OUTDOOR_UNIT` |

## EVR Technologie

`N2_EVR_TECHNOLOGY`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Überhitzung | 2 … 15 K | Zielabstand zwischen Sauggastemperatur und Verdampfungstemperatur. | `N2_EVR_OVERHEATING` |
| Maximale Unterkühlung | 1 … 6 K | Begrenzt die Differenz zwischen Kondensationstemperatur und flüssigem Kältemittel. | `N2_EVR_MAX_SUBCOOLING` |
| Ventil 2 Maximalposition | 70 … 100 % | Obere Öffnungsgrenze des zweiten Ventils im Kältekreis. | `N2_SUBCOOL_VALVEPOS_MAX` |
| Überhitzung P | 0,1 … 120 | Reagiert auf die aktuelle Abweichung im Regelkreis für Überhitzung. | `N2_EVR_OVERHEATING_P` |
| Überhitzung I | 1 … 3600 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für Überhitzung. | `N2_EVR_OVERHEATING_I` |
| Überhitzung D | 0 … 3600 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für Überhitzung. | `N2_EVR_OVERHEATING_D` |
| Abtauung: Differenzdruck P | 0,1 … 120 | Reagiert auf die aktuelle Abweichung im Regelkreis für Druckdifferenz beim Abtauen. | `N2_EVR_DEFROST_DIFFPRESS_P` |
| Abtauung: Differenzdruck I | 0,1 … 3600 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für Druckdifferenz beim Abtauen. | `N2_EVR_DEFROST_DIFFPRESS_I` |
| Abtauung: Differenzdruck D | 0 … 3600 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für Druckdifferenz beim Abtauen. | `N2_EVR_DEFROST_DIFFPRESS_D` |
| Unterkühlung P | 0,1 … 120 | Reagiert auf die aktuelle Abweichung im Regelkreis für Unterkühlung. | `N2_EVR_SUBCOOLING_P` |
| Unterkühlung I | 1 … 3600 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für Unterkühlung. | `N2_EVR_SUBCOOLING_I` |
| Unterkühlung D | 0 … 3600 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für Unterkühlung. | `N2_EVR_SUBCOOLING_D` |
| Niederdruck | 0,3 … 8 bar | Untere Druckgrenze auf der Verdampferseite. | `N2_EVR_LOW_PRESSURE` |
| Hochdruck | 19 … 42 bar | Obere Druckgrenze auf der Verflüssigerseite. | `N2_EVR_HIGH_PRESSURE` |

## Modulation

`N2_MODULATION`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Minimale Leistung Heizen | 25 … 80 % | Untere Modulationsgrenze im Heizbetrieb. Daraus allein lässt sich keine elektrische Mindestleistung ableiten. | `N2_MOD_MIN_POWER_HEATING` |
| Maximale Leistung Heizen | 50 … 100 % | Begrenzt die Modulation für Raumheizung nach oben. | `N2_MOD_MAX_POWER_HEATING` |
| Maximale Leistung Warmwasser | 70 … 90 % | Obergrenze der Modulation beim Laden des Warmwasserspeichers. | `N2_MOD_HOTWATER_POWER_MAX` |
| Minimale Leistung Warmwasser | 40 … 70 % | Untergrenze der Modulation während der Warmwasserbereitung. | `N2_MOD_HOTWATER_POWER_MIN` |
| Abtauleistung | 50 … 100 % | Leistungsvorgabe für den Abtauvorgang. | `N2_MOD_DEFROST_POWER` |
| Ladepumpe Minimaldrehzahl | 30 … 70 % | Unterer Drehzahlanschlag bei modulierender Ladepumpe. | `N2_MOD_CHARGE_PUMP_MIN_SPEED` |
| Ladepumpe Maximaldrehzahl | 50 … 100 % | Oberer Drehzahlanschlag bei modulierender Ladepumpe. | `N2_MOD_CHARGE_PUMP_MAX_SPEED` |

## Verdichterstufen

`N2_COMPRESSOR_STAGES`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Leistungsmodulation P | 0,1 … 1000 | Reagiert auf die aktuelle Abweichung im Regelkreis für Verdichtermodulation. | `N2_CASCADE_STAGE_CONNECTION_P` |
| Leistungsmodulation I | 0,1 … 1000 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für Verdichtermodulation. | `N2_CASCADE_STAGE_CONNECTION_I` |
| Leistungsmodulation D | 0 … 1000 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für Verdichtermodulation. | `N2_CASCADE_STAGE_CONNECTION_D` |

## Heizkreis A

`N2_HEATING_CIRCUIT_A`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Raumtemperaturerfassung | Auswahl | Quelle des Istwerts für die Raumtemperaturregelung. | `N2_HC_ROOM_SENSOR` |
| Heizkreis mit iDM Einzelraumregelung | Ja/nein | Bindet den Kreis an die iDM-Regelung der einzelnen Räume an. | `N2_HC_ERR` |
| Betriebsart Heizkreis A | Auswahl | Wählt für Kreis A zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_A_MODE` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Programm Heizkreis A | Zeitprogramm | Ordnet Kreis A die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_A_PROGRAM` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Maximale Vorlauftemperatur Heizen | 20 … 90 °C | Begrenzt das berechnete Vorlaufziel dieses Heizkreises nach oben. | `N2_HC_MAX_FLOW_TEMP` |
| Minimale Vorlauftemperatur Heizen | 12 … 50 °C | Untere Grenze für den berechneten Heizvorlauf dieses Kreises. | `N2_HC_MIN_FLOW_TEMP` |
| Estrich Heizen | Auswahl | Zeigt die Auswahl für das besondere Aufheizprogramm des Estrichs. | `N2_HC_SCREED_DRYING` |
| Heizkreis mit Anforderung | Auswahl | Bestimmt, ob dieser Kreis selbst Wärme beim Erzeuger anfordern kann. | `N2_HC_REQUEST` |
| Heizkreis Frostschutz | Auswahl | Regelt den Frostschutz für diesen einzelnen Heizkreis. | `N2_HC_FROST_PROTECTION` |
| Heizkreis Schnellabsenkung | Auswahl | Beim Wechsel auf Eco kann die Pumpe pausieren, solange der Raum wärmer als das Eco-Ziel ist. | `N2_QUICK_REDUCTION` |
| Mischerlaufzeit | 10 … 300 s | Zeit für eine vollständige Fahrt des Mischermotors zwischen den Endlagen. | `N2_HC_MIXER_RUNTIME` |
| Mischer Nachstellzeit | 1 … 500 s | Zeitmaß für den Ausgleich bleibender Vorlaufabweichungen durch den Mischer. | `N2_HC_MIXER_I` |
| Mischer Proportionalanteil | 0 … 200 | Bestimmt, wie stark der Mischer direkt auf die aktuelle Abweichung reagiert. | `N2_HC_MIXER_P` |
| Mischer Intervall | 0 … 60 s | Zeit zwischen zwei Regelschritten des Mischers. | `N2_HC_MIXER_TS` |

## Heizkreis B

`N2_HEATING_CIRCUIT_B`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Betriebsart Heizkreis B | Auswahl | Wählt für Kreis B zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_B_MODE` |
| Programm Heizkreis B | Zeitprogramm | Ordnet Kreis B die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_B_PROGRAM` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heizkreis C

`N2_HEATING_CIRCUIT_C`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Betriebsart Heizkreis C | Auswahl | Wählt für Kreis C zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_C_MODE` |
| Programm Heizkreis C | Zeitprogramm | Ordnet Kreis C die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_C_PROGRAM` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heizkreis D

`N2_HEATING_CIRCUIT_D`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Raumtemperaturerfassung | Auswahl | Quelle des Istwerts für die Raumtemperaturregelung. | `N2_HC_ROOM_SENSOR` |
| Heizkreis mit iDM Einzelraumregelung | Ja/nein | Bindet den Kreis an die iDM-Regelung der einzelnen Räume an. | `N2_HC_ERR` |
| Betriebsart Heizkreis D | Auswahl | Wählt die Betriebsweise des Kreises D unabhängig von Kreis A. | `N2_HC_D_MODE` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Programm Heizkreis D | Zeitprogramm | Ordnet Kreis D die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_D_PROGRAM` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Maximale Vorlauftemperatur Heizen | 20 … 90 °C | Begrenzt das berechnete Vorlaufziel dieses Heizkreises nach oben. | `N2_HC_MAX_FLOW_TEMP` |
| Minimale Vorlauftemperatur Heizen | 12 … 50 °C | Untere Grenze für den berechneten Heizvorlauf dieses Kreises. | `N2_HC_MIN_FLOW_TEMP` |
| Estrich Heizen | Auswahl | Zeigt die Auswahl für das besondere Aufheizprogramm des Estrichs. | `N2_HC_SCREED_DRYING` |
| Heizkreis mit Anforderung | Auswahl | Bestimmt, ob dieser Kreis selbst Wärme beim Erzeuger anfordern kann. | `N2_HC_REQUEST` |
| Heizkreis Frostschutz | Auswahl | Regelt den Frostschutz für diesen einzelnen Heizkreis. | `N2_HC_FROST_PROTECTION` |
| Heizkreis Schnellabsenkung | Auswahl | Beim Wechsel auf Eco kann die Pumpe pausieren, solange der Raum wärmer als das Eco-Ziel ist. | `N2_QUICK_REDUCTION` |
| Mischerlaufzeit | 10 … 300 s | Zeit für eine vollständige Fahrt des Mischermotors zwischen den Endlagen. | `N2_HC_MIXER_RUNTIME` |
| Mischer Nachstellzeit | 1 … 500 s | Zeitmaß für den Ausgleich bleibender Vorlaufabweichungen durch den Mischer. | `N2_HC_MIXER_I` |
| Mischer Proportionalanteil | 0 … 200 | Bestimmt, wie stark der Mischer direkt auf die aktuelle Abweichung reagiert. | `N2_HC_MIXER_P` |
| Mischer Intervall | 0 … 60 s | Zeit zwischen zwei Regelschritten des Mischers. | `N2_HC_MIXER_TS` |

## Heizkreis E

`N2_HEATING_CIRCUIT_E`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Nachlaufzeit Kühlen | Reglerabhängig | Nachlaufzeit Kühlen für Heizkreis E. | `N2_HC_ADD_ON_TIME_COOLING` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Kühlgrenze | Reglerabhängig | Kühlgrenze für Heizkreis E. | `N2_HC_COOLING_LIMIT` |
| Taupunktabstand | Reglerabhängig | Taupunktabstand für Heizkreis E. | `N2_HC_DEWPOINT_GAP` |
| Betriebsart Heizkreis E | Auswahl | Wählt für Kreis E zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_E_MODE` |
| Programm Heizkreis E | Zeitprogramm | Ordnet Kreis E die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_E_PROGRAM` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Raumhysterese Kühlen | Reglerabhängig | Raumhysterese Kühlen für Heizkreis E. | `N2_HC_HYSTERESIS_ROOM_COOLING` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Kühlsollwert Eco | Reglerabhängig | Kühlsollwert Eco für Heizkreis E. | `N2_HC_ROOM_TEMP_COOLING_ECO` |
| Kühlsollwert Normal | Reglerabhängig | Kühlsollwert Normal für Heizkreis E. | `N2_HC_ROOM_TEMP_COOLING_NORMAL` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heizkreis F

`N2_HEATING_CIRCUIT_F`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Betriebsart Heizkreis F | Auswahl | Wählt für Kreis F zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_F_MODE` |
| Programm Heizkreis F | Zeitprogramm | Ordnet Kreis F die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_F_PROGRAM` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heizkreis G

`N2_HEATING_CIRCUIT_G`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Heizsystem | Auswahl | Legt den Heizkreistyp fest. Davon hängen weitere sichtbare Einstellungen ab. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Zuschaltzeit Heizen | 1 … 240 min | Verzögert die Anforderung, wenn der maßgebende Vorlauf mindestens 1 K unter Soll liegt. Das reduziert kurze Takte. | `N2_HC_ADD_ON_TIME_HEATING` |
| Betriebsart Heizkreis G | Auswahl | Wählt für Kreis G zwischen den verfügbaren Betriebsweisen, etwa Zeitbetrieb oder Dauerbetrieb. | `N2_HC_G_MODE` |
| Programm Heizkreis G | Zeitprogramm | Ordnet Kreis G die Zeitfenster für Normal- und Eco-Betrieb zu. | `N2_HC_G_PROGRAM` |
| Heizgrenze | 0 … 50 °C | Außentemperaturschwelle, oberhalb derer die Raumheizung aussetzt. | `N2_HC_HEATING_LIMIT` |
| Heizkurve | 0,1 … 3,5 | Steilheit der Heizkurve. Bei größerer Steilheit steigt das Vorlaufziel bei Kälte stärker an. | `N2_HC_HEATING_SLOPE` |
| Parallelverschiebung | 0 … 30 °C | Hebt die gesamte Heizkurve an, ohne ihre Steilheit zu ändern. | `N2_HC_PARALLEL_TRANSLATION` |
| Raumeinflussfaktor | 0 … 4 | Gewichtet, wie stark eine Abweichung im Raum den Vorlaufsollwert verändert. | `N2_HC_ROOM_FACTOR` |
| Raumtemperatur Heizen Normal | 15 … 30 °C | Raumziel für normale Heizzeiten. Es dient der Berechnung des Vorlaufs. | `N2_HC_ROOM_TEMP_HEATING` |
| Raumtemperatur Heizen Eco | 10 … 25 °C | Raumziel für abgesenkte Heizzeiten. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Wärmespeicher

`N2_HEATING_BUFFER`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Hysterese Wärmespeicher | 1 … 10 K | Abschalttemperatur im Puffer ergibt sich aus der höchsten Heizanforderung plus diesem Abstand. | `N2_HEATING_BUFFER_HYSTERESIS` |
| Ausschaltbedingung Heizen | Auswahl | Wählt den Fühler oder das Kriterium, das die Heizladung beendet. | `N2_HB_SWITCH_OFF` |
| Externe Ansteuerung Heizen | Auswahl | Quelle des Vorlaufziels bei externer Anforderung, etwa über einen analogen Eingang. | `N2_HB_EXTERNAL_CONTROL` |
| Externe Ansteuerung Heiztemperatur | 20 … 65 °C | Festes Temperaturziel, wenn die externe Ansteuerung einen festen Sollwert nutzt. | `N2_HB_EC_HEATING_TEMP` |

## Kältespeicher

`N2_COOLING_BUFFER`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Hysterese Kältespeicher | 1 … 10 K | Abschalttemperatur im Puffer ergibt sich aus der niedrigsten Kühlanforderung minus diesem Abstand. | `N2_COOLING_BUFFER_HYSTERESIS` |
| Ausschaltbedingung Kühlen | Auswahl | Wählt den Fühler oder das Kriterium für das Ende der Kühlung. | `N2_CB_SWITCH_OFF` |

## Zirkulation

`N2_HW_CIRCULATION`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Zirkulation | Auswahl | Kennzeichnet die vorhandene Trinkwasserzirkulation. | `N2_HW_CIRCULATION` |
| Laufzeit Zirkulationspumpe | 1 … 60 min | Dauer eines Pumpenlaufs für die Warmwasserzirkulation. | `N2_CIRCULATION_RUNTIME` |
| Pausenzeit Zirkulationspumpe | 0 … 240 min | Pause zwischen zwei Läufen der Zirkulationspumpe. | `N2_CIRCULATION_BREAK_TIME` |
| Programm Zirkulation | Zeitprogramm | Zeitfenster für den planmäßigen Zirkulationsbetrieb. | `N2_CIRCULATION_PROGRAM` |
| Zirkulationslanze-/station | Auswahl | Berücksichtigt eine Zirkulationslanze oder Station, damit die Pumpe beim Zapfen pausieren kann. | `N2_CIRCULATION_LANCE` |
| Zirkulationsautomatik | Auswahl | Bestimmt, ob kurzes Zapfen einen Zirkulationslauf auslösen kann. | `N2_CIRCULATION_MODE_AUTOMATED` |

## Warmwasserstation 3.0

`N2_HWS_3`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Warmwasser Solltemperatur | 30 … 60 °C | Gewünschte Temperatur am Warmwasserausgang der Station, getrennt vom Speicherziel. | `N2_HOT_WATER_DESIRED_TEMP` |
| Mischtemperatur Heizungswasser | 30 … 70 °C | Referenz für die am Mischventil tatsächlich eingestellte Heizwassertemperatur. | `N2_HWS_HEWATEMP_MIXED` |

## myIDM Fahrplan

`N2_CONTROLENERGY`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| iON Fallback Abweichungsgrad-Minuten | 10 … 600 K·min | Schwelle für den Rückfall aus dem iON-Fahrplan bei anhaltender Temperaturabweichung. | `N2_ION_FB_HEAT_DEV_DEG_MIN` |
| Fallback Heizen aktivieren | Auswahl | Erlaubt der Heizung, bei erfüllter Rückfallbedingung vom Fahrplan abzuweichen. | `N2_ION_FB_HEAT_EN` |

## Zweiter Wärmeerzeuger

`N2_BIVALENCE_AUXILIARY_HEAT_1`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Bivalenzstrategie | Auswahl | Legt fest, ob der zweite Erzeuger die Wärmepumpe unterstützt, ersetzt oder je nach Außentemperatur beides kann. | `N2_BIVALENCE_STRATEGY` |
| Bivalenzpunkt 1 | -40 … 40 °C | Unter dieser Außentemperatur kann der zweite Erzeuger freigegeben werden. Ein Start hängt von der Strategie ab. | `N2_BIVALENCE_POINT_1` |
| Bivalenzpunkt 2 | -40 … 40 °C | Unter dieser Schwelle wechselt die kombinierte Strategie zum alternativen Betrieb. | `N2_BIVALENCE_POINT_2` |
| Minimale Stehzeit | 2 … 120 min | Sperrzeit nach dem Abschalten des zweiten Erzeugers. Für den Verdichter gilt eine eigene Zeit. | `N2_BIVALENCE_MIN_DWELL_TIME` |
| Minimale Laufzeit | 2 … 120 min | Vorgesehene Mindestdauer eines Laufs des zweiten Erzeugers. | `N2_BIVALENCE_MIN_RUNTIME` |
| Abweichungsgradminuten Heizen | 10 … 600 K·min | Aufsummiertes Wärmedefizit, ab dem Zusatzwärme für Raumheizung angefordert werden kann. | `N2_BIVALENCE_DEV_DEGREE_MINUTES_HEATING` |
| Abweichungsgradminuten Warmwasser | 10 … 600 K·min | Eigene Defizitschwelle für zusätzliche Wärme bei der Warmwasserladung. | `N2_BIVALENCE_DEV_DEGREE_MINUTES_HOTWATER` |
| EVU Sperre | Auswahl | Legt fest, ob die EVU-Sperre auch den zweiten Erzeuger betrifft. Das sagt nichts über Register 4108 aus. | `N2_BIVALENCE_EVU` |
| Heizstab für Abtauung | Auswahl | Erlaubt Zusatzwärme bei zu kaltem Vorlauf oder Puffer während der Abtauung. | `N2_BIVALENCE_DEFROSTING` |

## Fühlerabgleich · Wärmepumpe

`N2_HEAT_PUMP`

Diese 22 Werte korrigieren Messungen. Bei null bleibt der Messwert unverändert.

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Außentemperatur (B32) | -15 … 15 K | Korrektur des Messwerts für Außentemperatur. | `N2_AI_OUTDOOR_TEMP` |
| WP-Vorlauftemperatur 1 (B33/B113) | -15 … 15 K | Korrektur des Messwerts für WP-Vorlauftemperatur 1. | `N2_AI_HEAT_PUMP_FLOW_TEMP` |
| Ladefühlertemperatur (B45) | -15 … 15 K | Korrektur des Messwerts für Ladefühlertemperatur. | `N2_AI_HEAT_PUMP_LOAD_TEMP` |
| WP-Rücklauftemperatur 1 (B34/B114) | -15 … 15 K | Korrektur des Messwerts für WP-Rücklauftemperatur 1. | `N2_AI_HEAT_PUMP_RETURN_TEMP` |
| Luftansaugtemperatur (B37) | -15 … 15 K | Korrektur des Messwerts für Luftansaugtemperatur. | `N2_AI_AIR_INTAKE_TEMP` |
| Wärmespeichertemperatur (B38) | -15 … 15 K | Korrektur des Messwerts für Wärmespeichertemperatur. | `N2_AI_HEATING_BUFFER_TEMP` |
| Trinkwarmwassererwärmertemp. unten (B41) | -15 … 15 K | Korrektur des Messwerts für Trinkwarmwassererwärmertemp. unten. | `N2_AI_DHW_HEATER_TEMP_1` |
| Trinkwarmwassererwärmertemp. oben (B48) | -15 … 15 K | Korrektur des Messwerts für Trinkwarmwassererwärmertemp. oben. | `N2_AI_DHW_HEATER_TEMP_2` |
| Feuchtesensor (B31) | -15 … 15 % | Korrektur des Messwerts für Feuchtesensor. | `N2_AI_HUMIDITY_SENSOR` |
| Verdampferaustrittstemperatur (B79) | -15 … 15 K | Korrektur des Messwerts für Verdampferaustrittstemperatur. | `N2_AI_EVAPORATOR_OUTLET_TEMP` |
| Verdampfungsdruck (B78) | -15 … 15 bar | Korrektur des Messwerts für Verdampfungsdruck. | `N2_AI_EVAPORATOR_PRESSURE` |
| Heißgastemperatur (B71) | -15 … 15 K | Korrektur des Messwerts für Heißgastemperatur. | `N2_AI_HOTGAS_TEMP_1` |
| Kondensationsdruck (B86) | -15 … 15 bar | Korrektur des Messwerts für Kondensationsdruck. | `N2_AI_CONDENSER_PRESSURE` |
| Flüssigkeitsleitungstemperatur (B87) | -15 … 15 K | Korrektur des Messwerts für Flüssigkeitsleitungstemperatur. | `N2_AI_LIQUID_PIPE_TEMP` |
| Vorlauftemperatur Heizkreis A (B51) | -15 … 15 K | Korrektur des Messwerts für Vorlauftemperatur Heizkreis A. | `N2_AI_FLOW_TEMP_HC_A` |
| Raumtemperatur Heizkreis A (B61) | -15 … 15 K | Korrektur des Messwerts für Raumtemperatur Heizkreis A. | `N2_AI_ROOM_TEMP_HC_A` |
| Vorlauftemperatur Heizkreis D (B54) | -15 … 15 K | Korrektur des Messwerts für Vorlauftemperatur Heizkreis D. | `N2_AI_FLOW_TEMP_HC_D` |
| Raumtemperatur Heizkreis D (B64) | -15 … 15 K | Korrektur des Messwerts für Raumtemperatur Heizkreis D. | `N2_AI_ROOM_TEMP_HC_D` |
| Durchfluss 1 (B2/B122) | -15 … 15 l/min | Korrektur des Messwerts für Durchfluss 1. | `N2_AI_FLOW_HEATING_OFFSET` |
| Warmwassertemperatur (B42) | -15 … 15 K | Korrektur des Messwerts für Warmwassertemperatur. | `N2_AI_HWS_T_B42` |
| Kaltwassertemperatur (B121) | -15 … 15 K | Korrektur des Messwerts für Kaltwassertemperatur. | `N2_AI_HWS_T_B121` |
| Heizungswasser Austrittstemperatur (B110) | -15 … 15 K | Korrektur des Messwerts für Heizungswasser Austrittstemperatur. | `N2_AI_HWS_T_B110` |

## Abtauung

`N2_DEFROSTING`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Temperatur Abtauende | 6 … 50 °C | Kondensationstemperatur, bei der die Abtauung beendet werden kann. | `N2_TEMP_DEFROST_END` |
| Maximale Abtauzeit | 10 … 35 min | Zeitliche Obergrenze eines Abtauvorgangs. | `N2_MAX_DEFROST_TIME` |
| Abtaufreigabetemperatur | 5 … 25 °C | Unter dieser Außentemperatur darf die Regelung bei Bedarf abtauen. | `N2_DEFROST_RELEASE_TEMP` |
| Ventilatordrehzahl bei Abtauung | 0 … 10 | Lüfteransteuerung während der Abtauphase auf der Reglerskala. | `N2_DEFROST_FAN_SPEED` |
| Abtausperrzeit | 10 … 120 min | Zeit, in der eine erneute reguläre Abtauung gesperrt bleibt. | `N2_DEFROST_BLOCK_TIME` |
| Abtaustillstandszeit | 0 … 600 s | Stillstand nach der Abtauung, damit Schmelzwasser ablaufen kann. | `N2_DEFROST_DOWNTIME_TIME` |
| Sicherheitsabtauung | 0 … 6 h | Zeitintervall der zusätzlichen Sicherheitsabtauung. | `N2_DEFROST_SAFETY_DEFROSTING` |
| Abtaudifferenz | 10 … 200 K·min | Schwelle der aufsummierten Abweichung für den Start einer bedarfsgerechten Abtauung. | `N2_DEFROST_DIFFERENCE` |

## Warmwasserladung

`N2_HOTWATER_CHARGE`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Warmwasserladung Ausschalttemperatur | 46 … 67 °C | Speichertemperatur, bei der die Warmwasserladung endet. | `N2_HOTWATER_MAX_TEMP` |
| Warmwasserladung Einschalttemperatur | 30 … 50 °C | Bei Unterschreitung kann im freigegebenen Zeitraum eine Ladung beginnen. | `N2_HOTWATER_MIN_TEMP` |
| Warmwasser-Komfort | Auswahl | Erlaubt eine bedarfsabhängige Nachladung außerhalb der üblichen Ladezeiten. | `N2_HOTWATER_COMFORT` |
| Ladepumpe P | 0,1 … 120 | Reagiert auf die aktuelle Abweichung im Regelkreis für Ladepumpe bei Warmwasserladung. | `N2_HOTWATER_SPEED_CHARGE_PUMP_P` |
| Ladepumpe I | 0,1 … 220 | Gleicht länger anhaltende Abweichungen aus im Regelkreis für Ladepumpe bei Warmwasserladung. | `N2_HOTWATER_SPEED_CHARGE_PUMP_I` |
| Ladepumpe D | 0 … 220 | Reagiert auf die Änderungsgeschwindigkeit der Abweichung im Regelkreis für Ladepumpe bei Warmwasserladung. | `N2_HOTWATER_SPEED_CHARGE_PUMP_D` |
| Minimale Ladepumpendrehzahl | 0 … 100 % | Untere Drehzahlgrenze der Ladepumpe bei Warmwasserbereitung. | `N2_HOTWATER_MIN_SPEED` |
| Maximale Ladepumpendrehzahl | 13 … 100 % | Obere Drehzahlgrenze der Ladepumpe bei Warmwasserbereitung. | `N2_CHARGE_PUMP_MAX_SPEED_PRIO` |
| Programm Warmwasserladung | Zeitprogramm | Zeitfenster für die reguläre Ladung des Warmwasserspeichers. | `N2_HOTWATER_PROGRAM` |
| Bivalente Warmwassernachladung | Auswahl | Erlaubt dem zweiten Erzeuger, das Warmwasserziel etwa bei tiefer Außentemperatur zu erreichen. | `N2_AUTOEXAG_FUNCION` |
| Legionellenfunktion | Auswahl | Auswahl der Legionellenfunktion. Der Eintrag belegt keine erreichte Temperatur oder Einwirkzeit. | `N2_LEGIONELLA_FUNCTION` |

## Pumpenkenndaten

`N2_MENUE_HWS_PUMPCHAR`

| Parameter | Bereich oder Format | Bedeutung | API-Schlüssel |
|---|---|---|---|
| Minimale Pumpendrehzahl | 13 … 35 % | Untergrenze der Pumpendrehzahl in der Warmwasserstation während der Zapfung. | `N2_HWS_PUMPSPEED_MIN` |

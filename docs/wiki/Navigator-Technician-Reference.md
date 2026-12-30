# Navigator 10 technician settings

The reference includes **282 fields in 27 API groups** with 221 distinct identifiers. Match each key with its group. Availability depends on device, access level and firmware.

## Reading the tables

- The limits describe this controller's menus. They are neither factory defaults nor recommended settings. A selection may be a numeric index. Check its meaning on the same controller. A schedule describes time windows. An enabled function alone does not establish that equipment is running.
- °C denotes a temperature and K a temperature difference. A sustained 3 K shortfall over 10 minutes contributes 30 K·min. This is accumulated error, not a countdown. Fan commands use the controller scale. A range without a unit is shown as reported.
- A low [electrical limit on register 4108](Findings-and-Documentation) can stop the compressor. Check minimum off time and demand before interpreting a delayed restart. Modulation percentages cannot be converted directly to electrical kW. Utility blocking and auxiliary heat have separate settings. These fields cannot confirm that a heater is covered by the limit. An independently controlled AC•THOR needs separate metering.
- The [one-time API inspection](https://github.com/Xerolux/idm-heatpump-api/wiki/API-Contract#one-shot-local-inspection) reads the [reviewed fields](https://github.com/Xerolux/idm-heatpump-api/blob/v2.29.0/idm_heatpump/inspection_fields.py) without changing settings. Sign-in can elevate other clients. Follow the [local sign-out procedure](Local-Web-Interface) for message **20005** and check that SERVICE disappears. Keep codes, schedules and snapshots private.

## General settings

`N2_GENERAL_SETTINGS`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Language | Language | Language used for menus and messages. | `N2_LANGUAGE` |
| Display Timeout | 0 … 3600 s | Idle time before the display turns off. The controller keeps running. | `N2_DISPLAY_TIMEOUT` |
| Holiday Mode | Selection | Operating mode during a configured holiday. | `N2_HOLIDAY_MODE` |
| Set average outdoor temperature | -25 … 50 °C | Override for the outdoor temperature average, separate from the live sensor reading. | `N2_SET_AVG_OUT_TEMP` |
| Average outdoor temperature | 0.1 … 48 h | Averaging window used for decisions such as enabling space heating. | `N2_AVG_OUT_TEMP_INTERVAL` |
| Outdoor Temp. from Weather Forecast | Selection | Selects the weather service as the outdoor temperature source instead of the probe. | `N2_WEATHEROUTTEMP` |
| Log Rate | 1 … 255 | Interval for SD card logging and myiDM reporting. | `N2_LOGFREQ` |
| Bivalence Only | Selection | Assigns heating and hot water exclusively to the auxiliary generator. | `N2_BIVALENTMANUAL` |
| Restricted operation in case of error | Selection | Determines reduced operation after a locking fault, such as using the Eco heating temperature. | `N2_RESTRICTED_OPERATION` |

## Configuration

`N2_CONFIGURATION`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heat Pump Type | Selection | Unit variant used to determine operating limits. | `N2_HEAT_PUMP_TYPE` |
| Cooling Type | Selection | Installed cooling arrangement. A cooling menu alone does not establish cooling capability. | `N2_COOLING_TYPE` |
| External Setpoint 0-10V | Selection | Indicates an external analogue setpoint supplied by the voltage input. | `N2_EXTERNAL_SETPOINT_0-10V` |
| Inverter Type | Selection | Drive type used to vary compressor speed. | `N2_INVERTER_TYPE` |
| Fan Manufacturer | Selection | Identifies the fan manufacturer for the control interface. | `N2_FAN_MANUFACTURER` |
| Heating Buffer Sensor | Selection | Indicates whether the heating buffer has its own temperature sensor. | `N2_HEATING_BUFFER_SENSOR` |
| Domestic Hot Water Preparation | Selection | Selects the storage arrangement for domestic hot water (DHW). | `N2_DHW_HEATING` |
| Volume Hygienik | Selection | Nominal combined tank capacity selected for the installation. | `N2_HYGIENIK_VOLUME` |
| Hot Water Sensor at Top | Selection | Indicates a second probe at the top of the tank in addition to the lower probe. | `N2_HOTWATER_CHARGE_2_SENSORS` |
| Separation Plate Function | Selection | Accounts for the separator between the DHW and heating zones in a combined tank. | `N2_SEPARATION_PLATE` |
| Hot Water Station | Selection | Identifies the fresh water station model. | `N2_HOT_WATER_STATION` |
| Size Hot Water Station | Selection | Rated draw-off capacity of the station. Actual flow can differ. | `N2_HWS_SIZE` |
| Hot water station with mixing valve | Selection | Indicates whether a mixing valve conditions heating water entering the station. | `N2_HWS_MIXING_VALVE` |
| Circulation | Selection | Indicates that a DHW recirculation loop is fitted. | `N2_HW_CIRCULATION` |
| Return flow stratification | Selection | Accounts for the accessory that routes return water into the appropriate tank layer. | `N2_HWS_R_LAYERING` |
| Cascade System | Selection | Identifies a cascade of multiple heat pumps. | `N2_CASCADE_SYSTEM` |
| Bivalence 1 | Selection | Duties assigned to the first auxiliary generator, such as heating and DHW. | `N2_BIVALENCE_1` |
| Charge Pump M73 Bivalence 1 | Selection | Specifies whether the first auxiliary generator also uses charging pump M73. | `N2_CHARGE_PUMP_BIVALENCE_1` |
| Bivalence 2 | Selection | Configuration of a second auxiliary stage if fitted. | `N2_BIVALENCE_2` |
| Separating heat exchanger | Selection | Indicates hydraulic separation through a heat exchanger. | `N2_FROSTPROTECTION_HEATING_SIDE` |
| Charge Pump Manufacturer | Selection | Charging pump manufacturer used by the control interface. | `N2_CHARGE_PUMP_MANUFACTURER` |
| Charge Pump Type | Selection | Charging pump control signal and characteristic, for example PWM. | `N2_CHARGE_PUMP_TYPE` |
| Heat Quantity Meter | Selection | Indicates metering of thermal energy delivered. | `N2_HEAT_METER` |
| Electric Meter | Yes/no | Enables electrical consumption statistics. It does not confirm meter connectivity. | `N2_ELECTRIC_METER` |
| Digital Input Variable 1 | Selection | Assigns a function such as external DHW charging to a configurable digital input. | `N2_DIGITAL_INPUT_VARIABLE` |
| Solar Scheme | Selection | Hydraulic layout for solar thermal input, separate from photovoltaic electricity. | `N2_SOLAR_SCHEME` |
| DeltaT Controller | Selection | Indicates internal control based on the temperature difference between two probes. | `N2_DTCONTROL` |
| PV Signal | Selection | Selects the PV signal source, such as a building management system or Smartfox. It does not establish data freshness. | `N2_PV_SIGNAL` |
| Controlled Domestic Ventilation | Selection | Identifies the connected residential ventilation system. | `N2_KWL` |
| Heat Pump Configured | Selection | Indicates configuration status. It does not by itself establish permission to run. | `N2_HEAT_PUMP_CONFIGURED` |

## Photovoltaics

`N2_PV`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| PV Signal | Selection | Selects the PV signal source, such as a building management system or Smartfox. It does not establish data freshness. | `N2_PV_SIGNAL` |
| Domestic Hot Water Preparation | Selection | Enables use of PV surplus for DHW heating. | `N2_DHW_HEATING` |
| Domestic hot water preparation with electrical heating element | Selection | Permits electric assistance for PV-driven DHW heating. It does not confirm an active heater stage. | `N2_BIVALENCE_WW` |
| DHW Heater Maximum Temperature | 25 … 67 °C | Tank temperature ceiling in the PV menu. Tap temperature has its own target. | `N2_DHW_HEATER_MAX_TEMP` |
| Hysteresis Domestic Hot Water Preperation | 2 … 20 K | Temperature drop below the upper threshold before another PV charge is eligible. | `N2_PV_HOT_WATER_HYSTERESIS` |
| Charge Heating Buffer | Selection | Permits heating buffer charging from surplus PV power. | `N2_CHARGE_HEATING_BUFFER` |
| Heating Buffer Maximum Temperature | 25 … 64 °C | Upper temperature limit for PV charging of the heating buffer. | `N2_HEATING_BUFFER_MAX_TEMP` |
| Hysteresis Heating Buffer | 2 … 20 K | Temperature drop required to re-enable PV charging of the heating buffer. | `N2_PV_HEATING_HYSTERESIS` |
| Domestic Hot Water Abort | 60 … 240 min | Limits the PV hot-water boost duration so space heating requests can resume. | `N2_PV_PRIORITYLOAD_CANCEL` |
| Skip Over Heating Limit | Selection | Determines whether PV operation may override the normal heating cut-off. | `N2_HEATLIMIT_SKIP` |
| Floor Heating | 0 … 6 K | Extra underfloor heating temperature lift during PV surplus. | `N2_PV_FLOOR_HEATING` |
| Minimum Battery Charge Level | 10 … 100 % | Battery charge threshold for making PV power available to the heat pump. | `N2_BATMIN` |
| PV Consumption Offset | -5 … 5 kW | Adjusts the assumed power requirement used to decide when PV operation starts. | `N2_PVCONSUMPTIONOFFSET` |
| Power Control P | 0 … 1000 | Responds to the present error in the PV power control loop. | `N2_MOD_POWER_CONTROL_P` |
| Power Control I | 0 … 1000 | Compensates for persistent error over time in the PV power control loop. | `N2_MOD_POWER_CONTROL_I` |
| Power Control D | 0 … 1000 | Responds to the rate of change of the error in the PV power control loop. | `N2_MOD_POWER_CONTROL_D` |
| Housepower (Off-Grid) | 0 … 10 kW | Assumed household demand excluding the heat pump, whose load is added separately. | `N2_PVOffGridHousePower` |
| Statischer Hausverbrauch | Selection | Selects continuous use of the fixed household load or fallback when measurements are missing. | `N2_PVStaticHousepwrActive` |

## Smart Grid

`N2_SMART_GRID`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Program Utility Lock | Schedule | Periods when scheduled utility blocking applies. On means the block is active. | `N2_EVU_PROGRAM` |
| Variable Electricity Tariff | Selection | Enables use of variable electricity tariffs. | `N2_VARTARIFF` |
| Behavior with EVU switching signal (digital input) | Selection | Response to the utility signal at the digital input. The auxiliary stage has a separate lock option. | `N2_EVU_SPERRMODUS` |

## Energy Monitoring

`N2_ENERGYMONITORING`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| S0 Counter | Selection | Enables discovery of pulse meters on the S0 interface. | `N2_S0COUNTER` |

## Building Management System

`N2_GLT`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Modbus TCP | Yes/no | Enables the Modbus TCP interface for local communication. | `N2_MODBUSTCP` |
| KNX | Yes/no | Controller KNX support, separate from the Home Assistant KNX bridge. | `N2_KNX` |
| BACnet IP | Yes/no | Enables BACnet communication over IP. | `N2_BACNET` |
| BMS Outdoor Temperature | Selection | Selects an outdoor temperature supplied by the building management system (BMS). | `N2_BUSOUTTEMP` |
| BMS Humidity | Selection | Indicates whether humidity comes from the BMS. | `N2_BUSHUMIDITY` |
| BMS Heating Buffer Temperature | Selection | Selects the BMS temperature input for the heating buffer. | `N2_BUS_BUFFER_HEAT` |
| BMS Cooling Buffer Temperature | Selection | Selects the BMS temperature input for the cooling buffer. | `N2_BUS_BUFFER_COOL` |
| BMS DHW Temperature Top | Selection | Selects the BMS measurement for the upper DHW tank zone. | `N2_BUS_BUFFER_FRWA_TOP` |
| BMS Log Enable | Yes/no | Controls logging of BMS communication. | `N2_GLTLOG` |

## Heat Pump · General settings

`N2_GENERAL_SETTINGS`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Time Program Low-Noise Operation | Schedule | Time windows for quieter operation at reduced speed. | `N2_TIME_PROGRAM_NOISE_REDUCTION` |
| Minimum Runtime Compressor | 10 … 25 min | Minimum intended run after compressor start. Protective stops remain possible. | `N2_MIN_RUNTIME_COMPRESSOR` |
| Minimum Dwell Time Compressor | 10 … 60 min | Minimum off time before a normal restart. Demand must still be present when it expires. | `N2_MIN_DWELL_TIME_COMPRESSOR` |
| Charge Pump Lead Time | 3 … 600 s | Time allowed for the charging pump to establish flow before compressor start. | `N2_CHARGE_PUMP_LEAD_TIME` |
| load pump post-run time | 10 … 600 s | Time the charging pump continues moving residual heat after shutdown. | `N2_CHARGE_PUMP_POST_RUN_TIME` |
| Fan Minimum Speed | 2 … 10 | Lower fan command limit, also used in quiet operation. | `N2_FAN_MIN_SPEED` |
| Fan Maximum Speed | 2 … 10 | Caps the fan command on the controller scale. | `N2_FAN_MAX_SPEED` |
| Condensation Drain Heating | 10 … 60 min | How long the drain heater remains on after defrost. | `N2_SYPHON_HEATING` |
| Condensation drain heating control type | Selection | Selects the control logic for the condensate drain heater. | `N2_SYPHON_HEATING_CONTROL_TYPE` |
| Valve Runtime | 1 … 10 min | Time allowed for diverter valves to travel before changing modes. | `N2_VALVE_RUNTIME` |
| Valve and pump kick | Selection | Day for briefly exercising pumps and valves to prevent sticking. | `N2_VALVE_AND_PUMP_KICK` |
| Valve and pump kick time | 0 … 23 h | Hour at which the exercise cycle starts on the selected day. | `N2_VALVE_AND_PUMP_KICK_TIME` |
| Offset Flow Temperature Heating | 0 … 5 K | Adds a margin to the heat pump flow target during heating. | `N2_MOD_OFFSET_FLOW_TEMP` |
| Offset Flow Temperature Cooling | -5 … 0 K | Lowers the heat pump flow target during cooling. | `N2_MOD_OFFSET_FLOW_TEMP_COOLING` |

## Monitoring Functions

`N2_MONITORING_FUNCTIONS`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Max. Heat Pump Flow Temp. Heating | 46 … 72 °C | Upper monitored outlet temperature during space heating. | `N2_MAX_HP_FLOW_TEMP` |
| Max. Heat Pump Flow Temp. Hot Water Mode | 55 … 72 °C | Upper flow limit during tank charging, distinct from tap temperature. | `N2_MAX_HP_FLOW_TEMP_PRIORITY` |
| Minimum Heat Pump Flow Temperature | 7 … 12 °C | Lower temperature limit at the heat pump outlet. | `N2_MIN_HP_FLOW_TEMP` |
| Limitation of use offset | 0 … 10 K | Adjusts the threshold for monitoring the operating envelope. | `N2_PARA_LIMIT_OF_USE_OFFSET` |
| Minimum Flow Limit Heating Side | 0 … 150 l/min | Minimum water flow required by the heating-side flow monitor. | `N2_MIN_FLOW_LIMIT` |
| Minimum Flow Limit Defrost | 15 … 150 l/min | Separate flow threshold for extracting heat during defrost. | `N2_MIN_FLOW_LIMIT_DEFROST` |
| Frost Protection Outdoor Temperature | -20 … 10 °C | Outdoor temperature threshold for frost protection. | `N2_FROST_PROTECTION_OUTDOOR_TEMP` |
| Frost Protection Flow Temperature | 1 … 50 °C | Water flow temperature used by frost protection. | `N2_FROST_PROTECTION_FLOW_TEMP` |
| Frost Protection Outdoor Unit | Selection | Selects frost protection for the outdoor unit. | `N2_FROST_PROTECTION_OUTDOOR_UNIT` |

## EVR Technology

`N2_EVR_TECHNOLOGY`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Overheating | 2 … 15 K | Target difference between suction gas temperature and evaporation temperature. | `N2_EVR_OVERHEATING` |
| EVR Maximum Subcooling | 1 … 6 K | Limits the difference between condensing and liquid refrigerant temperatures. | `N2_EVR_MAX_SUBCOOLING` |
| Valve 2 Maximum Position | 70 … 100 % | Maximum opening of the second refrigerant valve. | `N2_SUBCOOL_VALVEPOS_MAX` |
| Overheating P | 0.1 … 120 | Responds to the present error in the superheat control loop. | `N2_EVR_OVERHEATING_P` |
| Overheating I | 1 … 3600 | Compensates for persistent error over time in the superheat control loop. | `N2_EVR_OVERHEATING_I` |
| Overheating D | 0 … 3600 | Responds to the rate of change of the error in the superheat control loop. | `N2_EVR_OVERHEATING_D` |
| Defrost: Difference Pressure P | 0.1 … 120 | Responds to the present error in the pressure difference during defrost control loop. | `N2_EVR_DEFROST_DIFFPRESS_P` |
| Defrost: Difference Pressure I | 0.1 … 3600 | Compensates for persistent error over time in the pressure difference during defrost control loop. | `N2_EVR_DEFROST_DIFFPRESS_I` |
| Defrost: Difference Pressure D | 0 … 3600 | Responds to the rate of change of the error in the pressure difference during defrost control loop. | `N2_EVR_DEFROST_DIFFPRESS_D` |
| Subcooling P | 0.1 … 120 | Responds to the present error in the subcooling control loop. | `N2_EVR_SUBCOOLING_P` |
| Subcooling I | 1 … 3600 | Compensates for persistent error over time in the subcooling control loop. | `N2_EVR_SUBCOOLING_I` |
| EVR Subcooling D | 0 … 3600 | Responds to the rate of change of the error in the subcooling control loop. | `N2_EVR_SUBCOOLING_D` |
| Low Pressure | 0.3 … 8 bar | Lower pressure limit on the evaporator side. | `N2_EVR_LOW_PRESSURE` |
| High Pressure | 19 … 42 bar | Upper pressure limit on the condenser side. | `N2_EVR_HIGH_PRESSURE` |

## Modulation

`N2_MODULATION`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Minimum Power Heating | 25 … 80 % | Lower heating modulation limit. It alone cannot determine minimum electrical input. | `N2_MOD_MIN_POWER_HEATING` |
| Maximum Power Heating | 50 … 100 % | Upper modulation limit for space heating. | `N2_MOD_MAX_POWER_HEATING` |
| Maximum Power Hot Water | 70 … 90 % | Upper modulation limit while charging the domestic hot water tank. | `N2_MOD_HOTWATER_POWER_MAX` |
| Minimum Power Hot Water | 40 … 70 % | Lower modulation limit for domestic hot water production. | `N2_MOD_HOTWATER_POWER_MIN` |
| Defrost Power | 50 … 100 % | Output command during a defrost cycle. | `N2_MOD_DEFROST_POWER` |
| Charge Pump Minimum Speed | 30 … 70 % | Minimum speed command for the modulating charging pump. | `N2_MOD_CHARGE_PUMP_MIN_SPEED` |
| Charge Pump Maximum Speed | 50 … 100 % | Maximum speed command for the modulating charging pump. | `N2_MOD_CHARGE_PUMP_MAX_SPEED` |

## Compressor Stages

`N2_COMPRESSOR_STAGES`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Power Modulation P | 0.1 … 1000 | Responds to the present error in the compressor modulation control loop. | `N2_CASCADE_STAGE_CONNECTION_P` |
| Power Modulation I | 0.1 … 1000 | Compensates for persistent error over time in the compressor modulation control loop. | `N2_CASCADE_STAGE_CONNECTION_I` |
| Power Modulation D | 0 … 1000 | Responds to the rate of change of the error in the compressor modulation control loop. | `N2_CASCADE_STAGE_CONNECTION_D` |

## Heating Circuit A

`N2_HEATING_CIRCUIT_A`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Room Temperature Sensor | Selection | Source of the actual room temperature used for control. | `N2_HC_ROOM_SENSOR` |
| Heating Circuit with iDM Room Control | Yes/no | Links the circuit to iDM individual room control. | `N2_HC_ERR` |
| Mode Heating Circuit A | Selection | Selects the operating mode for circuit A, such as timed or continuous operation. | `N2_HC_A_MODE` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. A steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Program Heating Circuit A | Schedule | Schedules normal and Eco periods for circuit A. | `N2_HC_A_PROGRAM` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Maximum Flow Temperature Heating | 20 … 90 °C | Caps the calculated flow target for this circuit. | `N2_HC_MAX_FLOW_TEMP` |
| Minimum Flow Temperature Heating | 12 … 50 °C | Lower bound for the calculated heating flow target of this circuit. | `N2_HC_MIN_FLOW_TEMP` |
| Screed Drying | Selection | Identifies the dedicated screed heating program selection. | `N2_HC_SCREED_DRYING` |
| Heating Circuit With Request | Selection | Determines whether this circuit can request heat from the generator. | `N2_HC_REQUEST` |
| Frost Protection Heating Circuit | Selection | Controls frost protection for this particular circuit. | `N2_HC_FROST_PROTECTION` |
| Heat Circuit Rapid Lowering | Selection | On entering Eco mode the pump can pause while the room is above its Eco target. | `N2_QUICK_REDUCTION` |
| Mixer Runtime | 10 … 300 s | Time the mixer actuator needs to move between end stops. | `N2_HC_MIXER_RUNTIME` |
| Mixer I | 1 … 500 s | Integral time for correcting persistent flow temperature errors at the mixer. | `N2_HC_MIXER_I` |
| Mixer P | 0 … 200 | Sets how strongly the mixer responds to the current error. | `N2_HC_MIXER_P` |
| Mixer interval | 0 … 60 s | Interval between successive mixer control steps. | `N2_HC_MIXER_TS` |

## Heating Circuit B

`N2_HEATING_CIRCUIT_B`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Mode Heating Circuit B | Selection | Selects the operating mode for circuit B, such as timed or continuous operation. | `N2_HC_B_MODE` |
| Program Heating Circuit B | Schedule | Schedules normal and Eco periods for circuit B. | `N2_HC_B_PROGRAM` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. B steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heating Circuit C

`N2_HEATING_CIRCUIT_C`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Mode Heating Circuit C | Selection | Selects the operating mode for circuit C, such as timed or continuous operation. | `N2_HC_C_MODE` |
| Program Heating Circuit C | Schedule | Schedules normal and Eco periods for circuit C. | `N2_HC_C_PROGRAM` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. C steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heating Circuit D

`N2_HEATING_CIRCUIT_D`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Room Temperature Sensor | Selection | Source of the actual room temperature used for control. | `N2_HC_ROOM_SENSOR` |
| Heating Circuit with iDM Room Control | Yes/no | Links the circuit to iDM individual room control. | `N2_HC_ERR` |
| Mode Heating Circuit D | Selection | Selects the operating mode for circuit D independently of circuit A. | `N2_HC_D_MODE` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. A steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Program Heating Circuit D | Schedule | Schedules normal and Eco periods for circuit D. | `N2_HC_D_PROGRAM` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Maximum Flow Temperature Heating | 20 … 90 °C | Caps the calculated flow target for this circuit. | `N2_HC_MAX_FLOW_TEMP` |
| Minimum Flow Temperature Heating | 12 … 50 °C | Lower bound for the calculated heating flow target of this circuit. | `N2_HC_MIN_FLOW_TEMP` |
| Screed Drying | Selection | Identifies the dedicated screed heating program selection. | `N2_HC_SCREED_DRYING` |
| Heating Circuit With Request | Selection | Determines whether this circuit can request heat from the generator. | `N2_HC_REQUEST` |
| Frost Protection Heating Circuit | Selection | Controls frost protection for this particular circuit. | `N2_HC_FROST_PROTECTION` |
| Heat Circuit Rapid Lowering | Selection | On entering Eco mode the pump can pause while the room is above its Eco target. | `N2_QUICK_REDUCTION` |
| Mixer Runtime | 10 … 300 s | Time the mixer actuator needs to move between end stops. | `N2_HC_MIXER_RUNTIME` |
| Mixer I | 1 … 500 s | Integral time for correcting persistent flow temperature errors at the mixer. | `N2_HC_MIXER_I` |
| Mixer P | 0 … 200 | Sets how strongly the mixer responds to the current error. | `N2_HC_MIXER_P` |
| Mixer interval | 0 … 60 s | Interval between successive mixer control steps. | `N2_HC_MIXER_TS` |

## Heating Circuit E

`N2_HEATING_CIRCUIT_E`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Cooling run-on time | Controller-defined | Cooling run-on time for circuit E. | `N2_HC_ADD_ON_TIME_COOLING` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Cooling limit | Controller-defined | Cooling limit for circuit E. | `N2_HC_COOLING_LIMIT` |
| Dew point margin | Controller-defined | Dew point margin for circuit E. | `N2_HC_DEWPOINT_GAP` |
| Mode Heating Circuit E | Selection | Selects the operating mode for circuit E, such as timed or continuous operation. | `N2_HC_E_MODE` |
| Program Heating Circuit E | Schedule | Schedules normal and Eco periods for circuit E. | `N2_HC_E_PROGRAM` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. E steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Room cooling hysteresis | Controller-defined | Room cooling hysteresis for circuit E. | `N2_HC_HYSTERESIS_ROOM_COOLING` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Eco cooling target | Controller-defined | Eco cooling target for circuit E. | `N2_HC_ROOM_TEMP_COOLING_ECO` |
| Normal cooling target | Controller-defined | Normal cooling target for circuit E. | `N2_HC_ROOM_TEMP_COOLING_NORMAL` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heating Circuit F

`N2_HEATING_CIRCUIT_F`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Mode Heating Circuit F | Selection | Selects the operating mode for circuit F, such as timed or continuous operation. | `N2_HC_F_MODE` |
| Program Heating Circuit F | Schedule | Schedules normal and Eco periods for circuit F. | `N2_HC_F_PROGRAM` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. F steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heating Circuit G

`N2_HEATING_CIRCUIT_G`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Circuit System | Selection | Selects the circuit type and determines which further settings are available. | `N2_HEATING_CIRCUIT_SYSTEM` |
| Add On Time Heating | 1 … 240 min | Delays a heat request when the governing flow temperature falls 1 K below target to reduce short cycling. | `N2_HC_ADD_ON_TIME_HEATING` |
| Mode Heating Circuit G | Selection | Selects the operating mode for circuit G, such as timed or continuous operation. | `N2_HC_G_MODE` |
| Program Heating Circuit G | Schedule | Schedules normal and Eco periods for circuit G. | `N2_HC_G_PROGRAM` |
| Heating Limit | 0 … 50 °C | Outdoor temperature above which space heating is suspended. | `N2_HC_HEATING_LIMIT` |
| Heating Slope | 0.1 … 3.5 | Heating curve slope. G steeper curve raises the flow target more as outdoor temperature falls. | `N2_HC_HEATING_SLOPE` |
| Parallel Translation | 0 … 30 °C | Raises the entire heating curve without changing its slope. | `N2_HC_PARALLEL_TRANSLATION` |
| Room Influence Factor | 0 … 4 | Weights the effect of room temperature error on the flow target. | `N2_HC_ROOM_FACTOR` |
| Room Temperature Heating Normal | 15 … 30 °C | Room target used to calculate flow temperature in normal heating periods. | `N2_HC_ROOM_TEMP_HEATING` |
| Room Temperature Heating Eco | 10 … 25 °C | Room target during setback periods. | `N2_HC_ROOM_TEMP_HEATING_ECO` |

## Heating Buffer

`N2_HEATING_BUFFER`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Heating Buffer Hysteresis | 1 … 10 K | The buffer stops charging at the highest heating request plus this margin. | `N2_HEATING_BUFFER_HYSTERESIS` |
| Switch-Off Condition Heating | Selection | Selects the sensor or condition that ends heating. | `N2_HB_SWITCH_OFF` |
| External Control Heating | Selection | Source of the flow target for an external request, such as an analogue input. | `N2_HB_EXTERNAL_CONTROL` |
| External Control Heating Temperature | 20 … 65 °C | Fixed temperature target when external control uses a constant setpoint. | `N2_HB_EC_HEATING_TEMP` |

## Cooling Buffer

`N2_COOLING_BUFFER`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Cooling Buffer Hysteresis | 1 … 10 K | Cooling ends at the lowest cooling request minus this margin. | `N2_COOLING_BUFFER_HYSTERESIS` |
| Switch-Off Condition Cooling | Selection | Selects the sensor or condition that ends cooling. | `N2_CB_SWITCH_OFF` |

## Circulation

`N2_HW_CIRCULATION`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Circulation | Selection | Indicates that a DHW recirculation loop is fitted. | `N2_HW_CIRCULATION` |
| Circulation Pump Runtime | 1 … 60 min | Length of one DHW recirculation pump run. | `N2_CIRCULATION_RUNTIME` |
| Circulation Pump Break Time | 0 … 240 min | Rest interval between recirculation pump runs. | `N2_CIRCULATION_BREAK_TIME` |
| Program Circulation | Schedule | Time windows for scheduled recirculation. | `N2_CIRCULATION_PROGRAM` |
| Circulation Lance | Selection | Accounts for a recirculation lance or station so the pump can pause during a draw. | `N2_CIRCULATION_LANCE` |
| Circulation mode automated | Selection | Determines whether a brief draw can trigger a recirculation cycle. | `N2_CIRCULATION_MODE_AUTOMATED` |

## Hot water station 3.0

`N2_HWS_3`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Desired Hot Water Temperature | 30 … 60 °C | Desired outlet temperature at the hot water station, separate from the tank target. | `N2_HOT_WATER_DESIRED_TEMP` |
| Mixing temperatur heating water | 30 … 70 °C | Reference for the heating water temperature set at the mixing valve. | `N2_HWS_HEWATEMP_MIXED` |

## myIDM Scheduler

`N2_CONTROLENERGY`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| iON fallback deviation degree minutes | 10 … 600 K·min | Accumulated temperature error threshold for fallback from the iON schedule. | `N2_ION_FB_HEAT_DEV_DEG_MIN` |
| Fallback Heating activate | Selection | Allows heating to depart from the schedule when the fallback condition is met. | `N2_ION_FB_HEAT_EN` |

## Auxiliary Heat 1

`N2_BIVALENCE_AUXILIARY_HEAT_1`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Bivalence Strategy | Selection | Determines whether auxiliary heat supplements or replaces the heat pump or switches between the two strategies. | `N2_BIVALENCE_STRATEGY` |
| Bivalence Point 1 | -40 … 40 °C | Below this outdoor temperature auxiliary heat can be enabled. Starting depends on the selected strategy. | `N2_BIVALENCE_POINT_1` |
| Bivalence Point 2 | -40 … 40 °C | Below this threshold the combined strategy switches to auxiliary heat in place of the heat pump. | `N2_BIVALENCE_POINT_2` |
| Minimum Dwell Time | 2 … 120 min | Off time following auxiliary shutdown. The compressor has a separate timer. | `N2_BIVALENCE_MIN_DWELL_TIME` |
| Minimum Runtime | 2 … 120 min | Intended minimum duration of an auxiliary heating cycle. | `N2_BIVALENCE_MIN_RUNTIME` |
| Deviation Degree Minutes Heating | 10 … 600 K·min | Accumulated heat deficit at which space heating can request assistance. | `N2_BIVALENCE_DEV_DEGREE_MINUTES_HEATING` |
| Deviation Degree Minutes Hot Water | 10 … 600 K·min | Separate deficit threshold for auxiliary heat when charging the DHW tank. | `N2_BIVALENCE_DEV_DEGREE_MINUTES_HOTWATER` |
| Utility Lock | Selection | Determines whether the utility block also applies to the auxiliary source. It says nothing about register 4108. | `N2_BIVALENCE_EVU` |
| Defrosting with Electric Heating Element | Selection | Allows auxiliary heat during defrost if flow or buffer temperature is too low. | `N2_BIVALENCE_DEFROSTING` |

## Sensor calibration · Heat Pump

`N2_HEAT_PUMP`

These 22 offsets correct measurements. Zero leaves the reading unchanged.

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Outdoor Temperature (B32) | -15 … 15 K | Calibration offset applied to the reading for outdoor temperature. | `N2_AI_OUTDOOR_TEMP` |
| HP Flow Temperature 1 (B33/B113) | -15 … 15 K | Calibration offset applied to the reading for hp flow temperature 1. | `N2_AI_HEAT_PUMP_FLOW_TEMP` |
| Load Sensor Temperature (B45) | -15 … 15 K | Calibration offset applied to the reading for load sensor temperature. | `N2_AI_HEAT_PUMP_LOAD_TEMP` |
| HP Return Temperature 1 (B34/B114) | -15 … 15 K | Calibration offset applied to the reading for hp return temperature 1. | `N2_AI_HEAT_PUMP_RETURN_TEMP` |
| Air Intake Temperature (B37) | -15 … 15 K | Calibration offset applied to the reading for air intake temperature. | `N2_AI_AIR_INTAKE_TEMP` |
| Heating Buffer Temperature (B38) | -15 … 15 K | Calibration offset applied to the reading for heating buffer temperature. | `N2_AI_HEATING_BUFFER_TEMP` |
| DHW Heater Temperature Bottom (B41) | -15 … 15 K | Calibration offset applied to the reading for dhw heater temperature bottom. | `N2_AI_DHW_HEATER_TEMP_1` |
| DHW Heater Temperature Top (B48) | -15 … 15 K | Calibration offset applied to the reading for dhw heater temperature top. | `N2_AI_DHW_HEATER_TEMP_2` |
| Humidity Sensor (B31) | -15 … 15 % | Calibration offset applied to the reading for humidity sensor. | `N2_AI_HUMIDITY_SENSOR` |
| Evaporator Outlet Temperature (B79) | -15 … 15 K | Calibration offset applied to the reading for evaporator outlet temperature. | `N2_AI_EVAPORATOR_OUTLET_TEMP` |
| Evaporator Pressure (B78) | -15 … 15 bar | Calibration offset applied to the reading for evaporator pressure. | `N2_AI_EVAPORATOR_PRESSURE` |
| Hotgas Temperature (B71) | -15 … 15 K | Calibration offset applied to the reading for hotgas temperature. | `N2_AI_HOTGAS_TEMP_1` |
| Condenser Pressure (B86) | -15 … 15 bar | Calibration offset applied to the reading for condenser pressure. | `N2_AI_CONDENSER_PRESSURE` |
| Liquid Pipe Temperature (B87) | -15 … 15 K | Calibration offset applied to the reading for liquid pipe temperature. | `N2_AI_LIQUID_PIPE_TEMP` |
| Flow Temp. Heating Circuit A (B51) | -15 … 15 K | Calibration offset applied to the reading for flow temp. heating circuit a. | `N2_AI_FLOW_TEMP_HC_A` |
| Room Temp. Heating Circuit A (B61) | -15 … 15 K | Calibration offset applied to the reading for room temp. heating circuit a. | `N2_AI_ROOM_TEMP_HC_A` |
| Flow Temp. Heating Circuit D (B54) | -15 … 15 K | Calibration offset applied to the reading for flow temp. heating circuit d. | `N2_AI_FLOW_TEMP_HC_D` |
| Room Temp. Heating Circuit D (B64) | -15 … 15 K | Calibration offset applied to the reading for room temp. heating circuit d. | `N2_AI_ROOM_TEMP_HC_D` |
| Flow 1 (B2/B122) | -15 … 15 l/min | Calibration offset applied to the reading for flow 1. | `N2_AI_FLOW_HEATING_OFFSET` |
| Hot water temperature (B42) | -15 … 15 K | Calibration offset applied to the reading for hot water temperature. | `N2_AI_HWS_T_B42` |
| Cold water temperature (B121) | -15 … 15 K | Calibration offset applied to the reading for cold water temperature. | `N2_AI_HWS_T_B121` |
| Heating water exit temperature (B110) | -15 … 15 K | Calibration offset applied to the reading for heating water exit temperature. | `N2_AI_HWS_T_B110` |

## Defrosting

`N2_DEFROSTING`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Temperature Defrost End | 6 … 50 °C | Condensing temperature at which defrost can end. | `N2_TEMP_DEFROST_END` |
| Maximum Defrost Time | 10 … 35 min | Time limit for a single defrost cycle. | `N2_MAX_DEFROST_TIME` |
| Defrost Release Temperature | 5 … 25 °C | Below this outdoor temperature the controller may defrost on demand. | `N2_DEFROST_RELEASE_TEMP` |
| Defrost Fan Speed | 0 … 10 | Fan command on the controller scale during defrost. | `N2_DEFROST_FAN_SPEED` |
| Defrost Blocking Time | 10 … 120 min | Interval blocking another regular defrost cycle. | `N2_DEFROST_BLOCK_TIME` |
| Defrost Dwell Time | 0 … 600 s | Pause after defrost to let meltwater drain. | `N2_DEFROST_DOWNTIME_TIME` |
| Defrost Safety Defrosting | 0 … 6 h | Interval for the additional safety defrost cycle. | `N2_DEFROST_SAFETY_DEFROSTING` |
| Defrost Difference | 10 … 200 K·min | Accumulated deviation that triggers demand-based defrost. | `N2_DEFROST_DIFFERENCE` |

## Hot Water Loading

`N2_HOTWATER_CHARGE`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Switch-off Temperature | 46 … 67 °C | Tank temperature at which DHW charging stops. | `N2_HOTWATER_MAX_TEMP` |
| Switch-on Temperature | 30 … 50 °C | Below this tank temperature charging can start in an enabled period. | `N2_HOTWATER_MIN_TEMP` |
| Hot water comfort | Selection | Allows charging on demand outside the regular time windows. | `N2_HOTWATER_COMFORT` |
| Charge Pump P | 0.1 … 120 | Responds to the present error in the DHW charging pump control loop. | `N2_HOTWATER_SPEED_CHARGE_PUMP_P` |
| Charge Pump I | 0.1 … 220 | Compensates for persistent error over time in the DHW charging pump control loop. | `N2_HOTWATER_SPEED_CHARGE_PUMP_I` |
| Charge Pump D | 0 … 220 | Responds to the rate of change of the error in the DHW charging pump control loop. | `N2_HOTWATER_SPEED_CHARGE_PUMP_D` |
| Charge Pump Minimum Speed | 0 … 100 % | Lower speed limit of the charging pump during DHW production. | `N2_HOTWATER_MIN_SPEED` |
| Charge Pump Maximum Speed | 13 … 100 % | Upper speed limit of the charging pump during DHW production. | `N2_CHARGE_PUMP_MAX_SPEED_PRIO` |
| Program Hot Water | Schedule | Time windows for normal DHW tank charging. | `N2_HOTWATER_PROGRAM` |
| Bivalent Hot Water Charge | Selection | Allows auxiliary heat to help reach the DHW target in cold weather. | `N2_AUTOEXAG_FUNCION` |
| Legionella Function | Selection | Legionella control selection. This field cannot confirm achieved temperature or holding time. | `N2_LEGIONELLA_FUNCTION` |

## Pump characteristics

`N2_MENUE_HWS_PUMPCHAR`

| Parameter | Range or format | Meaning | API key |
|---|---|---|---|
| Minimum pump speed | 13 … 35 % | Minimum speed of the hot water station pump during a draw. | `N2_HWS_PUMPSPEED_MIN` |

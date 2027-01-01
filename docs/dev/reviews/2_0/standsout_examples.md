# The line over every example, main against the one finder (stands_out.py)

## Third round (agent/stands-out-3), against main at 48dade472: 130 recordings, 25 changed, none worse

Made by reading every recording under `examples/` with each tree's own code (`Store().open_file`, `run_line.line` in English and Hebrew) and comparing the two texts. Judged by the builder.

| Recording | Main | Now | Judged |
|---|---|---|---|
| automations/platform_run.csv | the scale factor of imu[1] | the same, and: imu[0].ay jumped to 14.9 and back, at 200 s | better: the one sample is in the file (0.0, 14.9, 0.1), main said nothing of it |
| ballistics/firing_table.csv | elevation_deg oscillates at 0.04 Hz | Nothing stands out | better: a table of shots, not a time signal |
| bench/pump_run_08.parquet | no samples for 2 s | the same, and: Pressure jumped to 21 bar and back, at 412 s | better: the water hammer the example plants (0.1 s), missed by main |
| copter_flight.bin | RATE.R up to 73.5 deg/s from its command | the same; other signals named beside it | same |
| engine_dyno/dyno_sweep.csv | Nothing stands out | Vibration_g went from 0.293 to 1.14 for 99.2 s and came back, at 299.9 s | better: the resonance of the sweep |
| folder_of_flights/X8-A_2026-10-07.bin | RATE.P up to 52.5 deg/s from its command, RATE.R, vibration | the same three; other signals named beside them | same |
| investigate/heavy_payload.csv | Motor3 at its limit, then Roll away from its command, 3 of 3 times | Wind out of its usual level, then Motor3 at its limit, 3 of 3 times; then Roll, 3 times; then Motor1, 3 times | better: the gust the demo plants comes first |
| investigate/heavy_payload_new_props.csv | Nothing stands out | Wind left its level and came back 3 times, the farthest to 11.3, the first at 38.1 s; Vibe_Z, Motor3, Motor1 and Battery_V with it | better: the three gusts |
| investigate/light_payload.csv | Nothing stands out | Vibe_Z left its level and came back 3 times, the farthest to 3.39, the first at 38.2 s; Motor3 and Motor1 with it | better: the same three |
| multirate/recorder.h5, recorder_empty_cells.csv, recorder_own_time.csv | IMU.ax oscillates at 0.4 Hz | Nothing stands out | better: a wave that is the same all along (Checks still lists it) |
| serial_link/link_columns.csv | byte_8 oscillates at 3.9 Hz | Nothing stands out | better: a byte of a counter |
| sim_vs_flight/flight_attitude_doublets.bin | three accelerations oscillate at 82 Hz | Nothing stands out | same: a steady vibration all along (Checks still lists it) |
| homework/step_measured.csv, step_sim.mat; simulation/montecarlo/mc_*_f1_*.csv (8) | Nothing stands out | y (pos) went from 0 to 1 (10) between ... and ... and stayed there. Nothing else stands out | better: the step itself is what the file holds; no finding is counted |
| sweeps/drone_tuning.csv | energy_wh jumped to 133 and back, at 5 s | Nothing stands out | better: a table of runs; "5 s" was its wind |

## First and second round

Before: origin/main at fbfee2a. After: agent/stands-out. 129 recordings, 17 changed. Long lines are cut with "...".

| Recording | Before | After | Would an engineer agree |
|---|---|---|---|
| automations/platform_run.csv | imu[1]: acc x: scale factor 0.73 (more than 5.00 % off 1). ins stayed within 1.5 m of 6dof horizontally, the farthest at 230.0 s. The gap of ins: as far as it flies in 0.075 s. Compared with the true path in the recording (6dof). | imu[1]: acc x: scale factor 0.73 (more than 5.00 % off 1). Also: imu[0].ax jumped to 16.6 and back, at 20 s, in CLIMB. ins stayed within 1.5 m of 6dof horizontally, the farthest at 230.0 s. The gap of ins: as far as it flies in 0.075 s. Compared with the true ... | agree (a real jump of one channel) |
| ballistics/firing_table.csv | elevation_deg oscillates at 0.04 Hz – 39.4 peak to peak, 65 % of its movement, at 1 s, in standard. | Nothing stands out. | agree (a table of shots, not a time signal) |
| copter_flight.bin | RATE.R was up to 73.5 deg/s away from its command, at 139.9 s, for 5.9 s (137.4 – 143.3 s), in AUTO; usually within 10.1 deg/s; a larger gap (107 deg/s) only while it was answering a step of its command. At the same time: RATE.P away from its command, VIBE[0]. ... | RATE.R was up to 73.5 deg/s away from its command, at 139.9 s, for 5.9 s (137.4 – 143.3 s), in AUTO; usually within 10.1 deg/s; a larger gap (107 deg/s) only while it was answering a step of its command. At the same time: RATE.P away from its command, VIBE[0]. ... | agree (VibeZ bump added; headline the same) |
| engine_dyno/dyno_sweep.csv | Nothing stands out. | Vibration_g went from 0.293 to 1.14 for 99.2 s and came back, at 299.9 s. | agree (a raised stretch of vibration) |
| folder_of_flights/X8-A_2026-10-07.bin | RATE.P was up to 52.5 deg/s away from its command, at 142.2 s, for 1.8 s (141.6 – 143.4 s), in AUTO; usually within 6.07 deg/s; a larger gap (67.2 deg/s) only while it was answering a step of its command. At the same time: VIBE[0].VibeX out of its level. Also: ... | RATE.P was up to 52.5 deg/s away from its command, at 142.2 s, for 1.8 s (141.6 – 143.4 s), in AUTO; usually within 6.07 deg/s; a larger gap (67.2 deg/s) only while it was answering a step of its command. At the same time: XKF4[0].SP out of its level, XKF4[0]. ... | agree (headline the same; companions re-ordered) |
| gnc_end_to_end/mission_run.csv | Waypoint 3 was passed 150 m away, at 139.9 s, in ATT_HOLD; the others within 1 m; guidance itself recorded 2.5 m to it at that moment. Also: ins was off by up to 25.8 m horizontally, at 199.9 s, and act.aileron_r_cmd with it, in TURN; ekf: its velocity does no ... | Waypoint 3 was passed 150 m away, at 139.9 s, in ATT_HOLD; the others within 1 m; guidance itself recorded 2.5 m to it at that moment. Also: ins was off by up to 25.8 m horizontally, at 199.9 s, and act.aileron_r_cmd with it, in TURN; ekf: its velocity does no ... | agree (same headline) |
| gnc_split/faults_nav.csv | Nothing to compare the navigation with: its error was not checked. The position of ins jumps by 15.5 m at 200.0 s, more than its motion explains. The recording has no truth and no GNSS receiver. Nothing else stands out. | ins.vel.n went from 21.7 to 25.4 for 6 s and came back, at 170 s. Nothing to compare the navigation with: its error was not checked. The position of ins jumps by 15.5 m at 200.0 s, more than its motion explains. The recording has no truth and no GNSS receiver. | agree (the planted fault, not said before) |
| investigate/heavy_payload_new_props.csv | Nothing stands out. | Wind went from 2.5 to 11.1 for 1.2 s and came back, at 63.1 s, in AUTO. At the same time: Motor3 out of its level. Also: Vibe_Z went from 0.799 to 3.4 for 0.96 s and came back, at 38.3 s, and Motor1 and Battery_V with it, in AUTO. | agree (the demo's planted disturbances) |
| investigate/light_payload.csv | Nothing stands out. | Vibe_Z went from 0.806 to 3.38 for 1.2 s and came back, at 38.2 s, in AUTO. Also: Motor3 went from 1591 to 1885 for 0.86 s and came back, at 63.3 s, in AUTO. | agree (the demo's planted disturbances) |
| multirate/recorder.h5 | IMU/ax oscillates at 0.4 Hz – 0.598 peak to peak, 95 % of its movement, at 0 s. Nothing to compare the position of GPS with: its error was not checked. | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. | agree (a wave the same all along) |
| multirate/recorder_empty_cells.csv | IMU.ax oscillates at 0.4 Hz – 0.598 peak to peak, 95 % of its movement, at 0 s. Nothing to compare the position of GPS with: its error was not checked. | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. | agree (same) |
| multirate/recorder_own_time.csv | IMU.ax oscillates at 0.4 Hz – 0.598 peak to peak, 95 % of its movement, at 0 s. Nothing to compare the position of GPS with: its error was not checked. | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. | agree (same) |
| serial_link/link_columns.csv | byte_8 oscillates at 3.9 Hz – 147 peak to peak, 62 % of its movement, at 0.0103 s. | Nothing stands out. | agree (a counter-like byte) |
| sim_vs_flight/flight_attitude_doublets.bin | IMU[0].AccZ [m/s/s] oscillates at 82 Hz – 4.8 m/s/s peak to peak, 98 % of its movement, at 95.0 s. At the same time: IMU[0].AccX [m/s/s] oscillates at 82 Hz – 1.2 m/s/s peak to peak, 89 % of its movement, IMU[0].AccY [m/s/s] oscillates at 82 Hz – 1 m/s/s peak ... | Nothing stands out. | partly (steady 82 Hz vibration is no longer named) |
| sweeps/drone_tuning.csv | energy_wh jumped to 133 and back, at 5 s, in strong. | Nothing stands out. | agree (a table of runs) |
| uav_flight.csv | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. | Battery went from 16.8 to 16 V for 59.7 s and came back, at 30.2 s, in TAKEOFF. Nothing to compare the position of GPS with: its error was not checked. | partly (a real sag, but expected under take-off load) |
| uav_flight_windy.csv | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. | Battery went from 16.7 to 15.8 V for 59.9 s and came back, at 42.1 s, in TAKEOFF. Nothing to compare the position of GPS with: its error was not checked. | partly (same) |

## Unchanged

| Recording | Line |
|---|---|
| ardupilot_lanes.csv | The navigation stayed with GPS[0]: no gap beyond what is usual between them (3.36 m). An error smaller than that cannot be seen against GPS[0]. Compared with GP ... |
| ballistics/model_nominal.csv | model.att.pitch reached -62.1 deg, at 77.6 s, from 75.1 s to the end of the recording (2.5 s); outside -60 … 60 deg. |
| ballistics/model_with_met.csv | Nothing stands out. Nothing to compare the position of met with: its error was not checked. |
| ballistics/radar_track.csv | Nothing stands out. Nothing to compare the position of radar with: its error was not checked. |
| ballistics/vacuum.csv | Nothing stands out. Nothing to compare the position of vacuum with: its error was not checked. |
| bench/pump_run_07.parquet | No samples for 2 s, from 300 s, in STEADY. Also: Pressure jumped to 21 bar and back, at 412 s, in STEADY. |
| bench/pump_run_08.parquet | No samples for 2 s, from 300 s, in STEADY. |
| bridge_inspection/field_test.csv | clearance: 2.91 m from East abutment at 256.6 s - nearer than the 3 m to keep, for 1.2 s in all (once). Also: coverage: only 28 of 32 points inspected (88 %; re ... |
| bridge_inspection/montecarlo/mc_01.csv | clearance: 1.94 m from West abutment at 319.0 s - nearer than the 3 m to keep, for 3 s in all (once). Also: coverage: only 28 of 32 points inspected (88 %; requ ... |
| bridge_inspection/montecarlo/mc_02.csv | ins stayed within 0.63 m of 6dof horizontally, the farthest at 219.4 s. The gap of ins: as far as it flies in 0.42 s. The GNSS was lost 5 times, 37 s in all; th ... |
| bridge_inspection/montecarlo/mc_03.csv | clearance: 2.35 m from West abutment at 320.2 s - nearer than the 3 m to keep, for 3 s in all (once). ins stayed within 4.55 m of 6dof horizontally, the farthes ... |
| bridge_inspection/montecarlo/mc_04.csv | ins: believes it inspected 2 point(s) it never saw: P1E-lo, P2E-lo - it reports 100 %, the truth is 94 %. ins stayed within 4.6 m of 6dof horizontally, the fart ... |
| bridge_inspection/montecarlo/mc_05.csv | clearance: 1.66 m from West abutment at 319.8 s - nearer than the 3 m to keep, for 3.8 s in all (once). ins stayed within 4.64 m of 6dof horizontally, the farth ... |
| bridge_inspection/montecarlo/mc_06.csv | ins stayed within 1.12 m of 6dof horizontally, the farthest at 219.0 s. The gap of ins: as far as it flies in 0.74 s. The GNSS was lost 5 times, 31 s in all; th ... |
| bridge_inspection/montecarlo/mc_07.csv | clearance: 2.71 m from East abutment at 361.2 s - nearer than the 3 m to keep, for 2 s in all (once). ins stayed within 4.5 m of 6dof horizontally, the farthest ... |
| bridge_inspection/montecarlo/mc_08.csv | ins stayed within 1.48 m of 6dof horizontally, the farthest at 195.4 s. The gap of ins: as far as it flies in 0.96 s. The GNSS was lost 5 times, 66 s in all; th ... |
| bridge_inspection/montecarlo/mc_09.csv | clearance: 2.88 m from West abutment at 319.6 s - nearer than the 3 m to keep, for 1 s in all (once). ins stayed within 1.59 m of 6dof horizontally, the farthes ... |
| bridge_inspection/montecarlo/mc_10.csv | clearance: 1.73 m from West abutment at 320.0 s - nearer than the 3 m to keep, for 4 s in all (once). ins stayed within 5.06 m of 6dof horizontally, the farthes ... |
| bridge_inspection/montecarlo/mc_11.csv | clearance: 1.68 m from West abutment at 319.0 s - nearer than the 3 m to keep, for 3.4 s in all (once). Also: coverage: only 28 of 32 points inspected (88 %; re ... |
| bridge_inspection/montecarlo/mc_12.csv | ins: believes it inspected 1 point(s) it never saw: P1E-lo - it reports 100 %, the truth is 97 %. ins stayed within 2.42 m of 6dof horizontally, the farthest at ... |
| bridge_inspection/sim_run.csv | gdn.alt was up to 7.19 away from its command, at 363.5 s, for 28 s (363.5 – 391.2 s), in RETURN; usually within 0.061; a larger gap (18.6) only while it was ans ... |
| can_bus/vehicle.log | WheelSpeeds.fl went from 85.1 to 0 km/h for 1 s and came back, at 95 s, in SPORT. Also: Battery has no samples, for 1.6 s (141.9 – 143.5 s), in NORMAL. Nothing ... |
| can_bus/vehicle_start.blf | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. |
| can_bus/vehicle_start.mf4 | Nothing stands out. Nothing to compare the position of GPS with: its error was not checked. |
| channel/link_run1.csv | Nothing stands out. |
| channel/link_run2.csv | Nothing stands out. |
| drones/drone_a.csv | Nothing stands out. |
| drones/drone_b.csv | Nothing stands out. |
| drones/drone_c.csv | Nothing stands out. |
| engine_dyno/runup_vibration.csv | Nothing stands out. |
| folder_of_flights/X8-A_2026-09-02.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-A_2026-09-09.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-A_2026-09-16.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-A_2026-09-23.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-A_2026-09-30.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-B_2026-09-05.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-B_2026-09-19.bin | Poor GPS precision: HDop up to 3.2 (more than 2), at 118.4 s, in AUTO. At the same time: Few GPS satellites: down to 5. Nothing to compare the position of GPS[0 ... |
| folder_of_flights/X8-B_2026-10-03.bin | Nothing stands out. Nothing to compare the position of GPS[0] with: its error was not checked. |
| folder_of_flights/X8-B_2026-10-17.bin | Battery below its low limit (14 V) for 10 s or longer: lowest 13.62 V, at 222.4 s, in LAND. Nothing to compare the position of GPS[0] with: its error was not ch ... |
| gnc_split/faults_6dof.csv | 6dof.alpha reached 24 deg, at 150.0 s, for 0.5 s (150.0 – 150.5 s); outside -10 … 20 deg. |
| gnc_split/faults_control.csv | ctrl.q was up to 8.01 away from its command, at 161.5 s, for 9.8 s (160.1 – 169.9 s); usually within 0.029. At the same time: act.aileron_l_cmd · act.aileron_r_ ... |
| gnc_split/faults_guidance.csv | Nothing stands out. |
| gnc_split/faults_sensors.csv | gps has no samples, for 4.2 s (59.8 – 64.0 s). Nothing to compare the position of gps with: its error was not checked. |
| gnc_split/gusty_6dof.csv | Nothing stands out. |
| gnc_split/gusty_control.csv | act.aileron_l_cmd (20), act.aileron_r_cmd (-20) held their largest recorded values, for 60 s, 25 % of the recording (the longest 140.0 – 200.0 s). |
| gnc_split/gusty_guidance.csv | Nothing stands out. |
| gnc_split/gusty_nav.csv | Nothing to compare the navigation with: its error was not checked. The recording has no truth and no GNSS receiver. Nothing else stands out. |
| gnc_split/gusty_sensors.csv | Nothing stands out. Nothing to compare the position of gps with: its error was not checked. |
| gnc_split/nominal_6dof.csv | Nothing stands out. |
| gnc_split/nominal_control.csv | act.aileron_l_cmd (20), act.aileron_r_cmd (-20) held their largest recorded values, for 60 s, 25 % of the recording (the longest 140.0 – 200.0 s). |
| gnc_split/nominal_guidance.csv | Nothing stands out. |
| gnc_split/nominal_nav.csv | Nothing to compare the navigation with: its error was not checked. The recording has no truth and no GNSS receiver. Nothing else stands out. |
| gnc_split/nominal_sensors.csv | Nothing stands out. Nothing to compare the position of gps with: its error was not checked. |
| gps_nmea/city_drive.nmea | GGA.lat [deg] has no samples, for 4.2 s (70.8 – 75.0 s), in A. |
| gps_nmea/city_drive_uart.csv | Nothing stands out. |
| gps_nmea/receiver.nmea | GGA.lat [deg] has no samples, for 5.2 s (59.8 – 65.0 s), in A. |
| gps_nmea/receiver_uart.csv | Nothing stands out. |
| homework/step_measured.csv | Nothing stands out. |
| homework/step_sim.mat | Nothing stands out. |
| inspection_local/flight_1.csv | nav stayed within 0.54 m of true horizontally, the farthest at 104.2 s. Compared with the true path in the recording (true). Nothing else stands out. |
| inspection_local/flight_2.csv | clearance: 0.68 m from Bridge at 105.2 s - nearer than the 1.50 m to keep, for 3.45 s in all (once). nav stayed within 3.21 m of true horizontally, the farthest ... |
| inspection_local/flight_3.csv | clearance: a collision: 0 m from Bridge at 101.5 s (the vehicle's own size: 0.30 m). nav stayed within 6.23 m of true horizontally, the farthest at 105.7 s. The ... |
| local_frames.csv | Nothing stands out. |
| nav_fault/fault.csv | Nothing stands out. |
| nav_fault/ref.csv | Nothing stands out. |
| param_change/pump_kt050.csv | Nothing stands out. |
| param_change/pump_kt055.csv | Nothing stands out. |
| report_demo/mission_gust.csv | ctrl.roll was up to 27.5 deg away from its command, at 150.0 s, for 17 s (140.8 – 157.6 s), in CRUISE; usually within 0.3 deg. Also: modes: 4 loop(s) never sett ... |
| report_demo/mission_ref.csv | modes: 4 loop(s) never settle after a mode change - ctrl.alt after 260.0 s (into LAND). nav stayed within 1.41 m of sim horizontally, the farthest at 172.8 s. T ... |
| run_012.csv | Nothing stands out. |
| run_013.csv | Nothing stands out. |
| run_014.csv | Nothing stands out. |
| run_envelope/columns.csv | Nothing stands out. |
| serial_link/link_mixed.csv | Nothing stands out. |
| serial_link/link_tx_rx.csv | Nothing stands out. |
| serial_link/link_tx_rx_day2.csv | Nothing stands out. |
| serial_link/power_uart.csv | Nothing stands out. |
| serial_link/sensor_uart.csv | Nothing stands out. |
| sim_vs_flight/sim_attitude_doublets.mat | Nothing stands out. |
| simulation/cruise_sim.csv | Nothing stands out. |
| simulation/cruise_test.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f0.6_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f0.6_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f0.6_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f0.6_s4.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f1_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f1_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f1_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m0.8_f1_s4.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f0.6_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f0.6_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f0.6_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f0.6_s4.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f1_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f1_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f1_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1.3_f1_s4.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f0.6_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f0.6_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f0.6_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f0.6_s4.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f1_s1.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f1_s2.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f1_s3.csv | Nothing stands out. |
| simulation/montecarlo/mc_m1_f1_s4.csv | Nothing stands out. |
| simulation/process_plant.h5 | Nothing stands out. |
| simulation/servo_step.mat | Nothing stands out. |
| sweeps/drone_tuning_refine.csv | Nothing stands out. |
| sweeps/mission_assumptions.csv | Nothing stands out. |
| sweeps/payload_transfer.csv | Nothing stands out. |
| three_objects.csv | nav stayed within 3.27 m of phys horizontally, the farthest at 108.8 s. The gap of nav: as far as it flies in 0.055 s, no more than gps itself is usually off by ... |

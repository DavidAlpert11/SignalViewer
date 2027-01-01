from real import *
m='gnc_end_to_end/mission_run.csv'; h='investigate/heavy_payload.csv'; p='simulation/process_plant.h5'
cmd(h,38,39.3,'Roll'); cmd(h,38.8,40,'Roll');cmd(h,99,101,'Roll'); cmd(h,38,38.6,'Battery_V'); cmd(h,37.5,38.5,'Wind'); cmd(h,99,101,'Mode')
cmd(p,595,610,'plant/temperature_C'); cmd(p,1495,1510,'plant/temperature_C'); cmd(p,1795,1815,'controller/output_kW'); cmd(p,598,604,'plant/heater_kW')
cmd('param_change/pump_kt055.csv',2.5,4,'motor.torque*'); cmd('param_change/pump_kt055.csv',2.5,4,'motor.speed*')
cmd('run_013.csv',7,8,'RPM');cmd('run_013.csv',4,6,'Thr*')
cmd('uav_flight.csv',86,92,'ATT.Pitch*');cmd('uav_flight.csv',88,92,'ATT.Roll*')

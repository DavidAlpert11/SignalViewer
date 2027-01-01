from real import *
m='gnc_end_to_end/mission_run.csv';n='nav_fault/fault.csv';v='can_bus/vehicle.log'
cmd(m,19,22,'6dof.att.pitch');cmd(m,98,102,'6dof.att.roll');cmd(m,138,142,'act.aileron_l');cmd(m,79,82,'gdn.speed')
cmd(n,1.5,3,'nav.pitch*');cmd(n,13.5,15,'nav.status');cmd(n,35,37,'true.pitch*')
cmd('simulation/servo_step.mat',0,2,'*angle*')

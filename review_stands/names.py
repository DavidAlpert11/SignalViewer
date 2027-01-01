from h import *
from svcore import reportparts as rp
for a in (["RATE.RDes","RATE.R"],["CTUN.DAlt","CTUN.Alt"],["desired_speed","speed"],["speed_ref","speed"],["speed_setpoint","speed"],["SP_temp","PV_temp"],["temp_sp","temp"],["target_rpm","rpm"],["u1","y1"],["valve_soll","valve_ist"],["pos_cmd"],["rcin.C1","rcout.C1"]):
    print(a,[ (p["setpoint"][2:],p["measured"][2:]) for p in rp.setpoint_pairs(["r/"+x for x in a],{})])

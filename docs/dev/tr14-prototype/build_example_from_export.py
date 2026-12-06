import json,sys,importlib.util
spec_=importlib.util.spec_from_file_location("sd","/home/claude/work/sweep_decision.py");sd=importlib.util.module_from_spec(spec_);spec_.loader.exec_module(sd)
D=json.load(open('src/data.json'))
# an Across result `r` as transfer() returns it, rebuilt from the export's own blocks
r={"column":"payload_kg","columns":["payload_kg"],"values":[2,1,3],"combos":[[2],[1],[3]],"params":D["params"],
   "scenarios":["wind_mps","air_temp_c","gusts"],"outputs":["tracking_error_deg","overshoot_pct","motor_temp_c","energy_wh"],
   "goal":{"column":"energy_wh","direction":"min"},"order":{"payload_kg":[2,1,3]},
   "conditions":[{"column":k,"op":v["op"],"limit":v["limit"],"label":f"{k} {v['op']} {v['limit']:g}"} for k,v in D["limits"].items()],
   "perValue":[{"value":2,"holding":1,"best":70.88},{"value":1,"holding":0,"best":None},{"value":3,"holding":1,"best":82.05}],
   "every":{"columns":D["axes"],"runs":D["every"]["runs"]}}
html=sd.page(r,title="Controller gains under uncertain payload: from the problem to the choice",source="mission_assumptions_across_payload_kg")
open("Decision_report_payload_kg.html","w",encoding="utf-8").write(html);print(len(html))

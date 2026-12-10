# A bridge inspection: the simulation and the field test

**The question:** does the inspection plan that passed in the simulation hold in the field?

**The answer:** no - the simulation said 100 % with room to spare; in the field the vehicle inspected fewer points than required and came inside the distance to keep, because its navigation without GPS drifts more, and it answers slower, than its model allows.

[[summary]]

## The mission

A small multirotor with a camera inspects a road bridge: 32 points to photograph on the deck's two faces, on the four faces of each pier and under the deck. The mission was planned and flown in a simulation (`sim_run.csv`), then flown for real (`field_test.csv`, its reference a track processed after the flight, `truth.*`). Both are judged by one file beside them, `site.json`: the bridge's bodies, the points, the camera's range and field of view, the distance to keep and the coverage required.

Three questions decide whether an inspection worked, and a fourth comes with every simulation:

1. Were the points inspected - in range, in view, from the front of their surface, nothing in between, when a photograph was taken?
2. How near did the vehicle come to the structure?
3. Does the vehicle know? Under the deck there is no GPS; the navigation drifts and the controller flies the drifted position along the plan.
4. Is the model right - and what in it should change?

## Inspected, clear of the structure - and what the vehicle believes

The simulation passes all three. The field test does not: the coverage falls below the share required, the vehicle comes nearer to an abutment than the distance to keep, and its navigation **believes every point was photographed**. The mission report the vehicle would hand in is wrong, and only the reference track shows it.

[[chain mission]]

## Where the navigation went

Each recording's navigation against its own reference. In the simulation the error stays small under the deck; in the field the GPS is lost for longer and the error grows to several metres - the size of the gap between the camera and a pier's face.

[[navigation | position, top 1]]

## The model against reality

The same measures taken on the simulation and on the test, each on its own samples, the different ones first with what in the model to look at.

[[chain fidelity]]

## The physical model from the flight

The vehicle's physics fitted from each recording - thrust, drag, the moments, each loop's time constant. The flight's value over the simulation's is the factor to put on the model's parameter.

[[chain identify]]

## Conclusion

- **The plan is not valid as simulated:** the simulation said 100 % with room to spare; the vehicle inspected fewer points than required and came inside the distance to keep.
- **Why:** the navigation without GPS drifts more than the model allows (longer outages, a compass bent near the steel, a noisier barometer), and the vehicle answers slower and with more drag than its model.
- **What to do:** put the factors of the last section into the model, widen the GPS outage and the sensors' errors to the levels measured, and run the Monte-Carlo again (`montecarlo/`, twelve runs here) - the plan is chosen by the share of runs that reach the coverage with no body approached, with its interval:

```
signalviewer-cli report "examples/bridge_inspection/montecarlo/*.csv" --doc runs.md --out runs.html
```

with `runs.md` holding `[[chain mission | table]]`.

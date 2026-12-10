# Find what went wrong: the roll in the gusts

**The question:** why is the roll lost in the gusts on the heavy run, and do the new propellers fix it?

**The answer:** with 2.4 kg motor 3 saturates at 2000 in each gust, so the roll cannot be held (the error reaches {{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }}°); the light run has room to spare; with larger propellers the same 2.4 kg keeps motor 3 at most {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} - the fix holds for these gusts.

## The question

One quadcopter mission - takeoff, AUTO through three wind gusts, loiter, land - flown three times:

| Run | Payload | Largest roll error [°] | Motor 3, highest |
|---|---|---|---|
| `heavy_payload.csv` - went wrong | 2.4 kg | {{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }} | {{ max({heavy_payload.csv:Motor3}) :.0f }} |
| `light_payload.csv` - good | 1.2 kg | {{ absmax({light_payload.csv:Roll} - {light_payload.csv:DesRoll}) :.1f }} | {{ max({light_payload.csv:Motor3}) :.0f }} |
| `heavy_payload_new_props.csv` - the fix, flown | 2.4 kg, larger propellers | {{ absmax({heavy_payload_new_props.csv:Roll} - {heavy_payload_new_props.csv:DesRoll}) :.1f }} | {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} |

In the heavy run the roll leaves its command three times, at the three gusts - each time for about a second. Why there,
and why not in the other runs?

## The command and the response

[[tracking roll]]

## The runs compared, the differences ranked

The good run is the baseline; every signal the runs share is compared with it on every sample, and ranked by how far it
differs as a share of how much it moves.

[[differences | base light_payload.csv]]

Two kinds of difference: the motors differ all the run long - their level follows the weight and the propellers; the
roll differs only in short regions, the first at 38.4 s. The short ones are the event.

## What sets the bad run apart

Motor 3 at its limit (above 1990) names the run that went wrong; the payload alone does not - the fix carries the same
2.4 kg.

[[runs max Motor3 > 1990]]

## The order of events

Around the first gust, in the heavy run: the wind rises first, the vibration about 0.1 s later, motor 3 reaches its
limit 0.1 s after that, and the roll leaves its command about 0.15 s after the motor (in the app: two cursors on the
first bump, then **What changed?**).

[[plot {heavy_payload.csv:Wind}, {heavy_payload.csv:Vibe_Z} | 36..42]]

[[plot {heavy_payload.csv:Motor3}, {heavy_payload.csv:Motor1} | 36..42]]

[[plot {heavy_payload.csv:Roll}, {heavy_payload.csv:DesRoll} | 36..42]]

## The answer

- **The cause.** A gust asks motor 3 for more thrust. With 2.4 kg it already hovers near its limit: it saturates at
  2000 for {{ integral({heavy_payload.csv:Motor3} > 1990) :.1f }} s over the three gusts, and the roll cannot be held - the error
  reaches {{ absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f }}°.
- **Not the payload alone.** The light run (1.2 kg) meets the same gusts with room to spare (motor 3 at most
  {{ max({light_payload.csv:Motor3}) :.0f }}); its roll holds.
- **The fix holds.** Larger propellers give the same thrust at a lower output: with the same 2.4 kg motor 3 peaks at
  {{ max({heavy_payload_new_props.csv:Motor3}) :.0f }} and the roll error stays at {{ absmax({heavy_payload_new_props.csv:Roll} - {heavy_payload_new_props.csv:DesRoll}) :.1f }}°. The margin is
  {{ 2000 - max({heavy_payload_new_props.csv:Motor3}) :.0f }} - enough for these gusts; a stronger gust would find the limit again.

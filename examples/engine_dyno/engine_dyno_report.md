# An engine on a dyno: its map, and what its vibration says

**The question:** where does the engine use the least fuel, and what makes it vibrate?

**The answer:** the least fuel per kWh is at high load in the middle of the speed range (the map's island); the vibration hump at 4000-4500 RPM is the mount's resonance, not the engine; and the envelope shows an outer-race bearing defect - replace the bearing.

## The two recordings

- `dyno_sweep.csv` - the engine held at steady points, 10 Hz: the speed from 1000 to 6000 RPM in steps of 500, at each
  speed the throttle from 10 to 100 % (each point held 4 s); torque, power, fuel per kWh (BSFC), exhaust and coolant
  temperatures and the vibration level.
- `runup_vibration.csv` - the engine block's accelerometer at 2 kHz for 20 s: idle, a run-up to 6000 RPM, a coast down
  to 3000 and a hold there; with the speed, its command and the data system's envelope channel (a band-pass of
  550-950 Hz, demodulated).

## The engine map

{{ tb = tmin({BSFC_g_kWh}) }}{{ tv = tmax({Vibration_g}) }}

- **Least fuel per kWh:** {{ min({BSFC_g_kWh}) :.0f }} g/kWh, at {{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} RPM and
  {{ mean({Throttle_pct}, tb - 0.2, tb + 0.2) :.0f }} % throttle - an island on the map; light loads cost the most
  (up to {{ max({BSFC_g_kWh}) :.0f }} g/kWh).
- **Most power:** {{ max({Power_kW}) :.0f }} kW; most torque {{ max({Torque_Nm}) :.0f }} N·m.
- **Exhaust** from {{ min({Exhaust_C}) :.0f }} to {{ max({Exhaust_C}) :.0f }} °C, rising with both speed and load;
  **coolant** held at {{ mean({Coolant_C}) :.1f }} °C by the thermostat.

## The vibration: a hump, and where it comes from

The sweep's vibration level is calm most of the time - about {{ mean({Vibration_g}, 0, 300) :.2f }} g below 4000 RPM -
and has a second hump in its spread: up to {{ max({Vibration_g}) :.2f }} g, at {{ mean({RPM}, tv - 0.2, tv + 0.2) :.0f }} RPM.
The map shows it as a band across every throttle between 4000 and 4500 RPM: a speed, not a load.

The run-up tells why. Its spectrogram has three kinds of line:

1. **The engine's orders** - 1×, 2× (a four-cylinder fires twice a revolution) and 4× the shaft speed: lines that rise
   and fall with the speed.
2. **The mount's resonance** - a line at 142 Hz that stays whatever the speed. The 2nd order crosses it at
   142 × 60 / 2 = 4260 RPM, and the block shakes hardest there - on the way up and again on the way down
   (the largest vibration below 300 Hz at {{ tr = tmax(abs(lowpass({block.accel [g]}, 300))) }}{{ tr :.1f }} s, at
   {{ mean({engine.rpm}, tr - 0.05, tr + 0.05) :.0f }} RPM). That is the hump of the sweep.
3. **Lines at 3.57× and 7.14× the shaft speed, and a band near 760 Hz** that grows with the speed - no whole order of
   the engine: a bearing's defect, striking its housing, which rings at 760 Hz.

[[plot engine.rpm_cmd, engine.rpm]]

## The bearing, in the envelope

The envelope channel follows the 760 Hz ring's amplitude: its spectrum in the hold at
{{ mean({engine.rpm}, 15, 20) :.0f }} RPM ({{ mean({engine.rpm}, 15, 20) / 60 :.1f }} Hz on the shaft) has its line at
the rate of the impacts. The bearing's data sheet gives its outer-race defect frequency as 3.57 × the shaft:
{{ 3.57 * mean({engine.rpm}, 15, 20) / 60 :.1f }} Hz - not a multiple of the shaft speed, so not the engine. The line
(and its multiples) is there: an outer-race defect.

[[plot block.accel_env [g] | 16..16.2]]

## The run-up's phases

[[states phase]]

## The engine's speed against its command

[[tracking]]

## What to do

- Move the mount's resonance away from the 2nd order's running range, or damp it - the vibration hump at 4000-4500 RPM
  is the mount, not the engine.
- Replace the bearing; watch the envelope line at 3.57 × the shaft on the next run.
- Run the engine in its island of least fuel ({{ mean({RPM}, tb - 0.2, tb + 0.2) :.0f }} RPM, high load) where the
  application allows.

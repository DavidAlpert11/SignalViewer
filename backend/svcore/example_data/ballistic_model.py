#!/usr/bin/env python3
"""A point-mass exterior-ballistics model - small enough to read in one sitting.

The projectile is a point of mass m that carries a drag force along the air-relative velocity (no lift, no spin,
no attitude dynamics: the body is taken to point along its velocity). Written to be shown to students; the
numbers are textbook numbers of a generic 155 mm class shell on a generic test range, not of any real system.

Equations of motion (local flat-Earth frame, East-North-Up, origin at the muzzle)
------------------------------------------------------------------------------
    dr/dt = v
    dv/dt = -(1/2m) rho(h) S Cd(M) |v - w| (v - w)   drag, along the air-relative velocity
            + g                                       gravity, g = (0, 0, -9.80665) m/s^2 (constant)
            - 2 Omega x v                             Coriolis (optional), Omega = w_E (0, cos(lat), sin(lat))

    r = (east, north, up) [m]      v = ground velocity [m/s]      w = (w_east, w_north, 0): a constant wind [m/s]
    M = |v - w| / a(h): the Mach number      S = pi d^2 / 4: the reference area      m: the mass

Atmosphere: the International Standard Atmosphere (ISA) - the temperature falls 6.5 K per km up to 11 km and is
constant above it (to 20 km); the pressure follows from hydrostatics, rho = p / (R T), a = sqrt(gamma R T).
Drag coefficient: a table of Cd against Mach (CD_TABLE below, a typical shape of a spin-stabilised shell: low and flat
below Mach 0.8, a steep rise through the sound barrier, then a slow fall); linear between the points.

Integration: the classical fourth-order Runge-Kutta method with a fixed step; the flight stops at ground impact,
the last step shortened (a few Newton iterations on its length) so the shell ends exactly at up = 0.

The model also integrates the work done by drag, so the specific energy e = |v|^2 / 2 + g h can be checked:
    e(t) - e(0) - W_drag(t) = 0    (gravity is in e; Coriolis does no work)
- a residual that should stay at the integrator's round-off.

Assumptions (what the model leaves out): a flat, non-rotating Earth apart from the Coriolis term; constant gravity;
wind constant with height; no lift, no yaw of repose, no spin drift (Magnus), no base bleed or rocket assist.

Run it by itself (numpy is the only package it needs):
    python ballistic_model.py --v0 800 --elev 45 --out run.csv
    python ballistic_model.py --v0 800 --elev 45 --wind-north 5 --coriolis --lat 32.6 --out run.csv
    python ballistic_model.py --v0 800 --elev 45 --vacuum --out vacuum.csv
"""
import argparse
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

G0 = 9.80665              # standard gravity [m/s^2]
R_AIR = 287.05287         # gas constant of dry air [J/(kg K)]
GAMMA = 1.4               # ratio of specific heats of air
OMEGA_EARTH = 7.292115e-5  # the Earth's rotation rate [rad/s]

# ISA: sea level, the tropopause
T0, P0, LAPSE = 288.15, 101325.0, 0.0065          # K, Pa, K/m
H_TROPO = 11000.0                                  # m
T_TROPO = T0 - LAPSE * H_TROPO                     # 216.65 K
P_TROPO = P0 * (T_TROPO / T0) ** (G0 / (LAPSE * R_AIR))

# Cd against Mach: the typical shape of a spin-stabilised artillery shell (zero yaw, power off)
CD_TABLE = (
    (0.00, 0.50, 0.70, 0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.20, 1.40, 1.60, 2.00, 2.50, 3.00),
    (0.130, 0.130, 0.132, 0.140, 0.160, 0.230, 0.320, 0.360, 0.355, 0.345, 0.320, 0.300, 0.270, 0.240, 0.220),
)


def atmosphere(h: float) -> Tuple[float, float, float]:
    """ISA at height h [m]: temperature [K], air density [kg/m^3], speed of sound [m/s]."""
    h = min(max(h, 0.0), 20000.0)                  # the table's range: below the ground and above 20 km held
    if h <= H_TROPO:
        T = T0 - LAPSE * h
        p = P0 * (T / T0) ** (G0 / (LAPSE * R_AIR))
    else:
        T = T_TROPO
        p = P_TROPO * math.exp(-G0 * (h - H_TROPO) / (R_AIR * T_TROPO))
    return T, p / (R_AIR * T), math.sqrt(GAMMA * R_AIR * T)


def drag_coefficient(mach: float, scale: float = 1.0) -> float:
    """Cd at this Mach number (linear in the table, held beyond its ends), times `scale`."""
    return scale * float(np.interp(mach, CD_TABLE[0], CD_TABLE[1]))


@dataclass
class Shell:
    """The projectile and how it is fired."""
    mass: float = 43.5            # kg
    diameter: float = 0.155       # m
    v0: float = 800.0             # muzzle velocity [m/s]
    elevation: float = 45.0       # quadrant elevation [deg]
    azimuth: float = 0.0          # firing direction [deg from north, clockwise]
    cd_scale: float = 1.0         # the drag table times this (a shell that drags more or less than the table)

    @property
    def area(self) -> float:
        return math.pi * self.diameter ** 2 / 4


@dataclass
class Conditions:
    """Where and in what air it flies."""
    wind_east: float = 0.0        # m/s, the air's velocity (where the wind blows TO)
    wind_north: float = 0.0
    drag: bool = True             # False: in vacuum (the analytic check case)
    coriolis: bool = False
    latitude: float = 32.6        # deg (Coriolis)
    uniform_air: bool = False     # True: sea-level air at every height (drag without the thinning of the air)


@dataclass
class Trajectory:
    """The flight sampled every `every` steps: arrays by name, and the impact found by the last, shortened step."""
    t: np.ndarray
    r: np.ndarray                 # (n, 3) east, north, up [m]
    v: np.ndarray                 # (n, 3) ground velocity [m/s]
    work: np.ndarray              # work of the drag per unit mass [J/kg]
    extra: Dict[str, np.ndarray] = field(default_factory=dict)


def acceleration(r, v, shell: Shell, cond: Conditions) -> Tuple[Tuple[float, float, float], float]:
    """dv/dt at this state, and the power of the drag per unit mass (a . v) for the energy check."""
    ax = ay = 0.0
    az = -G0
    p_drag = 0.0
    if cond.drag:
        _, rho, a = atmosphere(0.0 if cond.uniform_air else r[2])
        ux, uy, uz = v[0] - cond.wind_east, v[1] - cond.wind_north, v[2]       # the air-relative velocity
        u = math.sqrt(ux * ux + uy * uy + uz * uz)
        k = 0.5 * rho * shell.area * drag_coefficient(u / a, shell.cd_scale) * u / shell.mass
        ax, ay, az = ax - k * ux, ay - k * uy, az - k * uz
        p_drag = -k * (ux * v[0] + uy * v[1] + uz * v[2])
    if cond.coriolis:
        lat = math.radians(cond.latitude)
        oy, oz = OMEGA_EARTH * math.cos(lat), OMEGA_EARTH * math.sin(lat)       # Omega = (0, oy, oz) in E-N-U
        # -2 Omega x v
        ax -= 2 * (oy * v[2] - oz * v[1])
        ay -= 2 * (oz * v[0])
        az -= 2 * (-oy * v[0])
    return (ax, ay, az), p_drag


def _deriv(s, shell, cond):
    """The state s = (x, y, z, vx, vy, vz, W) and its time derivative."""
    a, p = acceleration(s[0:3], s[3:6], shell, cond)
    return (s[3], s[4], s[5], a[0], a[1], a[2], p)


def _rk4(s, h, shell, cond):
    k1 = _deriv(s, shell, cond)
    k2 = _deriv([x + 0.5 * h * k for x, k in zip(s, k1)], shell, cond)
    k3 = _deriv([x + 0.5 * h * k for x, k in zip(s, k2)], shell, cond)
    k4 = _deriv([x + h * k for x, k in zip(s, k3)], shell, cond)
    return [x + h / 6 * (a + 2 * b + 2 * c + d) for x, a, b, c, d in zip(s, k1, k2, k3, k4)]


def fly(shell: Shell, cond: Conditions, dt: float = 0.01, every: int = 5, t_max: float = 400.0) -> Trajectory:
    """Fly the shell from the muzzle (at up = 0) to the ground; a sample every `every` steps and at impact."""
    el, az = math.radians(shell.elevation), math.radians(shell.azimuth)
    s = [0.0, 0.0, 0.0, shell.v0 * math.cos(el) * math.sin(az), shell.v0 * math.cos(el) * math.cos(az), shell.v0 * math.sin(el), 0.0]
    t, k = 0.0, 0
    out_t, out_s = [0.0], [list(s)]
    while t < t_max:
        nxt = _rk4(s, dt, shell, cond)
        if nxt[2] < 0.0 and k > 0:
            # the ground is crossed in this step: shorten it until the shell is exactly at up = 0 (Newton on h)
            h = dt * s[2] / (s[2] - nxt[2])
            for _ in range(4):
                end = _rk4(s, h, shell, cond)
                h -= end[2] / end[5]
            s = _rk4(s, h, shell, cond)
            s[2] = 0.0 if abs(s[2]) < 1e-6 else s[2]
            out_t.append(t + h)
            out_s.append(list(s))
            break
        s, t, k = nxt, t + dt, k + 1
        if k % every == 0:
            out_t.append(t)
            out_s.append(list(s))
    a = np.array(out_s)
    return Trajectory(np.array(out_t), a[:, 0:3], a[:, 3:6], a[:, 6])


def facts(tr: Trajectory, shell: Shell) -> Dict[str, float]:
    """The numbers of a firing table: range, time of flight, apex, impact speed and angle, drift (to the right +)."""
    az = math.radians(shell.azimuth)
    down = tr.r[:, 0] * math.sin(az) + tr.r[:, 1] * math.cos(az)
    cross = tr.r[:, 0] * math.cos(az) - tr.r[:, 1] * math.sin(az)
    v = tr.v[-1]
    speed = float(math.sqrt(v @ v))
    return {"range": float(down[-1]), "tof": float(tr.t[-1]), "apex": float(tr.r[:, 2].max()), "impact_speed": speed,
            "impact_angle": float(math.degrees(math.asin(-v[2] / speed))), "drift": float(cross[-1])}


def channels(tr: Trajectory, shell: Shell, cond: Conditions) -> Dict[str, np.ndarray]:
    """Everything a recording shows, computed from the states: speed, Mach, angles, air, drag, energy, range frame."""
    az = math.radians(shell.azimuth)
    e, n, u = tr.r[:, 0], tr.r[:, 1], tr.r[:, 2]
    ve, vn, vu = tr.v[:, 0], tr.v[:, 1], tr.v[:, 2]
    speed = np.sqrt(ve ** 2 + vn ** 2 + vu ** 2)
    air = np.array([atmosphere(0.0 if cond.uniform_air else h) for h in u])
    ux, uy = ve - cond.wind_east, vn - cond.wind_north
    airspeed = np.sqrt(ux ** 2 + uy ** 2 + vu ** 2)
    mach = airspeed / air[:, 2]
    rho = air[:, 1] if cond.drag else np.zeros_like(u)
    cd = np.array([drag_coefficient(m, shell.cd_scale) for m in mach]) if cond.drag else np.zeros_like(u)
    qbar = 0.5 * rho * airspeed ** 2
    drag = qbar * shell.area * cd
    energy = 0.5 * speed ** 2 + G0 * u
    return {
        "east": e, "north": n, "up": u, "vel_e": ve, "vel_n": vn, "vel_u": vu, "speed": speed, "mach": mach,
        "gamma": np.degrees(np.arctan2(vu, np.hypot(ve, vn))),             # the flight-path angle (the body's pitch)
        "heading": np.degrees(np.arctan2(ve, vn)) % 360.0,                  # the course (the body's yaw)
        "downrange": e * math.sin(az) + n * math.cos(az), "crossrange": e * math.cos(az) - n * math.sin(az),
        "temp": air[:, 0], "rho": rho, "sound": air[:, 2], "cd": cd, "qbar": qbar, "drag": drag, "decel": drag / shell.mass,
        "energy": energy, "energy_resid": energy - energy[0] - tr.work,
    }


def write_csv(path: str, tr: Trajectory, shell: Shell, cond: Conditions) -> None:
    ch = channels(tr, shell, cond)
    cols: List[Tuple[str, np.ndarray]] = [("time", tr.t)] + [(k, v) for k, v in ch.items()]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(",".join(k for k, _ in cols) + "\n")
        for i in range(len(tr.t)):
            f.write(",".join("%.6g" % c[i] for _, c in cols) + "\n")


def main(argv: Optional[List[str]] = None) -> None:
    ap = argparse.ArgumentParser(description="Fly a point-mass shell and write its trajectory as CSV.")
    ap.add_argument("--v0", type=float, default=800.0, help="muzzle velocity [m/s]")
    ap.add_argument("--elev", type=float, default=45.0, help="elevation [deg]")
    ap.add_argument("--azimuth", type=float, default=0.0, help="firing direction [deg from north]")
    ap.add_argument("--mass", type=float, default=43.5, help="mass [kg]")
    ap.add_argument("--diameter", type=float, default=0.155, help="calibre [m]")
    ap.add_argument("--cd-scale", type=float, default=1.0, help="the drag table times this")
    ap.add_argument("--wind-east", type=float, default=0.0, help="wind blowing to the east [m/s]")
    ap.add_argument("--wind-north", type=float, default=0.0, help="wind blowing to the north [m/s]")
    ap.add_argument("--vacuum", action="store_true", help="no air at all (the analytic parabola)")
    ap.add_argument("--coriolis", action="store_true", help="include the Coriolis acceleration")
    ap.add_argument("--lat", type=float, default=32.6, help="latitude for Coriolis [deg]")
    ap.add_argument("--uniform-air", action="store_true", help="sea-level air at every height")
    ap.add_argument("--dt", type=float, default=0.01, help="integration step [s]")
    ap.add_argument("--out", help="CSV file to write")
    a = ap.parse_args(argv)
    shell = Shell(a.mass, a.diameter, a.v0, a.elev, a.azimuth, a.cd_scale)
    cond = Conditions(a.wind_east, a.wind_north, not a.vacuum, a.coriolis, a.lat, a.uniform_air)
    tr = fly(shell, cond, a.dt)
    for k, v in facts(tr, shell).items():
        print(f"{k:>13}: {v:.2f}")
    if a.out:
        write_csv(a.out, tr, shell, cond)
        print(f"wrote {a.out}")


if __name__ == "__main__":
    main()

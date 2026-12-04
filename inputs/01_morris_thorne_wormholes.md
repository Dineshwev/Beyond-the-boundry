# Morris-Thorne Traversable Wormholes & Time-Machine Conversion

## Core Metric & Geometry
In 1988, Michael Morris and Kip Thorne analyzed static, spherically symmetric traversable wormholes as exact solutions of Einstein's Field Equations:

ds^2 = -e^{2 Phi(r)} c^2 dt^2 + dr^2 / (1 - b(r)/r) + r^2 (d theta^2 + sin^2(theta) d phi^2)

where:
- `Phi(r)` is the redshift function (must remain finite everywhere so no event horizon forms),
- `b(r)` is the shape function defining the wormhole throat at radius `r = b_0` where `b(b_0) = b_0`.

## Flare-Out Condition & Exotic Matter
To prevent the wormhole throat from pinching off and to allow light rays and travelers to pass through, the geometry must satisfy the flare-out condition near the throat:
- `(b(r) - r b'(r)) / b(r)^2 > 0` (at the throat, `b'(b_0) < 1`).

Substituting this geometry into Einstein's Field Equations implies that at the throat, the radial tension `tau_0` must exceed the energy density `rho_0 c^2`:
- `rho_0 c^2 - tau_0 < 0`

This directly violates the **Null Energy Condition (NEC)** (and therefore also the Weak Energy Condition). Matter with this property is termed "exotic matter" (negative energy density in at least some null observer's reference frame).

## Converting a Wormhole into a Time Machine (Morris, Thorne & Yurtsever, 1988)
If a traversable wormhole exists with mouths A and B initially synchronized:
1. Keep mouth A stationary while accelerating mouth B to relativistic velocities on a round trip (or placing mouth B in a deep gravitational potential well).
2. By relativistic time dilation, proper time elapsed at mouth B is less than proper time elapsed at mouth A.
3. Because the wormhole interior maintains a short proper-distance connection linking equal proper times of the two mouths, once the time offset exceeds the external light-travel time between A and B, **Closed Timelike Curves (CTCs)** form.
4. A Cauchy horizon (specifically, a **chronology horizon**) separates the earlier chronology-respecting region from the later region containing CTCs.

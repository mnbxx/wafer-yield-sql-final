# Fail pattern to candidate causes

A spatial fail signature narrows where to look first; it does not prove a cause. The same pattern can
come from several process steps or from the test side, so the next step in a fab is to check the
affected lots against process history (tool, chamber, recipe, time) and parametric data.

- **Center:** fails cluster at the wafer center; center-zone yield is well below edge and the fail rate
  falls with radius. Check center-to-edge non-uniformity in deposition or etch, CMP center removal
  rate, and resist thickness at the center. On the test side, rule out probe contact or chuck
  flatness at the center.
- **Donut:** a ring of fails at mid radius; mid-zone yield is lowest. Check zone-dependent heating
  (lamp or heater zones), CMP carrier pressure zones, and gas distribution rings. Test-side causes are
  rare; a prober tilt or a chuck temperature ring are worth a look.
- **Edge-Ring:** fails along the whole edge; the fail rate jumps near r ≈ 0.85–1. Check edge etch or
  deposition rate, plasma edge effects such as focus-ring wear, edge bead removal, and film stress at
  the bevel. On the test side, edge dies can have weaker probe contact.
- **Edge-Loc:** fails on one part of the edge; smaller edge loss than Edge-Ring, in one angular sector.
  Check clamp, chuck-pin or handling contact, notch-related effects, and local edge chipping. On the
  test side, check prober alignment at that sector.
- **Loc:** a local cluster away from the edge, with no radial trend. Check particle clusters or local
  contamination, and tool hardware that touches the wafer locally (lift pins). On the test side, a bad
  probe needle or local overdrive.
- **Scratch:** a thin line of fails, visible on the map but small in zone yield. Check CMP pad or
  slurry debris and robot or cassette handling. On the test side, probe-card scrub marks.
- **Random:** fails spread across the wafer, with a flat radial profile at a raised fail rate. Check
  particle levels, overall process-window margin and contamination. On the test side, check whether a
  test limit or guard band is too tight.
- **Near-full:** almost every die fails, in every zone. Check for gross misprocessing (a missed step or
  wrong recipe), but check the test setup or program first.

# Direction 8 · Join rules to places and sites

The atlas says what a government's code provides. A site selector, a planner or a neighbor asks about a
location. This direction builds the joins that take a location to the rules that govern it, and the physical
layers that sit next to those rules. It stops short of a parcel determination.

## Where it stands

- Rules join to Census state, county, place and county-subdivision IDs. Places are points, not zoning
  polygons.
- No zoning-district geometry, parcel layer or service-area boundary is held.
- "A map count cannot establish whether a parcel qualifies" is stated on the site, correctly.
- Nothing joins the atlas to contaminated-site, retired-plant, substation, water or flood layers.

## What to build

1. **A jurisdiction spine.** One table of governments with stable IDs: FIPS or GEOID as strings, government
   type, parent county or counties, whether it zones, and boundary vintage. Every other table joins through
   it. Towns that span counties and independent cities are handled explicitly.
2. **A "which governments apply here" lookup.** Given a point: the state, county, municipality if any, and
   the overlapping special districts and utilities the atlas knows, each with the rules the atlas holds and
   the layers it has not read. Returns governments, never a parcel answer.
3. **Zoning-district geometry where the government publishes it.** Start with the ten jurisdictions with the
   most facilities. Store the service URL, retrieval date and hash; join district codes to the pathway table
   from direction 3. Where no official layer exists, record that.
4. **Site layers by county and by point**, each from its primary public source with a date: contaminated and
   remediated federal sites, retired and retiring power plants, high-voltage substations and lines, flood
   zones, water-stress and service areas, fiber routes where public, nonattainment areas.
5. **A reuse screen.** For a candidate brownfield or retired plant: the zoning pathway for a data center in
   that jurisdiction, whether a moratorium is in force, the approvals matrix from direction 6, and the
   physical layers. Each check shows pass, fail, or not read, with the cited threshold.
6. **Envelope checks.** Given a reference building (footprint, height, generator count, modeled sound level at
   distance), compare against the jurisdiction's setbacks, height limit and noise limit at the property line.
   Output is a comparison against cited numbers, not an approval.
7. **Exports**: GeoJSON and GeoPackage with provenance on every feature.

## Steps

1. Build the spine from the existing national frame; add `zones` (yes, no, unknown) by review.
2. Write the point lookup as a static, client-side function over the spine and published boundaries.
3. Collect district geometry for the first ten jurisdictions through the existing ArcGIS helper.
4. Add county-level joins for the site layers first; point-level second.
5. Build the reuse screen for one state end to end before generalizing.
6. Add the envelope check using the noise, setback and height features from direction 2.

## Done when

- The lookup returns the governing bodies for any point in the ten jurisdictions, and names what it cannot
  resolve.
- District geometry carries its source, date and hash.
- Every screen result links to the rule and the layer behind it.
- The words "permitted", "eligible" and "approved" do not appear in screen output without the cited district
  and pathway.

## Risks

- **False precision.** District geometry goes stale, and parcels carry proffers, overlays and prior approvals
  the layer does not show. Say so on every result.
- **County-level joins over-attribute.** A county may contain a dozen zoning governments. Join at the
  government that zones.
- **Licensing.** Some parcel and fiber layers are not open. Link, do not bundle.
- **Size.** Geometry breaks the single-file viewer budget. Load it on demand.

## Depends on

Directions 2, 3 and 6.

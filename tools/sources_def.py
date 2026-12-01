"""Where every number in Big Game Atlas comes from. tools/refresh.py writes docs/sources.json from this."""
OSM = ('Roads, tracks and trails', 'OpenStreetMap contributors, with Forest Service (MVUM) and BLM route rules', 'https://www.openstreetmap.org/copyright')
NAIP = ('Aerial imagery', 'USDA NAIP (newest flight, 2024–25 in most places) with USGS imagery as fallback', 'https://naip-usdaonline.hub.arcgis.com/')
FIRE = ('Recent burns', 'NIFC interagency fire perimeters', 'https://data-nifc.opendata.arcgis.com/')
SNOW = ('Early snow', 'USDA NRCS SNOTEL stations', 'https://www.nrcs.usda.gov/resources/data-and-reports/snow-and-water-interactive-map')
DRIVE = ('Drive times', 'OSRM routing on OpenStreetMap roads', 'https://project-osrm.org/')
S = {
 'CO': [
  (['bsq', 'btr'], 'Deer harvest by unit', 'CPW statewide deer harvest estimates (all manners of take; species not split)', '2021–2024', 'https://cpw.state.co.us/activities/hunting/big-game/hunting-deer/deer-statistics'),
  (['mpts'], 'Deer draw', 'CPW 2026 deer post-draw recap; hunt code units from the 2026 Big Game brochure', '2026 draw', 'https://cpw.state.co.us/activities/hunting/big-game/hunting-deer/deer-statistics'),
  (['draw', 'fill'], 'Draw odds', 'CPW elk post-draw and secondary-draw reports', '2021–2026 draws', 'https://cpw.state.co.us/activities/hunting/big-game/hunting-elk/elk-statistics'),
  (['succ', 'usucc', 'press', 'spress'], 'Harvest success and hunters', 'CPW elk harvest reports', '2021–2025 seasons', 'https://cpw.state.co.us/activities/hunting/big-game/hunting-elk/elk-statistics'),
  (['herd'], 'Bulls per 100 cows', 'CPW post-hunt population and sex-ratio estimates', '2025', 'https://cpw.state.co.us/activities/hunting/big-game/hunting-elk/elk-statistics'),
  (['otc'], 'OTC bull tags', 'CPW big game brochure (hunt codes); OTC inferred where no limited bull tag exists', '2026', 'https://cpw.state.co.us/hunting/big-game/elk'),
  (['pub', 'remote'], 'Public land', 'BLM Colorado surface management agency, CPW properties and State Land Board', '2026', 'https://gbp-blm-egis.hub.arcgis.com/'),
  (['summer', 'wolf'], 'Elk range and wolf activity', 'CPW species activity mapping', '2026', 'https://cpw.state.co.us/'),
  (['sxs'], 'Side-by-side access', 'USFS motor vehicle use maps, BLM routes, OpenStreetMap', '2026', 'https://www.fs.usda.gov/visit/maps'),
 ],
 'MT': [
  (['bsq', 'big', 'btr'], 'Mule deer harvest', 'Montana FWP harvest estimates by district (mule deer rows)', '2019–2025', 'https://myfwp.mt.gov/fwpPub/harvestReports'),
  (['perm'], 'Mule deer permits', 'Montana FWP 2026 deer permit drawing statistics and bonus point report', '2026 draw', 'https://myfwp.mt.gov/fwpPub/drawingStatistics'),
  (['draw', 'fill'], 'Draw odds', 'Montana FWP drawing statistics', '2026 draw', 'https://myfwp.mt.gov/fwpPub/drawingStatistics'),
  (['succ', 'usucc', 'spress'], 'Harvest success and hunters', 'Montana FWP harvest estimates', '2019–2024 seasons; 2025 harvest only', 'https://myfwp.mt.gov/fwpPub/harvestReports'),
  (['pub', 'remote'], 'Public land', 'BLM, USFS, Montana DNRC, FWP lands and Block Management', '2026', 'https://fwp.mt.gov/hunt/access'),
  (['summer', 'wolf'], 'Elk range and wolf activity', 'Montana FWP', '2026', 'https://fwp.mt.gov/'),
  (['sxs'], 'Side-by-side access', 'USFS motor vehicle use maps, BLM routes, OpenStreetMap', '2026', 'https://www.fs.usda.gov/visit/maps'),
 ],
 'WY': [
  (['draw', 'fill'], 'Draw odds', 'Wyoming Game and Fish drawing odds and demand reports', '2026 draw', 'https://wgfd.wyo.gov/licenses-applications/draw-results-odds'),
  (['succ', 'usucc', 'spress'], 'Harvest success and hunters', 'Wyoming Game and Fish harvest reports', '2024–2025 seasons', 'https://wgfd.wyo.gov/hunting-trapping/harvest-reports-surveys'),
  (['pub', 'remote'], 'Public land', 'BLM, USFS, state trust land, Walk-In and Hunter Management Areas', '2026', 'https://wgfd.wyo.gov/'),
  (['summer', 'wolf'], 'Elk range and wolf activity', 'Wyoming Game and Fish', '2026', 'https://wgfd.wyo.gov/'),
  (['sxs'], 'Side-by-side access', 'USFS motor vehicle use maps, BLM routes, OpenStreetMap', '2026', 'https://www.fs.usda.gov/visit/maps'),
 ],
 'ID': [
  (['draw', 'fill'], 'Draw odds', 'IDFG Hunt Planner drawing odds (controlled hunts, nonresident first choice) and the 2026 nonresident general tag draw by zone', '2021–2026 draws', 'https://idfg.idaho.gov/ifwis/huntplanner/odds/'),
  (['succ', 'usucc', 'spress'], 'Harvest success and hunters', 'IDFG harvest statistics (general seasons by unit, controlled hunts by hunt)', '2021–2025 seasons', 'https://idfg.idaho.gov/ifwis/huntplanner/stats/'),
  ([], 'Seasons and tags', 'IDFG Hunt Planner hunt list from the 2026 Big Game Seasons and Rules', '2026', 'https://idfg.idaho.gov/hunt/rules/big-game'),
  (['pub', 'remote'], 'Public land', 'BLM surface management agency, IDFG Access Yes!, large-tract access agreements and wildlife habitat areas', '2026', 'https://idfg.idaho.gov/access'),
  (['sxs'], 'Side-by-side access', 'USFS motor vehicle use maps, BLM routes, OpenStreetMap', '2026', 'https://www.fs.usda.gov/visit/maps'),
 ],
 'WD': [
  (['bsq', 'tsq', 'bsucc', 'nrh'], 'Deer harvest by hunt area', 'Wyoming Game and Fish deer harvest reports (mule deer and white-tailed deer tables by hunt area)', '2024–2025 seasons', 'https://wgfd.wyo.gov/hunting-trapping/harvest-reports-surveys'),
  (['draw', 'fill'], 'Draw odds', 'Wyoming Game and Fish nonresident deer demand reports (regular and special, preference point and random)', '2023–2026 draws', 'https://wgfd.wyo.gov/licenses-applications/draw-results-odds'),
  (['succ'], 'License success and seasons', 'WGFD 2025 deer harvest report by license type; WGFD Chapter 6 deer regulation', '2025 season; 2026 seasons', 'https://wgfd.wyo.gov/regulations'),
  (['pub', 'remote'], 'Public land', 'BLM, USFS, state trust land, Walk-In and Hunter Management Areas listing deer', '2026', 'https://wgfd.wyo.gov/'),
  (['sxs'], 'Side-by-side access', 'USFS motor vehicle use maps, BLM routes, OpenStreetMap', '2026', 'https://www.fs.usda.gov/visit/maps'),
 ],
 'MN': [
  (['bsq', 'tsq', 'btr'], 'Deer harvest', 'Minnesota DNR deer harvest reports (Table 3, harvest per permit area)', '2021–2025 seasons', 'https://files.dnr.state.mn.us/wildlife/deer/reports/harvest/deerharvest_2025.pdf'),
  (['lot'], 'Antlerless lottery', 'Minnesota DNR antlerless permit lottery tables in the deer harvest reports', '2021–2025', 'https://files.dnr.state.mn.us/wildlife/deer/reports/harvest/deerharvest_2025.pdf'),
  (['bag'], 'Bag limits and seasons', 'Minnesota DNR hunting regulations', '2026', 'https://www.dnr.state.mn.us/regulations/hunting/index.html'),
  (['pub', 'remote'], 'Public land', 'USGS PAD-US, DNR wildlife management areas, state and county forests', '2026', 'https://www.usgs.gov/programs/gap-analysis-project/science/pad-us-data-overview'),
 ],
 'ND': [
  (['lsq', 'blsq', 'ltr'], 'Gun licenses by unit', 'NDGF deer gun lottery summaries (licenses available by unit and type)', '2019–2026', 'https://gf.nd.gov/licensing/lotteries/summary/deer'),
  (['lot', 'nrlot'], 'Lottery odds by bonus points', 'NDGF resident and nonresident deer gun lottery statistics', '2019–2026', 'https://gf.nd.gov/licensing/lotteries/summary/deer'),
  ([], 'Seasons', 'NDGF 2026 Deer Hunting Guide', '2026', 'https://gf.nd.gov/gnf/regulations/docs/deer/2026-Deer-Guide.pdf'),
  (['pub', 'remote'], 'Public and walk-in land', 'USGS PAD-US 4.1 and NDGF PLOTS lands', '2026', 'https://gf.nd.gov/plots/guide'),
 ],
 'IA': [
  (['bsq', 'tsq', 'btr'], 'Deer harvest by county', 'Iowa DNR real-time deer harvest report (hunter-reported, all seasons)', '2015–2026', 'https://gooutdoorsiowa.com/RealTimeHarvestReport.aspx'),
  (['nrg', 'nrb'], 'Nonresident draw', 'Iowa DNR nonresident deer drawing statistics and zone quotas (IAC 571—106.7)', '2026', 'https://www.iowadnr.gov/media/1698/download'),
  ([], 'Seasons', 'Iowa DNR 2026–27 hunting season dates', '2026', 'https://www.iowadnr.gov/hunting/hunting-season-dates'),
  (['pub', 'remote'], 'Public and walk-in land', 'USGS PAD-US 4.1, Iowa DNR public hunting areas and IHAP tracts', '2026', 'https://www.iowadnr.gov/ihap'),
 ],
 'WI': [
  (['bsq', 'tsq', 'btr'], 'Deer registrations by DMU', 'Wisconsin DNR Deer Metrics harvest history (registration data) and the current-season harvest summary', '2014–2026', 'https://apps.dnr.wi.gov/deermetrics/DeerStats.aspx?R=HarvestHistory'),
  ([], 'Units and zones', 'Wisconsin DNR deer management zones, units and metro subunits (2025 boundaries)', '2025', 'https://data-wi-dnr.opendata.arcgis.com/datasets/wi-dnr::deer-management-zones-units-and-metro-subunits'),
  ([], 'Seasons and licenses', 'Wisconsin DNR 2026 deer season dates and license fees', '2026', 'https://dnr.wisconsin.gov/topic/hunt/deer'),
  (['pub', 'remote'], 'Public and access land', 'USGS PAD-US 4.1, DNR-managed lands, county forests and Voluntary Public Access leases', '2026', 'https://dnr.wisconsin.gov/topic/WildlifeHabitat/VPA'),
 ],
 'SD': [
  (['bsq', 'tsq', 'btr', 'app', 'succ', 'nrapp', 'nrl'], 'Deer harvest and licenses', 'SD GFP East River, West River and Black Hills firearm deer harvest projections (by unit and license type)', '2021–2025', 'https://gfp.sd.gov/harvest-reports/'),
  ([], 'Seasons and licenses', 'SD GFP 2026 East River, West River and Black Hills deer applications', '2026', 'https://gfp.sd.gov/deer/'),
  ([], 'Unit boundaries', 'Drawn from Census county lines, OpenStreetMap roads and rivers, PAD-US and the SD GFP Deer Unit Descriptions (approximate; Black Hills edges simplified)', '2026', 'https://gfp.sd.gov/images/Licensing/Deer%20Unit%20Descriptions.pdf'),
  (['pub', 'remote'], 'Public and walk-in land', 'USGS PAD-US 4.1 and the SD GFP public lands file (Walk-In Areas, CREP, CHAP)', '2026', 'https://gfp.sd.gov/alternative-maps/'),
 ],
}
COMMON = [(['burn'],) + FIRE[:1] + (FIRE[1], 'Last 10 years', FIRE[2]), (['snow'],) + SNOW[:1] + (SNOW[1], 'Station history', SNOW[2]), (['drive'],) + DRIVE[:1] + (DRIVE[1], 'Live', DRIVE[2]),
          ([],) + OSM[:1] + (OSM[1], '2026', OSM[2]), ([],) + NAIP[:1] + (NAIP[1], '2024–25', NAIP[2])]

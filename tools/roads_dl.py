"""Re-download road/trail sources with ~2 m generalization (for roads.json). Run from /home/claude."""
import sys,json,subprocess,urllib.parse,time
sys.path.insert(0,'elk-atlas/tools');from agsdl import dl
OFF="0.00002";D="data/hr/"
T="https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/Transportation/MapServer"
B="https://gis.blm.gov/coarcgis/rest/services";E="https://apps.fs.usda.gov/arcx/rest/services/EDW"
w=sys.argv[1]
if w=='tprim':dl(T+"/2",D+"tprim.json",where="1=1",fields="NAME,RTTYP,MTFCC",off_geom=OFF,oid="OBJECTID")
if w=='tsec':dl(T+"/6",D+"tsec.json",where="MTFCC='S1200'",fields="NAME,RTTYP,MTFCC",off_geom=OFF,oid="OBJECTID")
if w=='tcty':dl(T+"/8",D+"tcty.json",where="RTTYP='C'",fields="NAME,RTTYP,MTFCC",off_geom=OFF,oid="OBJECTID")
if w=='gtlf':dl(B+"/transportation/BLM_CO_GTLF/FeatureServer/0",D+"gtlf.json",off_geom=OFF)
if w=='fstr':dl(E+"/EDW_TrailNFSPublish_01/MapServer/0",D+"fstrails.json",fields="trail_name,trail_no,terra_motorized,allowed_terra_use",off_geom=OFF,page=1000)
if w in('mvum1','mvum2'):dl(E+"/EDW_MVUM_02/MapServer/"+w[-1],D+w+".json",off_geom=OFF,oid="objectid")

[out:json][timeout:120];
(
  way["highway"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  relation["highway"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  nwr["leisure"~"park|garden|playground|pitch|recreation_ground"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  nwr["landuse"~"recreation_ground|grass|village_green|residential|commercial|retail|education"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  nwr["amenity"~"school|kindergarten|college|university|marketplace|hospital|clinic|place_of_worship|library|community_centre|police|fire_station"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  nwr["building"~"school|university|hospital|public|civic|retail|commercial"](19.463871,-99.0520118,19.476719799999998,-99.036541);
  node["place"="neighbourhood"](19.463871,-99.0520118,19.476719799999998,-99.036541);
);
out geom;

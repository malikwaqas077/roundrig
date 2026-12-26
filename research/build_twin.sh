#!/bin/sh
# Rebuild the SUMO network of Dock Gate 1 Roundabout, Felixstowe, from the saved OpenStreetMap extract (ODbL).
set -e
cd "$(dirname "$0")"
netconvert --osm-files dock_gate_1.osm -o /tmp/dg1.net.xml --lefthand --geometry.remove --roundabouts.guess --junctions.join \
  --tls.discard-simple --no-turnarounds --keep-edges.by-vclass passenger \
  --keep-edges.in-geo-boundary 1.3205,51.9528,1.3335,51.9592 --remove-edges.isolated --output.street-names --proj.utm
gzip -9nc /tmp/dg1.net.xml > ../backend/roundrig/data/dock_gate_1.net.xml.gz

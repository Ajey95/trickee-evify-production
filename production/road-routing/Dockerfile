FROM ghcr.io/project-osrm/osrm-backend@sha256:86140c634512916259f51e59587d9ef828e5551fe4a893a1115d71069cf82775
COPY india.osrm* /data/
COPY source.json /data/source.json
EXPOSE 8080
CMD ["osrm-routed", "--algorithm", "mld", "--mmap", "--port", "8080", "--threads", "2", "/data/india.osrm"]

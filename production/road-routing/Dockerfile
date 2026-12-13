FROM ghcr.io/project-osrm/osrm-backend:v26.11.0
COPY india.osrm* /data/
COPY source.json /data/source.json
EXPOSE 8080
CMD ["osrm-routed", "--algorithm", "mld", "--mmap", "--port", "8080", "--threads", "2", "/data/india.osrm"]

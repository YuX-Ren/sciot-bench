FROM sciot-bench-base:0.4.0
WORKDIR /app
COPY public/ /app/
COPY labscriptai-data/ /var/lib/labscriptai-plugin-data/
COPY labscriptai-data/ /root/.local/share/labscriptai-ot/
RUN chmod -R 777 /var/lib/labscriptai-plugin-data /root/.local/share/labscriptai-ot

FROM sciot-bench-base:0.4.0
WORKDIR /app
COPY public/ /app/
COPY labscriptai-data/ /var/lib/labscriptai-plugin-data/
COPY labscriptai-data/ /root/.local/share/labscriptai-ot/
RUN ln -sf /opt/labscriptai-ot/AGENTS.md /app/AGENTS.md \
    && ln -sf /opt/labscriptai-ot/policy /app/policy \
    && ln -sf /opt/labscriptai-ot/rules /app/rules \
    && chmod -R 777 /var/lib/labscriptai-plugin-data /root/.local/share/labscriptai-ot

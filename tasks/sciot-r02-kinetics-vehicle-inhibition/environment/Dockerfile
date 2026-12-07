FROM sciot-bench-base:0.4.0
WORKDIR /app
COPY public/ /app/
COPY lab-cli /usr/local/bin/lab-cli
COPY labscriptai-data/ /var/lib/labscriptai-plugin-data/
COPY labscriptai-data/ /root/.local/share/labscriptai-ot/
RUN chmod 755 /usr/local/bin/lab-cli \
    && rm -rf /opt/sciot-runtime \
              /usr/local/lib/python3.12/site-packages/sciot* \
              /usr/local/bin/sciot-* \
    && ln -sf /opt/labscriptai-ot/AGENTS.md /app/AGENTS.md \
    && ln -sf /opt/labscriptai-ot/policy /app/policy \
    && ln -sf /opt/labscriptai-ot/rules /app/rules \
    && chmod -R 777 /var/lib/labscriptai-plugin-data /root/.local/share/labscriptai-ot

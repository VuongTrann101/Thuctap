FROM alpine:3.20

RUN apk add --no-cache \
    bash \
    iproute2 \
    iptables \
    haproxy \
    tcpdump \
    python3 \
    iputils

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
COPY exporter.py /usr/local/bin/exporter.py
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 9102
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]

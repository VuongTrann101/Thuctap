FROM haproxy:2.9-alpine

USER root
RUN apk add --no-cache openssl bash && \
    mkdir -p /etc/haproxy/certs && \
    openssl req -x509 -newkey rsa:2048 -nodes \
      -keyout /tmp/key.pem -out /tmp/cert.pem -days 365 \
      -subj "/CN=vnf-lb.vnf-system.local/O=VNF-K8S-Platform" && \
    cat /tmp/cert.pem /tmp/key.pem > /etc/haproxy/certs/vnf-lb.pem && \
    rm -f /tmp/key.pem /tmp/cert.pem && \
    chmod 644 /etc/haproxy/certs/vnf-lb.pem

COPY haproxy.cfg /etc/haproxy/haproxy.cfg.tmpl
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 8080 8443 8404
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]

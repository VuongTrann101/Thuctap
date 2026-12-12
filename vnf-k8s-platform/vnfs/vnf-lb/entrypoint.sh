#!/usr/bin/env bash
set -euo pipefail

DNS_IP=$(awk '/^nameserver/{print $2; exit}' /etc/resolv.conf)
DNS_IP="${DNS_IP:-10.43.0.10}"

sed "s|__DNS_IP__|${DNS_IP}|g" /etc/haproxy/haproxy.cfg.tmpl > /tmp/haproxy.cfg
exec haproxy -f /tmp/haproxy.cfg

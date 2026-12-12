#include <linux/bpf.h>
#include <linux/if_ether.h>
#include <linux/in.h>
#include <linux/ip.h>
#include <linux/tcp.h>

#define SEC(NAME) __attribute__((section(NAME), used))

/* Blacklisted IP 10.10.99.250 in network byte order (0x0a.0x0a.0x63.0xfa) */
#define BLACKLIST_IP_BE __constant_htonl(0x0a0a63fa)

SEC("xdp")
int vnf_xdp_firewall(struct xdp_md *ctx) {
    void *data = (void *)(long)ctx->data;
    void *data_end = (void *)(long)ctx->data_end;

    struct ethhdr *eth = data;
    if ((void *)(eth + 1) > data_end)
        return XDP_PASS;

    if (eth->h_proto != __constant_htons(ETH_P_IP))
        return XDP_PASS;

    struct iphdr *iph = (void *)(eth + 1);
    if ((void *)(iph + 1) > data_end)
        return XDP_PASS;

    if (iph->saddr == BLACKLIST_IP_BE)
        return XDP_DROP;

    if (iph->protocol == IPPROTO_TCP) {
        if (iph->ihl != 5)
            return XDP_PASS;
        struct tcphdr *tcph = (void *)(iph + 1);
        if ((void *)(tcph + 1) > data_end)
            return XDP_PASS;
        if (tcph->dest == __constant_htons(23))
            return XDP_DROP;
    }

    return XDP_PASS;
}

char _license[] SEC("license") = "GPL";

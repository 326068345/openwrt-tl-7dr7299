# DNS 分流与 DDNS 回查

本文的 Nikki 和 DDNS 配置适用于完整版或已自行安装相应组件的系统。

以下是可选部署示例。用实际管理的公网域名替换 `example.net`，用已有的 IPv4 DDNS 服务段名替换 `myddns`。上游地址按部署环境选择。示例未写入固件默认配置。

## 三处需要配合的设置

| 入口 | 配置 | 作用 |
|---|---|---|
| DDNS 脚本 | `dns_server=127.0.0.1` | 指定本机 IPv4 回环地址，避免默认解析器另选 `::1`。本机 53 端口仍可能被重定向到 Nikki。 |
| Nikki | 自有后缀使用独立的 nameserver-policy，并保留 Fake-IP 排除 | 被接管的查询走指定 DoH，返回真实地址。 |
| dnsmasq | 自有后缀使用专用 server 规则 | 未被接管且使用路由器 DNS 的设备走指定普通 DNS。设备自带的外部 DoH 需要独立核查。 |

将下列命令放在对应配置原有的 `uci commit` 之前。保留正常缓存，最低 TTL 设为 0，避免强制延长短 TTL。重复执行前删除同值列表项。

~~~sh
uci set ddns.myddns.dns_server='127.0.0.1'

uci set dhcp.@dnsmasq[0].min_cache_ttl='0'
uci -q del_list dhcp.@dnsmasq[0].server='/example.net/223.5.5.5' || :
uci -q del_list dhcp.@dnsmasq[0].server='/example.net/223.6.6.6' || :
uci add_list dhcp.@dnsmasq[0].server='/example.net/223.5.5.5'
uci add_list dhcp.@dnsmasq[0].server='/example.net/223.6.6.6'
~~~

在 Nikki 已启用 DNS 分流和 Fake-IP 黑名单时，将公网后缀从原来的 `system` 合并项拆出，放在通用地理规则之前。下面展示预期运行配置的相关部分。保留已有的其他过滤项和策略。

~~~yaml
dns:
  fake-ip-filter:
    - "+.lan"
    - "+.local"
    - "+.test.com"
    - "+.example.net"
  nameserver-policy:
    "+.lan,+.test.com":
      - system
    "+.example.net":
      - https://223.5.5.5/dns-query
      - https://223.6.6.6/dns-query
~~~

## 换 IP 后如何判断

1. 核对路由器时钟、WAN IPv4 和 DDNS 日志中的更新结果。校时前的签名请求可能因时间戳过期被拒绝。
2. 从未被本机 DNS 规则接管的网络直接查询权威服务器，记录 A、TTL 和权威应答标志。对照两条本地路径的实际结果，并检查重定向计数。仅更换查询端口无法证明走了不同上游。
3. 在缓存到期前后分别观察一次，并保留下一次自动回查日志。只有权威记录也错时才应优先排查更新目标和服务商写入。权威已正确但递归仍旧时，先核对各层剩余 TTL 和上游应答。

2026-12-18 实测中，dnsmasq 缓存容量为 8000，最低 TTL 为 0，权威 A 记录 TTL 为 600 秒。首次成功上报约 600 秒后仍有一次回查返回旧地址，未捕获那一刻各上游的应答。后续两台权威服务器、两条本地路径和两台指定 DoH 均返回当前 WAN 地址。跨过缓存到期点后，下一次自动回查直接进入等待，无重复上报。固定回查入口仍允许递归缓存按 TTL 存活。

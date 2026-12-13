# TL-7DR7299 v1 的 MT7992 组密钥修复

下文的 973 基线为 `tl7299-20261215.1-final`。沿用 20261214.2-final 的配置、359 包清单和固定 feeds 提交。只更新 MTWiFi 组密钥命令及其测试和验证，保留历史接收路径修复。旧文档中的版本号和实机记录描述旧基线。新版本不含路由器现用配置。

## 当前版本的 974 增量

[974 补丁](../package/mtk/drivers/mt_wifi7/patches/974-mt7992-group-confirm.patch)在 973 之后应用，涉及 19 个文件。双频共享站点表按所属接口匹配，密钥命令等待固件结果，并在安装失败时处理广播状态和密钥索引。启动恢复和运行期重试均有边界。运行 `./rebuild/check-inputs.sh` 验证 970 至 974 依序应用后的 [809 个文件摘要](../rebuild/974.sha256)。[镜像验证](../rebuild/verify-final.py)继续对照构建目录的实际驱动模块。

以下早期版本号和试验结果保留用于追溯。源码校验不覆盖芯片固件执行结果、真实空口转发或特定中继长期稳定性。

## 证据和来源

本地补丁为 [973-mt7992-pmf-group-keys.patch](../package/mtk/drivers/mt_wifi7/patches/973-mt7992-pmf-group-keys.patch)，SHA-256 为 `cd1deaacfc62bfe4bb71b3765b4ac1c1fcc0ce7ef41c322915a424413c554c21`。本项目根据本地驱动源码实现，没有可引用的联发科官方发布或厂商认可记录。OpenWrt 主线 mt76 与这里使用的厂商 mt_wifi7 属于不同实现。

原版 mt_wifi 下 ap/ap_sec.c 的 ap_set_key_for_sta_rec() 与 common/security/cmm_wpa.c 的 group_key_install() 会把 GTK 和 IGTK 组合提交。chip/mcu/fw_cmd.c 中 fill_key_install_uni_cmd_dynsize_check_v2() 为数据密钥 CCMP128 和管理密钥 BIP-CMAC128 分配两个记录的位置。原 common/security/cmm_sec.c 中 fill_uni_cmd_wtbl_key_info_struc_v2() 通过互斥分支只写入 IGTK，开启信标保护时可能只写入 BIGTK。单独执行原函数即可复现记录缺失，无需连接任何对端。

修改限于 MT7992 原生 AP 编译、发送方向、添加组密钥且算法恰好为 CCMP128 与 BIP-CMAC128 的组合。验证密钥长度和总长度后写入 GTK 和 IGTK，并保留可选 BIGTK 处理。未修改 SAE、PMF 要求或 PMKID 验证。驱动版本为 `20261215~pmf.cd1deaacfc62`，尾段是本地补丁摘要前 12 位。

## 测试与限制

执行 `./rebuild/build.sh build` 将在独立工作目录中按顺序应用补丁。主机测试从未打补丁的 src 临时提取原函数及类型，并在临时副本上应用 973，使用模拟数据对比修复前后。Debian 13 的 gcc 需要可用的 ASan 和 UBSan 运行库。可从本源码根目录单独运行以下命令。

~~~bash
python3 rebuild/test-wifi-pmf.py package/mtk/drivers/mt_wifi7/src package/mtk/drivers/mt_wifi7/patches/973-mt7992-pmf-group-keys.patch
~~~

构建验收还会核对补丁、打完补丁后的 cmm_sec.c，以及升级镜像内的模块和本轮驱动打包目录是否逐字节一致。应在保留 build_dir 的构建工作目录运行 verify-final.py。

旧版系统单独加载同一补丁编译的驱动后，测试中继 在 WPA3-SAE、PMF 必选下关联成功。一次加速换钥期间连续 ping 210 次，广播 ARP 探测 100 次，均有应答。旧租约可能仍有效，未记录完整新 DHCP 获取过程，未排除对端存在独立兼容性问题。此处记录是模块级测试，不代表重新编译的整个固件已经刷入或完成实机验收。

## 2026-12-18 整机观察

含 973 和 974 的部署镜像启动后，中继首次关联返回状态 53，约 2.4 秒后关联成功。随后约半小时的内核日志未出现周期性重连。连续 139 秒内抽查 138 次，5 GHz 站点始终在表中，收发计数持续增长。信号约 −85 dBm，两轮有线侧 ping 分别收到 63/65 和 92/92 个应答，丢包时未发现重新关联。

本次存在静态地址预留，主路由租约表没有对应记录，日志也未捕获中继续租。无线关联、ARP 可达、DHCP 租约和换钥完成需要分别取证。复测时应按时间对齐站点在线时长、换钥结果、桥上 ARP 与 DHCP 请求和应答，至少覆盖一次自然换钥和一次续租。本次观察无法确认此前 28 秒断开的根因。

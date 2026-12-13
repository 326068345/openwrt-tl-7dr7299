# TP-Link TL-7DR7299 v1 固件源码

默认构建 **287 包纯净版**。需要 Nikki、FRPS、OpenVPN、DDNS 等应用时，选择 **359 包完整版**。两种版本均使用 ImmortalWrt 24.10-SNAPSHOT、Linux 6.6.164 和 MT7992 厂商驱动，包含无线补丁 973、974。目标板为 `tplink,tl-7dr7299-v1`，平台为 `mediatek/filogic_a73`。

## 构建

按[构建指南](docs/最终版.md)准备 Debian 依赖及缓存。使用普通用户，在保留符号链接和可执行权限的 Linux 文件系统中进入源码根目录。任选一条构建命令即可。

| 升级镜像 | 构建命令 | 版本标识 | 包清单 |
|---|---|---|---|
| 纯净版（默认） | `./rebuild/build.sh build` | `tl7299-20261218.1-base` | [287 包](rebuild/base-packages.txt) |
| 完整版 | `./rebuild/build.sh build full` | `tl7299-20261218.1-full` | [359 包](rebuild/final-packages.txt) |

省略所有参数或使用 `build base` 均生成纯净版。普通 `make` 的根文件系统安装步骤默认也只安装基础包。完整版请使用上表脚本，以便先保存精简恢复镜像，再为升级版添加应用。

每次构建都会打印独立工作目录。成功后在该目录的 `release/` 下取文件。`squashfs-sysupgrade.itb` 用于对应板型的系统升级，`initramfs-recovery.itb` 是精简恢复镜像。两种模式都保留 287 包的恢复环境。升级前请核对 `.manifest`、`metadata.json` 和 `SHA256SUMS`。旧配置可能在保留配置升级后继续生效。

## 仅做检查

| 检查范围 | 纯净版 | 完整版 |
|---|---|---|
| 离线核对输入、驱动回归 | `./rebuild/check-inputs.sh` | `./rebuild/check-inputs.sh full` |
| 另建工作目录并检查 feeds、配置和依赖 | `./rebuild/build.sh check` | `./rebuild/build.sh check full` |

两个版本固定 4 个 feeds 提交和 13 个厂商下载件。纯净版不依赖 `rebuild/apps/` 中的预编译 IPK。完整版额外安装 57 个固定 IPK 和 15 个本轮构建的软件包。完整构建仍需下载其余依赖，或准备相应缓存。仓库不提供私人部署脚本、订阅、证书或签名私钥。请在分发前核实第三方软件和厂商材料的许可。

## 相关文档

- [发布与验收](docs/发布与验收.md)、[板级与网络修复历史](docs/修复与验收.md)
- [无线修复与回归](docs/WPA3.md)
- [完整版应用版本](rebuild/app-versions.tsv)、[IPK 摘要](rebuild/apps.sha256)、[本地编译包](rebuild/local-app-packages.txt)
- [FRPS 移植及重建](docs/frps-port/说明.md)、[DNS 分流与 DDNS 回查](docs/DNS-DDNS.md)
- [上游说明](README.upstream.md)

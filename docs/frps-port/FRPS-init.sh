# 仅替换原来的 FRPS 代码块，配套本次移植包。外层脚本提供两个变量。
(
    set +x
    [ -n "${frps_token:-}" ] || exit 0
    umask 077
    fail_frps() {
        logger -t frps '初始化失败，请检查服务账号、配置及启动日志'
        exit 1
    }
    [ -x /usr/bin/frps ] && [ -x /etc/init.d/frps ] || fail_frps
    [ "$(id -u frps 2>/dev/null)" -gt 0 ] 2>/dev/null || fail_frps
    grep -q '^frps:' /etc/group || fail_frps
    case "$frps_token${frps_admin_pwd:-}" in
        *"$(printf '\r')"*|*'
'*) fail_frps ;;
    esac
    # 独立生成完整配置，避免重复段、单个字段写入失败及命令行泄密。
    tmp_frps="$(mktemp /etc/.frps.XXXXXX)" || fail_frps
    trap 'rm -f "$tmp_frps"' EXIT
    frps_option() {
        printf "\toption %s '" "$1" &&
        printf '%s' "$2" | sed "s/'/'\\\\''/g" &&
        printf "'\n"
    }
    {
        cat <<'UCI'
config init
    option enabled '1'
    option stdout '1'
    option stderr '1'
    option user 'frps'
    option group 'frps'
    option respawn '1'

config conf 'common'
    option bind_addr '0.0.0.0'
    option bind_port '17000'
    option kcp_bind_port '17000'
    option authentication_method 'token'
    option log_file 'console'
    option log_level 'info'
    option log_max_days '3'
UCI
        frps_option token "$frps_token" || fail_frps
        if [ -n "${frps_admin_pwd:-}" ]; then
            # 面板只绑定 LAN。请确认示例端口未被其他服务占用。
            cat <<'UCI'
    option admin_addr '192.0.2.1'
    option admin_port '17500'
    option admin_user 'admin'
UCI
            frps_option admin_pwd "$frps_admin_pwd" || fail_frps
        fi
    } >"$tmp_frps" || fail_frps
    [ -z "$(uci -q changes frps)" ] || fail_frps
    chmod 600 "$tmp_frps" && mv -f "$tmp_frps" /etc/config/frps || fail_frps
    trap - EXIT
    umask 022
    /etc/init.d/frps enable && /etc/init.d/frps start || fail_frps
)

# The dashboard on this board may bind to LAN before netifd has assigned its IP.
# Arm the marker before checking, so an ifup between the check and return is safe.
_frps_ready() {
	local addr port token method source pwd
	config_get method common authentication_method token
	config_get token common token
	config_get source common token_source_type
	if [ "$method" = token ] && [ -z "$token$source" ]; then
		_err "No token configured"
		return 1
	fi
	config_get port common admin_port 0
	config_get addr common admin_addr 127.0.0.1
	config_get pwd common admin_pwd
	if [ -n "$port" ] && [ "$port" != 0 ]; then
		[ -n "$pwd" ] || { _err "Dashboard needs a password"; return 1; }
		case "$addr" in
			''|0.0.0.0|127.*|*[!0-9.]*) ;;
			*)
				: > /var/run/frps.wait-lan || return 1
				if ! ip -4 -o addr show | awk -v host="$addr" '$3=="inet" {split($4,a,"/");if(a[1]==host) ok=1} END{exit !ok}'; then
					logger -t frps "Waiting for local dashboard address"
					return 2
				fi
				rm -f /var/run/frps.wait-lan
			;;
		esac
	fi
	return 0
}

stop_service() {
	rm -f /var/run/frps.wait-lan
}

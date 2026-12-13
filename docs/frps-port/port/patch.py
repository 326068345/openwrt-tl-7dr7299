from pathlib import Path
d=Path(__file__).parent
f=d/'files'
s=(d.parent/'originals/frps.init').read_text()
s=s.replace('start_service() {',(f/'checks.inc').read_text()+'\nstart_service() {')
s=s.replace('\t[ "$enabled" -eq 1 ] || return 0\n\n\tmkdir -p /var/etc','''	mkdir -p /var/run || return 1
	rm -f /var/run/frps.wait-lan
	[ "$enabled" -eq 1 ] || return 0
	_frps_ready
	case "$?" in 0) ;; 2) return 0 ;; *) return 1 ;; esac

	mkdir -p /var/etc || return 1
	local final_file="$CONF_FILE"
	local CONF_FILE
	CONF_FILE="$(mktemp /var/etc/.frps.XXXXXX)" || return 1
	trap "rm -f '$CONF_FILE'" EXIT''')
s=s.replace('config_get run_user "$init_cfg" user','config_get run_user "$init_cfg" user frps')
s=s.replace('config_get run_group "$init_cfg" group','config_get run_group "$init_cfg" group frps')
s=s.replace('if [ -n "$run_user" ]; then', """[ -n "$run_user" ] && [ -n "$run_group" ] &&
		awk -F: -v u="$run_user" '$1==u{found=1} END{exit !found}' /etc/passwd &&
		awk -F: -v g="$run_group" '$1==g{found=1} END{exit !found}' /etc/group || {
		_err "Missing service user or group"
		return 1
	}
	if [ -n "$run_user" ]; then""")
s=s.replace('\tprocd_open_instance' ,'''	if [ "$_ALLOW_UNSAFE_TOKEN_SOURCE_EXEC" != 1 ]; then
		"$PROG" verify -c "$CONF_FILE" >/dev/null 2>&1 || {
			_err "FRPS configuration verification failed"
			return 1
		}
	fi
	mv -f "$CONF_FILE" "$final_file" || return 1
	trap - EXIT
	CONF_FILE="$final_file"
	procd_open_instance''')
(f/'frps.init').write_text(s)

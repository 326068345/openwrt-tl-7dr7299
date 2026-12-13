# Normalize the exact legacy pair: factory anonymous frps, followed by
# the named root stanza. Preserve unfamiliar layouts instead of discarding data.
if [ "$(uci -q get 'frps.@init[0].user')" = frps ] &&
   [ "$(uci -q get 'frps.@init[1].user')" = root ] &&
   [ "$(uci -q get frps.init.user)" = root ] &&
   ! uci -q get 'frps.@init[2]' >/dev/null &&
   [ "$(uci -q show frps | grep '=init$' | tail -1)" = 'frps.init=init' ] &&
   ! uci -q show frps.init | grep -qvE '^frps\.init(=init$|\.(user|group|enabled|stdout|stderr|respawn)=)'; then
	for k in enabled stdout stderr respawn; do
		v="$(uci -q get "frps.init.$k")" && uci set "frps.@init[0].$k=$v"
	done
	uci delete frps.init || exit 1
	changed=1
fi

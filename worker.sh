#!/bin/bash
# Source this loop once to update a running v0.3 shell without replacing its PID.
if [[ -z ${__t3_root-} ]]; then
    readonly __t3_root=$1
    exec {__t3_fd}<>"$__t3_root/in" || exit 1
    printf 'T3 • Bash %s\n' "$$"
fi
trap ':' INT
printf 'v4\n' > "$__t3_root/ready"
while IFS= read -r -u "$__t3_fd" __t3_id; do
    [[ $__t3_id =~ ^[a-f0-9]{16}$ ]] || continue
    __t3_cmd=$(<"$__t3_root/command")
    : > "$__t3_root/command"
    __t3_v4=0
    if [[ -f $__t3_root/header ]] && IFS= read -r __t3_key < "$__t3_root/header" && [[ $__t3_key == "$__t3_id" ]]; then
        __t3_v4=1
        {
            read -r __t3_key
            IFS= read -r __t3_clock
            IFS= read -r __t3_title
            IFS= read -r __t3_dir
        } < "$__t3_root/header"
        printf '\033]2;%s\007\n\033[1;36m❯ %s\033[0m  \033[2m%s\033[0m\n' "$__t3_title" "${__t3_dir:-$PWD}"
        printf '%s\n' "$__t3_cmd" | /usr/bin/awk 'NR<=6 { print "  " substr($0,1,112) (length($0)>112?"…":"") } END {if (NR>6) print "  … +" NR-6 " lines"}'
        printf '\033[2m── %s ──\033[0m\n' "$__t3_clock"
        __t3_begin=${EPOCHREALTIME/./}
    else
        # Old MCP clients still parse their original delimiters.
        printf '\n%s $ %s\n[t3:%s]\n' "$PWD" "$__t3_cmd" "$__t3_id"
        __t3_dir=
    fi
    if [[ -n $__t3_dir ]] && ! builtin cd -- "$__t3_dir"; then
        __t3_rc=1
    else
        builtin eval -- "$__t3_cmd"
        __t3_rc=$?
    fi
    if (( __t3_v4 )); then
        __t3_ms=$(( (${EPOCHREALTIME/./} - __t3_begin) / 1000 ))
        if (( __t3_rc == 0 )); then
            printf '\n\033[32m✓ 完了'
        else
            printf '\n\033[31m✗ 終了コード %d' "$__t3_rc"
        fi
        printf '  ·  %d.%03d s\033[0m\n' "$((__t3_ms / 1000))" "$((__t3_ms % 1000))"
    else
        printf '\n[end:%s] exit %s\n' "$__t3_id" "$__t3_rc"
    fi
    printf '%s %s\n' "$__t3_id" "$__t3_rc" > "$__t3_root/status.tmp"
    /bin/mv -f "$__t3_root/status.tmp" "$__t3_root/status"
done

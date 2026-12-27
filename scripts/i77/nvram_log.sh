#!/bin/bash
# #77: make the guest kernel print each key that nvram_get() and getvar() are asked for.
# Run after a first build. Usage: nvram_log.sh OBJ_DIR SRC_DIR OUT_DIR CROSS_PREFIX
# Finds the object that defines each function (nm), patches its .c, records it.
set -euo pipefail
O=$1; K=$2; OUT=$3; CC=$4
: > "$OUT/nvram_log_patched.txt"
for fn in nvram_get getvar; do
  find "$O" -name '*.o' ! -name 'built-in.o' ! -name '*.mod.o' -print0 \
    | xargs -0 "${CC}nm" -A 2>/dev/null | grep -E " T ${fn}\$" > "$OUT/def_$fn.txt" || true
  while IFS=: read -r obj _; do
    rel=${obj#"$O"/}
    f=$K/${rel%.o}.c
    [ -f "$f" ] || { echo "$fn $rel: no .c" >> "$OUT/nvram_log_patched.txt"; continue; }
    line=$(grep -nE "(^|[ *])${fn}[ ]*\(" "$f" | grep -v ';' | head -1 | cut -d: -f1)
    [ -n "$line" ] || { echo "$fn $rel: no definition line" >> "$OUT/nvram_log_patched.txt"; continue; }
    # the key is the last parameter of both functions; read it from the lines up to '{'
    sig=$(sed -n "${line},/{/p" "$f" | tr '\n' ' ')
    p=$(printf '%s' "$sig" | sed -E 's/.*[ *]([a-zA-Z_][a-zA-Z0-9_]*)[ ]*\).*/\1/')
    INC=""; [ "$fn" = nvram_get ] && INC=$(dirname "$0")/i77nv.c.inc
    awk -v L="$line" -v P="$p" -v F="$fn" -v INC="$INC" '
      # at the top of the file: the return type can sit on the line before the name (job 13717)
      NR==1 && INC != "" { while ((getline l < INC) > 0) print l }
      { print }
      NR>=L && !done && /\{/ {
        printf "\tprintk(KERN_INFO \"i77 %s %%s\\n\", %s ? %s : \"(null)\");\n", F, P, P
        if (INC != "") printf "\tif (i77nv_lookup(%s)) { printk(KERN_INFO \"i77 nvram_set_by_cmdline %%s\\n\", %s); return i77nv_lookup(%s); }\n", P, P, P
        done=1 }
    ' "$f" > "$f.i77" && mv "$f.i77" "$f"
    echo "$fn $rel:$line param=$p" >> "$OUT/nvram_log_patched.txt"
  done < "$OUT/def_$fn.txt"
done

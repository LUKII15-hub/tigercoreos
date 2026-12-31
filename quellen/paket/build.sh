#!/bin/bash
# one clean build at a time
cd /home/claude/tigercore; exec 9>/tmp/tc.lock; flock 9; ./sync.sh; bash upd2.sh 2>&1 | grep -iE 'Wrote|error|conflict'; ./configure2.sh 2>&1 | tail -3; ./mkiso2.sh "zstd -Xcompression-level 12" 2>&1 | tail -1
R=boot/work/root2; cmp shell/apps.py $R/usr/share/tigercore/shell/apps.py && cmp wm/tigerwm $R/usr/bin/tigerwm && echo BAU-OK; date

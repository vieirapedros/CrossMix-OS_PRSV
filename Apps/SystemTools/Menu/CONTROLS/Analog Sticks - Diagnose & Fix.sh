#!/bin/sh
# System Tools > CONTROLS > Analog Sticks - Diagnose & Fix
#
# Shows what the pad stack looks like on this unit (device type, installed input
# daemon and what it talks to, calibration files, published input devices, the
# axis numbering and the mirror-workaround state) and offers the actions that
# help:
#   * guided direction test - checks every analog stick this device has against
#     the direction the daemon reports on TRIMUI Player1, so it can name the
#     layer that mirrors (pad frame vs emulator mapping) and bind the right axis
#   * horizontal mirror fix - reversible RetroArch binding swap for the units
#     whose pad frame reports left/right the other way round
#   * re-apply / undo the fix - an OS update or a settings restore rewrites
#     retroarch.cfg and can drop it, so both directions are one tap away
#   * reinstall the input daemon - a daemon built for another device makes the
#     whole pad report wrong buttons and directions
#   * calibration reset - archive the calibration files and recalibrate
#
# The full report is written to the Analog Sticks log (Apps/SystemTools/Logs),
# not shown on screen, so the menu opens straight away. Menus use selector, the
# same program the RomM app uses. The Brick has no analog sticks: the menu then
# only offers the input daemon check.

PATH="/mnt/SDCARD/System/bin:/mnt/SDCARD/System/usr/trimui/scripts:$PATH"
export LD_LIBRARY_PATH="/mnt/SDCARD/System/lib:/usr/trimui/lib:$LD_LIBRARY_PATH"

STICK="/mnt/SDCARD/System/usr/trimui/scripts/stick_diag.sh"
SELECTOR="/mnt/SDCARD/System/bin/selector"
LOG="/mnt/SDCARD/Apps/SystemTools/Logs/Analog Sticks.log"

if [ ! -x "$STICK" ]; then
    infoscreen.sh -m "stick_diag.sh not found." -c red -t 2
    exit 1
fi

# One line in the Analog Sticks log per menu step, so a menu that does not open
# still leaves a trace of how far it got.
mlog() {
    mkdir -p "$(dirname "$LOG")" 2>/dev/null
    printf '%s\n' "menu: $*" >>"$LOG" 2>/dev/null
}

# pick "title" item... -> prints the chosen item; nothing when cancelled
pick() {
    _pt=$1
    shift
    if [ ! -f "$SELECTOR" ]; then
        mlog "selector not found"
        return 0
    fi
    "$SELECTOR" -t "$_pt" -c "$@" 2>/dev/null | sed -n 's/^.*You selected: //p' | head -n 1
}

# The input daemon's output goes to the log; the screen gets one short line.
done_screen() {
    infoscreen.sh -m "Input daemon checked. Details in the Analog Sticks log." -t 3
}

# The report goes to the log only; the menu title carries the state.
"$STICK" -q report >/dev/null 2>&1
state=$("$STICK" -q status | tr -d '\r')
flip=$("$STICK" -q flip 2>/dev/null | head -n 1 | sed 's/.*: //')
sides=$("$STICK" -q sides 2>/dev/null | tr -d '\r')
mlog "opened: state=$state mirror=$flip sticks=${sides:-none}"

if [ -z "$sides" ]; then
    # No analog sticks on this device (Brick): nothing to test, flip or reset.
    # The input daemon can still be the wrong one for this device, so offer that.
    choice=$(pick "Analog sticks: no sticks here ($state)" "Nothing" "Reinstall the input daemon for this device")
    mlog "choice: ${choice:-cancelled}"
    case "$choice" in
    Reinstall*)
        "$STICK" -q verify >/dev/null 2>&1
        done_screen
        ;;
    esac
    exit 0
fi

choice=$(pick "Analog sticks: $state | mirror fix: $flip" \
    "Nothing" \
    "1. Direction test" \
    "2. Enable mirror fix (games)" \
    "3. Re-apply mirror fix (after an update)" \
    "4. Undo mirror fix" \
    "5. Reinstall input daemon for this device" \
    "6. Clear calibration (recalibrate)")
mlog "choice: ${choice:-cancelled}"

case "$choice" in
"1. Direction test")
    # 3 seconds per step: the user has to follow the on-screen prompts.
    "$STICK" test 3
    ;;
"2. Enable mirror fix (games)")
    # Inverting a stick that is already correct breaks it, so ask which one.
    # The recommended stick is listed first, so a quick A press never inverts both.
    case "$sides" in
    lr) side=$(pick "Which stick moves the wrong way?" "Left stick (recommended)" "Right stick" "Both sticks") ;;
    r) side=$(pick "Which stick moves the wrong way?" "Right stick") ;;
    *) side=$(pick "Which stick moves the wrong way?" "Left stick (recommended)") ;;
    esac
    mlog "mirror fix side: ${side:-cancelled}"
    case "$side" in
    Both*) "$STICK" flip on both ;;
    Right*) "$STICK" flip on r ;;
    Left*) "$STICK" flip on l ;;
    esac
    ;;
"3. Re-apply mirror fix (after an update)")
    "$STICK" flip reapply
    ;;
"4. Undo mirror fix")
    "$STICK" flip off
    ;;
"5. Reinstall input daemon for this device")
    "$STICK" -q verify >/dev/null 2>&1
    done_screen
    ;;
"6. Clear calibration (recalibrate)")
    "$STICK" reset
    ;;
*)
    echo "Nothing to do."
    ;;
esac

exit 0

#include "sound.h"
#include <windows.h>
#include <mmsystem.h>

int32_t mail_sound_can(void) { return 1; }

/* The names are those of the events under "Sounds" in the settings of Windows. The first of each is newer, and the second is for a scheme without it.
   With SND_NODEFAULT nothing else is played in their place, so a scheme without sounds stays silent. An alarm is played once, because SND_LOOP is not asked for. */
int32_t mail_sound_play(int32_t which) {
    static const wchar_t *const events[4][2] = {
        {L"Notification.Mail", L"MailBeep"},
        {L"Notification.IM", L"SystemAsterisk"},
        {L"Notification.Reminder", L"SystemExclamation"},
        {L"Notification.Looping.Alarm", L"SystemHand"},
    };
    if (which < 1 || which > 4) { return 0; }
    for (int i = 0; i < 2; i++) {
        if (PlaySoundW(events[which - 1][i], NULL, SND_ALIAS | SND_ASYNC | SND_NODEFAULT)) { return 1; }
    }
    return 0;
}

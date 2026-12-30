# 29. Closing the window can leave the program where it is

Status: accepted, on Windows. Date: 2026-12-30.

## Why

Mail is fetched, sent at a chosen time, and woken by the daemon, and that lives in the program with the window ([ADR 3](0003-app-and-daemon.md)). So
all of it stopped when the window was closed. Whoever closes a mail program in the evening still wants "send it at 8".

## What was decided

- **It is a choice, and off from the start.** "When I close the window" is "Quit" until the owner says "Keep it running". The first time it stays, it
  says so. "Quit" in the menu of the icon and in the palette ends all of it.
- **The window is really closed, not hidden.** Its pictures, its text and its hold on the graphics card are given back. `ui` can open another window in
  the same program: twelve times in a row left no more memory, handles or objects behind than twice. The next window begins with a new `State`,
  at the same place, message and draft, in the way that a new version already comes back.
- **The daemon does not notice.** Nothing is hurried when only the window closes: what can still be taken back leaves when its time is over. The window waits at most three seconds for the store to take a message that was just sent, and stays when it was
  not. Quitting
  beside the clock in those seconds, or from outside, asks the same question as the window does ([ADR 5](0005-sending.md)), in a window that is opened for
  it. The store knows what there is to ask about, also what was sent from the command line. Without an answer the program ends when the message has left at its time.
- **One program for each store.** A program takes a name made from the path of its store. Whoever starts it again asks the one that has the name to show
  its window, and ends. The one that is started looks for it before anything else, so it does not count as a try of a new version. When the other one is
  ending, the new one waits for that and goes on.
- **A thread of its own hears**, with a window that is never shown. So the icon answers also while the window is busy or being opened. It knows
  nothing about mail: it gives the rest of the program three bits, for open, quit and "what you just told about". See `tray/tray_win.c`.
- **Started by Windows, it has no window.** The command is a value in the `Run` key of this user, and names the program that was installed, because that is
  the one that no update changes. It ends in `--tray`, after the path of the store: the versions before this one read only the first word, so
  one that is used again opens the right store, with a window.

## New versions

A program without a window counts as one that nobody uses. But a version that is tried has to draw its window, or nobody knows that it can. So it is only
put in place from there when nobody has touched the computer for 15 minutes. Then the window of the new version is seen for a moment, and is gone when it
has worked. When the window was open, it stays open, also if Windows had started the program without one. Nothing that can still be taken back is waiting then, or the new version waits. A version on trial that is closed before that never stays: it ends, as before.

## Messages about new mail

- **Off from the start**, and then for people or for all mail. "People" are those who wrote to the owner and wait for an answer, by the rule in
  [ADR 18](0018-later.md). So a copy, a list and what a program sends are not told about.
- What is new is decided as on the phone (`app/tidings.blood`), and what was seen is written down **before** it is told, in `mail.db.told`. So nothing is
  told twice, also after a restart. A file that is lost or spoilt means "the first time", and then nothing is told.
- Mail that comes together is one message. It is told two seconds after the last of it, and at the latest twelve seconds after the first.
- Nothing is told while the window is in front. What comes in quiet hours is not told later either.
- A message that was not sent as it should is told whatever is chosen about new mail, when there is no window. It is told without its recipient or subject,
  and again when the program starts without a window, until the owner has clicked it away in the window. When the answer of the store was lost, it says that it is not known, and to look in Sent first. It also stands under the pointer on the icon.
- The sender and subject can be left out. Each account can be left out too.
- `Shell_NotifyIcon` shows it, without a sound, and Windows holds it back when the owner has asked for that. That kind has no buttons.

**With buttons when Windows knows the program**, from a package or from the installer, that makes the shortcut the newer kind of message needs
([ADR 35](0035-installing.md)). See `tray/toast_win.c` and `app/press.blood`.

- Only a message about one mail has them, and only when it says which: nobody should delete what they cannot see. They are for that mail, not its thread.
- What comes back is a word and a number that the program wrote itself. Anything else is nothing. Sender and subject are escaped, so a mail cannot add a button.
- An account that only reads has no Delete, and "read" and "archived" stay on this device ([ADR 28](0028-kept-here.md)). Nor has one without a bin.
- It is done like any other choice of the owner: through the daemon, in the log, and it can be undone in the window.
- Nobody hears a button when the program has ended. So its messages are taken away when it ends, and when it starts after it was stopped. Windows could start it for
  one, but that takes a part of the program that anybody on the computer can call.

## Ending it from outside

An installer that uses the Restart Manager is heard, and so is `WM_CLOSE` to the hidden window, whose class begins with `mail.window.`. Both mean "quit". A
`WM_CLOSE` to the window that can be seen only means what the button does, so a program that wants the files has to ask the hidden one too.
When Windows itself is ending, the program does nothing: it is stopped where it is, the store can take that, and a message that could still be taken
back is not sent sooner because of it. When the program starts after its time, it is a draft again, and that is said.

## Not done

Linux and macOS have none of this. It is not a service of Windows, so nothing is fetched before the owner has signed in.

# Changes to Blood's packages

Blood does not take pull requests from outside, so each patch here is also in an issue there. A patch is deleted
when a release we use has the fix.

| Patch | What it does | Issue | Used by |
|---|---|---|---|
| `ui-scroll-by.patch` | Lets a program scroll a text itself, for keys such as Page Down | [#1390](https://github.com/anomalyco/blood/issues/1390) | `scripts/patched-source.sh` |
| `ui-windows-frame.patch` | On Windows, gives the title bar the color of the window under it, and the window the icon that is linked in as resource 1, from `app/icon/app.rc` | [#220](https://github.com/anomalyco/blood/issues/220), [#2959](https://github.com/anomalyco/blood/issues/2959) | `scripts/patched-source.sh` |
| `ui-right-button.patch` | Tells the program about the right button of the mouse, and about the menu key as F10. `ui` could already take the button in, and no system sent it | Not reported yet | `scripts/patched-source.sh` |
| `ui-pictures-on-dots.patch` | On Windows and Linux, puts a picture that has one dot for each dot of the screen on whole dots. Between them it is soft, and messages in HTML are such pictures | Not reported yet | `scripts/patched-source.sh` |
| `ui-held-keys.patch` and `ui-app-held-keys.patch` | Lets the program say that a key means the same for as long as it is held. When it was said many times before there was time to draw, each of them counts and the window is drawn once. Else it is drawn twice for each, up to 128 times, and stands still for seconds | Not reported yet | `scripts/patched-source.sh` |

`ui-windows-frame.patch` changes only Windows. The command line and the daemon need no patch on any system.

`app/` holds the code of ours that needs a patch, and its tests. `scripts/patched-source.sh` puts it over the files with
the same names in `app`, which do nothing, so that `blood check` works here without the patches.

## Pictures

On a Linux machine without a screen the app draws in `Xvfb`, with the Vulkan driver of Mesa that runs on the processor. `ui` needs the
headers of Wayland, XCB with `randr` and `render`, xkbcommon, Fontconfig, FreeType and HarfBuzz, and `wgpu-native` v29. They do not
have to be installed: unpack them in a folder, and point `BLOOD_CC` at a script that calls Clang with those folders, as the README of
`ui` shows. Without the headers the app builds, and says that it has no window. `MAIL_PLAY` does things in the window one after the
other, for example `MAIL_PLAY="drafts open all"` or `"new write:Hello"`, `MAIL_LOOK` is `light` or `dark`, `MAIL_SIZE` is a size, a
space or both, such as `"130 roomy"`, and `MAIL_TIMES=1` says how long each took. The steps are in `app/window.blood`.

"""Lets TRY_DPI say how many dots Windows has to an inch, in the copy of `ui` that this trial builds. Windows takes a scale of its own, such as 120 percent,
only when somebody signs in again, which cannot be done here. Usage: dpi.py FOLDER-WITH-BLOOD-UI"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "win/shell_win.c"
t = p.read_text("utf-8")
at = "static float monitor_dpi_scale(HMONITOR mon, HWND fallback_hwnd) {\n"
assert t.count(at) == 1
before, after = t.split(at)
assert "GetDpiForWindow(" not in before
after = after.replace("GetDpiForWindow(", "try_dpi_of(")
new = """static UINT try_dpi(void) {
    wchar_t b[8];
    DWORD n = GetEnvironmentVariableW(L"TRY_DPI", b, 8u);
    UINT v = 0u;
    if (n == 0u || n >= 8u) return 0u;
    for (DWORD i = 0u; i < n; i++) v = v * 10u + (UINT)(b[i] - L'0');
    return v;
}
static UINT try_dpi_of(HWND h) { UINT v = try_dpi(); return v ? v : GetDpiForWindow(h); }

"""
p.write_text(before + new + at + "    if (try_dpi() >= 48u) return (float)try_dpi() / 96.0f;\n" + after, "utf-8", newline="\n")

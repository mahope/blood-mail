#include "look.h"
#define COBJMACROS
#include <windows.h>
#include <initguid.h>
#include <d3d12.h>
#include <dxgi1_6.h>

/* "Choose your default app mode" in the settings of Windows. */
int32_t mail_look_dark(void) {
    DWORD light = 1, size = sizeof(light);
    LSTATUS r = RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize",
                             L"AppsUseLightTheme", RRF_RT_REG_DWORD, NULL, &light, &size);
    if (r != ERROR_SUCCESS) { return -1; }
    return light == 0 ? 1 : 0;
}

/* "Animation effects" in the settings of Windows. */
int32_t mail_look_still(void) {
    BOOL moves = TRUE;
    if (!SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &moves, 0)) { return -1; }
    return moves ? 0 : 1;
}

/* "Text size" under "Accessibility" in the settings of Windows. Until the owner has moved it, there is no value. How large the screen itself is
   set to is another setting, and `ui` follows that one. */
int32_t mail_look_size(void) {
    DWORD percent = 100, size = sizeof(percent);
    LSTATUS r = RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Accessibility", L"TextScaleFactor", RRF_RT_REG_DWORD, NULL, &percent, &size);
    if (r == ERROR_FILE_NOT_FOUND) { return 100; }
    if (r != ERROR_SUCCESS || percent < 100 || percent > 225) { return -1; }
    return (int32_t)percent;
}

/* The driver takes 200 to 300 ms to open the graphics card. Windows has one device for each card in a program, so the
   one that is opened here, while the rest starts, is the one that `ui` gets when it asks for the same card. */
static DWORD WINAPI open_card(LPVOID nothing) {
    (void)nothing;
    IDXGIFactory6 *factory = NULL;
    ID3D12Device *device = NULL;
    if (FAILED(CreateDXGIFactory2(0, &IID_IDXGIFactory6, (void **)&factory))) { return 0; }
    for (UINT i = 0; device == NULL; i++) {
        IDXGIAdapter1 *card = NULL;
        DXGI_ADAPTER_DESC1 what;
        if (FAILED(IDXGIFactory6_EnumAdapterByGpuPreference(factory, i, DXGI_GPU_PREFERENCE_MINIMUM_POWER, &IID_IDXGIAdapter1, (void **)&card))) { break; }
        BOOL real = SUCCEEDED(IDXGIAdapter1_GetDesc1(card, &what)) && !(what.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) && !(what.VendorId == 0x1414 && what.DeviceId == 0x008c);
        if (real && FAILED(D3D12CreateDevice((IUnknown *)card, D3D_FEATURE_LEVEL_11_0, &IID_ID3D12Device, (void **)&device))) { device = NULL; }
        IDXGIAdapter1_Release(card);
    }
    IDXGIFactory6_Release(factory);
    if (device != NULL) {
        /* Then `ui` has it. A device that breaks can be made again only when nobody holds the old one. */
        Sleep(5000);
        ID3D12Device_Release(device);
    }
    return 0;
}

/* `ui` turns the debug layer on before it opens the card, and that takes away a device that is open already. With WARP it
   uses no card at all. */
static BOOL is_set(const wchar_t *name) { return GetEnvironmentVariableW(name, NULL, 0) != 0; }

int32_t mail_look_warm(void) {
    if (is_set(L"BLOOD_UI_D3D12_DEBUG") || is_set(L"BLOOD_UI_FORCE_WARP")) { return 0; }
    HANDLE t = CreateThread(NULL, 0, open_card, NULL, 0, NULL);
    if (t == NULL) { return -1; }
    CloseHandle(t);
    return 0;
}

/* A trial, not a part of the program: the web view of Windows in a window of `ui`, in C alone.
 *
 * It has the interface of spikes/html/mailview.h, so the hostile mails there can be run against it, and what the trial itself needs. A view stands
 * in the window in one of two ways:
 *   composed   it has no window of its own. It is drawn under what `ui` draws, which leaves a hole for it, and gets the mouse from us
 *   child      it is a child window, with its own mouse and wheel
 */
#include <windows.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <math.h>
#include <shlwapi.h>
#include <psapi.h>
#include <tlhelp32.h>
#include "WebView2.h"
#include "../../spikes/html/mailview.h"
#include "view.h"

#define DIE_NOT(hr, v, what) do { HRESULT h_ = (hr); if (FAILED(h_)) { fault((v), what, h_); return h_; } } while (0)
#define ASK(from, kind, to) IUnknown_QueryInterface((IUnknown *)(from), &IID_##kind, (void **)(to))
#define DROP(p) do { if (p) { IUnknown_Release((IUnknown *)(p)); (p) = NULL; } } while (0)

static const wchar_t HOME[] = L"mailview://mail/m/";
static const wchar_t POLICY[] =
    L"Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n"
    L"Content-Security-Policy: default-src 'none'; img-src cid: data:; style-src 'unsafe-inline'; "
    L"form-action 'none'; base-uri 'none'; frame-ancestors 'none'; sandbox allow-popups\r\n"
    L"Referrer-Policy: no-referrer\r\nX-DNS-Prefetch-Control: off\r\n";
static const wchar_t NO_POLICY[] = L"Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n";
static const wchar_t ARGS[] =
    L"--disable-background-networking --disable-component-update --disable-domain-reliability "
    L"--disable-sync --no-pings --dns-prefetch-disable --no-first-run --disable-breakpad "
    L"--host-resolver-rules=\"MAP * ~NOTFOUND\" --proxy-server=\"http://127.0.0.1:9\" "
    L"--proxy-bypass-list=\"<-loopback>\" --webrtc-ip-handling-policy=disable_non_proxied_udp "
    L"--disable-features=msSmartScreenProtection,NetworkPrediction,Prerender2,SpareRendererForSitePerProcess,"
    L"OptimizationHints,MediaRouter,AutofillServerCommunication,NetworkTimeServiceQuerying";

/* DirectComposition as C sees it. Of two functions with one name the one that was declared last comes first. */
typedef struct Dev Dev; typedef struct Tgt Tgt; typedef struct Vis Vis;
typedef struct { void *unknown[3]; HRESULT (STDMETHODCALLTYPE *Commit)(Dev *); void *a[2];
    HRESULT (STDMETHODCALLTYPE *CreateTargetForHwnd)(Dev *, HWND, BOOL, Tgt **); HRESULT (STDMETHODCALLTYPE *CreateVisual)(Dev *, Vis **); } DevV;
typedef struct { void *unknown[3]; HRESULT (STDMETHODCALLTYPE *SetRoot)(Tgt *, Vis *); } TgtV;
typedef struct { void *unknown[3]; void *x_anim; HRESULT (STDMETHODCALLTYPE *SetOffsetX)(Vis *, float); void *y_anim;
    HRESULT (STDMETHODCALLTYPE *SetOffsetY)(Vis *, float); void *b[9];
    HRESULT (STDMETHODCALLTYPE *AddVisual)(Vis *, Vis *, BOOL, Vis *); HRESULT (STDMETHODCALLTYPE *RemoveVisual)(Vis *, Vis *); } VisV;
struct Dev { const DevV *v; }; struct Tgt { const TgtV *v; }; struct Vis { const VisV *v; };
_Static_assert(offsetof(VisV, AddVisual) == 16 * sizeof(void *), "AddVisual");
static const GUID DEV_ID = {0xC37EA93A, 0xE7AA, 0x450D, {0xB1, 0x6F, 0x97, 0x46, 0xCB, 0x04, 0x07, 0xF3}};
STDAPI DCompositionCreateDevice(IUnknown *, REFIID, void **);

typedef struct Event { struct Event *next; char text[1]; } Event;
typedef struct Part { struct Part *next; char *cid, *mime; void *data; int len; } Part;

struct mv_view {
    HWND parent;
    int layers;
    BOOL composed, menus, closed, expected, have_html;
    char choose[40]; /* the line in the browser's own menu that is taken the next time */
    ICoreWebView2Environment *env;
    ICoreWebView2Controller *controller;
    ICoreWebView2CompositionController *composition;
    ICoreWebView2 *web;
    Vis *visual;
    RECT at;
    BOOL placed;
    Event *first, *last;
    Part *pending, *parts;
    char *html;
    int html_len;
    wchar_t *shown; /* the address of what is shown */
    unsigned serial;
};

/* One device, target and root for the window, whatever the number of views. */
static Dev *device;
static Tgt *target;
static Vis *root;
static HWND rooted;

static wchar_t *wide(const char *s) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s ? s : "", -1, NULL, 0);
    wchar_t *w = malloc(n * sizeof *w);
    MultiByteToWideChar(CP_UTF8, 0, s ? s : "", -1, w, n);
    return w;
}
static char *narrow(const wchar_t *s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s ? s : L"", -1, NULL, 0, NULL, NULL);
    char *b = malloc(n);
    WideCharToMultiByte(CP_UTF8, 0, s ? s : L"", -1, b, n, NULL, NULL);
    return b;
}
static char *take(LPWSTR s) { char *b = narrow(s); CoTaskMemFree(s); return b; }

static void emit(mv_view *v, const char *kind, const char *detail) {
    size_t n = strlen(kind) + strlen(detail) + 2;
    Event *e = malloc(sizeof *e + n);
    e->next = NULL;
    snprintf(e->text, n, "%s %s", kind, detail);
    if (v->last) v->last->next = e; else v->first = e;
    v->last = e;
}
static void fault(mv_view *v, const char *what, HRESULT hr) {
    char b[160];
    snprintf(b, sizeof b, "%s 0x%08lx", what, (unsigned long)hr);
    emit(v, "error", b);
}

/* Everything that the view calls back is one of these. All of them take two values, and give a result. */
typedef HRESULT (*Did)(mv_view *, void *, void *);
typedef struct Hook { const void *vtbl; LONG refs; const IID *iid; Did did; mv_view *v; } Hook;
static HRESULT STDMETHODCALLTYPE hook_ask(Hook *h, REFIID iid, void **out) {
    if (IsEqualIID(iid, &IID_IUnknown) || IsEqualIID(iid, h->iid)) { InterlockedIncrement(&h->refs); *out = h; return S_OK; }
    *out = NULL;
    return E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE hook_add(Hook *h) { return InterlockedIncrement(&h->refs); }
static ULONG STDMETHODCALLTYPE hook_drop(Hook *h) { ULONG n = InterlockedDecrement(&h->refs); if (!n) free(h); return n; }
static HRESULT STDMETHODCALLTYPE hook_did(Hook *h, void *a, void *b) { return h->did(h->v, a, b); }
static const void *const hook_vtbl[] = {hook_ask, hook_add, hook_drop, hook_did};
static void *hook(mv_view *v, const IID *iid, Did did) {
    Hook *h = malloc(sizeof *h);
    *h = (Hook){hook_vtbl, 0, iid, did, v};
    return h;
}
#define HOOK(v, kind, did) ((ICoreWebView2##kind *)hook((v), &IID_ICoreWebView2##kind, (did)))

/* What the environment is told. Only what it must know is answered: the arguments, and our two schemes. */
typedef struct { const void *vtbl; const wchar_t *name; BOOL host; } Scheme;
static wchar_t *copied(const wchar_t *s) { size_t n = (wcslen(s) + 1) * sizeof *s; wchar_t *c = CoTaskMemAlloc(n); if (c) memcpy(c, s, n); return c; }
static HRESULT STDMETHODCALLTYPE scheme_ask(Scheme *s, REFIID iid, void **out) {
    BOOL ok = IsEqualIID(iid, &IID_IUnknown) || IsEqualIID(iid, &IID_ICoreWebView2CustomSchemeRegistration);
    *out = ok ? s : NULL;
    return ok ? S_OK : E_NOINTERFACE;
}
static ULONG STDMETHODCALLTYPE still(void *s) { (void)s; return 1; }
static HRESULT STDMETHODCALLTYPE scheme_name(Scheme *s, LPWSTR *out) { *out = copied(s->name); return S_OK; }
static HRESULT STDMETHODCALLTYPE yes(void *s, BOOL *out) { (void)s; *out = TRUE; return S_OK; }
static HRESULT STDMETHODCALLTYPE no(void *s, BOOL *out) { (void)s; *out = FALSE; return S_OK; }
static HRESULT STDMETHODCALLTYPE not_put(void *s, void *x) { (void)s; (void)x; return E_NOTIMPL; }
static HRESULT STDMETHODCALLTYPE scheme_from(Scheme *s, UINT32 *n, LPWSTR **out) {
    (void)s;
    *out = CoTaskMemAlloc(sizeof **out);
    (*out)[0] = copied(L"mailview://mail");
    *n = 1;
    return S_OK;
}
static HRESULT STDMETHODCALLTYPE scheme_not_from(void *s, UINT32 n, void *x) { (void)s; (void)n; (void)x; return E_NOTIMPL; }
static HRESULT STDMETHODCALLTYPE scheme_host(Scheme *s, BOOL *out) { *out = s->host; return S_OK; }
static const void *const scheme_vtbl[] = {scheme_ask, still, still, scheme_name, yes, not_put, scheme_from, scheme_not_from, scheme_host, not_put};
static Scheme schemes[2] = {{scheme_vtbl, L"cid", FALSE}, {scheme_vtbl, L"mailview", TRUE}};

typedef struct { const void *vtbl; } Face;
static wchar_t *all_args;
static Face options, options3, options4;
static HRESULT STDMETHODCALLTYPE opt_ask(void *s, REFIID iid, void **out) {
    (void)s;
    *out = IsEqualIID(iid, &IID_IUnknown) || IsEqualIID(iid, &IID_ICoreWebView2EnvironmentOptions) ? &options
         : IsEqualIID(iid, &IID_ICoreWebView2EnvironmentOptions3) ? &options3 : IsEqualIID(iid, &IID_ICoreWebView2EnvironmentOptions4) ? &options4 : NULL;
    return *out ? S_OK : E_NOINTERFACE;
}
static HRESULT STDMETHODCALLTYPE opt_args(void *s, LPWSTR *out) { (void)s; *out = copied(all_args); return S_OK; }
static HRESULT STDMETHODCALLTYPE opt_none(void *s, LPWSTR *out) { (void)s; *out = NULL; return S_OK; }
static HRESULT STDMETHODCALLTYPE opt_least(void *s, LPWSTR *out) { (void)s; *out = copied(L"120.0.2210.55"); return S_OK; }
static HRESULT STDMETHODCALLTYPE opt_schemes(void *s, UINT32 *n, ICoreWebView2CustomSchemeRegistration ***out) {
    (void)s;
    *out = CoTaskMemAlloc(2 * sizeof **out);
    for (int i = 0; i < 2; i++) (*out)[i] = (ICoreWebView2CustomSchemeRegistration *)&schemes[i];
    *n = 2;
    return S_OK;
}
static const void *const opt_vtbl[] = {opt_ask, still, still, opt_args, not_put, opt_none, not_put, opt_least, not_put, no, not_put};
/* Yes to "custom crash reporting" means that nothing about a crash is sent to anybody. */
static const void *const opt3_vtbl[] = {opt_ask, still, still, yes, not_put};
static const void *const opt4_vtbl[] = {opt_ask, still, still, opt_schemes, scheme_not_from};
static Face options = {opt_vtbl}, options3 = {opt3_vtbl}, options4 = {opt4_vtbl};

static void navigate(mv_view *v) {
    if (!v->web || !v->have_html) return;
    wchar_t u[64];
    swprintf(u, 64, L"%ls%u", HOME, ++v->serial);
    free(v->shown);
    v->shown = _wcsdup(u);
    v->expected = TRUE;
    HRESULT hr = ICoreWebView2_Navigate(v->web, v->shown);
    if (FAILED(hr)) fault(v, "navigate", hr);
}

static HRESULT answer(mv_view *v, ICoreWebView2WebResourceRequestedEventArgs *a, const void *body, int len, int status, const wchar_t *headers) {
    IStream *s = body ? SHCreateMemStream(body, len) : NULL;
    ICoreWebView2WebResourceResponse *r = NULL;
    HRESULT hr = ICoreWebView2Environment_CreateWebResourceResponse(v->env, s, status, status == 200 ? L"OK" : L"Blocked", headers, &r);
    if (SUCCEEDED(hr)) hr = ICoreWebView2WebResourceRequestedEventArgs_put_Response(a, r);
    DROP(r);
    DROP(s);
    return hr;
}

static HRESULT on_request(mv_view *v, void *sender, void *args) {
    (void)sender;
    ICoreWebView2WebResourceRequestedEventArgs *a = args;
    ICoreWebView2WebResourceRequest *q = NULL;
    LPWSTR u = NULL;
    ICoreWebView2WebResourceRequestedEventArgs_get_Request(a, &q);
    if (q) ICoreWebView2WebResourceRequest_get_Uri(q, &u);
    DROP(q);
    BOOL own = u && v->shown && !wcscmp(u, v->shown);
    char *uri = take(u);
    HRESULT hr = S_OK;
    if (own) {
        hr = answer(v, a, v->html, v->html_len, 200, v->layers & MV_CSP ? POLICY : NO_POLICY);
    } else {
        Part *p = NULL;
        if (!strncmp(uri, "cid:", 4)) for (p = v->parts; p && strcmp(p->cid, uri + 4); p = p->next) {}
        if (p && (!strcmp(p->mime, "image/png") || !strcmp(p->mime, "image/jpeg") || !strcmp(p->mime, "image/gif") || !strcmp(p->mime, "image/webp"))) {
            wchar_t h[128], *m = wide(p->mime);
            swprintf(h, 128, L"Content-Type: %ls\r\nX-Content-Type-Options: nosniff\r\n", m);
            free(m);
            hr = answer(v, a, p->data, p->len, 200, h);
        } else if (v->layers & MV_REQUESTS) {
            emit(v, "denied", uri);
            hr = answer(v, a, NULL, 0, 403, L"");
        }
    }
    free(uri);
    return hr;
}

static HRESULT on_navigation(mv_view *v, void *sender, void *args) {
    (void)sender;
    ICoreWebView2NavigationStartingEventArgs *a = args;
    LPWSTR u = NULL;
    ICoreWebView2NavigationStartingEventArgs_get_Uri(a, &u);
    BOOL own = v->expected && u && v->shown && !wcscmp(u, v->shown);
    char *uri = take(u);
    if (own) v->expected = FALSE;
    else if (v->layers & MV_EVENTS) {
        emit(v, "nav", uri);
        ICoreWebView2NavigationStartingEventArgs_put_Cancel(a, TRUE);
    }
    free(uri);
    return S_OK;
}
static HRESULT on_frame(mv_view *v, void *sender, void *args) {
    (void)sender;
    LPWSTR u = NULL;
    ICoreWebView2NavigationStartingEventArgs_get_Uri((ICoreWebView2NavigationStartingEventArgs *)args, &u);
    char *uri = take(u);
    emit(v, "frame", uri);
    free(uri);
    return ICoreWebView2NavigationStartingEventArgs_put_Cancel((ICoreWebView2NavigationStartingEventArgs *)args, TRUE);
}
static HRESULT on_completed(mv_view *v, void *sender, void *args) {
    (void)sender;
    BOOL ok = FALSE;
    ICoreWebView2NavigationCompletedEventArgs_get_IsSuccess((ICoreWebView2NavigationCompletedEventArgs *)args, &ok);
    emit(v, "loaded", ok ? "ok" : "failed");
    return S_OK;
}
static HRESULT on_failed(mv_view *v, void *sender, void *args) {
    (void)sender;
    COREWEBVIEW2_PROCESS_FAILED_KIND k = 0;
    char b[40];
    ICoreWebView2ProcessFailedEventArgs_get_ProcessFailedKind((ICoreWebView2ProcessFailedEventArgs *)args, &k);
    snprintf(b, sizeof b, "kind %d", (int)k);
    emit(v, "gone", b);
    return S_OK;
}
static HRESULT on_window(mv_view *v, void *sender, void *args) {
    (void)sender;
    ICoreWebView2NewWindowRequestedEventArgs *a = args;
    LPWSTR u = NULL;
    ICoreWebView2NewWindowRequestedEventArgs_get_Uri(a, &u);
    ICoreWebView2NewWindowRequestedEventArgs_put_Handled(a, TRUE);
    if (!(v->layers & MV_EVENTS)) ICoreWebView2_Navigate(v->web, u);
    char *uri = take(u);
    emit(v, "window", uri);
    free(uri);
    return S_OK;
}
static HRESULT on_permission(mv_view *v, void *sender, void *args) {
    (void)sender;
    emit(v, "permission", "asked");
    return ICoreWebView2PermissionRequestedEventArgs_put_State((ICoreWebView2PermissionRequestedEventArgs *)args, COREWEBVIEW2_PERMISSION_STATE_DENY);
}
static HRESULT on_download(mv_view *v, void *sender, void *args) {
    (void)sender;
    emit(v, "download", "asked");
    ICoreWebView2DownloadStartingEventArgs_put_Handled((ICoreWebView2DownloadStartingEventArgs *)args, TRUE);
    return ICoreWebView2DownloadStartingEventArgs_put_Cancel((ICoreWebView2DownloadStartingEventArgs *)args, TRUE);
}
static HRESULT on_external(mv_view *v, void *sender, void *args) {
    (void)sender;
    LPWSTR u = NULL;
    ICoreWebView2LaunchingExternalUriSchemeEventArgs_get_Uri((ICoreWebView2LaunchingExternalUriSchemeEventArgs *)args, &u);
    char *uri = take(u);
    emit(v, "external", uri);
    free(uri);
    return ICoreWebView2LaunchingExternalUriSchemeEventArgs_put_Cancel((ICoreWebView2LaunchingExternalUriSchemeEventArgs *)args, TRUE);
}
static HRESULT on_auth(mv_view *v, void *sender, void *args) {
    (void)sender;
    emit(v, "auth", "asked");
    return ICoreWebView2BasicAuthenticationRequestedEventArgs_put_Cancel((ICoreWebView2BasicAuthenticationRequestedEventArgs *)args, TRUE);
}
/* What the browser would have in its menu. We show none of it, and say what it was. */
static HRESULT on_menu(mv_view *v, void *sender, void *args) {
    (void)sender;
    ICoreWebView2ContextMenuRequestedEventArgs *a = args;
    ICoreWebView2ContextMenuTarget *t = NULL;
    ICoreWebView2ContextMenuItemCollection *items = NULL;
    char line[1024] = "";
    if (SUCCEEDED(ICoreWebView2ContextMenuRequestedEventArgs_get_ContextMenuTarget(a, &t)) && t) {
        COREWEBVIEW2_CONTEXT_MENU_TARGET_KIND k = 0;
        BOOL link = FALSE, source = FALSE, chosen = FALSE;
        ICoreWebView2ContextMenuTarget_get_Kind(t, &k);
        ICoreWebView2ContextMenuTarget_get_HasLinkUri(t, &link);
        ICoreWebView2ContextMenuTarget_get_HasSourceUri(t, &source);
        ICoreWebView2ContextMenuTarget_get_HasSelection(t, &chosen);
        snprintf(line, sizeof line, "kind=%d link=%d picture=%d selection=%d items:", (int)k, link, source, chosen);
        DROP(t);
    }
    if (SUCCEEDED(ICoreWebView2ContextMenuRequestedEventArgs_get_MenuItems(a, &items)) && items) {
        UINT32 n = 0;
        ICoreWebView2ContextMenuItemCollection_get_Count(items, &n);
        for (UINT32 i = 0; i < n; i++) {
            ICoreWebView2ContextMenuItem *it = NULL;
            LPWSTR name = NULL;
            if (FAILED(ICoreWebView2ContextMenuItemCollection_GetValueAtIndex(items, i, &it))) continue;
            ICoreWebView2ContextMenuItem_get_Name(it, &name);
            char *s = take(name);
            size_t used = strlen(line);
            if (*v->choose && !strcmp(s, v->choose)) {
                INT32 id = 0;
                ICoreWebView2ContextMenuItem_get_CommandId(it, &id);
                ICoreWebView2ContextMenuRequestedEventArgs_put_SelectedCommandId(a, id);
                *v->choose = 0;
            }
            if (*s && used + strlen(s) + 2 < sizeof line) snprintf(line + used, sizeof line - used, " %s", s);
            free(s);
            DROP(it);
        }
        DROP(items);
    }
    emit(v, "menu", line);
    return ICoreWebView2ContextMenuRequestedEventArgs_put_Handled(a, TRUE);
}
static HRESULT on_key(mv_view *v, void *sender, void *args) {
    (void)sender;
    UINT k = 0;
    char b[32];
    ICoreWebView2AcceleratorKeyPressedEventArgs_get_VirtualKey((ICoreWebView2AcceleratorKeyPressedEventArgs *)args, &k);
    snprintf(b, sizeof b, "0x%02x", k);
    emit(v, "accelerator", b);
    return S_OK;
}

/* Each must succeed. A view that lacks one is not used half locked. */
static HRESULT lock_settings(mv_view *v) {
    ICoreWebView2Settings *s = NULL;
    ICoreWebView2Settings9 *s9 = NULL;
    DIE_NOT(ICoreWebView2_get_Settings(v->web, &s), v, "settings");
    HRESULT hr = ASK(s, ICoreWebView2Settings9, &s9);
    DROP(s);
    DIE_NOT(hr, v, "settings9");
    HRESULT r[] = {
        ICoreWebView2Settings9_put_IsScriptEnabled(s9, FALSE), ICoreWebView2Settings9_put_IsWebMessageEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_AreHostObjectsAllowed(s9, FALSE), ICoreWebView2Settings9_put_AreDefaultScriptDialogsEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_AreDevToolsEnabled(s9, FALSE), ICoreWebView2Settings9_put_AreDefaultContextMenusEnabled(s9, v->menus),
        ICoreWebView2Settings9_put_IsStatusBarEnabled(s9, FALSE), ICoreWebView2Settings9_put_IsBuiltInErrorPageEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_IsZoomControlEnabled(s9, FALSE), ICoreWebView2Settings9_put_IsPinchZoomEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_AreBrowserAcceleratorKeysEnabled(s9, FALSE), ICoreWebView2Settings9_put_IsPasswordAutosaveEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_IsGeneralAutofillEnabled(s9, FALSE), ICoreWebView2Settings9_put_IsSwipeNavigationEnabled(s9, FALSE),
        ICoreWebView2Settings9_put_IsReputationCheckingRequired(s9, FALSE), ICoreWebView2Settings9_put_IsNonClientRegionSupportEnabled(s9, FALSE)};
    DROP(s9);
    for (size_t i = 0; i < sizeof r / sizeof *r; i++) DIE_NOT(r[i], v, "setting");
    return S_OK;
}

static HRESULT hook_events(mv_view *v) {
    EventRegistrationToken t;
    ICoreWebView2_22 *w = NULL;
    BOOL lock = v->layers & MV_EVENTS, asks = v->layers & MV_REQUESTS;
    DIE_NOT(ASK(v->web, ICoreWebView2_22, &w), v, "webview22");
    const COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS all = COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL;
    HRESULT r[] = {
        ICoreWebView2_22_AddWebResourceRequestedFilterWithRequestSourceKinds(w, asks ? L"*" : L"mailview://mail/m/*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL, all),
        asks ? S_OK : ICoreWebView2_22_AddWebResourceRequestedFilterWithRequestSourceKinds(w, L"cid:*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL, all),
        ICoreWebView2_22_add_WebResourceRequested(w, HOOK(v, WebResourceRequestedEventHandler, on_request), &t),
        ICoreWebView2_22_add_NavigationStarting(w, HOOK(v, NavigationStartingEventHandler, on_navigation), &t),
        ICoreWebView2_22_add_NavigationCompleted(w, HOOK(v, NavigationCompletedEventHandler, on_completed), &t),
        ICoreWebView2_22_add_ProcessFailed(w, HOOK(v, ProcessFailedEventHandler, on_failed), &t),
        ICoreWebView2_22_add_NewWindowRequested(w, HOOK(v, NewWindowRequestedEventHandler, on_window), &t),
        ICoreWebView2_22_add_PermissionRequested(w, HOOK(v, PermissionRequestedEventHandler, on_permission), &t),
        ICoreWebView2_22_add_DownloadStarting(w, HOOK(v, DownloadStartingEventHandler, on_download), &t),
        ICoreWebView2_22_add_LaunchingExternalUriScheme(w, HOOK(v, LaunchingExternalUriSchemeEventHandler, on_external), &t),
        ICoreWebView2_22_add_ContextMenuRequested(w, HOOK(v, ContextMenuRequestedEventHandler, on_menu), &t),
        lock ? ICoreWebView2_22_add_FrameNavigationStarting(w, HOOK(v, NavigationStartingEventHandler, on_frame), &t) : S_OK,
        lock ? ICoreWebView2_22_add_BasicAuthenticationRequested(w, HOOK(v, BasicAuthenticationRequestedEventHandler, on_auth), &t) : S_OK,
        ICoreWebView2Controller_add_AcceleratorKeyPressed(v->controller, HOOK(v, AcceleratorKeyPressedEventHandler, on_key), &t)};
    DROP(w);
    for (size_t i = 0; i < sizeof r / sizeof *r; i++) DIE_NOT(r[i], v, "event");
    return S_OK;
}

/* The picture of the view goes under what `ui` draws: a window can have one tree over its children, which `ui` has, and one under them. */
static HRESULT compose(mv_view *v) {
    if (!device || rooted != v->parent) {
        DIE_NOT(DCompositionCreateDevice(NULL, &DEV_ID, (void **)&device), v, "device");
        DIE_NOT(device->v->CreateTargetForHwnd(device, v->parent, FALSE, &target), v, "target");
        DIE_NOT(device->v->CreateVisual(device, &root), v, "root");
        DIE_NOT(target->v->SetRoot(target, root), v, "set root");
        rooted = v->parent;
    }
    DIE_NOT(device->v->CreateVisual(device, &v->visual), v, "visual");
    DIE_NOT(root->v->AddVisual(root, v->visual, TRUE, NULL), v, "add visual");
    DIE_NOT(ICoreWebView2CompositionController_put_RootVisualTarget(v->composition, (IUnknown *)v->visual), v, "visual target");
    return device->v->Commit(device);
}

static HRESULT settle(mv_view *v) {
    DIE_NOT(ICoreWebView2Controller_get_CoreWebView2(v->controller, &v->web), v, "webview");
    HRESULT hr = v->layers & MV_SETTINGS ? lock_settings(v) : S_OK;
    if (SUCCEEDED(hr)) hr = hook_events(v);
    if (SUCCEEDED(hr) && v->composed) hr = compose(v);
    if (FAILED(hr)) { DROP(v->web); return S_OK; }
    if (v->placed) wv_place(v, v->at.left, v->at.top, v->at.right - v->at.left, v->at.bottom - v->at.top);
    ICoreWebView2Controller_put_IsVisible(v->controller, TRUE);
    emit(v, "ready", "");
    navigate(v);
    return S_OK;
}
static HRESULT on_controller(mv_view *v, void *code, void *c) {
    HRESULT hr = (HRESULT)(intptr_t)code;
    if (v->closed) return S_OK;
    if (FAILED(hr)) { fault(v, "controller", hr); return S_OK; }
    if (v->composed) {
        v->composition = c;
        IUnknown_AddRef((IUnknown *)c);
        hr = ASK(c, ICoreWebView2Controller, &v->controller);
        if (FAILED(hr)) { fault(v, "controller of composition", hr); return S_OK; }
    } else {
        v->controller = c;
        IUnknown_AddRef((IUnknown *)c);
    }
    return settle(v);
}

static ICoreWebView2Environment *shared;
static HRESULT make_controller(mv_view *v) {
    ICoreWebView2Environment10 *e = NULL;
    ICoreWebView2ControllerOptions *o = NULL;
    DIE_NOT(ASK(v->env, ICoreWebView2Environment10, &e), v, "environment10");
    HRESULT hr = ICoreWebView2Environment10_CreateCoreWebView2ControllerOptions(e, &o);
    if (SUCCEEDED(hr)) hr = ICoreWebView2ControllerOptions_put_IsInPrivateModeEnabled(o, TRUE);
    if (SUCCEEDED(hr)) hr = v->composed
        ? ICoreWebView2Environment10_CreateCoreWebView2CompositionControllerWithOptions(e, v->parent, o, HOOK(v, CreateCoreWebView2CompositionControllerCompletedHandler, on_controller))
        : ICoreWebView2Environment10_CreateCoreWebView2ControllerWithOptions(e, v->parent, o, HOOK(v, CreateCoreWebView2ControllerCompletedHandler, on_controller));
    DROP(o);
    DROP(e);
    DIE_NOT(hr, v, "create controller");
    return S_OK;
}
static HRESULT on_environment(mv_view *v, void *code, void *e) {
    HRESULT hr = (HRESULT)(intptr_t)code;
    if (v->closed) return S_OK;
    if (FAILED(hr)) { fault(v, "environment", hr); return S_OK; }
    LPWSTR version = NULL;
    v->env = shared = e;
    IUnknown_AddRef((IUnknown *)e);
    ICoreWebView2Environment_get_BrowserVersionString(v->env, &version);
    char *s = take(version);
    emit(v, "version", s);
    free(s);
    make_controller(v);
    return S_OK;
}

mv_view *wv_open(void *parent, const char *folder, int layers, const char *more, int composed, int menus) {
    HRESULT hr = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    if (FAILED(hr)) return NULL;
    static const wchar_t *const names[] = {L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", L"WEBVIEW2_USER_DATA_FOLDER", L"WEBVIEW2_BROWSER_EXECUTABLE_FOLDER",
        L"WEBVIEW2_RELEASE_CHANNEL_PREFERENCE", L"WEBVIEW2_CHANNEL_SEARCH_KIND", L"WEBVIEW2_RELEASE_CHANNELS"};
    for (size_t i = 0; i < sizeof names / sizeof *names; i++) SetEnvironmentVariableW(names[i], NULL);
    mv_view *v = calloc(1, sizeof *v);
    v->parent = parent;
    v->layers = layers;
    v->composed = composed;
    v->menus = menus;
    if (shared) {
        v->env = shared;
        make_controller(v);
        return v;
    }
    wchar_t *f = wide(folder), *x = wide(more);
    all_args = calloc(wcslen(ARGS) + wcslen(x) + 2, sizeof *all_args);
    if (layers & MV_ARGS) wcscat(all_args, ARGS);
    wcscat(all_args, L" ");
    wcscat(all_args, x);
    hr = CreateCoreWebView2EnvironmentWithOptions(NULL, f, (ICoreWebView2EnvironmentOptions *)&options,
        HOOK(v, CreateCoreWebView2EnvironmentCompletedHandler, on_environment));
    free(f);
    free(x);
    if (FAILED(hr)) { free(v); return NULL; }
    return v;
}
mv_view *mv_open(void *parent, const char *folder, int layers, const char *more) {
    mv_view *v = wv_open(parent, folder, layers, more, 0, 0);
    RECT r;
    if (v && GetClientRect(parent, &r)) wv_place(v, 0, 0, r.right, r.bottom);
    return v;
}
void mv_close(mv_view *v) {
    if (!v) return;
    v->closed = TRUE; /* what is on its way finds this. A trial does not free it */
    if (v->visual && root) root->v->RemoveVisual(root, v->visual);
    if (v->controller) ICoreWebView2Controller_Close(v->controller);
    DROP(v->web);
    DROP(v->composition);
    DROP(v->controller);
}
void mv_resize(mv_view *v, int w, int h) { wv_place(v, 0, 0, w, h); }

void wv_place(mv_view *v, int x, int y, int w, int h) {
    RECT now = {x, y, x + w, y + h};
    v->at = now;
    BOOL again = !v->placed;
    v->placed = TRUE;
    if (!v->controller) { return; }
    if (!v->composed) {
        ICoreWebView2Controller_put_Bounds(v->controller, now);
        return;
    }
    /* Only a new size goes to the browser. A new place is a matter between us and the system. */
    RECT size = {0, 0, w, h}, has = {0};
    if (!again) ICoreWebView2Controller_get_Bounds(v->controller, &has);
    if (again || has.right != w || has.bottom != h) ICoreWebView2Controller_put_Bounds(v->controller, size);
    if (v->visual) {
        v->visual->v->SetOffsetX(v->visual, (float)x);
        v->visual->v->SetOffsetY(v->visual, (float)y);
    }
}
void wv_choose(mv_view *v, const char *name) { snprintf(v->choose, sizeof v->choose, "%s", name); }
void wv_commit(void) { if (device) device->v->Commit(device); }
void wv_show(mv_view *v, int on) { if (v->controller) ICoreWebView2Controller_put_IsVisible(v->controller, on); }
void wv_focus(mv_view *v) { if (v->controller) ICoreWebView2Controller_MoveFocus(v->controller, COREWEBVIEW2_MOVE_FOCUS_REASON_PROGRAMMATIC); }
void wv_thrift(mv_view *v) {
    ICoreWebView2_19 *w = NULL;
    if (v->web && SUCCEEDED(ASK(v->web, ICoreWebView2_19, &w))) { ICoreWebView2_19_put_MemoryUsageTargetLevel(w, COREWEBVIEW2_MEMORY_USAGE_TARGET_LEVEL_LOW); DROP(w); }
}
int wv_hits(mv_view *v, POINT p) { return v->composed && v->composition && PtInRect(&v->at, p); }
int wv_mouse(mv_view *v, UINT m, WPARAM w, POINT p) {
    POINT in = {p.x - v->at.left, p.y - v->at.top};
    return ICoreWebView2CompositionController_SendMouseInput(v->composition, (COREWEBVIEW2_MOUSE_EVENT_KIND)m, (COREWEBVIEW2_MOUSE_EVENT_VIRTUAL_KEYS)(w & 0xffff), 0, in);
}
HCURSOR wv_cursor(mv_view *v) { HCURSOR c = NULL; if (v->composition) ICoreWebView2CompositionController_get_Cursor(v->composition, &c); return c; }

static void drop_parts(Part *p) { while (p) { Part *n = p->next; free(p->cid); free(p->mime); free(p->data); free(p); p = n; } }
void mv_add_part(mv_view *v, const char *cid, const char *mime, const void *data, int len) {
    Part *p = malloc(sizeof *p);
    *p = (Part){v->pending, _strdup(cid), _strdup(mime), malloc(len), len};
    memcpy(p->data, data, len);
    v->pending = p;
}
void mv_show(mv_view *v, const char *html, int len) {
    free(v->html);
    v->html = malloc(len + 1);
    memcpy(v->html, html, len);
    v->html_len = len;
    v->have_html = TRUE;
    drop_parts(v->parts);
    v->parts = v->pending;
    v->pending = NULL;
    navigate(v);
}
int mv_event(mv_view *v, char *buf, int cap) {
    Event *e = v->first;
    if (!e || cap < 1) return 0;
    v->first = e->next;
    if (!v->first) v->last = NULL;
    snprintf(buf, cap, "%s", e->text);
    free(e);
    return 1;
}

static HRESULT on_value(mv_view *v, void *code, void *json) {
    char *s = FAILED((HRESULT)(intptr_t)code) ? _strdup("failed") : narrow(json);
    emit(v, "value", s);
    free(s);
    return S_OK;
}
static HRESULT on_tool(mv_view *v, void *code, void *json) { (void)json; emit(v, "click", FAILED((HRESULT)(intptr_t)code) ? "failed" : "ok"); return S_OK; }
void mv_test_eval(mv_view *v, const char *js) {
    if (!v->web) return;
    wchar_t *w = wide(js);
    ICoreWebView2_ExecuteScript(v->web, w, HOOK(v, ExecuteScriptCompletedHandler, on_value));
    free(w);
}
void wv_tool(mv_view *v, const char *name, const char *json) {
    if (!v->web) return;
    wchar_t *n = wide(name), *j = wide(json);
    ICoreWebView2_CallDevToolsProtocolMethod(v->web, n, j, HOOK(v, CallDevToolsProtocolMethodCompletedHandler, on_tool));
    free(n);
    free(j);
}
void mv_test_click(mv_view *v, int x, int y) {
    static const char *const kinds[] = {"mousePressed", "mouseReleased"};
    for (int i = 0; i < 2; i++) {
        char j[160];
        snprintf(j, sizeof j, "{\"type\":\"%s\",\"x\":%d,\"y\":%d,\"button\":\"left\",\"clickCount\":1}", kinds[i], x, y);
        wv_tool(v, "Input.dispatchMouseEvent", j);
    }
}
void mv_test_navigate(mv_view *v, const char *url) {
    if (!v->web) return;
    wchar_t *u = wide(url);
    free(v->shown);
    v->shown = u;
    v->expected = TRUE;
    ICoreWebView2_Navigate(v->web, u);
}
RECT wv_at(mv_view *v) { return v->at; }

#include "mailview.h"

#include <windows.h>
#include <shlwapi.h>
#include <wrl.h>

#include <deque>
#include <map>
#include <string>

#include "WebView2.h"
#include "WebView2EnvironmentOptions.h"

using Microsoft::WRL::Callback;
using Microsoft::WRL::ComPtr;
using Microsoft::WRL::Make;

// The address of every mail. A scheme of our own, so a mail never has a network address.
static const wchar_t kOrigin[] = L"mailview://mail/";

static const wchar_t kCsp[] =
    L"Content-Security-Policy: default-src 'none'; img-src cid: data:; style-src 'unsafe-inline'; "
    L"form-action 'none'; base-uri 'none'; frame-ancestors 'none'; sandbox allow-popups\r\n"
    L"Referrer-Policy: no-referrer\r\n"
    L"X-DNS-Prefetch-Control: off\r\n";

// Browser arguments are not a supported security boundary, so they are only the last layer.
static const wchar_t kArgs[] =
    L"--disable-background-networking --disable-component-update --disable-domain-reliability "
    L"--disable-sync --no-pings --dns-prefetch-disable --no-first-run --disable-breakpad "
    L"--host-resolver-rules=\"MAP * ~NOTFOUND\" --proxy-server=\"http://127.0.0.1:9\" "
    L"--proxy-bypass-list=\"<-loopback>\" --webrtc-ip-handling-policy=disable_non_proxied_udp "
    L"--disable-features=msSmartScreenProtection,NetworkPrediction,Prerender2,SpareRendererForSitePerProcess,"
    L"OptimizationHints,MediaRouter,AutofillServerCommunication,NetworkTimeServiceQuerying";

struct Part {
    std::string mime, data;
};

struct mv_view {
    HWND parent = nullptr;
    int layers = 0;
    int width = 0, height = 0;
    bool closed = false;
    ComPtr<ICoreWebView2Environment> env;
    ComPtr<ICoreWebView2Controller> controller;
    ComPtr<ICoreWebView2> web;
    std::deque<std::string> events;
    std::map<std::string, Part> pending, parts;
    std::string html;
    bool have_html = false;
    std::wstring url;      // address of the mail on show
    bool expected = false; // the next navigation to `url` is ours
    unsigned serial = 0;
};

static std::wstring wide(const char *s, int n = -1) {
    if (!s) return L"";
    if (n < 0) n = (int)strlen(s);
    int w = MultiByteToWideChar(CP_UTF8, 0, s, n, nullptr, 0);
    std::wstring out(w, 0);
    MultiByteToWideChar(CP_UTF8, 0, s, n, out.data(), w);
    return out;
}

static std::string narrow(LPCWSTR s) {
    if (!s) return "";
    int n = (int)wcslen(s);
    int w = WideCharToMultiByte(CP_UTF8, 0, s, n, nullptr, 0, nullptr, nullptr);
    std::string out(w, 0);
    WideCharToMultiByte(CP_UTF8, 0, s, n, out.data(), w, nullptr, nullptr);
    return out;
}

static std::string take(LPWSTR s) {
    std::string out = narrow(s);
    CoTaskMemFree(s);
    return out;
}

static void emit(mv_view *v, const char *kind, const std::string &detail = "") {
    v->events.push_back(std::string(kind) + " " + detail);
}

static bool failed(mv_view *v, HRESULT hr, const char *what) {
    if (SUCCEEDED(hr)) return false;
    char b[160];
    snprintf(b, sizeof b, "%s 0x%08lx", what, (unsigned long)hr);
    emit(v, "error", b);
    return true;
}

static void navigate(mv_view *v) {
    if (!v->web || !v->have_html) return;
    v->url = std::wstring(kOrigin) + L"m/" + std::to_wstring(++v->serial);
    v->expected = true;
    failed(v, v->web->Navigate(v->url.c_str()), "navigate");
}

static HRESULT answer(mv_view *v, ICoreWebView2WebResourceRequestedEventArgs *args, const std::string *body,
                      int status, const std::wstring &headers) {
    ComPtr<IStream> stream;
    if (body) stream.Attach(SHCreateMemStream((const BYTE *)body->data(), (UINT)body->size()));
    ComPtr<ICoreWebView2WebResourceResponse> r;
    HRESULT hr = v->env->CreateWebResourceResponse(stream.Get(), status, status == 200 ? L"OK" : L"Blocked",
                                                   headers.c_str(), &r);
    if (FAILED(hr)) return hr;
    return args->put_Response(r.Get());
}

static HRESULT on_request(mv_view *v, ICoreWebView2WebResourceRequestedEventArgs *args) {
    ComPtr<ICoreWebView2WebResourceRequest> req;
    args->get_Request(&req);
    LPWSTR raw = nullptr;
    if (req) req->get_Uri(&raw);
    std::string uri = take(raw);
    if (!uri.empty() && uri == narrow(v->url.c_str())) {
        std::wstring h = L"Content-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\n";
        if (v->layers & MV_CSP) h += kCsp;
        return answer(v, args, &v->html, 200, h);
    }
    if (uri.rfind("cid:", 0) == 0) {
        auto it = v->parts.find(uri.substr(4));
        // Bitmap types only: an SVG part is a document with its own fetches.
        if (it != v->parts.end() && (it->second.mime == "image/png" || it->second.mime == "image/jpeg" ||
                                     it->second.mime == "image/gif" || it->second.mime == "image/webp"))
            return answer(v, args, &it->second.data, 200,
                          L"Content-Type: " + wide(it->second.mime.c_str()) +
                              L"\r\nX-Content-Type-Options: nosniff\r\n");
    }
    if (!(v->layers & MV_REQUESTS)) return S_OK;
    emit(v, "denied", uri);
    return answer(v, args, nullptr, 403, L"");
}

// Each setting must succeed: a runtime that lacks one is refused, not used half locked.
static bool lock_settings(mv_view *v) {
    ComPtr<ICoreWebView2Settings> s;
    if (failed(v, v->web->get_Settings(&s), "settings")) return false;
    ComPtr<ICoreWebView2Settings3> s3;
    ComPtr<ICoreWebView2Settings4> s4;
    ComPtr<ICoreWebView2Settings6> s6;
    ComPtr<ICoreWebView2Settings8> s8;
    ComPtr<ICoreWebView2Settings9> s9;
    if (failed(v, s.As(&s3), "settings3") || failed(v, s.As(&s4), "settings4") || failed(v, s.As(&s6), "settings6") ||
        failed(v, s.As(&s8), "settings8") || failed(v, s.As(&s9), "settings9"))
        return false;
    HRESULT r[] = {s->put_IsScriptEnabled(FALSE),
                   s->put_IsWebMessageEnabled(FALSE),
                   s->put_AreHostObjectsAllowed(FALSE),
                   s->put_AreDefaultScriptDialogsEnabled(FALSE),
                   s->put_AreDevToolsEnabled(FALSE),
                   s->put_AreDefaultContextMenusEnabled(FALSE),
                   s->put_IsStatusBarEnabled(FALSE),
                   s->put_IsBuiltInErrorPageEnabled(FALSE),
                   s3->put_AreBrowserAcceleratorKeysEnabled(FALSE),
                   s4->put_IsPasswordAutosaveEnabled(FALSE),
                   s4->put_IsGeneralAutofillEnabled(FALSE),
                   s6->put_IsSwipeNavigationEnabled(FALSE),
                   s8->put_IsReputationCheckingRequired(FALSE),
                   s9->put_IsNonClientRegionSupportEnabled(FALSE)};
    for (HRESULT hr : r)
        if (failed(v, hr, "setting")) return false;
    return true;
}

static bool hook_events(mv_view *v) {
    const bool lock = v->layers & MV_EVENTS;
    EventRegistrationToken t;
    ComPtr<ICoreWebView2_4> w4;
    ComPtr<ICoreWebView2_10> w10;
    ComPtr<ICoreWebView2_18> w18;
    ComPtr<ICoreWebView2_22> w22;
    if (failed(v, v->web.As(&w4), "webview4") || failed(v, v->web.As(&w10), "webview10") ||
        failed(v, v->web.As(&w18), "webview18") || failed(v, v->web.As(&w22), "webview22"))
        return false;

    // Without MV_REQUESTS only the mail itself and cid: are answered.
    HRESULT filter = v->layers & MV_REQUESTS
                         ? w22->AddWebResourceRequestedFilterWithRequestSourceKinds(
                               L"*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL, COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL)
                         : w22->AddWebResourceRequestedFilterWithRequestSourceKinds(
                               L"mailview://mail/m/*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL,
                               COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL);
    if (failed(v, filter, "filter")) return false;
    if (!(v->layers & MV_REQUESTS))
        w22->AddWebResourceRequestedFilterWithRequestSourceKinds(L"cid:*", COREWEBVIEW2_WEB_RESOURCE_CONTEXT_ALL,
                                                                 COREWEBVIEW2_WEB_RESOURCE_REQUEST_SOURCE_KINDS_ALL);
    HRESULT hr = v->web->add_WebResourceRequested(
        Callback<ICoreWebView2WebResourceRequestedEventHandler>(
            [v](ICoreWebView2 *, ICoreWebView2WebResourceRequestedEventArgs *a) { return on_request(v, a); })
            .Get(),
        &t);
    if (failed(v, hr, "requests")) return false;

    hr = v->web->add_NavigationStarting(
        Callback<ICoreWebView2NavigationStartingEventHandler>([v, lock](ICoreWebView2 *,
                                                                        ICoreWebView2NavigationStartingEventArgs *a) {
            LPWSTR u = nullptr;
            a->get_Uri(&u);
            std::string uri = take(u);
            if (v->expected && uri == narrow(v->url.c_str())) {
                v->expected = false;
                return S_OK;
            }
            if (!lock) return S_OK;
            BOOL user = FALSE;
            a->get_IsUserInitiated(&user);
            emit(v, "nav", (user ? "user " : "auto ") + uri);
            return a->put_Cancel(TRUE);
        }).Get(),
        &t);
    if (failed(v, hr, "navigation")) return false;

    hr = v->web->add_NavigationCompleted(
        Callback<ICoreWebView2NavigationCompletedEventHandler>(
            [v](ICoreWebView2 *, ICoreWebView2NavigationCompletedEventArgs *a) {
                BOOL ok = FALSE;
                a->get_IsSuccess(&ok);
                emit(v, "loaded", ok ? "ok" : "failed");
                return S_OK;
            })
            .Get(),
        &t);
    if (failed(v, hr, "completed")) return false;

    v->web->add_ProcessFailed(Callback<ICoreWebView2ProcessFailedEventHandler>(
                                  [v](ICoreWebView2 *, ICoreWebView2ProcessFailedEventArgs *a) {
                                      COREWEBVIEW2_PROCESS_FAILED_KIND k;
                                      a->get_ProcessFailedKind(&k);
                                      emit(v, "error", "process failed " + std::to_string((int)k));
                                      return S_OK;
                                  })
                                  .Get(),
                              &t);

    hr = v->web->add_NewWindowRequested(
        Callback<ICoreWebView2NewWindowRequestedEventHandler>(
            [v, lock](ICoreWebView2 *, ICoreWebView2NewWindowRequestedEventArgs *a) {
                LPWSTR u = nullptr;
                a->get_Uri(&u);
                std::wstring uri = u ? u : L"";
                CoTaskMemFree(u);
                emit(v, "window", narrow(uri.c_str()));
                a->put_Handled(TRUE);
                // The unlocked control follows the link in the same view so no window pops up.
                if (!lock) v->web->Navigate(uri.c_str());
                return S_OK;
            })
            .Get(),
        &t);
    if (failed(v, hr, "windows")) return false;

    // Denied in the control as well: a permission prompt would wait for a person.
    hr = v->web->add_PermissionRequested(Callback<ICoreWebView2PermissionRequestedEventHandler>(
                                             [v](ICoreWebView2 *, ICoreWebView2PermissionRequestedEventArgs *a) {
                                                 COREWEBVIEW2_PERMISSION_KIND k;
                                                 a->get_PermissionKind(&k);
                                                 emit(v, "permission", std::to_string((int)k));
                                                 return a->put_State(COREWEBVIEW2_PERMISSION_STATE_DENY);
                                             })
                                             .Get(),
                                         &t);
    if (failed(v, hr, "permissions")) return false;

    // Cancelled in the control as well: the request has already been sent at this point.
    hr = w4->add_DownloadStarting(Callback<ICoreWebView2DownloadStartingEventHandler>(
                                      [v](ICoreWebView2 *, ICoreWebView2DownloadStartingEventArgs *a) {
                                          emit(v, "download");
                                          a->put_Handled(TRUE);
                                          return a->put_Cancel(TRUE);
                                      })
                                      .Get(),
                                  &t);
    if (failed(v, hr, "downloads")) return false;

    // Cancelled in the control as well: it would start another program.
    hr = w18->add_LaunchingExternalUriScheme(
        Callback<ICoreWebView2LaunchingExternalUriSchemeEventHandler>(
            [v](ICoreWebView2 *, ICoreWebView2LaunchingExternalUriSchemeEventArgs *a) {
                LPWSTR u = nullptr;
                a->get_Uri(&u);
                emit(v, "external", take(u));
                return a->put_Cancel(TRUE);
            })
            .Get(),
        &t);
    if (failed(v, hr, "external")) return false;
    if (!lock) return true;

    hr = v->web->add_FrameNavigationStarting(Callback<ICoreWebView2NavigationStartingEventHandler>(
                                                 [v](ICoreWebView2 *, ICoreWebView2NavigationStartingEventArgs *a) {
                                                     LPWSTR u = nullptr;
                                                     a->get_Uri(&u);
                                                     emit(v, "frame", take(u));
                                                     return a->put_Cancel(TRUE);
                                                 })
                                                 .Get(),
                                             &t);
    if (failed(v, hr, "frames")) return false;
    hr = w10->add_BasicAuthenticationRequested(
        Callback<ICoreWebView2BasicAuthenticationRequestedEventHandler>(
            [v](ICoreWebView2 *, ICoreWebView2BasicAuthenticationRequestedEventArgs *a) {
                emit(v, "auth");
                return a->put_Cancel(TRUE);
            })
            .Get(),
        &t);
    return !failed(v, hr, "auth");
}

static HRESULT on_controller(mv_view *v, HRESULT hr, ICoreWebView2Controller *c) {
    if (v->closed) {
        if (c) c->Close();
        delete v;
        return S_OK;
    }
    if (failed(v, hr, "controller")) return S_OK;
    v->controller = c;
    if (failed(v, c->get_CoreWebView2(&v->web), "webview")) return S_OK;
    if (((v->layers & MV_SETTINGS) && !lock_settings(v)) || !hook_events(v)) {
        v->web.Reset(); // nothing is ever shown in a view that is not fully locked
        return S_OK;
    }
    mv_resize(v, v->width, v->height);
    c->put_IsVisible(TRUE);
    emit(v, "ready");
    navigate(v);
    return S_OK;
}

static HRESULT on_environment(mv_view *v, HRESULT hr, ICoreWebView2Environment *e) {
    if (v->closed) {
        delete v;
        return S_OK;
    }
    if (failed(v, hr, "environment")) return S_OK;
    v->env = e;
    LPWSTR version = nullptr;
    if (SUCCEEDED(e->get_BrowserVersionString(&version))) emit(v, "version", take(version));
    ComPtr<ICoreWebView2Environment10> e10;
    ComPtr<ICoreWebView2ControllerOptions> o;
    if (failed(v, v->env.As(&e10), "environment10") ||
        failed(v, e10->CreateCoreWebView2ControllerOptions(&o), "controller options") ||
        failed(v, o->put_IsInPrivateModeEnabled(TRUE), "in-private"))
        return S_OK;
    failed(v,
           e10->CreateCoreWebView2ControllerWithOptions(
               v->parent, o.Get(),
               Callback<ICoreWebView2CreateCoreWebView2ControllerCompletedHandler>(
                   [v](HRESULT hr, ICoreWebView2Controller *c) { return on_controller(v, hr, c); })
                   .Get()),
           "create controller");
    return S_OK;
}

extern "C" mv_view *mv_open(void *parent, const char *folder, int layers, const char *extra_args) {
    if (FAILED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED))) return nullptr;
    // The loader lets these override what the host asks for.
    for (LPCWSTR name : {L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", L"WEBVIEW2_USER_DATA_FOLDER",
                         L"WEBVIEW2_BROWSER_EXECUTABLE_FOLDER", L"WEBVIEW2_RELEASE_CHANNEL_PREFERENCE",
                         L"WEBVIEW2_CHANNEL_SEARCH_KIND", L"WEBVIEW2_RELEASE_CHANNELS"})
        SetEnvironmentVariableW(name, nullptr);

    mv_view *v = new mv_view;
    v->parent = (HWND)parent;
    v->layers = layers;
    RECT rc = {};
    GetClientRect(v->parent, &rc);
    v->width = rc.right;
    v->height = rc.bottom;

    auto options = Make<CoreWebView2EnvironmentOptions>();
    std::wstring args = layers & MV_ARGS ? kArgs : L"";
    if (extra_args) args += L" " + wide(extra_args);
    options->put_AdditionalBrowserArguments(args.c_str());
    options->put_AllowSingleSignOnUsingOSPrimaryAccount(FALSE);
    ComPtr<ICoreWebView2EnvironmentOptions3> o3;
    ComPtr<ICoreWebView2EnvironmentOptions4> o4;
    if (SUCCEEDED(options.As(&o3))) o3->put_IsCustomCrashReportingEnabled(TRUE); // no crash upload
    // cid: becomes a real scheme, so the mail's own cid: addresses work unchanged.
    auto cid = Make<CoreWebView2CustomSchemeRegistration>(L"cid");
    const wchar_t *origins[] = {L"mailview://mail"};
    cid->put_TreatAsSecure(TRUE);
    cid->SetAllowedOrigins(1, origins);
    auto mail = Make<CoreWebView2CustomSchemeRegistration>(L"mailview");
    mail->put_TreatAsSecure(TRUE);
    mail->put_HasAuthorityComponent(TRUE);
    ICoreWebView2CustomSchemeRegistration *schemes[] = {cid.Get(), mail.Get()};
    HRESULT hr = options.As(&o4);
    if (SUCCEEDED(hr)) hr = o4->SetCustomSchemeRegistrations(2, schemes);
    if (SUCCEEDED(hr))
        hr = CreateCoreWebView2EnvironmentWithOptions(
            nullptr, wide(folder).c_str(), options.Get(),
            Callback<ICoreWebView2CreateCoreWebView2EnvironmentCompletedHandler>(
                [v](HRESULT hr, ICoreWebView2Environment *e) { return on_environment(v, hr, e); })
                .Get());
    if (FAILED(hr)) {
        delete v;
        return nullptr;
    }
    return v;
}

extern "C" void mv_close(mv_view *v) {
    if (!v) return;
    if (!v->controller) { // still starting: the completion handler cleans up
        v->closed = true;
        return;
    }
    v->controller->Close();
    delete v;
}

extern "C" void mv_resize(mv_view *v, int width, int height) {
    v->width = width;
    v->height = height;
    if (v->controller) v->controller->put_Bounds(RECT{0, 0, width, height});
}

extern "C" void mv_add_part(mv_view *v, const char *cid, const char *mime, const void *data, int len) {
    v->pending[cid] = Part{mime, std::string((const char *)data, len)};
}

extern "C" void mv_show(mv_view *v, const char *html, int len) {
    v->html.assign(html, len);
    v->have_html = true;
    v->parts = std::move(v->pending);
    v->pending.clear();
    navigate(v);
}

extern "C" int mv_event(mv_view *v, char *buf, int cap) {
    if (v->events.empty() || cap < 1) return 0;
    std::string &e = v->events.front();
    size_t n = e.size() < (size_t)cap - 1 ? e.size() : (size_t)cap - 1;
    memcpy(buf, e.data(), n);
    buf[n] = 0;
    v->events.pop_front();
    return 1;
}

extern "C" void mv_test_eval(mv_view *v, const char *js) {
    if (!v->web) return;
    v->web->ExecuteScript(wide(js).c_str(), Callback<ICoreWebView2ExecuteScriptCompletedHandler>(
                                                [v](HRESULT hr, LPCWSTR json) {
                                                    emit(v, "value", FAILED(hr) ? "failed" : narrow(json));
                                                    return S_OK;
                                                })
                                                .Get());
}

extern "C" void mv_test_click(mv_view *v, int x, int y) {
    if (!v->web) return;
    for (const wchar_t *type : {L"mousePressed", L"mouseReleased"}) {
        wchar_t j[160];
        swprintf(j, 160, L"{\"type\":\"%ls\",\"x\":%d,\"y\":%d,\"button\":\"left\",\"clickCount\":1}", type, x, y);
        v->web->CallDevToolsProtocolMethod(L"Input.dispatchMouseEvent", j,
                                           Callback<ICoreWebView2CallDevToolsProtocolMethodCompletedHandler>(
                                               [v](HRESULT hr, LPCWSTR) {
                                                   emit(v, "click", FAILED(hr) ? "failed" : "ok");
                                                   return S_OK;
                                               })
                                               .Get());
    }
}

extern "C" void mv_test_navigate(mv_view *v, const char *url) {
    if (!v->web) return;
    v->url = wide(url);
    v->expected = true;
    failed(v, v->web->Navigate(v->url.c_str()), "navigate");
}

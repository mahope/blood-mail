#define COBJMACROS
#include "tray_win.h"
#include <roapi.h>
#include <winstring.h>
#include <windows.data.xml.dom.h>
#include <windows.ui.notifications.h>
#include <string.h>

/* Messages with buttons. Windows takes them only from a program that it knows, by a package or by a shortcut in the Start menu with the same name.
   What is pressed is heard while this program runs. When it ends, its messages are taken away, because then nobody would hear a button. */

typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotificationManagerStatics Manager;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotificationManagerStatics2 Manager2;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotificationHistory History;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotifier Notifier;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotificationFactory Factory;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastNotification Toast;
typedef __x_ABI_CWindows_CUI_CNotifications_CIToastActivatedEventArgs Pressed;
typedef __x_ABI_CWindows_CData_CXml_CDom_CIXmlDocument Document;
typedef __x_ABI_CWindows_CData_CXml_CDom_CIXmlDocumentIO DocumentIO;
typedef __FITypedEventHandler_2_Windows__CUI__CNotifications__CToastNotification_IInspectable Handler;
typedef __FITypedEventHandler_2_Windows__CUI__CNotifications__CToastNotification_IInspectableVtbl HandlerTable;

/* The headers only name these in C. */
static const IID MANAGER = { 0x50ac103f, 0xd235, 0x4598, { 0xbb, 0xef, 0x98, 0xfe, 0x4d, 0x1a, 0x3a, 0xd4 } };
static const IID MANAGER_2 = { 0x7ab93c52, 0x0e48, 0x4750, { 0xba, 0x9d, 0x1a, 0x41, 0x13, 0x98, 0x18, 0x47 } };
static const IID FACTORY = { 0x04124b20, 0x82c6, 0x4229, { 0xb1, 0x09, 0xfd, 0x9e, 0xd4, 0x66, 0x2b, 0x53 } };
static const IID DOCUMENT = { 0xf7f3a506, 0x1e87, 0x42d6, { 0xbc, 0xfb, 0xb8, 0xc8, 0x09, 0xfa, 0x54, 0x94 } };
static const IID DOCUMENT_IO = { 0x6cd0e74e, 0xee65, 0x4489, { 0x9e, 0xbf, 0xca, 0x43, 0xe8, 0x7b, 0xa6, 0x37 } };
static const IID PRESSED = { 0xe3bf92f3, 0xc197, 0x436f, { 0x82, 0x65, 0x06, 0x25, 0x82, 0x4f, 0x8d, 0xac } };
static const IID HANDLER = { 0xab54de2d, 0x97d9, 0x5528, { 0xb6, 0xad, 0x10, 0x5a, 0xfe, 0x15, 0x65, 0x30 } };
static const IID UNKNOWN = { 0x00000000, 0x0000, 0x0000, { 0xc0, 0, 0, 0, 0, 0, 0, 0x46 } };
/* It may be called from any thread. */
static const IID AGILE = { 0x94ea2b94, 0xe9cc, 0x49e0, { 0xc0, 0xff, 0xee, 0x64, 0xca, 0x8f, 0x5b, 0x90 } };

/* What was pressed and is not taken yet. */
#define MOST_PRESSED 16
#define LONGEST 64
static SRWLOCK lock = SRWLOCK_INIT;
static char pressed[MOST_PRESSED][LONGEST];
static int count;

static void took(const wchar_t *text, UINT32 length) {
    /* It is a word and a number that this program wrote itself. */
    if (length == 0 || length >= LONGEST) { return; }
    AcquireSRWLockExclusive(&lock);
    BOOL room = count < MOST_PRESSED;
    if (room) {
        for (UINT32 i = 0; i < length; i++) { pressed[count][i] = text[i] > 0 && text[i] < 128 ? (char)text[i] : '?'; }
        pressed[count][length] = 0;
        count++;
    }
    ReleaseSRWLockExclusive(&lock);
    if (room) { tray_ask(TRAY_BUTTON | (wcsncmp(text, L"open", 4) == 0 ? TRAY_OPEN : 0)); }
}

int64_t mail_tray_pressed(uint8_t *out, size_t room) {
    int64_t n = 0;
    AcquireSRWLockExclusive(&lock);
    if (count > 0) {
        size_t length = strlen(pressed[0]);
        if (length <= room) {
            memcpy(out, pressed[0], length);
            n = (int64_t)length;
        }
        count--;
        memmove(pressed[0], pressed[1], (size_t)count * LONGEST);
    }
    ReleaseSRWLockExclusive(&lock);
    return n;
}

static HRESULT STDMETHODCALLTYPE query(Handler *me, REFIID id, void **out) {
    if (IsEqualIID(id, &UNKNOWN) || IsEqualIID(id, &AGILE) || IsEqualIID(id, &HANDLER)) {
        *out = me;
        return S_OK;
    }
    *out = NULL;
    return E_NOINTERFACE;
}
/* There is one, and it is there as long as the program. */
static ULONG STDMETHODCALLTYPE hold(Handler *me) { (void)me; return 2; }
static ULONG STDMETHODCALLTYPE let_go(Handler *me) { (void)me; return 1; }
static HRESULT STDMETHODCALLTYPE hears(Handler *me, Toast *toast, IInspectable *given) {
    (void)me; (void)toast;
    Pressed *p = NULL;
    HSTRING words = NULL;
    if (given == NULL || FAILED(given->lpVtbl->QueryInterface(given, &PRESSED, (void **)&p))) { return S_OK; }
    if (SUCCEEDED(p->lpVtbl->get_Arguments(p, &words))) {
        UINT32 length = 0;
        const wchar_t *text = WindowsGetStringRawBuffer(words, &length);
        took(text, length);
        WindowsDeleteString(words);
    }
    p->lpVtbl->Release(p);
    return S_OK;
}
static HandlerTable table = { query, hold, let_go, hears };
static Handler handler = { &table };

static HRESULT factory(const wchar_t *name, REFIID id, void **out) {
    HSTRING_HEADER h;
    HSTRING s;
    *out = NULL;
    HRESULT r = WindowsCreateStringReference(name, (UINT32)wcslen(name), &h, &s);
    return FAILED(r) ? r : RoGetActivationFactory(s, id, out);
}

static Document *read_xml(const wchar_t *xml) {
    HSTRING_HEADER h, g;
    HSTRING name, text;
    IInspectable *made = NULL;
    DocumentIO *io = NULL;
    Document *d = NULL;
    const wchar_t *kind = RuntimeClass_Windows_Data_Xml_Dom_XmlDocument;
    if (FAILED(WindowsCreateStringReference(kind, (UINT32)wcslen(kind), &h, &name)) || FAILED(WindowsCreateStringReference(xml, (UINT32)wcslen(xml), &g, &text))) { return NULL; }
    if (FAILED(RoActivateInstance(name, &made))) { return NULL; }
    if (SUCCEEDED(made->lpVtbl->QueryInterface(made, &DOCUMENT_IO, (void **)&io))) {
        if (SUCCEEDED(io->lpVtbl->LoadXml(io, text)) && FAILED(made->lpVtbl->QueryInterface(made, &DOCUMENT, (void **)&d))) { d = NULL; }
        io->lpVtbl->Release(io);
    }
    made->lpVtbl->Release(made);
    return d;
}

BOOL tray_show_toast(const wchar_t *xml) {
    if (xml[0] == 0 || tray_known() == KNOWN_NOT) { return FALSE; }
    Manager *m = NULL;
    Notifier *n = NULL;
    Factory *f = NULL;
    Toast *t = NULL;
    BOOL shown = FALSE;
    Document *d = read_xml(xml);
    if (d == NULL) { return FALSE; }
    if (SUCCEEDED(factory(RuntimeClass_Windows_UI_Notifications_ToastNotificationManager, &MANAGER, (void **)&m)) &&
        SUCCEEDED(factory(RuntimeClass_Windows_UI_Notifications_ToastNotification, &FACTORY, (void **)&f))) {
        HRESULT r;
        if (tray_known() == KNOWN_PACKAGE) { r = m->lpVtbl->CreateToastNotifier(m, &n); } else {
            HSTRING_HEADER h;
            HSTRING id;
            r = WindowsCreateStringReference(tray_identity(), (UINT32)wcslen(tray_identity()), &h, &id);
            if (SUCCEEDED(r)) { r = m->lpVtbl->CreateToastNotifierWithId(m, id, &n); }
        }
        if (SUCCEEDED(r) && SUCCEEDED(f->lpVtbl->CreateToastNotification(f, d, &t))) {
            EventRegistrationToken token;
            /* When the owner has turned messages off for this program, Windows takes it and shows nothing. An icon must not say it instead. */
            shown = SUCCEEDED(t->lpVtbl->add_Activated(t, &handler, &token)) && SUCCEEDED(n->lpVtbl->Show(n, t));
        }
    }
    if (t != NULL) { t->lpVtbl->Release(t); }
    if (n != NULL) { n->lpVtbl->Release(n); }
    if (f != NULL) { f->lpVtbl->Release(f); }
    if (m != NULL) { m->lpVtbl->Release(m); }
    d->lpVtbl->Release(d);
    return shown;
}

void tray_clear_toasts(void) {
    if (tray_known() == KNOWN_NOT) { return; }
    Manager2 *m = NULL;
    History *all = NULL;
    if (FAILED(factory(RuntimeClass_Windows_UI_Notifications_ToastNotificationManager, &MANAGER_2, (void **)&m))) { return; }
    if (SUCCEEDED(m->lpVtbl->get_History(m, &all))) {
        if (tray_known() == KNOWN_PACKAGE) { all->lpVtbl->Clear(all); } else {
            HSTRING_HEADER h;
            HSTRING id;
            if (SUCCEEDED(WindowsCreateStringReference(tray_identity(), (UINT32)wcslen(tray_identity()), &h, &id))) { all->lpVtbl->ClearWithId(all, id); }
        }
        all->lpVtbl->Release(all);
    }
    m->lpVtbl->Release(m);
}

/* A locked-down WebView2 that shows one HTML mail from memory.
 *
 * Plain C, no callbacks and no structs, so it can be called through a simple FFI.
 * Every call must come from the thread that called mv_open, and that thread must run a
 * Windows message loop. All text is UTF-8.
 */
#ifndef MAILVIEW_H
#define MAILVIEW_H
#ifdef __cplusplus
extern "C" {
#endif

typedef struct mv_view mv_view;

/* Protection layers. A product uses MV_ALL. The others exist so the test can switch them off. */
enum {
    MV_SETTINGS = 1,  /* scripts, dev tools, web messages, host objects, autofill, ... off */
    MV_REQUESTS = 2,  /* every request is answered here; unknown ones get an empty 403 */
    MV_CSP = 4,       /* Content-Security-Policy header with sandbox */
    MV_EVENTS = 8,    /* navigation, windows, downloads, permissions, external links cancelled */
    MV_ARGS = 16,     /* browser arguments: no DNS, dead proxy, no background networking */
    MV_ALL = 31
};

/* Starts creating a view in `parent` (an HWND). `folder` is a private user-data folder.
 * `extra_args` is added to the browser arguments and may be NULL.
 * Returns NULL on immediate failure. Later failures arrive as an "error" event. */
mv_view *mv_open(void *parent, const char *folder, int layers, const char *extra_args);
void mv_close(mv_view *v);
void mv_resize(mv_view *v, int width, int height);

/* Inline parts of the next mail, shown for src="cid:ID". Cleared by mv_show. */
void mv_add_part(mv_view *v, const char *cid, const char *mime, const void *data, int len);
/* Shows a mail. May be called before the view is ready; it is then shown as soon as it is. */
void mv_show(mv_view *v, const char *html, int len);

/* Copies the next event into `buf` and returns 1, or returns 0 when there is none.
 * Format "kind detail": ready, loaded, denied, nav, frame, window, permission, download,
 * external, auth, error, value, click. */
int mv_event(mv_view *v, char *buf, int cap);

/* For the test only. */
void mv_test_eval(mv_view *v, const char *js); /* host script; answer arrives as "value" */
void mv_test_click(mv_view *v, int x, int y);  /* a real, trusted mouse click */
void mv_test_navigate(mv_view *v, const char *url);

#ifdef __cplusplus
}
#endif
#endif

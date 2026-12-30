/* What the trial needs beside spikes/html/mailview.h. */
#ifndef TRY_VIEW_H
#define TRY_VIEW_H
#include <windows.h>
#include "../../spikes/html/mailview.h"
mv_view *wv_open(void *parent, const char *folder, int layers, const char *more, int composed, int menus);
void wv_place(mv_view *v, int x, int y, int w, int h); /* in dots of the window */
void wv_choose(mv_view *v, const char *name); /* a line in the browser's own menu, for the next one that is asked for */
void wv_commit(void);
void wv_show(mv_view *v, int on);
void wv_focus(mv_view *v);
void wv_thrift(mv_view *v);
int wv_hits(mv_view *v, POINT p);
int wv_mouse(mv_view *v, UINT message, WPARAM w, POINT p);
HCURSOR wv_cursor(mv_view *v);
void wv_tool(mv_view *v, const char *name, const char *json); /* for the test only */
RECT wv_at(mv_view *v);
#endif

package io.github.mahope.bloodmail;

import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.os.Bundle;

/** Asks what others can read on the home screen, before the inbox is put there, and again when the owner wants to change it. Without an answer it is not put there. */
public final class WidgetChoice extends Activity {
    @Override protected void onCreate(Bundle kept) {
        super.onCreate(kept);
        int id = getIntent().getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID);
        Intent answer = new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, id);
        setResult(RESULT_CANCELED, answer);
        if (!Widget.isOurs(this, id)) {
            finish();
            return;
        }
        // The order is that of the numbers in `Widget`. What shows the least is first.
        String[] all = {getString(R.string.shows_count), getString(R.string.shows_who), getString(R.string.shows_all)};
        new AlertDialog.Builder(this).setTitle(R.string.shows_what).setItems(all, (d, which) -> {
            Widget.choose(this, id, which);
            setResult(RESULT_OK, answer);
            Widget.refresh(getApplicationContext(), () -> {});
        }).setNegativeButton(R.string.not_now, null).setOnDismissListener(d -> finish()).show();
    }
}

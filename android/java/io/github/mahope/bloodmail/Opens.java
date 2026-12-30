package io.github.mahope.bloodmail;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/** A press on a mail on the home screen. It shows nothing itself: the app opens the mail. It is closed to other apps, so none of them can choose what the app shows. */
public final class Opens extends Activity {
    @Override protected void onCreate(Bundle kept) {
        super.onCreate(kept);
        Bridge.pressed("open " + getIntent().getLongExtra(Widget.MESSAGE, 0));
        startActivity(new Intent(this, MailActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        finish();
    }
}

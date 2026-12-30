// Between the library and `Bridge.java`: bytes in, bytes out, and nothing decided here.
#include <android/log.h>
#include <jni.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include "AndroidApp.h"

int32_t blood_android_register_view(uint64_t java_vm);
uint64_t mail_widget(const uint8_t *folder, size_t folder_len, uint32_t shows, uint8_t *out, size_t room);
int64_t mail_archive(const uint8_t *folder, size_t folder_len, int64_t message, int64_t seal);
bool mail_begin(void);
void mail_work(const uint8_t *folder, size_t len);
bool mail_wait(void);
void mail_carry(void);
uint64_t mail_tidings(const uint8_t *folder, size_t folder_len, const uint8_t *kept, size_t kept_len, uint32_t how, uint8_t *out, size_t room);
// As in own/own.h.
void mail_own_use_store(int64_t (*store)(int32_t what, const uint8_t *in, size_t length, uint8_t *out, size_t room));

static JavaVM *g_vm;
static jclass g_bridge;
static jmethodID g_order;
static jclass g_keys;
static jmethodID g_through;
static _Atomic uint64_t g_kept[4];
static _Atomic uint64_t g_turn;

void mail_keep(uint32_t at, uint64_t handle) { if (at < 4) atomic_store(&g_kept[at], handle); }
uint64_t mail_kept(uint32_t at) { return at < 4 ? atomic_load(&g_kept[at]) : 0; }

uint64_t mail_turn(void) { return atomic_fetch_add(&g_turn, 1) + 1; }
uint64_t mail_newest(void) { return atomic_load(&g_turn); }

// The app asks Android for something. This is on the thread that draws, which is one of Java's.
void mail_order(uint32_t what, const uint8_t *data, size_t len) {
    JNIEnv *env = NULL;
    if (!g_vm || (*g_vm)->GetEnv(g_vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return;
    jbyteArray b = (*env)->NewByteArray(env, (jsize)len);
    if (!b) { (*env)->ExceptionClear(env); return; }
    if (len) (*env)->SetByteArrayRegion(env, b, 0, (jsize)len, (const jbyte *)data);
    (*env)->CallStaticVoidMethod(env, g_bridge, g_order, (jint)what, b);
    if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
    (*env)->DeleteLocalRef(env, b);
}

// To the key store and back. A thread of the library is not one of Java's until it says so.
static int64_t through(int32_t what, const uint8_t *in, size_t length, uint8_t *out, size_t room) {
    JNIEnv *env = NULL;
    if (!g_vm || length == 0 || length > 65536) return -1;
    jint is = (*g_vm)->GetEnv(g_vm, (void **)&env, JNI_VERSION_1_6);
    if (is != JNI_OK && (is != JNI_EDETACHED || (*g_vm)->AttachCurrentThread(g_vm, &env, NULL) != JNI_OK)) return -1;
    int64_t n = -1;
    jbyteArray got = NULL, b = (*env)->NewByteArray(env, (jsize)length);
    if (b) {
        (*env)->SetByteArrayRegion(env, b, 0, (jsize)length, (const jbyte *)in);
        got = (jbyteArray)(*env)->CallStaticObjectMethod(env, g_keys, g_through, (jint)what, b);
    }
    if ((*env)->ExceptionCheck(env)) (*env)->ExceptionClear(env);
    else if (got) {
        jsize many = (*env)->GetArrayLength(env, got);
        if (many > 0 && (size_t)many <= room) {
            (*env)->GetByteArrayRegion(env, got, 0, many, (jbyte *)out);
            n = many;
        }
        // What was opened does not stay in Java's memory until that is tidied.
        jbyte *all = (what & 1) ? (*env)->GetPrimitiveArrayCritical(env, got, NULL) : NULL;
        if (all) {
            for (jsize i = 0; i < many; i++) ((volatile jbyte *)all)[i] = 0;
            (*env)->ReleasePrimitiveArrayCritical(env, got, all, 0);
        }
    }
    if (got) (*env)->DeleteLocalRef(env, got);
    if (b) (*env)->DeleteLocalRef(env, b);
    if (is == JNI_EDETACHED) (*g_vm)->DetachCurrentThread(g_vm);
    return n;
}

// Only the number: a message could hold words from a mail.
static bool stopped(const char *where) {
    int code = (int)blood_last_trap_code();
    if (code) __android_log_print(ANDROID_LOG_ERROR, "mail", "%s stopped with %d", where, code);
    return code != 0;
}

static jboolean begin(JNIEnv *env, jclass cls) {
    (void)env; (void)cls;
    bool ok = mail_begin();
    return ok && !stopped("begin");
}

static void work(JNIEnv *env, jclass cls, jbyteArray folder) {
    (void)cls;
    uint8_t path[1024];
    jsize n = (*env)->GetArrayLength(env, folder);
    if (n <= 0 || (size_t)n > sizeof path) return;
    (*env)->GetByteArrayRegion(env, folder, 0, n, (jbyte *)path);
    mail_work(path, (size_t)n);
    if (!stopped("work")) __android_log_print(ANDROID_LOG_WARN, "mail", "work came to its end");
}

static jboolean wait_for_news(JNIEnv *env, jclass cls) {
    (void)env; (void)cls;
    bool news = mail_wait();
    return news && !stopped("wait");
}

static void carry(JNIEnv *env, jclass cls) {
    (void)env; (void)cls;
    mail_carry();
    stopped("carry");
}

// Nothing when it is not known. The mark and a few names are far smaller than the room for them.
static jbyteArray tidings(JNIEnv *env, jclass cls, jbyteArray folder, jbyteArray kept, jint how) {
    (void)cls;
    enum { ROOM = 256 << 10, PATH = 1024 };
    jsize f = (*env)->GetArrayLength(env, folder), k = (*env)->GetArrayLength(env, kept);
    if (f <= 0 || f > PATH || k > ROOM) return NULL;
    uint8_t *all = malloc(PATH + 2 * (size_t)ROOM);
    if (!all) return NULL;
    uint8_t *mark = all + PATH, *out = mark + ROOM;
    (*env)->GetByteArrayRegion(env, folder, 0, f, (jbyte *)all);
    (*env)->GetByteArrayRegion(env, kept, 0, k, (jbyte *)mark);
    uint64_t n = mail_tidings(all, (size_t)f, mark, (size_t)k, (uint32_t)how, out, ROOM);
    jbyteArray said = NULL;
    if (!stopped("tidings") && n > 0 && n <= ROOM && (said = (*env)->NewByteArray(env, (jsize)n))) (*env)->SetByteArrayRegion(env, said, 0, (jsize)n, (const jbyte *)out);
    free(all);
    return said;
}

enum { MOST_PATH = 1024 };

// How long the path is, or 0.
static size_t path_in(JNIEnv *env, jbyteArray folder, uint8_t path[MOST_PATH]) {
    jsize n = (*env)->GetArrayLength(env, folder);
    if (n <= 0 || n > MOST_PATH) return 0;
    (*env)->GetByteArrayRegion(env, folder, 0, n, (jbyte *)path);
    return (size_t)n;
}

// Nothing when it is not known. Eight lines of what is cut to a line are far smaller than the room for them.
static jbyteArray widget(JNIEnv *env, jclass cls, jbyteArray folder, jint shows) {
    (void)cls;
    uint8_t path[MOST_PATH], out[16 << 10];
    size_t f = path_in(env, folder, path);
    if (!f) return NULL;
    uint64_t n = mail_widget(path, f, (uint32_t)shows, out, sizeof out);
    jbyteArray said = NULL;
    if (!stopped("widget") && n > 0 && n <= sizeof out && (said = (*env)->NewByteArray(env, (jsize)n))) (*env)->SetByteArrayRegion(env, said, 0, (jsize)n, (const jbyte *)out);
    return said;
}

static jlong archive(JNIEnv *env, jclass cls, jbyteArray folder, jlong message, jlong seal) {
    (void)cls;
    uint8_t path[MOST_PATH];
    size_t f = path_in(env, folder, path);
    if (!f) return 0;
    int64_t undo = mail_archive(path, f, message, seal);
    return stopped("archive") ? 0 : undo;
}

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    (void)reserved;
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
    jclass cls = (*env)->FindClass(env, "io/github/mahope/bloodmail/Bridge");
    if (!cls) return JNI_ERR;
    const JNINativeMethod m[] = {{"begin", "()Z", begin}, {"work", "([B)V", work}, {"waitForNews", "()Z", wait_for_news}, {"carry", "()V", carry}, {"tidings", "([B[BI)[B", tidings}, {"widget", "([BI)[B", widget}, {"archive", "([BJJ)J", archive}};
    if ((*env)->RegisterNatives(env, cls, m, sizeof m / sizeof m[0]) != JNI_OK) return JNI_ERR;
    g_order = (*env)->GetStaticMethodID(env, cls, "order", "(I[B)V");
    g_bridge = (*env)->NewGlobalRef(env, cls);
    jclass keys = (*env)->FindClass(env, "io/github/mahope/bloodmail/Keys");
    if (!g_order || !g_bridge || !keys) return JNI_ERR;
    g_through = (*env)->GetStaticMethodID(env, keys, "through", "(I[B)[B");
    g_keys = (*env)->NewGlobalRef(env, keys);
    if (!g_through || !g_keys) return JNI_ERR;
    g_vm = vm;
    // Before anything looks for a password.
    mail_own_use_store(through);
    return blood_android_register_view((uint64_t)(uintptr_t)vm);
}

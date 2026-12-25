// Between the library and `Bridge.java`: bytes in, bytes out, and nothing decided here.
#include <android/log.h>
#include <jni.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include "AndroidApp.h"

int32_t blood_android_register_view(uint64_t java_vm);
bool mail_begin(void);
void mail_work(const uint8_t *folder, size_t len);
bool mail_wait(void);
void mail_carry(void);

static JavaVM *g_vm;
static jclass g_bridge;
static jmethodID g_order;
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

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *reserved) {
    (void)reserved;
    JNIEnv *env = NULL;
    if ((*vm)->GetEnv(vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
    jclass cls = (*env)->FindClass(env, "io/github/mahope/bloodmail/Bridge");
    if (!cls) return JNI_ERR;
    const JNINativeMethod m[] = {{"begin", "()Z", begin}, {"work", "([B)V", work}, {"waitForNews", "()Z", wait_for_news}, {"carry", "()V", carry}};
    if ((*env)->RegisterNatives(env, cls, m, 4) != JNI_OK) return JNI_ERR;
    g_order = (*env)->GetStaticMethodID(env, cls, "order", "(I[B)V");
    g_bridge = (*env)->NewGlobalRef(env, cls);
    if (!g_order || !g_bridge) return JNI_ERR;
    g_vm = vm;
    return blood_android_register_view((uint64_t)(uintptr_t)vm);
}

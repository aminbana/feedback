/*
 * fbsandbox: run one untrusted program under resource limits, without root.
 *
 *   fbsandbox [options] -- PROGRAM [ARGS...]
 *     --cpu-ms N       CPU time to measure against (RLIMIT_CPU kills at ceil(N/1000)+1 s)
 *     --wall-ms N      wall-clock limit (process group is SIGKILLed when exceeded)
 *     --as-mb N        RLIMIT_AS (address space); 0 = unlimited
 *     --stack-mb N     RLIMIT_STACK; 0 = unchanged
 *     --fsize-mb N     RLIMIT_FSIZE (max size of any written file, incl. stdout); 0 = unlimited
 *     --stdin P / --stdout P / --stderr P     redirections (default /dev/null)
 *     --cwd P          working directory for the program
 *     --restrict       apply Landlock (only PROGRAM may be executed/read, no other filesystem
 *                      access, no TCP) and a seccomp filter (no fork, no sockets, no signals or
 *                      ptrace/prlimit/scheduling calls aimed at other processes, ...)
 *
 * Prints one JSON object on stdout:
 *   {"exit_code":N|null,"signal":N|null,"cpu_ms":N,"wall_ms":N,"maxrss_kb":N,
 *    "wall_timeout":bool,"setup_error":"stage"|null,"errno":N,"landlock_abi":N}
 * Exit status of fbsandbox itself: 0 if the report was produced, 2 on usage/internal error.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <sched.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>

#if defined(__x86_64__)
#define ARCH_NR AUDIT_ARCH_X86_64
#elif defined(__aarch64__)
#define ARCH_NR AUDIT_ARCH_AARCH64
#else
#error "unsupported architecture"
#endif

#ifndef __NR_landlock_create_ruleset
#define __NR_landlock_create_ruleset 444
#define __NR_landlock_add_rule 445
#define __NR_landlock_restrict_self 446
#endif
#ifndef __NR_pidfd_open
#define __NR_pidfd_open 434
#endif
#ifndef __NR_close_range
#define __NR_close_range 436
#endif

/* Landlock UAPI (defined here so old kernel headers still compile). */
struct ll_ruleset_attr { uint64_t handled_access_fs; uint64_t handled_access_net; };
struct ll_path_beneath_attr { uint64_t allowed_access; int32_t parent_fd; } __attribute__((packed));
#define LL_CREATE_RULESET_VERSION (1U << 0)
#define LL_RULE_PATH_BENEATH 1
#define LL_FS_EXECUTE (1ULL << 0)
#define LL_FS_READ_FILE (1ULL << 2)
#define LL_NET_BIND_TCP (1ULL << 0)
#define LL_NET_CONNECT_TCP (1ULL << 1)

static long cpu_ms = 1000, wall_ms = 2000, as_mb = 0, stack_mb = 0, fsize_mb = 0;
static const char *in_path = "/dev/null", *out_path = "/dev/null", *err_path = "/dev/null", *cwd = NULL;
static int restrict_mode = 0;

static int landlock_abi(void) {
    long abi = syscall(__NR_landlock_create_ruleset, NULL, 0, LL_CREATE_RULESET_VERSION);
    return abi < 0 ? 0 : (int)abi;
}

static int apply_landlock(const char *prog, int abi) {
    if (abi <= 0) return -1;
    struct ll_ruleset_attr attr = {0};
    attr.handled_access_fs = (abi >= 5) ? ((1ULL << 16) - 1) : (abi >= 3) ? ((1ULL << 15) - 1)
                           : (abi == 2) ? ((1ULL << 14) - 1) : ((1ULL << 13) - 1);
    size_t size = sizeof(uint64_t);
    if (abi >= 4) { attr.handled_access_net = LL_NET_BIND_TCP | LL_NET_CONNECT_TCP; size = sizeof(attr); }
    int rfd = (int)syscall(__NR_landlock_create_ruleset, &attr, size, 0);
    if (rfd < 0) return -1;
    struct ll_path_beneath_attr pb = { .allowed_access = LL_FS_EXECUTE | LL_FS_READ_FILE };
    pb.parent_fd = open(prog, O_PATH | O_CLOEXEC);
    if (pb.parent_fd < 0) return -1;
    if (syscall(__NR_landlock_add_rule, rfd, LL_RULE_PATH_BENEATH, &pb, 0)) return -1;
    close(pb.parent_fd);
    if (syscall(__NR_landlock_restrict_self, rfd, 0)) return -1;
    close(rfd);
    return 0;
}

/* ---- seccomp: deny-list of syscalls that could affect anything outside this process ---- */
#define MAXF 512
static struct sock_filter filt[MAXF];
static int nf = 0;
static void emit(struct sock_filter f) { if (nf < MAXF) filt[nf++] = f; }
#define LD_NR() emit((struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)))
#define LD_ARG_LO(i) emit((struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, args[i])))
#define RET(v) emit((struct sock_filter)BPF_STMT(BPF_RET | BPF_K, (v)))
#define JEQ(k, t, f) emit((struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, (k), (t), (f)))
#define JSET(k, t, f) emit((struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JSET | BPF_K, (k), (t), (f)))
#define ERRNO(e) (SECCOMP_RET_ERRNO | ((e) & SECCOMP_RET_DATA))

static void deny(int nr, int err) { JEQ((uint32_t)nr, 0, 1); RET(ERRNO(err)); }
/* allow only when the low 32 bits of args[0] equal one of a, b, c (pass b == c == a for one value) */
static void only_self(int nr, uint32_t a, uint32_t b, uint32_t c) {
    JEQ((uint32_t)nr, 0, 6);
    LD_ARG_LO(0);
    JEQ(a, 3, 0);
    JEQ(b, 2, 0);
    JEQ(c, 1, 0);
    RET(ERRNO(EPERM));
    RET(SECCOMP_RET_ALLOW);
    /* note: the accumulator now holds args[0] only inside the block, which always returns */
}

static int apply_seccomp(void) {
    uint32_t self = (uint32_t)getpid();
    emit((struct sock_filter)BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, arch)));
    JEQ(ARCH_NR, 1, 0);
    RET(SECCOMP_RET_KILL_PROCESS);
    LD_NR();
#if defined(__x86_64__)
    emit((struct sock_filter)BPF_JUMP(BPF_JMP | BPF_JGE | BPF_K, 0x40000000, 0, 1));   /* x32 ABI */
    RET(ERRNO(ENOSYS));
#endif
    /* processes: threads are fine, new processes are not */
#ifdef __NR_fork
    deny(__NR_fork, EPERM);
#endif
#ifdef __NR_vfork
    deny(__NR_vfork, EPERM);
#endif
    JEQ(__NR_clone, 0, 4);
    LD_ARG_LO(0);
    JSET(CLONE_THREAD, 0, 1);
    RET(SECCOMP_RET_ALLOW);
    RET(ERRNO(EPERM));
#ifdef __NR_clone3
    deny(__NR_clone3, ENOSYS);   /* args live in memory; glibc falls back to clone() */
#endif
    /* signals / limits / scheduling: only aimed at itself (pid 0 = own process or group) */
    only_self(__NR_kill, self, 0, (uint32_t)(-(int32_t)self));
    only_self(__NR_tkill, self, self, self);
    only_self(__NR_tgkill, self, self, self);
    only_self(__NR_prlimit64, 0, self, self);
    only_self(__NR_sched_setaffinity, 0, self, self);
    only_self(__NR_sched_setscheduler, 0, self, self);
    only_self(__NR_sched_setparam, 0, self, self);
    only_self(__NR_sched_setattr, 0, self, self);
    int denied[] = {
        __NR_socket, __NR_socketpair, __NR_connect, __NR_bind, __NR_listen, __NR_accept, __NR_accept4,
        __NR_ptrace, __NR_process_vm_readv, __NR_process_vm_writev, __NR_kcmp,
        __NR_rt_sigqueueinfo, __NR_rt_tgsigqueueinfo, __NR_setpriority, __NR_ioprio_set,
        __NR_migrate_pages, __NR_move_pages, __NR_bpf, __NR_perf_event_open, __NR_userfaultfd,
        __NR_io_uring_setup, __NR_io_uring_enter, __NR_io_uring_register,
        __NR_unshare, __NR_setns, __NR_mount, __NR_umount2, __NR_pivot_root, __NR_chroot,
        __NR_keyctl, __NR_add_key, __NR_request_key, __NR_setsid, __NR_setpgid,
#ifdef __NR_pidfd_send_signal
        __NR_pidfd_send_signal,
#endif
#ifdef __NR_pidfd_getfd
        __NR_pidfd_getfd,
#endif
#ifdef __NR_pidfd_open
        __NR_pidfd_open,
#endif
    };
    for (size_t i = 0; i < sizeof(denied) / sizeof(denied[0]); i++) deny(denied[i], EPERM);
    RET(SECCOMP_RET_ALLOW);
    if (nf >= MAXF) return -1;
    struct sock_fprog prog = { .len = (unsigned short)nf, .filter = filt };
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &prog);
}

static void set_limit(int res, rlim_t soft, rlim_t hard) {
    struct rlimit rl = { soft, hard };
    setrlimit(res, &rl);
}

struct child_err { char stage[24]; int err; };

static void child_fail(int fd, const char *stage) {
    struct child_err ce = {0};
    snprintf(ce.stage, sizeof ce.stage, "%s", stage);
    ce.err = errno;
    if (write(fd, &ce, sizeof ce) < 0) { /* nothing to do */ }
    _exit(127);
}

static long now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

int main(int argc, char **argv) {
    int i = 1;
    for (; i < argc; i++) {
        const char *a = argv[i];
        if (!strcmp(a, "--")) { i++; break; }
        if (!strcmp(a, "--restrict")) { restrict_mode = 1; continue; }
        if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", a); return 2; }
        const char *v = argv[++i];
        if (!strcmp(a, "--cpu-ms")) cpu_ms = atol(v);
        else if (!strcmp(a, "--wall-ms")) wall_ms = atol(v);
        else if (!strcmp(a, "--as-mb")) as_mb = atol(v);
        else if (!strcmp(a, "--stack-mb")) stack_mb = atol(v);
        else if (!strcmp(a, "--fsize-mb")) fsize_mb = atol(v);
        else if (!strcmp(a, "--stdin")) in_path = v;
        else if (!strcmp(a, "--stdout")) out_path = v;
        else if (!strcmp(a, "--stderr")) err_path = v;
        else if (!strcmp(a, "--cwd")) cwd = v;
        else { fprintf(stderr, "unknown option %s\n", a); return 2; }
    }
    if (i >= argc) { fprintf(stderr, "usage: fbsandbox [options] -- PROGRAM [ARGS...]\n"); return 2; }
    char **prog_argv = argv + i;
    int abi = landlock_abi();

    int pfd[2];
    if (pipe2(pfd, O_CLOEXEC)) { perror("pipe2"); return 2; }
    long t0 = now_ms();
    pid_t pid = fork();
    if (pid < 0) { perror("fork"); return 2; }
    if (pid == 0) {
        close(pfd[0]);
        setpgid(0, 0);
        prctl(PR_SET_PDEATHSIG, SIGKILL);
        if (cwd && chdir(cwd)) child_fail(pfd[1], "chdir");
        int fi = open(in_path, O_RDONLY | O_CLOEXEC);
        if (fi < 0) child_fail(pfd[1], "open_stdin");
        int fo = open(out_path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
        if (fo < 0) child_fail(pfd[1], "open_stdout");
        int fe = open(err_path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
        if (fe < 0) child_fail(pfd[1], "open_stderr");
        if (dup2(fi, 0) < 0 || dup2(fo, 1) < 0 || dup2(fe, 2) < 0) child_fail(pfd[1], "dup2");
        /* close everything except 0,1,2 and the status pipe (which is CLOEXEC) */
        for (int fd = 3; fd < 1024; fd++) if (fd != pfd[1]) close(fd);
        rlim_t cpu_s = (rlim_t)((cpu_ms + 999) / 1000 + 1);
        set_limit(RLIMIT_CPU, cpu_s, cpu_s + 1);
        if (as_mb > 0) set_limit(RLIMIT_AS, (rlim_t)as_mb << 20, (rlim_t)as_mb << 20);
        if (stack_mb > 0) set_limit(RLIMIT_STACK, (rlim_t)stack_mb << 20, (rlim_t)stack_mb << 20);
        if (fsize_mb > 0) set_limit(RLIMIT_FSIZE, (rlim_t)fsize_mb << 20, (rlim_t)fsize_mb << 20);
        set_limit(RLIMIT_CORE, 0, 0);
        if (restrict_mode) {
            if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) child_fail(pfd[1], "no_new_privs");
            if (apply_landlock(prog_argv[0], abi)) child_fail(pfd[1], "landlock");
            if (apply_seccomp()) child_fail(pfd[1], "seccomp");
        }
        char *envp[] = { "PATH=/usr/bin:/bin", "LC_ALL=C", NULL };
        execve(prog_argv[0], prog_argv, restrict_mode ? envp : environ);
        child_fail(pfd[1], "exec");
    }
    close(pfd[1]);

    int wall_timeout = 0, status = 0;
    struct rusage ru;
    memset(&ru, 0, sizeof ru);
    int pidfd = (int)syscall(__NR_pidfd_open, pid, 0);
    if (pidfd >= 0) {
        struct pollfd p = { .fd = pidfd, .events = POLLIN };
        for (;;) {
            long left = wall_ms - (now_ms() - t0);
            if (left <= 0) { wall_timeout = 1; break; }
            int r = poll(&p, 1, (int)(left > 1000000 ? 1000000 : left));
            if (r > 0) break;
            if (r < 0 && errno != EINTR) break;
        }
    } else { /* very old kernels: poll with WNOHANG */
        for (;;) {
            siginfo_t si; si.si_pid = 0;
            if (waitid(P_PID, pid, &si, WEXITED | WNOHANG | WNOWAIT) == 0 && si.si_pid == pid) break;
            if (now_ms() - t0 >= wall_ms) { wall_timeout = 1; break; }
            usleep(2000);
        }
    }
    if (wall_timeout) { kill(-pid, SIGKILL); kill(pid, SIGKILL); }
    while (wait4(pid, &status, 0, &ru) < 0 && errno == EINTR) {}
    long wall = now_ms() - t0;
    kill(-pid, SIGKILL); /* stragglers in the group, if any */

    struct child_err ce = {0};
    ssize_t n = read(pfd[0], &ce, sizeof ce);
    long cpu = ru.ru_utime.tv_sec * 1000L + ru.ru_utime.tv_usec / 1000L + ru.ru_stime.tv_sec * 1000L + ru.ru_stime.tv_usec / 1000L;

    printf("{\"exit_code\":");
    if (WIFEXITED(status)) printf("%d", WEXITSTATUS(status)); else printf("null");
    printf(",\"signal\":");
    if (WIFSIGNALED(status)) printf("%d", WTERMSIG(status)); else printf("null");
    printf(",\"cpu_ms\":%ld,\"wall_ms\":%ld,\"maxrss_kb\":%ld,\"wall_timeout\":%s,", cpu, wall, ru.ru_maxrss,
           wall_timeout ? "true" : "false");
    if (n == (ssize_t)sizeof ce) printf("\"setup_error\":\"%s\",\"errno\":%d,", ce.stage, ce.err);
    else printf("\"setup_error\":null,\"errno\":0,");
    printf("\"landlock_abi\":%d}\n", abi);
    return 0;
}

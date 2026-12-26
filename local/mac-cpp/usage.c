#include <libproc.h>
#include <mach/mach_time.h>
#include <sys/resource.h>

int sample(int pid, uint64_t *out) {
    struct rusage_info_v4 r;
    mach_timebase_info_data_t base;
    if (mach_timebase_info(&base) != KERN_SUCCESS ||
        proc_pid_rusage(pid, RUSAGE_INFO_V4, (rusage_info_t *)&r)) return -1;
    out[0] = (r.ri_user_time + r.ri_system_time) * base.numer / base.denom;
    out[1] = r.ri_resident_size;
    out[2] = r.ri_phys_footprint;
    out[3] = r.ri_lifetime_max_phys_footprint;
    out[4] = r.ri_diskio_bytesread;
    out[5] = r.ri_diskio_byteswritten;
    return 0;
}

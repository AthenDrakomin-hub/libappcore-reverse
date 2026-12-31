/* 第 104 轮 · ipc_port ip_kobject / ip_nsrequest 偏移的本地 gcc layout 探针（正式工具，长期保留）
 *
 * 选段镜像 xnu-12377.121.6 头（recovered/xnu-12377/round103|round104/ 已抓）：
 *   osfmk/ipc/ipc_object.h:220-249   struct ipc_object
 *   osfmk/ipc/ipc_types.h:219        ipc_object_type_t = __enum_decl(..., uint8_t, ...)
 *   osfmk/kern/waitq.h:272-283,305-308  WAITQ_FLAGS / WAITQ_HDR / struct waitq
 *   osfmk/kern/ticket_lock.h:116-131 hw_lck_ticket_t（4B union，uint32 lck_value）
 *   osfmk/kern/circle_queue.h:45-47  circle_queue_head_t
 *   osfmk/kern/priority_queue.h:271  priority_queue_sched_max
 *   osfmk/kern/mpsc_queue.h:50-56    struct mpsc_queue_chain
 *   osfmk/ipc/ipc_mqueue.h:83-116    struct ipc_mqueue
 *   bsd/sys/event.h:375              SLIST_HEAD(klist, knote) → struct klist = 8B
 *   osfmk/ipc/ipc_port.h:118-166     struct ipc_port（前导到 ip_nsrequest）
 *
 * 为什么需要 -DWQ_OPAQUE_ALIGN=16：
 *   waitq.h 里 struct waitq 带 __attribute__((aligned(WQ_OPAQUE_ALIGN)))，该宏在
 *   osfmk/kern/waitq.h 定义为 16（arm64）；不传 -D 时属性表达式编译不过。
 *
 * 编译：gcc -std=gnu11 -O0 -DWQ_OPAQUE_ALIGN=16 tools/xnu_ipc_port_layout_probe.c \
 *          -o .slb-scratch/round104_layout_probe && .slb-scratch/round104_layout_probe
 *
 * 关键期望输出（tests/test_round104_ipc_port_offsets.py 断言）：
 *   sizeof(ipc_object)=16 (align 8) / sizeof(waitq)=32 (align 16)
 *   sizeof(ipc_mqueue)=32 / sizeof(ipc_port)=160 (align 16)
 *   ipc_port.ip_kobject = 0x58 / ipc_port.ip_nsrequest = 0x58（同一 union）
 */
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <stddef.h>

typedef unsigned int natural_t;
typedef natural_t ipc_object_bits_t;
typedef uint8_t ipc_object_type_t;    /* __enum_decl(ipc_object_type_t, uint8_t, ...) */
typedef uint8_t ipc_object_state_t;

typedef struct { _Atomic uint32_t ref_count; } os_ref_atomic_t;

typedef struct circle_queue_head { void *head; } circle_queue_head_t;
struct priority_queue_sched_max { void *pq_root; };
struct mpsc_queue_chain { void *mpqc_next; };
typedef struct mpsc_queue_chain *mpsc_queue_chain_t;

typedef struct waitq_link_list_entry { struct waitq_link_list_entry *next; } waitq_link_list_t;

typedef uint32_t waitq_flags_t;
typedef uint32_t waitq_type_t;   /* __enum_decl(waitq_type_t, uint32_t, ...) */

typedef union hw_lck_ticket_s {
    struct {
        uint8_t lck_type;
        uint8_t lck_valid : 1;
        uint8_t lck_is_pv : 1;
        uint8_t lck_unused : 6;
        union {
            struct { uint8_t cticket; uint8_t nticket; };
            uint16_t tcurnext;
        };
    };
    uint32_t lck_value;
} hw_lck_ticket_t;

struct ipc_object {
    union {
        struct {
            ipc_object_type_t io_type;
            ipc_object_state_t io_state : 3;
            uint8_t io_filtered : 1;
            uint8_t __io_unused1 : 4;
            bool io_label_lock;
            uint8_t __io_unused2;
        };
        ipc_object_bits_t io_bits;
    };
    os_ref_atomic_t io_references;
    union {
        const void *iol_pointer;
        unsigned long iol_value;
    };
};

struct waitq {
    struct {
        waitq_type_t waitq_type : 3;
        waitq_flags_t waitq_fifo : 1, waitq_preposted : 1, waitq_eventmask : 27;
    };
    hw_lck_ticket_t waitq_interlock;
    uint8_t waitq_padding[sizeof(waitq_flags_t) - sizeof(hw_lck_ticket_t)];
    union {
        circle_queue_head_t waitq_queue;
        struct priority_queue_sched_max waitq_prio_queue;
        void *waitq_ts;
    };
    union {
        circle_queue_head_t waitq_links;
        waitq_link_list_t waitq_sellinks;
        void *waitq_inheritor;
        struct mpsc_queue_chain waitq_defer;
    };
} __attribute__((aligned(WQ_OPAQUE_ALIGN)));

struct klist { void *slh_first; };   /* SLIST_HEAD(klist, knote), bsd/sys/event.h:375 */

typedef struct ipc_mqueue {
    circle_queue_head_t imq_messages;
    uint32_t imq_seqno;             /* mach_port_seqno_t */
    uint32_t imq_receiver_name;     /* mach_port_name_t */
    uint16_t imq_msgcount;
    uint16_t imq_qlimit;
    uint32_t imq_context;
    union {
        struct klist imq_klist;
        void *imq_inheritor_knote;
        void *imq_inheritor_turnstile;
        void *imq_inheritor_thread_ref;
        void *imq_srp_owner_thread;
    };
} *ipc_mqueue_t;

struct ipc_port_request { void *p; uint32_t n; };

struct ipc_port {
    struct ipc_object ip_object;
    union {
        struct {
            waitq_type_t ip_waitq_type : 3;
            waitq_flags_t ip_waitq_fifo : 1, ip_waitq_preposted : 1,
                ip_fullwaiters : 1, ip_sprequests : 1, ip_spimportant : 1,
                ip_impdonation : 1, ip_tempowner : 1, ip_guarded : 1,
                ip_strict_guard : 1, ip_sync_link_state : 3,
                ip_sync_bootstrap_checkin : 1, ip_tg_block_tracking : 1,
                ip_has_watchport : 1, ip_kernel_iotier_override : 2,
                ip_kernel_qos_override : 3, ip_srp_lost_link : 1,
                ip_srp_msg_sent : 1, ip_bootstrap : 1, __ip_unused : 6;
        };
        struct waitq ip_waitq;
    };
    struct ipc_mqueue ip_messages;
    union { void *ip_receiver; struct ipc_port *ip_destination; unsigned long ip_timestamp; };
    union { uintptr_t ip_kobject; struct ipc_port *ip_nsrequest; };
    union { void *ip_imp_task; void *ip_sync_inheritor_port; void *ip_sync_inheritor_knote; void *ip_sync_inheritor_ts; };
    union { int ip_pid; void *ip_twe; struct ipc_port *ip_pdrequest; };
    void *ip_requests;
    void *ip_send_turnstile;
    unsigned long long ip_context;
    uint32_t ip_impcount;
    uint32_t ip_mscount;
    uint32_t ip_srights;
    uint32_t ip_sorights;
};

int main(void) {
    printf("== sizes ==\n");
    printf("sizeof(ipc_object)            = %zu (align %zu)\n", sizeof(struct ipc_object), _Alignof(struct ipc_object));
    printf("sizeof(hw_lck_ticket_t)       = %zu\n", sizeof(hw_lck_ticket_t));
    printf("sizeof(waitq)                 = %zu (align %zu)\n", sizeof(struct waitq), _Alignof(struct waitq));
    printf("sizeof(struct klist)          = %zu\n", sizeof(struct klist));
    printf("sizeof(ipc_mqueue)            = %zu (align %zu)\n", sizeof(struct ipc_mqueue), _Alignof(struct ipc_mqueue));
    printf("sizeof(ipc_port)              = %zu (align %zu)\n", sizeof(struct ipc_port), _Alignof(struct ipc_port));
    printf("\n== offsets ==\n");
    printf("ipc_object.io_bits            = 0x%zx\n", offsetof(struct ipc_object, io_bits));
    printf("ipc_object.io_references      = 0x%zx\n", offsetof(struct ipc_object, io_references));
    printf("ipc_object.iol_pointer        = 0x%zx\n", offsetof(struct ipc_object, iol_pointer));
    printf("waitq.waitq_type(bitfield)    = 0x%zx\n", 0UL);
    printf("waitq.waitq_interlock         = 0x%zx\n", offsetof(struct waitq, waitq_interlock));
    printf("waitq.waitq_queue             = 0x%zx\n", offsetof(struct waitq, waitq_queue));
    printf("waitq.waitq_links             = 0x%zx\n", offsetof(struct waitq, waitq_links));
    printf("ipc_mqueue.imq_messages       = 0x%zx\n", offsetof(struct ipc_mqueue, imq_messages));
    printf("ipc_mqueue.imq_seqno          = 0x%zx\n", offsetof(struct ipc_mqueue, imq_seqno));
    printf("ipc_mqueue.imq_klist          = 0x%zx\n", offsetof(struct ipc_mqueue, imq_klist));
    printf("ipc_port.ip_object            = 0x%zx\n", offsetof(struct ipc_port, ip_object));
    printf("ipc_port.ip_waitq             = 0x%zx\n", offsetof(struct ipc_port, ip_waitq));
    printf("ipc_port.ip_messages          = 0x%zx\n", offsetof(struct ipc_port, ip_messages));
    printf("ipc_port.ip_receiver          = 0x%zx\n", offsetof(struct ipc_port, ip_receiver));
    printf("ipc_port.ip_kobject           = 0x%zx\n", offsetof(struct ipc_port, ip_kobject));
    printf("ipc_port.ip_nsrequest         = 0x%zx\n", offsetof(struct ipc_port, ip_nsrequest));
    return 0;
}
